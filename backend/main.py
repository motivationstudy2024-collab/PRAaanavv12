from __future__ import annotations

import json
import os
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .ai_parser import build_student_announcement, get_ai_status, parse_disruption_text
from .db import db_session
from .engine import (
    load_active_constraints,
    load_all_entries,
    load_reference_data,
    plan_recovery,
    verify_decisions_before_apply,
    verify_live_timetable,
)
from .schemas import (
    AnalyzeRequest,
    ApplyDisruptionRequest,
    CustomVerifyRequest,
    RegenerateAnnouncementRequest,
)
from .seed import seed_database

# Load backend/.env if present
load_dotenv(Path(__file__).resolve().parent / ".env")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    with db_session() as conn:
        seed_database(conn, reset=False)
    yield


app = FastAPI(
    title="ClassRescue API",
    description="AI-Powered Intelligent Timetable Recovery System — AIgnite 2026 (ACES, Dept. of Computer Engineering, JSPM's RSCOE, Pune)",
    version="1.0.0",
    lifespan=lifespan,
)

DEFAULT_DEV_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
]


def _get_cors_config() -> tuple[list[str], str | None]:
    raw = os.getenv("ALLOWED_ORIGINS", "").strip()
    if raw:
        origins = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    else:
        origins = list(DEFAULT_DEV_ORIGINS)
    origin_regex = os.getenv("ALLOWED_ORIGIN_REGEX", "").strip() or None
    return origins, origin_regex


_allowed_origins, _allowed_origin_regex = _get_cors_config()

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_origin_regex=_allowed_origin_regex,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Accept"],
)


def _format_disruption_code(conn) -> str:
    row = conn.execute("SELECT COALESCE(MAX(id), 0) AS max_id FROM disruptions").fetchone()
    return f"DIS-{int(row['max_id']) + 1:03d}"


@app.get("/")
def root():
    return {
        "app": "ClassRescue API",
        "status": "online",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health")
def health():
    with db_session() as conn:
        total_entries = conn.execute("SELECT COUNT(*) FROM timetable_entries").fetchone()[0]
        active_disruptions = conn.execute("SELECT COUNT(*) FROM disruptions WHERE status = 'active'").fetchone()[0]
        verification = verify_live_timetable(conn)
    return {
        "status": "ok",
        "app": "ClassRescue",
        "ai": get_ai_status(),
        "stats": {
            "total_entries": total_entries,
            "active_disruptions": active_disruptions,
            "hard_conflicts": verification.hard_conflicts_count,
            "is_conflict_free": verification.is_valid,
        },
    }


@app.get("/api/entities")
def get_entities():
    with db_session() as conn:
        ref = load_reference_data(conn)
        constraints = load_active_constraints(conn)
    return {
        "days": list(ref["days"].values()),
        "time_slots": list(ref["slots"].values()),
        "faculty": list(ref["faculty"].values()),
        "rooms": list(ref["rooms"].values()),
        "classes": list(ref["classes"].values()),
        "subjects": list(ref["subjects"].values()),
        "active_constraints": constraints,
        "ai": get_ai_status(),
    }


@app.get("/api/dashboard")
def get_dashboard():
    with db_session() as conn:
        ref = load_reference_data(conn)
        entries = load_all_entries(conn)
        constraints = load_active_constraints(conn)
        verification = verify_live_timetable(conn)

        active_disruptions = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM disruptions WHERE status = 'active' ORDER BY id DESC"
            ).fetchall()
        ]
        total_disruptions = conn.execute("SELECT COUNT(*) FROM disruptions").fetchone()[0]
        total_announcements = conn.execute("SELECT COUNT(*) FROM announcements").fetchone()[0]
        audit_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM audit_log ORDER BY id DESC LIMIT 12"
            ).fetchall()
        ]

    recovered_count = sum(1 for e in entries if e["status"] == "recovered")
    rescheduled_count = sum(1 for e in entries if e["status"] == "rescheduled")
    cancelled_count = sum(1 for e in entries if e["status"] == "cancelled")
    normal_count = sum(1 for e in entries if e["status"] == "normal")

    # Faculty workload chart data (baseline vs current)
    fac_baseline: dict[int, int] = defaultdict(int)
    fac_current: dict[int, int] = defaultdict(int)
    for e in entries:
        fac_baseline[e["orig_faculty_id"]] += 1
        if e["status"] != "cancelled":
            fac_current[e["faculty_id"]] += 1

    faculty_workload = [
        {
            "id": f["id"],
            "name": f["name"].replace("Prof. ", "").replace("Dr. ", ""),
            "full_name": f["name"],
            "initials": f["initials"],
            "baseline": fac_baseline.get(f["id"], 0),
            "current": fac_current.get(f["id"], 0),
            "weekly_cap": f["max_daily_lectures"] * 5,
        }
        for f in ref["faculty"].values()
    ]

    # Room utilization chart data (35 weekly periods max)
    room_counts: dict[int, int] = defaultdict(int)
    room_orig_counts: dict[int, int] = defaultdict(int)
    for e in entries:
        room_orig_counts[e["orig_room_id"]] += 1
        if e["status"] != "cancelled":
            room_counts[e["room_id"]] += 1

    room_utilization = [
        {
            "id": r["id"],
            "code": r["code"],
            "name": r["name"],
            "type": r["room_type"],
            "capacity": r["capacity"],
            "sessions": room_counts.get(r["id"], 0),
            "baseline": room_orig_counts.get(r["id"], 0),
            "utilization_pct": round((room_counts.get(r["id"], 0) / 35) * 100, 1),
            "blocked": any(c.get("room_id") == r["id"] for c in constraints),
        }
        for r in ref["rooms"].values()
    ]

    # Day breakdown
    day_breakdown = []
    for d in ref["days"].values():
        day_entries = [e for e in entries if e["day_id"] == d["id"]]
        day_breakdown.append(
            {
                "day": d["code"],
                "day_name": d["name"],
                "normal": sum(1 for e in day_entries if e["status"] == "normal"),
                "recovered": sum(1 for e in day_entries if e["status"] in ("recovered", "rescheduled")),
                "cancelled": sum(1 for e in day_entries if e["status"] == "cancelled"),
            }
        )

    for ad in active_disruptions:
        ad["parsed_payload"] = json.loads(ad["parsed_payload"]) if ad["parsed_payload"] else []

    for a in audit_rows:
        a["details_json"] = json.loads(a["details_json"]) if a["details_json"] else {}

    return {
        "ai": get_ai_status(),
        "kpis": {
            "total_sessions": len(entries),
            "normal_sessions": normal_count,
            "recovered_sessions": recovered_count,
            "rescheduled_sessions": rescheduled_count,
            "cancelled_sessions": cancelled_count,
            "active_disruptions": len(active_disruptions),
            "total_disruptions": total_disruptions,
            "announcements_generated": total_announcements,
            "hard_conflicts": verification.hard_conflicts_count,
            "warnings": verification.warnings_count,
            "conflict_free_score": 100 if verification.is_valid else max(0, 100 - verification.hard_conflicts_count * 15),
        },
        "active_disruptions": active_disruptions,
        "active_constraints": constraints,
        "faculty_workload": faculty_workload,
        "room_utilization": room_utilization,
        "day_breakdown": day_breakdown,
        "recent_audit": audit_rows,
        "verification": verification.model_dump(),
    }


@app.get("/api/timetable")
def get_timetable(
    day_id: int | None = Query(default=None),
    class_id: int | None = Query(default=None),
    faculty_id: int | None = Query(default=None),
    room_id: int | None = Query(default=None),
    status: str | None = Query(default=None),
):
    with db_session() as conn:
        entries = load_all_entries(conn)
        verification = verify_live_timetable(conn)
        constraints = load_active_constraints(conn)

    if day_id is not None:
        entries = [e for e in entries if e["day_id"] == day_id]
    if class_id is not None:
        entries = [e for e in entries if e["class_id"] == class_id]
    if faculty_id is not None:
        entries = [e for e in entries if e["faculty_id"] == faculty_id]
    if room_id is not None:
        entries = [e for e in entries if e["room_id"] == room_id]
    if status is not None:
        entries = [e for e in entries if e["status"] == status]

    return {
        "count": len(entries),
        "entries": entries,
        "verification": verification.model_dump(),
        "active_constraints": constraints,
    }


@app.get("/api/timetable/verify")
def verify_timetable_endpoint():
    with db_session() as conn:
        report = verify_live_timetable(conn)
    return report.model_dump()


@app.post("/api/disruptions/analyze")
async def analyze_disruption(req: AnalyzeRequest):
    with db_session() as conn:
        ref = load_reference_data(conn)
        active_constraints = load_active_constraints(conn)

    parsed_items, parser_mode = await parse_disruption_text(
        req.text, ref, default_day_id=req.default_day_id
    )

    if not parsed_items:
        return {
            "understood": False,
            "parser_mode": parser_mode,
            "ai": get_ai_status(),
            "message": "Could not identify a specific faculty member, classroom, lab, or class in your description. Try e.g. 'Prof. Amit Joshi is absent on Monday afternoon' or 'LAB-B2 stopped working on Monday'.",
            "parsed_items": [],
            "affected_count": 0,
            "cascade_count": 0,
            "plan": [],
            "announcements_preview": [],
            "verification": None,
            "active_constraints_count": len(active_constraints),
        }

    with db_session() as conn:
        recovery = plan_recovery(conn, parsed_items)

    # Draft announcement previews strictly grounded in the verified recommended plan
    announcements_preview = []
    for p in recovery["plan"]:
        ann = build_student_announcement(
            entry=p["entry"],
            recommended=p["recommended"],
            reason=p["trigger_reason"],
            tone=req.tone,
        )
        announcements_preview.append(
            {
                "entry_id": p["entry"]["id"],
                "class_code": p["entry"]["class_code"],
                "subject_short": p["entry"]["subject_short"],
                "action": p["recommended"]["action"],
                **ann,
            }
        )

    return {
        "understood": True,
        "raw_text": req.text,
        "parser_mode": parser_mode,
        "ai": get_ai_status(),
        "parsed_items": [item.model_dump() for item in parsed_items],
        "affected_count": recovery["affected_count"],
        "cascade_count": recovery["cascade_count"],
        "plan": recovery["plan"],
        "verification": recovery["verification"],
        "announcements_preview": announcements_preview,
        "active_constraints_count": len(active_constraints),
    }


@app.post("/api/disruptions/verify-custom")
def verify_custom_plan(req: CustomVerifyRequest):
    with db_session() as conn:
        ref = load_reference_data(conn)
        entries = [dict(e) for e in load_all_entries(conn)]
        target = next((e for e in entries if e["id"] == req.entry_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Timetable entry not found")
        target["day_id"] = req.new_day_id
        target["slot_id"] = req.new_slot_id
        target["faculty_id"] = req.new_faculty_id
        target["room_id"] = req.new_room_id
        from .engine import build_blocked_sets, verify_entries
        constraints = load_active_constraints(conn)
        bf, br, fr, rr = build_blocked_sets(constraints)
        report = verify_entries(entries, ref, bf, br, fr, rr)
    return report.model_dump()


@app.post("/api/disruptions/apply")
def apply_disruption(req: ApplyDisruptionRequest):
    if not req.parsed_items:
        raise HTTPException(status_code=400, detail="No parsed disruption items provided.")

    with db_session() as conn:
        # Independent safety gate: verify ZERO hard conflicts BEFORE mutating SQLite!
        verification = verify_decisions_before_apply(conn, req.parsed_items, req.decisions)
        if not verification.is_valid:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Recovery plan blocked by deterministic conflict verifier.",
                    "conflicts": [c.model_dump() for c in verification.conflicts],
                },
            )

        code = _format_disruption_code(conn)
        entries_map = {e["id"]: e for e in load_all_entries(conn)}
        ref = load_reference_data(conn)

        recovered_count = sum(1 for d in req.decisions if d.action != "cancel")
        cancelled_count = sum(1 for d in req.decisions if d.action == "cancel")

        summary_parts = []
        for item in req.parsed_items:
            target = item.faculty_name or item.room_code or item.class_code or "Resource"
            summary_parts.append(f"{target} ({item.day_name}, {item.time_description})")
        summary = " · ".join(summary_parts)

        cur = conn.execute(
            """
            INSERT INTO disruptions (
                code, raw_text, parser_mode, parsed_payload, status,
                affected_count, recovered_count, cancelled_count, summary
            ) VALUES (?, ?, ?, ?, 'active', ?, ?, ?, ?)
            """,
            (
                code,
                req.raw_text,
                req.parser_mode,
                json.dumps([p.model_dump() for p in req.parsed_items]),
                len(req.decisions),
                recovered_count,
                cancelled_count,
                summary,
            ),
        )
        disruption_id = cur.lastrowid

        # Persist active disruption constraints so future consecutive disruptions respect them!
        for item in req.parsed_items:
            conn.execute(
                """
                INSERT INTO disruption_constraints (
                    disruption_id, disruption_type, faculty_id, room_id, class_id,
                    day_id, slot_ids, reason, severity, is_active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    disruption_id,
                    item.disruption_type,
                    item.faculty_id,
                    item.room_id,
                    item.class_id,
                    item.day_id,
                    json.dumps(item.slot_ids),
                    item.reason,
                    item.severity,
                ),
            )

        applied_changes = []
        generated_announcements = []
        reason_text = "; ".join(sorted({p.reason for p in req.parsed_items if p.reason})) or "Unplanned disruption"

        for dec in req.decisions:
            entry = entries_map.get(dec.entry_id)
            if not entry:
                continue

            new_status = (
                "cancelled"
                if dec.action == "cancel"
                else ("rescheduled" if dec.action == "reschedule_slot" else "recovered")
            )
            nf = ref["faculty"][dec.new_faculty_id]
            nr = ref["rooms"][dec.new_room_id]
            nd = ref["days"][dec.new_day_id]
            ns = ref["slots"][dec.new_slot_id]

            if dec.action == "replace_teacher":
                note = f"{code}: Sub {nf['name']} (was {entry['faculty_name']})"
            elif dec.action == "replace_room":
                note = f"{code}: Moved to {nr['code']} (was {entry['room_code']})"
            elif dec.action == "replace_both":
                note = f"{code}: {nf['name']} in {nr['code']} (dual recovery)"
            elif dec.action == "reschedule_slot":
                note = f"{code}: Rescheduled to {nd['name']} {ns['label']} ({nr['code']})"
            else:
                note = f"{code}: Cancelled ({reason_text})"

            conn.execute(
                """
                INSERT INTO recovery_changes (
                    disruption_id, entry_id, action,
                    prev_day_id, prev_slot_id, prev_faculty_id, prev_room_id,
                    prev_status, prev_last_disruption_id, prev_recovery_note,
                    new_day_id, new_slot_id, new_faculty_id, new_room_id,
                    new_status, score, reasons_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    disruption_id,
                    dec.entry_id,
                    dec.action,
                    entry["day_id"],
                    entry["slot_id"],
                    entry["faculty_id"],
                    entry["room_id"],
                    entry["status"],
                    entry["last_disruption_id"],
                    entry["recovery_note"],
                    dec.new_day_id,
                    dec.new_slot_id,
                    dec.new_faculty_id,
                    dec.new_room_id,
                    new_status,
                    dec.score,
                    json.dumps(dec.reasons),
                ),
            )

            conn.execute(
                """
                UPDATE timetable_entries
                SET day_id = ?, slot_id = ?, faculty_id = ?, room_id = ?,
                    status = ?, last_disruption_id = ?, recovery_note = ?,
                    updated_at = datetime('now', 'localtime')
                WHERE id = ?
                """,
                (
                    dec.new_day_id,
                    dec.new_slot_id,
                    dec.new_faculty_id,
                    dec.new_room_id,
                    new_status,
                    disruption_id,
                    note,
                    dec.entry_id,
                ),
            )

            rec_dict = {
                "action": dec.action,
                "new_day_name": nd["name"],
                "new_slot_display": ns["display_time"],
                "new_faculty_name": nf["name"],
                "new_room_code": nr["code"],
            }
            ann = build_student_announcement(entry, rec_dict, reason_text, tone=req.tone)
            ann_cur = conn.execute(
                """
                INSERT INTO announcements (
                    disruption_id, entry_id, class_code, title,
                    whatsapp_text, email_subject, email_body, notice_text, tone
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    disruption_id,
                    dec.entry_id,
                    entry["class_code"],
                    ann["title"],
                    ann["whatsapp_text"],
                    ann["email_subject"],
                    ann["email_body"],
                    ann["notice_text"],
                    req.tone,
                ),
            )
            generated_announcements.append(
                {
                    "id": ann_cur.lastrowid,
                    "disruption_id": disruption_id,
                    "disruption_code": code,
                    "class_code": entry["class_code"],
                    "tone": req.tone,
                    **ann,
                }
            )
            applied_changes.append({"entry_id": dec.entry_id, "note": note, "action": dec.action})

        # Post-apply audit verification inside same transaction
        post_verification = verify_live_timetable(conn)
        if not post_verification.is_valid:
            raise HTTPException(status_code=500, detail="Post-apply verification failed; transaction rolled back.")

        conn.execute(
            """
            INSERT INTO audit_log (event_type, disruption_id, message, details_json)
            VALUES (?, ?, ?, ?)
            """,
            (
                "disruption_applied",
                disruption_id,
                f"Applied {code}: {recovered_count} recovered, {cancelled_count} cancelled — 0 conflicts verified.",
                json.dumps({"code": code, "summary": summary, "parser_mode": req.parser_mode}),
            ),
        )

    return {
        "disruption_id": disruption_id,
        "code": code,
        "summary": summary,
        "recovered_count": recovered_count,
        "cancelled_count": cancelled_count,
        "applied_changes": applied_changes,
        "announcements": generated_announcements,
        "verification": post_verification.model_dump(),
    }


@app.get("/api/disruptions")
def list_disruptions():
    with db_session() as conn:
        rows = [
            dict(r)
            for r in conn.execute("SELECT * FROM disruptions ORDER BY id DESC").fetchall()
        ]
        for row in rows:
            row["parsed_payload"] = json.loads(row["parsed_payload"]) if row["parsed_payload"] else []
            changes = [
                dict(c)
                for c in conn.execute(
                    """
                    SELECT
                        rc.*,
                        sg.code AS class_code,
                        s.short_name AS subject_short, s.name AS subject_name,
                        pd.name AS prev_day_name, pts.label AS prev_slot_label,
                        pf.name AS prev_faculty_name, pr.code AS prev_room_code,
                        nd.name AS new_day_name, nts.label AS new_slot_label,
                        nf.name AS new_faculty_name, nr.code AS new_room_code
                    FROM recovery_changes rc
                    JOIN timetable_entries e ON e.id = rc.entry_id
                    JOIN student_groups sg ON sg.id = e.class_id
                    JOIN subjects s ON s.id = e.subject_id
                    JOIN days pd ON pd.id = rc.prev_day_id
                    JOIN time_slots pts ON pts.id = rc.prev_slot_id
                    JOIN faculty pf ON pf.id = rc.prev_faculty_id
                    JOIN rooms pr ON pr.id = rc.prev_room_id
                    JOIN days nd ON nd.id = rc.new_day_id
                    JOIN time_slots nts ON nts.id = rc.new_slot_id
                    JOIN faculty nf ON nf.id = rc.new_faculty_id
                    JOIN rooms nr ON nr.id = rc.new_room_id
                    WHERE rc.disruption_id = ?
                    ORDER BY rc.id
                    """,
                    (row["id"],),
                ).fetchall()
            ]
            for c in changes:
                c["reasons"] = json.loads(c["reasons_json"]) if c["reasons_json"] else []
            row["changes"] = changes
            row["constraints"] = [
                {**dict(dc), "slot_ids": json.loads(dc["slot_ids"]) if dc["slot_ids"] else []}
                for dc in conn.execute(
                    "SELECT * FROM disruption_constraints WHERE disruption_id = ?",
                    (row["id"],),
                ).fetchall()
            ]
    return {"disruptions": rows}


@app.post("/api/disruptions/{disruption_id}/rollback")
def rollback_disruption(disruption_id: int):
    with db_session() as conn:
        dis = conn.execute("SELECT * FROM disruptions WHERE id = ?", (disruption_id,)).fetchone()
        if not dis:
            raise HTTPException(status_code=404, detail="Disruption not found.")
        if dis["status"] != "active":
            raise HTTPException(status_code=400, detail="Disruption is already rolled back.")

        # Check if a newer active disruption touched any of the same entries (cascade safety!)
        my_changes = conn.execute(
            "SELECT * FROM recovery_changes WHERE disruption_id = ? ORDER BY id DESC",
            (disruption_id,),
        ).fetchall()
        my_entry_ids = [c["entry_id"] for c in my_changes]
        if my_entry_ids:
            placeholders = ",".join("?" for _ in my_entry_ids)
            newer = conn.execute(
                f"""
                SELECT DISTINCT d.code
                FROM recovery_changes rc
                JOIN disruptions d ON d.id = rc.disruption_id
                WHERE d.status = 'active' AND d.id > ? AND rc.entry_id IN ({placeholders})
                """,
                [disruption_id, *my_entry_ids],
            ).fetchall()
            if newer:
                codes = ", ".join(r["code"] for r in newer)
                raise HTTPException(
                    status_code=409,
                    detail=f"Cannot roll back {dis['code']} before rolling back dependent later disruption(s): {codes}.",
                )

        # Restore snapshots
        for ch in my_changes:
            conn.execute(
                """
                UPDATE timetable_entries
                SET day_id = ?, slot_id = ?, faculty_id = ?, room_id = ?,
                    status = ?, last_disruption_id = ?, recovery_note = ?,
                    updated_at = datetime('now', 'localtime')
                WHERE id = ?
                """,
                (
                    ch["prev_day_id"],
                    ch["prev_slot_id"],
                    ch["prev_faculty_id"],
                    ch["prev_room_id"],
                    ch["prev_status"],
                    ch["prev_last_disruption_id"],
                    ch["prev_recovery_note"],
                    ch["entry_id"],
                ),
            )

        conn.execute(
            "UPDATE disruption_constraints SET is_active = 0 WHERE disruption_id = ?",
            (disruption_id,),
        )
        conn.execute(
            "UPDATE disruptions SET status = 'rolled_back', rolled_back_at = datetime('now', 'localtime') WHERE id = ?",
            (disruption_id,),
        )
        conn.execute(
            """
            INSERT INTO audit_log (event_type, disruption_id, message, details_json)
            VALUES (?, ?, ?, ?)
            """,
            (
                "disruption_rolled_back",
                disruption_id,
                f"Rolled back {dis['code']} and restored {len(my_changes)} timetable entries.",
                json.dumps({"code": dis["code"], "restored": len(my_changes)}),
            ),
        )
        verification = verify_live_timetable(conn)

    return {
        "rolled_back": True,
        "code": dis["code"],
        "restored_count": len(my_changes),
        "verification": verification.model_dump(),
    }


@app.get("/api/announcements")
def list_announcements(disruption_id: int | None = None, class_code: str | None = None):
    with db_session() as conn:
        query = """
            SELECT a.*, d.code AS disruption_code, d.status AS disruption_status, d.summary AS disruption_summary
            FROM announcements a
            JOIN disruptions d ON d.id = a.disruption_id
            WHERE 1=1
        """
        params: list[Any] = []
        if disruption_id is not None:
            query += " AND a.disruption_id = ?"
            params.append(disruption_id)
        if class_code:
            query += " AND a.class_code = ?"
            params.append(class_code)
        query += " ORDER BY a.id DESC"
        rows = [dict(r) for r in conn.execute(query, params).fetchall()]
    return {"announcements": rows}


@app.post("/api/announcements/regenerate")
def regenerate_announcement(req: RegenerateAnnouncementRequest):
    if not req.announcement_id:
        raise HTTPException(status_code=400, detail="announcement_id is required")
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT a.*, d.parsed_payload
            FROM announcements a
            JOIN disruptions d ON d.id = a.disruption_id
            WHERE a.id = ?
            """,
            (req.announcement_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Announcement not found")

        rc = conn.execute(
            """
            SELECT
                rc.*,
                sg.code AS class_code,
                s.name AS subject_name, s.short_name AS subject_short,
                e.batch_label,
                pd.name AS day_name, pts.display_time AS slot_display,
                pf.name AS faculty_name, pr.code AS room_code,
                nd.name AS new_day_name, nts.display_time AS new_slot_display,
                nf.name AS new_faculty_name, nr.code AS new_room_code
            FROM recovery_changes rc
            JOIN timetable_entries e ON e.id = rc.entry_id
            JOIN student_groups sg ON sg.id = e.class_id
            JOIN subjects s ON s.id = e.subject_id
            JOIN days pd ON pd.id = rc.prev_day_id
            JOIN time_slots pts ON pts.id = rc.prev_slot_id
            JOIN faculty pf ON pf.id = rc.prev_faculty_id
            JOIN rooms pr ON pr.id = rc.prev_room_id
            JOIN days nd ON nd.id = rc.new_day_id
            JOIN time_slots nts ON nts.id = rc.new_slot_id
            JOIN faculty nf ON nf.id = rc.new_faculty_id
            JOIN rooms nr ON nr.id = rc.new_room_id
            WHERE rc.disruption_id = ? AND rc.entry_id = ?
            LIMIT 1
            """,
            (row["disruption_id"], row["entry_id"]),
        ).fetchone()
        if not rc:
            raise HTTPException(status_code=404, detail="Associated recovery change not found")

        parsed = json.loads(row["parsed_payload"]) if row["parsed_payload"] else []
        reason = "; ".join(sorted({p.get("reason", "") for p in parsed if p.get("reason")})) or "Unplanned disruption"
        updated = build_student_announcement(dict(rc), dict(rc), reason, tone=req.tone)
        conn.execute(
            """
            UPDATE announcements
            SET title = ?, whatsapp_text = ?, email_subject = ?, email_body = ?, notice_text = ?, tone = ?
            WHERE id = ?
            """,
            (
                updated["title"],
                updated["whatsapp_text"],
                updated["email_subject"],
                updated["email_body"],
                updated["notice_text"],
                req.tone,
                req.announcement_id,
            ),
        )
        new_row = dict(
            conn.execute(
                """
                SELECT a.*, d.code AS disruption_code, d.status AS disruption_status
                FROM announcements a JOIN disruptions d ON d.id = a.disruption_id
                WHERE a.id = ?
                """,
                (req.announcement_id,),
            ).fetchone()
        )
    return {"announcement": new_row}


@app.post("/api/demo/reset")
def reset_demo():
    with db_session() as conn:
        result = seed_database(conn, reset=True)
        verification = verify_live_timetable(conn)
    return {
        "reset": True,
        **result,
        "verification": verification.model_dump(),
    }


@app.get("/api/faculty/{faculty_id}/availability")
def faculty_availability(faculty_id: int):
    with db_session() as conn:
        ref = load_reference_data(conn)
        if faculty_id not in ref["faculty"]:
            raise HTTPException(status_code=404, detail="Faculty not found")
        entries = [e for e in load_all_entries(conn) if e["faculty_id"] == faculty_id and e["status"] != "cancelled"]
        constraints = [c for c in load_active_constraints(conn) if c.get("faculty_id") == faculty_id]
    return {
        "faculty": ref["faculty"][faculty_id],
        "sessions": entries,
        "constraints": constraints,
    }


@app.get("/api/rooms/{room_id}/availability")
def room_availability(room_id: int):
    with db_session() as conn:
        ref = load_reference_data(conn)
        if room_id not in ref["rooms"]:
            raise HTTPException(status_code=404, detail="Room not found")
        entries = [e for e in load_all_entries(conn) if e["room_id"] == room_id and e["status"] != "cancelled"]
        constraints = [c for c in load_active_constraints(conn) if c.get("room_id") == room_id]
    return {
        "room": ref["rooms"][room_id],
        "sessions": entries,
        "constraints": constraints,
    }
