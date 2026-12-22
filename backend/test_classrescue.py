import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_classrescue.db"
    monkeypatch.setenv("CLASSRESCUE_DB_PATH", str(db_file))
    monkeypatch.setenv("GEMINI_API_KEY", "")  # Ensure deterministic fallback testing

    from backend.main import app

    with TestClient(app) as tc:
        tc.post("/api/demo/reset")
        yield tc


def test_seed_is_100_percent_conflict_free(client: TestClient):
    res = client.get("/api/timetable/verify")
    assert res.status_code == 200
    data = res.json()
    assert data["is_valid"] is True, f"Seed has conflicts: {data['conflicts']}"
    assert data["hard_conflicts_count"] == 0
    assert data["total_entries_checked"] >= 80


def test_consecutive_multi_disruption_cascade_and_rollback(client: TestClient):
    # Disruption 1: Prof. Amit Joshi absent Monday full day
    r1 = client.post(
        "/api/disruptions/analyze",
        json={"text": "Prof. Amit Joshi is sick and absent on Monday all day"},
    )
    assert r1.status_code == 200
    p1 = r1.json()
    assert p1["understood"] is True
    assert p1["parser_mode"] == "fallback"
    assert p1["affected_count"] >= 3
    assert p1["verification"]["is_valid"] is True

    decisions1 = [
        {
            "entry_id": item["entry"]["id"],
            "action": item["recommended"]["action"],
            "new_day_id": item["recommended"]["new_day_id"],
            "new_slot_id": item["recommended"]["new_slot_id"],
            "new_faculty_id": item["recommended"]["new_faculty_id"],
            "new_room_id": item["recommended"]["new_room_id"],
            "score": item["recommended"]["score"],
            "reasons": item["recommended"]["reasons"],
        }
        for item in p1["plan"]
    ]
    a1 = client.post(
        "/api/disruptions/apply",
        json={
            "raw_text": p1["raw_text"],
            "parser_mode": p1["parser_mode"],
            "parsed_items": p1["parsed_items"],
            "decisions": decisions1,
            "tone": "concise",
        },
    )
    assert a1.status_code == 200
    d1_id = a1.json()["disruption_id"]
    assert a1.json()["verification"]["is_valid"] is True

    # Disruption 2: Lab B2 stops working on Monday afternoon (cascades onto CN Lab!)
    r2 = client.post(
        "/api/disruptions/analyze",
        json={"text": "LAB-B2 stopped working on Monday afternoon due to power outage"},
    )
    assert r2.status_code == 200
    p2 = r2.json()
    assert p2["understood"] is True
    assert p2["affected_count"] >= 1
    assert p2["cascade_count"] >= 1  # CN Lab was already recovered in Disruption 1!
    assert p2["verification"]["is_valid"] is True

    decisions2 = [
        {
            "entry_id": item["entry"]["id"],
            "action": item["recommended"]["action"],
            "new_day_id": item["recommended"]["new_day_id"],
            "new_slot_id": item["recommended"]["new_slot_id"],
            "new_faculty_id": item["recommended"]["new_faculty_id"],
            "new_room_id": item["recommended"]["new_room_id"],
            "score": item["recommended"]["score"],
            "reasons": item["recommended"]["reasons"],
        }
        for item in p2["plan"]
    ]
    a2 = client.post(
        "/api/disruptions/apply",
        json={
            "raw_text": p2["raw_text"],
            "parser_mode": p2["parser_mode"],
            "parsed_items": p2["parsed_items"],
            "decisions": decisions2,
            "tone": "urgent",
        },
    )
    assert a2.status_code == 200
    d2_id = a2.json()["disruption_id"]
    assert a2.json()["verification"]["is_valid"] is True

    # Disruption 3: Compound prompt hitting teacher AND classroom simultaneously
    r3 = client.post(
        "/api/disruptions/analyze",
        json={"text": "Dr. Priya Patil is on medical leave on Monday and CR-301 projector failed on Monday morning"},
    )
    assert r3.status_code == 200
    p3 = r3.json()
    assert len(p3["parsed_items"]) >= 2
    assert p3["affected_count"] >= 2
    assert p3["verification"]["is_valid"] is True

    # Cannot roll back d1 before d2 because d2 cascaded on d1's entry
    rb_blocked = client.post(f"/api/disruptions/{d1_id}/rollback")
    assert rb_blocked.status_code == 409

    # Rolling back d2 then d1 succeeds and stays conflict-free
    assert client.post(f"/api/disruptions/{d2_id}/rollback").status_code == 200
    assert client.post(f"/api/disruptions/{d1_id}/rollback").status_code == 200
    assert client.get("/api/timetable/verify").json()["is_valid"] is True


def test_announcements_generated_and_regenerated(client: TestClient):
    r = client.post("/api/disruptions/analyze", json={"text": "Prof. Rajesh Kulkarni absent on Tuesday morning"})
    p = r.json()
    decisions = [
        {
            "entry_id": item["entry"]["id"],
            "action": item["recommended"]["action"],
            "new_day_id": item["recommended"]["new_day_id"],
            "new_slot_id": item["recommended"]["new_slot_id"],
            "new_faculty_id": item["recommended"]["new_faculty_id"],
            "new_room_id": item["recommended"]["new_room_id"],
            "score": item["recommended"]["score"],
            "reasons": item["recommended"]["reasons"],
        }
        for item in p["plan"]
    ]
    applied = client.post(
        "/api/disruptions/apply",
        json={
            "raw_text": p["raw_text"],
            "parser_mode": p["parser_mode"],
            "parsed_items": p["parsed_items"],
            "decisions": decisions,
            "tone": "concise",
        },
    ).json()
    assert len(applied["announcements"]) >= 1
    ann_id = applied["announcements"][0]["id"]
    regen = client.post("/api/announcements/regenerate", json={"announcement_id": ann_id, "tone": "formal"})
    assert regen.status_code == 200
    assert "RSCOE" in regen.json()["announcement"]["whatsapp_text"]
