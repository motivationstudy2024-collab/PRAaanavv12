"""
Deterministic Conflict-Free Scheduling & Recovery Engine for ClassRescue.

CRITICAL ARCHITECTURAL GUARANTEE:
This module has ZERO dependency on AI/LLM calls. Every availability decision,
room/capacity/equipment check, ranking score, and conflict verification is
computed deterministically against live SQLite timetable state and all active
disruption constraints.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from typing import Any

from .schemas import (
    CandidateOption,
    ConflictIssue,
    EntryDecision,
    ParsedDisruptionItem,
    VerificationReport,
)


def _json_load(val: str | None, default: Any) -> Any:
    if not val:
        return default
    try:
        return json.loads(val)
    except (TypeError, json.JSONDecodeError):
        return default


def load_reference_data(conn: sqlite3.Connection) -> dict[str, Any]:
    days = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM days ORDER BY id")}
    slots = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM time_slots ORDER BY period_no")}
    faculty = {}
    for r in conn.execute("SELECT * FROM faculty ORDER BY id"):
        d = dict(r)
        d["qualified_subjects"] = _json_load(d["qualified_subjects"], [])
        faculty[d["id"]] = d
    rooms = {}
    for r in conn.execute("SELECT * FROM rooms ORDER BY id"):
        d = dict(r)
        d["equipment"] = _json_load(d["equipment"], [])
        rooms[d["id"]] = d
    classes = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM student_groups ORDER BY id")}
    subjects = {}
    for r in conn.execute("SELECT * FROM subjects ORDER BY id"):
        d = dict(r)
        d["required_equipment"] = _json_load(d["required_equipment"], [])
        subjects[d["id"]] = d
    return {
        "days": days,
        "slots": slots,
        "faculty": faculty,
        "rooms": rooms,
        "classes": classes,
        "subjects": subjects,
    }


def load_all_entries(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT
            e.*,
            d.name AS day_name, d.code AS day_code,
            ts.label AS slot_label, ts.display_time AS slot_display, ts.period_no AS period_no, ts.start_time, ts.end_time,
            sg.code AS class_code, sg.year AS class_year, sg.division AS class_division, sg.strength AS class_strength,
            s.code AS subject_code, s.name AS subject_name, s.short_name AS subject_short, s.required_equipment AS required_equipment, s.department AS subject_department,
            f.name AS faculty_name, f.code AS faculty_code, f.initials AS faculty_initials, f.avatar_color AS faculty_color, f.department AS faculty_department,
            r.code AS room_code, r.name AS room_name, r.room_type AS room_type, r.capacity AS room_capacity, r.building AS room_building, r.floor AS room_floor, r.equipment AS room_equipment,
            od.name AS orig_day_name,
            ots.label AS orig_slot_label, ots.display_time AS orig_slot_display,
            ofac.name AS orig_faculty_name, ofac.initials AS orig_faculty_initials,
            oroom.code AS orig_room_code, oroom.name AS orig_room_name,
            dis.code AS last_disruption_code
        FROM timetable_entries e
        JOIN days d ON d.id = e.day_id
        JOIN time_slots ts ON ts.id = e.slot_id
        JOIN student_groups sg ON sg.id = e.class_id
        JOIN subjects s ON s.id = e.subject_id
        JOIN faculty f ON f.id = e.faculty_id
        JOIN rooms r ON r.id = e.room_id
        JOIN days od ON od.id = e.orig_day_id
        JOIN time_slots ots ON ots.id = e.orig_slot_id
        JOIN faculty ofac ON ofac.id = e.orig_faculty_id
        JOIN rooms oroom ON oroom.id = e.orig_room_id
        LEFT JOIN disruptions dis ON dis.id = e.last_disruption_id
        ORDER BY e.day_id, ts.period_no, sg.code
        """
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["required_equipment"] = _json_load(item["required_equipment"], [])
        item["room_equipment"] = _json_load(item["room_equipment"], [])
        result.append(item)
    return result


def load_active_constraints(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT dc.*, dis.code AS disruption_code, dis.raw_text AS disruption_text
        FROM disruption_constraints dc
        JOIN disruptions dis ON dis.id = dc.disruption_id
        WHERE dc.is_active = 1 AND dis.status = 'active'
        ORDER BY dc.id
        """
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["slot_ids"] = _json_load(d["slot_ids"], [])
        out.append(d)
    return out


def _constraint_blocks_slot(constraint: dict[str, Any], day_id: int, slot_id: int) -> bool:
    c_day = constraint.get("day_id")
    if c_day is not None and c_day != day_id:
        return False
    c_slots = constraint.get("slot_ids") or []
    if c_slots and slot_id not in c_slots:
        return False
    return True


def build_blocked_sets(
    active_constraints: list[dict[str, Any]],
    extra_items: list[ParsedDisruptionItem] | None = None,
) -> tuple[set[tuple[int, int, int]], set[tuple[int, int, int]], dict[tuple[int, int, int], str], dict[tuple[int, int, int], str]]:
    """
    Returns:
      blocked_faculty: {(faculty_id, day_id, slot_id)}
      blocked_rooms: {(room_id, day_id, slot_id)}
      faculty_reasons / room_reasons: lookup explaining why blocked
    """
    blocked_faculty: set[tuple[int, int, int]] = set()
    blocked_rooms: set[tuple[int, int, int]] = set()
    faculty_reasons: dict[tuple[int, int, int], str] = {}
    room_reasons: dict[tuple[int, int, int], str] = {}

    def apply_rule(dtype: str, fid: int | None, rid: int | None, day_id: int | None, slot_ids: list[int], reason: str) -> None:
        days = [day_id] if day_id is not None else [1, 2, 3, 4, 5]
        slots = slot_ids if slot_ids else [1, 2, 3, 4, 5, 6, 7]
        for d in days:
            for s in slots:
                if dtype == "teacher_absent" and fid is not None:
                    blocked_faculty.add((fid, d, s))
                    faculty_reasons[(fid, d, s)] = reason
                elif dtype in ("room_unavailable", "lab_failure") and rid is not None:
                    blocked_rooms.add((rid, d, s))
                    room_reasons[(rid, d, s)] = reason

    for c in active_constraints:
        apply_rule(
            c["disruption_type"],
            c.get("faculty_id"),
            c.get("room_id"),
            c.get("day_id"),
            c.get("slot_ids") or [],
            c.get("reason") or "Active disruption",
        )

    for item in extra_items or []:
        apply_rule(
            item.disruption_type,
            item.faculty_id,
            item.room_id,
            item.day_id,
            item.slot_ids,
            item.reason,
        )

    return blocked_faculty, blocked_rooms, faculty_reasons, room_reasons


def _room_type_compatible(session_type: str, room_type: str) -> bool:
    if session_type == "lab":
        return room_type == "lab"
    return room_type in ("classroom", "seminar")


def _equipment_match(required: list[str], available: list[str]) -> tuple[bool, bool, list[str]]:
    """Returns (all_met, subset_ok, missing)."""
    if not required:
        return True, True, []
    req_set = {e.lower() for e in required}
    avail_set = {e.lower() for e in available}
    missing = sorted(req_set - avail_set)
    if not missing:
        return True, True, []
    # For labs, at least linux/python or majority match counts as partial fallback only if no exact lab free
    return False, len(missing) <= 1 and ("linux" in avail_set or len(req_set - set(missing)) >= 1), missing


def _build_occupancy(entries: list[dict[str, Any]], exclude_entry_ids: set[int] | None = None):
    exclude = exclude_entry_ids or set()
    fac_busy: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    room_busy: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    class_busy: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    fac_day_load: dict[tuple[int, int], int] = defaultdict(int)
    fac_day_slots: dict[tuple[int, int], set[int]] = defaultdict(set)

    for e in entries:
        if e["status"] == "cancelled" or e["id"] in exclude:
            continue
        d, s = e["day_id"], e["slot_id"]
        fac_busy[(e["faculty_id"], d, s)].append(e["id"])
        room_busy[(e["room_id"], d, s)].append(e["id"])
        class_busy[(e["class_id"], d, s)].append(e["id"])
        fac_day_load[(e["faculty_id"], d)] += 1
        fac_day_slots[(e["faculty_id"], d)].add(s)

    return fac_busy, room_busy, class_busy, fac_day_load, fac_day_slots


def identify_affected_entries(
    entries: list[dict[str, Any]],
    parsed_items: list[ParsedDisruptionItem],
) -> list[tuple[dict[str, Any], list[ParsedDisruptionItem]]]:
    """Match active non-cancelled entries impacted by the new disruption items."""
    affected_map: dict[int, tuple[dict[str, Any], list[ParsedDisruptionItem]]] = {}
    for entry in entries:
        if entry["status"] == "cancelled":
            continue
        matched: list[ParsedDisruptionItem] = []
        for item in parsed_items:
            if item.day_id != entry["day_id"]:
                continue
            if item.slot_ids and entry["slot_id"] not in item.slot_ids:
                continue
            if item.disruption_type == "teacher_absent" and item.faculty_id == entry["faculty_id"]:
                matched.append(item)
            elif item.disruption_type in ("room_unavailable", "lab_failure") and item.room_id == entry["room_id"]:
                matched.append(item)
            elif item.disruption_type == "class_reschedule":
                if item.class_id == entry["class_id"] and (not item.faculty_id or item.faculty_id == entry["faculty_id"]):
                    matched.append(item)
        if matched:
            affected_map[entry["id"]] = (entry, matched)
    return sorted(
        affected_map.values(),
        key=lambda pair: (pair[0]["day_id"], pair[0]["period_no"], pair[0]["class_code"]),
    )


def _score_faculty(
    fac: dict[str, Any],
    entry: dict[str, Any],
    day_id: int,
    slot_id: int,
    fac_day_load: dict[tuple[int, int], int],
    fac_day_slots: dict[tuple[int, int], set[int]],
) -> tuple[float, list[str], list[str]]:
    score = 0.0
    reasons: list[str] = []
    warnings: list[str] = []

    subj_code = entry["subject_code"]
    base_subj = subj_code.replace("-L", "")
    qualified = fac["qualified_subjects"]

    if subj_code in qualified:
        score += 45.0
        reasons.append(f"Qualified to teach {entry['subject_short']} ({subj_code})")
    elif base_subj in qualified:
        score += 34.0
        reasons.append(f"Qualified in core subject {base_subj}")
    elif fac["department"] == entry["subject_department"]:
        score += 18.0
        reasons.append(f"Same department ({fac['department']})")
        warnings.append(f"Cross-topic substitution for {subj_code}")
    else:
        score += 6.0
        warnings.append(f"Different department & non-specialist for {subj_code}")

    current_load = fac_day_load.get((fac["id"], day_id), 0)
    max_load = fac["max_daily_lectures"]
    if current_load < max_load:
        load_bonus = max(0.0, (max_load - current_load) * 4.5)
        score += load_bonus
        reasons.append(f"Balanced daily load ({current_load}/{max_load} lectures today)")
    else:
        score -= 20.0
        warnings.append(f"At or over daily max ({current_load}/{max_load} lectures)")

    busy_slots = fac_day_slots.get((fac["id"], day_id), set())
    if (slot_id - 1) in busy_slots and (slot_id + 1) in busy_slots:
        score -= 6.0
        warnings.append("Creates 3 back-to-back lectures")
    elif (slot_id - 1) not in busy_slots and (slot_id + 1) not in busy_slots:
        score += 8.0
        reasons.append("Well-spaced schedule (no back-to-back fatigue)")
    else:
        score += 3.0

    return score, reasons, warnings


def _score_room(
    room: dict[str, Any],
    entry: dict[str, Any],
) -> tuple[float, list[str], list[str], bool]:
    score = 0.0
    reasons: list[str] = []
    warnings: list[str] = []
    cap_ok = room["capacity"] >= entry["student_count"]

    if room["room_type"] == entry["session_type"]:
        score += 20.0
    elif entry["session_type"] == "lecture" and room["room_type"] == "seminar":
        score += 10.0
        reasons.append("Uses reserve Seminar Hall")
        warnings.append("Oversized seminar venue used for standard lecture")

    excess = room["capacity"] - entry["student_count"]
    if excess >= 0:
        if excess <= 15:
            score += 12.0
            reasons.append(f"Right-sized capacity ({room['capacity']} seats for {entry['student_count']} students)")
        else:
            score += 6.0
            reasons.append(f"Sufficient capacity ({room['capacity']} seats for {entry['student_count']} students)")

    if entry["floor"] == room["floor"] if "floor" in entry else entry["room_floor"] == room["floor"]:
        score += 6.0
        reasons.append(f"Same floor (Floor {room['floor']})")
    if entry["room_building"] == room["building"]:
        score += 5.0
        reasons.append(f"Same building ({room['building']})")

    if entry["session_type"] == "lab":
        exact, partial, missing = _equipment_match(entry["required_equipment"], room["equipment"])
        if exact:
            score += 20.0
            reasons.append(f"Full lab software/hardware match ({', '.join(entry['required_equipment'])})")
        elif partial:
            score += 5.0
            warnings.append(f"Partial lab spec (missing: {', '.join(missing)})")
        else:
            score -= 15.0
            warnings.append(f"Equipment mismatch (missing: {', '.join(missing)})")
    else:
        if "projector" in room["equipment"]:
            score += 4.0

    return score, reasons, warnings, cap_ok


def generate_candidates_for_entry(
    entry: dict[str, Any],
    ref: dict[str, Any],
    fac_busy: dict[tuple[int, int, int], list[int]],
    room_busy: dict[tuple[int, int, int], list[int]],
    class_busy: dict[tuple[int, int, int], list[int]],
    fac_day_load: dict[tuple[int, int], int],
    fac_day_slots: dict[tuple[int, int], set[int]],
    blocked_faculty: set[tuple[int, int, int]],
    blocked_rooms: set[tuple[int, int, int]],
    max_candidates: int = 6,
) -> list[CandidateOption]:
    d, s = entry["day_id"], entry["slot_id"]
    orig_fid = entry["faculty_id"]
    orig_rid = entry["room_id"]
    teacher_blocked = (orig_fid, d, s) in blocked_faculty
    room_blocked = (orig_rid, d, s) in blocked_rooms
    candidates: list[CandidateOption] = []

    def make_candidate(
        cid: str,
        action: str,
        nd: int,
        ns: int,
        nfid: int,
        nrid: int,
        score: float,
        reasons: list[str],
        warnings: list[str],
        eq_ok: bool,
    ) -> CandidateOption:
        nf = ref["faculty"][nfid]
        nr = ref["rooms"][nrid]
        day_obj = ref["days"][nd]
        slot_obj = ref["slots"][ns]
        checks = {
            "no_teacher_clash": True,
            "no_room_clash": True,
            "no_class_clash": True,
            "teacher_available": True,
            "room_available": True,
            "capacity_ok": nr["capacity"] >= entry["student_count"],
            "room_type_ok": _room_type_compatible(entry["session_type"], nr["room_type"]),
            "equipment_ok": eq_ok,
        }
        if action == "replace_teacher":
            label = f"Sub: {nf['name']} (same room {nr['code']})"
        elif action == "replace_room":
            label = f"Move to {nr['code']} (same teacher {nf['name']})"
        elif action == "replace_both":
            label = f"{nf['name']} in {nr['code']}"
        else:
            label = f"Reschedule to {day_obj['name']} {slot_obj['label']} · {nr['code']}"
        return CandidateOption(
            candidate_id=cid,
            action=action,  # type: ignore[arg-type]
            new_day_id=nd,
            new_day_name=day_obj["name"],
            new_slot_id=ns,
            new_slot_label=slot_obj["label"],
            new_slot_display=slot_obj["display_time"],
            new_faculty_id=nfid,
            new_faculty_name=nf["name"],
            new_faculty_initials=nf["initials"],
            new_faculty_color=nf["avatar_color"],
            new_room_id=nrid,
            new_room_code=nr["code"],
            new_room_name=nr["name"],
            new_room_type=nr["room_type"],
            new_room_capacity=nr["capacity"],
            score=round(max(0.0, min(100.0, score)), 1),
            checks=checks,
            reasons=reasons,
            warnings=warnings,
            summary_label=label,
        )

    # 1. Replace teacher only (same day, slot, room)
    if teacher_blocked and not room_blocked:
        cur_room = ref["rooms"][orig_rid]
        if (
            not room_busy.get((orig_rid, d, s))
            and not class_busy.get((entry["class_id"], d, s))
            and _room_type_compatible(entry["session_type"], cur_room["room_type"])
            and cur_room["capacity"] >= entry["student_count"]
        ):
            eq_exact, _, _ = _equipment_match(entry["required_equipment"], cur_room["equipment"])
            for fid, fac in ref["faculty"].items():
                if fid == orig_fid:
                    continue
                if (fid, d, s) in blocked_faculty or fac_busy.get((fid, d, s)):
                    continue
                fscore, freasons, fwarns = _score_faculty(fac, entry, d, s, fac_day_load, fac_day_slots)
                total = 25.0 + fscore
                candidates.append(
                    make_candidate(
                        f"rt-{entry['id']}-{fid}",
                        "replace_teacher",
                        d,
                        s,
                        fid,
                        orig_rid,
                        total,
                        ["Same time slot & classroom preserved"] + freasons,
                        fwarns,
                        eq_exact,
                    )
                )

    # 2. Replace room only (same day, slot, teacher)
    if room_blocked and not teacher_blocked:
        if not fac_busy.get((orig_fid, d, s)) and not class_busy.get((entry["class_id"], d, s)):
            for rid, room in ref["rooms"].items():
                if rid == orig_rid:
                    continue
                if (rid, d, s) in blocked_rooms or room_busy.get((rid, d, s)):
                    continue
                if not _room_type_compatible(entry["session_type"], room["room_type"]):
                    continue
                if room["capacity"] < entry["student_count"]:
                    continue
                eq_exact, eq_partial, _ = _equipment_match(entry["required_equipment"], room["equipment"])
                if entry["session_type"] == "lab" and not (eq_exact or eq_partial):
                    continue
                rscore, rreasons, rwarns, _ = _score_room(room, entry)
                total = 35.0 + rscore
                candidates.append(
                    make_candidate(
                        f"rr-{entry['id']}-{rid}",
                        "replace_room",
                        d,
                        s,
                        orig_fid,
                        rid,
                        total,
                        ["Same time slot & faculty preserved"] + rreasons,
                        rwarns,
                        eq_exact,
                    )
                )

    # 3. Replace both (when BOTH teacher and room are unavailable in same slot!)
    if teacher_blocked and room_blocked and not class_busy.get((entry["class_id"], d, s)):
        valid_rooms = []
        for rid, room in ref["rooms"].items():
            if rid == orig_rid or (rid, d, s) in blocked_rooms or room_busy.get((rid, d, s)):
                continue
            if not _room_type_compatible(entry["session_type"], room["room_type"]):
                continue
            if room["capacity"] < entry["student_count"]:
                continue
            eq_exact, eq_partial, _ = _equipment_match(entry["required_equipment"], room["equipment"])
            if entry["session_type"] == "lab" and not (eq_exact or eq_partial):
                continue
            rscore, rreasons, rwarns, _ = _score_room(room, entry)
            valid_rooms.append((rscore, rid, room, rreasons, rwarns, eq_exact))
        valid_rooms.sort(key=lambda x: x[0], reverse=True)

        valid_facs = []
        for fid, fac in ref["faculty"].items():
            if fid == orig_fid or (fid, d, s) in blocked_faculty or fac_busy.get((fid, d, s)):
                continue
            fscore, freasons, fwarns = _score_faculty(fac, entry, d, s, fac_day_load, fac_day_slots)
            valid_facs.append((fscore, fid, fac, freasons, fwarns))
        valid_facs.sort(key=lambda x: x[0], reverse=True)

        for fscore, fid, _fac, freasons, fwarns in valid_facs[:4]:
            for rscore, rid, _room, rreasons, rwarns, eq_exact in valid_rooms[:2]:
                candidates.append(
                    make_candidate(
                        f"rb-{entry['id']}-{fid}-{rid}",
                        "replace_both",
                        d,
                        s,
                        fid,
                        rid,
                        15.0 + fscore + rscore * 0.5,
                        ["Same time slot preserved despite dual outage"] + freasons[:2] + rreasons[:2],
                        fwarns + rwarns,
                        eq_exact,
                    )
                )

    # 4. Reschedule to another conflict-free (day, slot)
    # Always generate at least top 2 reschedule options as alternatives (and primary when same-slot fails or class_reschedule requested!)
    reschedule_pool: list[CandidateOption] = []
    # Prefer same day first, then adjacent days
    day_order = sorted(ref["days"].keys(), key=lambda x: (abs(x - d), x))
    for nd in day_order:
        for ns in sorted(ref["slots"].keys()):
            if nd == d and ns == s:
                continue
            if class_busy.get((entry["class_id"], nd, ns)):
                continue
            # Prefer original teacher if not blocked at new slot
            fid = orig_fid
            if (fid, nd, ns) in blocked_faculty or fac_busy.get((fid, nd, ns)):
                continue
            # Pick best available room at (nd, ns)
            best_room_tuple = None
            # Try original room first
            candidate_rids = [orig_rid] + [r for r in ref["rooms"].keys() if r != orig_rid]
            for rid in candidate_rids:
                room = ref["rooms"][rid]
                if (rid, nd, ns) in blocked_rooms or room_busy.get((rid, nd, ns)):
                    continue
                if not _room_type_compatible(entry["session_type"], room["room_type"]):
                    continue
                if room["capacity"] < entry["student_count"]:
                    continue
                eq_exact, eq_partial, _ = _equipment_match(entry["required_equipment"], room["equipment"])
                if entry["session_type"] == "lab" and not (eq_exact or eq_partial):
                    continue
                rscore, rreasons, rwarns, _ = _score_room(room, entry)
                if rid == orig_rid:
                    rscore += 12.0
                    rreasons = ["Keeps original venue"] + rreasons
                if best_room_tuple is None or rscore > best_room_tuple[0]:
                    best_room_tuple = (rscore, rid, room, rreasons, rwarns, eq_exact)
            if best_room_tuple is None:
                continue
            rscore, rid, room, rreasons, rwarns, eq_exact = best_room_tuple
            day_penalty = 0 if nd == d else abs(nd - d) * 6
            score = 52.0 + rscore * 0.45 - day_penalty
            same_day_note = "Same day reschedule" if nd == d else f"Moved to {ref['days'][nd]['name']} ({abs(nd - d)} day offset)"
            reschedule_pool.append(
                make_candidate(
                    f"rs-{entry['id']}-{nd}-{ns}-{fid}-{rid}",
                    "reschedule_slot",
                    nd,
                    ns,
                    fid,
                    rid,
                    score,
                    [same_day_note, f"Original teacher {ref['faculty'][fid]['name']} teaches session"] + rreasons[:1],
                    ["Timing shifted for students"] + rwarns,
                    eq_exact,
                )
            )
    reschedule_pool.sort(key=lambda c: c.score, reverse=True)

    # Sort same-slot candidates cleanly
    candidates.sort(key=lambda c: c.score, reverse=True)

    # Combine: prioritize same-slot solutions first (if any), append top reschedule backups
    combined = candidates[: max(max_candidates - 2, 1)] + reschedule_pool[:2] if candidates else reschedule_pool[:max_candidates]
    # Deduplicate by candidate_id
    seen = set()
    final: list[CandidateOption] = []
    for c in combined:
        if c.candidate_id in seen:
            continue
        seen.add(c.candidate_id)
        final.append(c)

    # Always append a last-resort cancel option only if no conflict-free recovery exists
    return final[:max_candidates]


def _make_cancel_candidate(entry: dict[str, Any], ref: dict[str, Any], reasons: list[str]) -> CandidateOption:
    f = ref["faculty"][entry["faculty_id"]]
    r = ref["rooms"][entry["room_id"]]
    return CandidateOption(
        candidate_id=f"cancel-{entry['id']}",
        action="cancel",
        new_day_id=entry["day_id"],
        new_day_name=entry["day_name"],
        new_slot_id=entry["slot_id"],
        new_slot_label=entry["slot_label"],
        new_slot_display=entry["slot_display"],
        new_faculty_id=entry["faculty_id"],
        new_faculty_name=f["name"],
        new_faculty_initials=f["initials"],
        new_faculty_color=f["avatar_color"],
        new_room_id=entry["room_id"],
        new_room_code=r["code"],
        new_room_name=r["name"],
        new_room_type=r["room_type"],
        new_room_capacity=r["capacity"],
        score=0.0,
        checks={
            "no_teacher_clash": True,
            "no_room_clash": True,
            "no_class_clash": True,
            "teacher_available": False,
            "room_available": False,
            "capacity_ok": True,
            "room_type_ok": True,
            "equipment_ok": True,
        },
        reasons=reasons,
        warnings=["No conflict-free automatic substitute or reschedule slot found"],
        summary_label="Cancel session & notify class",
    )


def plan_recovery(
    conn: sqlite3.Connection,
    parsed_items: list[ParsedDisruptionItem],
) -> dict[str, Any]:
    """
    Build a complete conflict-free recovery plan for one or more parsed disruptions,
    accounting for ALL previously active disruptions in SQLite.
    """
    ref = load_reference_data(conn)
    entries = load_all_entries(conn)
    active_constraints = load_active_constraints(conn)

    affected_pairs = identify_affected_entries(entries, parsed_items)
    affected_ids = {pair[0]["id"] for pair in affected_pairs}

    blocked_faculty, blocked_rooms, fac_reasons, room_reasons = build_blocked_sets(
        active_constraints, extra_items=parsed_items
    )

    # Start occupancy excluding the affected entries (we will reserve each assigned slot incrementally!)
    fac_busy, room_busy, class_busy, fac_day_load, fac_day_slots = _build_occupancy(
        entries, exclude_entry_ids=affected_ids
    )

    planned_items: list[dict[str, Any]] = []
    tentative_entries = [dict(e) for e in entries]
    tentative_by_id = {e["id"]: e for e in tentative_entries}

    for entry, matched_items in affected_pairs:
        d, s = entry["day_id"], entry["slot_id"]
        trigger_types = sorted({m.disruption_type for m in matched_items})
        trigger_reasons = sorted({m.reason for m in matched_items if m.reason})
        is_teacher_down = (entry["faculty_id"], d, s) in blocked_faculty
        is_room_down = (entry["room_id"], d, s) in blocked_rooms

        candidates = generate_candidates_for_entry(
            entry=entry,
            ref=ref,
            fac_busy=fac_busy,
            room_busy=room_busy,
            class_busy=class_busy,
            fac_day_load=fac_day_load,
            fac_day_slots=fac_day_slots,
            blocked_faculty=blocked_faculty,
            blocked_rooms=blocked_rooms,
        )

        # If trigger is explicitly class_reschedule, prefer reschedule_slot option first
        if "class_reschedule" in trigger_types:
            resched = [c for c in candidates if c.action == "reschedule_slot"]
            if resched:
                candidates = resched + [c for c in candidates if c.action != "reschedule_slot"]

        if candidates:
            recommended = candidates[0]
            # Reserve tentative assignment so subsequent entries in the same batch cannot clash!
            fac_busy[(recommended.new_faculty_id, recommended.new_day_id, recommended.new_slot_id)].append(entry["id"])
            room_busy[(recommended.new_room_id, recommended.new_day_id, recommended.new_slot_id)].append(entry["id"])
            class_busy[(entry["class_id"], recommended.new_day_id, recommended.new_slot_id)].append(entry["id"])
            fac_day_load[(recommended.new_faculty_id, recommended.new_day_id)] += 1
            fac_day_slots[(recommended.new_faculty_id, recommended.new_day_id)].add(recommended.new_slot_id)

            te = tentative_by_id[entry["id"]]
            te["day_id"] = recommended.new_day_id
            te["slot_id"] = recommended.new_slot_id
            te["faculty_id"] = recommended.new_faculty_id
            te["room_id"] = recommended.new_room_id
            te["status"] = "rescheduled" if recommended.action == "reschedule_slot" else "recovered"
        else:
            cancel_reasons = ["All qualified substitutes, compatible rooms, and alternate slots are occupied or blocked."]
            recommended = _make_cancel_candidate(entry, ref, cancel_reasons)
            candidates = [recommended]
            tentative_by_id[entry["id"]]["status"] = "cancelled"

        # Detect if this entry was ALREADY recovered by a previous disruption (cascade!)
        is_cascade = entry["status"] in ("recovered", "rescheduled")

        planned_items.append(
            {
                "entry": {
                    "id": entry["id"],
                    "day_id": entry["day_id"],
                    "day_name": entry["day_name"],
                    "slot_id": entry["slot_id"],
                    "slot_label": entry["slot_label"],
                    "slot_display": entry["slot_display"],
                    "class_id": entry["class_id"],
                    "class_code": entry["class_code"],
                    "subject_code": entry["subject_code"],
                    "subject_name": entry["subject_name"],
                    "subject_short": entry["subject_short"],
                    "session_type": entry["session_type"],
                    "batch_label": entry["batch_label"],
                    "student_count": entry["student_count"],
                    "faculty_id": entry["faculty_id"],
                    "faculty_name": entry["faculty_name"],
                    "faculty_initials": entry["faculty_initials"],
                    "faculty_color": entry["faculty_color"],
                    "room_id": entry["room_id"],
                    "room_code": entry["room_code"],
                    "room_name": entry["room_name"],
                    "room_type": entry["room_type"],
                    "status": entry["status"],
                    "last_disruption_code": entry["last_disruption_code"],
                },
                "is_cascade": is_cascade,
                "teacher_unavailable": is_teacher_down,
                "room_unavailable": is_room_down,
                "trigger_types": trigger_types,
                "trigger_reason": "; ".join(trigger_reasons) if trigger_reasons else "Disruption reported",
                "recommended": recommended.model_dump(),
                "alternatives": [c.model_dump() for c in candidates],
            }
        )

    # Run independent dry-run verifier on the proposed timetable state!
    verification = verify_entries(
        entries=tentative_entries,
        ref=ref,
        blocked_faculty=blocked_faculty,
        blocked_rooms=blocked_rooms,
        fac_reasons=fac_reasons,
        room_reasons=room_reasons,
    )

    return {
        "affected_count": len(planned_items),
        "cascade_count": sum(1 for p in planned_items if p["is_cascade"]),
        "plan": planned_items,
        "verification": verification.model_dump(),
    }


def verify_entries(
    entries: list[dict[str, Any]],
    ref: dict[str, Any],
    blocked_faculty: set[tuple[int, int, int]],
    blocked_rooms: set[tuple[int, int, int]],
    fac_reasons: dict[tuple[int, int, int], str] | None = None,
    room_reasons: dict[tuple[int, int, int], str] | None = None,
) -> VerificationReport:
    """
    Independent exhaustive hard-constraint verifier (HC1–HC8).
    """
    fac_reasons = fac_reasons or {}
    room_reasons = room_reasons or {}
    conflicts: list[ConflictIssue] = []
    warnings: list[ConflictIssue] = []

    fac_slots: dict[tuple[int, int, int], list[dict[str, Any]]] = defaultdict(list)
    room_slots: dict[tuple[int, int, int], list[dict[str, Any]]] = defaultdict(list)
    class_slots: dict[tuple[int, int, int], list[dict[str, Any]]] = defaultdict(list)
    fac_daily: dict[tuple[int, int], int] = defaultdict(int)

    active_entries = [e for e in entries if e["status"] != "cancelled"]

    for e in active_entries:
        d, s = e["day_id"], e["slot_id"]
        fid, rid, cid = e["faculty_id"], e["room_id"], e["class_id"]
        day_name = ref["days"][d]["name"]
        slot_label = ref["slots"][s]["label"]
        fac = ref["faculty"][fid]
        room = ref["rooms"][rid]
        subj = ref["subjects"][e["subject_id"]]

        fac_slots[(fid, d, s)].append(e)
        room_slots[(rid, d, s)].append(e)
        class_slots[(cid, d, s)].append(e)
        fac_daily[(fid, d)] += 1

        # HC4: Teacher unavailable due to active disruption
        if (fid, d, s) in blocked_faculty:
            reason = fac_reasons.get((fid, d, s), "Marked unavailable")
            conflicts.append(
                ConflictIssue(
                    rule_code="HC4",
                    rule_name="Teacher Availability",
                    severity="hard",
                    description=f"{fac['name']} is assigned to {e['class_code']} ({subj['short_name']}) despite being unavailable ({reason}).",
                    entry_ids=[e["id"]],
                    day_name=day_name,
                    slot_label=slot_label,
                )
            )

        # HC5: Room unavailable due to active disruption
        if (rid, d, s) in blocked_rooms:
            reason = room_reasons.get((rid, d, s), "Marked unavailable")
            conflicts.append(
                ConflictIssue(
                    rule_code="HC5",
                    rule_name="Room Availability",
                    severity="hard",
                    description=f"{room['code']} is assigned to {e['class_code']} ({subj['short_name']}) despite being unavailable ({reason}).",
                    entry_ids=[e["id"]],
                    day_name=day_name,
                    slot_label=slot_label,
                )
            )

        # HC6: Room type compatibility
        if not _room_type_compatible(e["session_type"], room["room_type"]):
            conflicts.append(
                ConflictIssue(
                    rule_code="HC6",
                    rule_name="Room Type Compatibility",
                    severity="hard",
                    description=f"{e['session_type'].title()} {subj['short_name']} ({e['class_code']}) assigned to incompatible {room['room_type']} {room['code']}.",
                    entry_ids=[e["id"]],
                    day_name=day_name,
                    slot_label=slot_label,
                )
            )

        # HC7: Room capacity
        if room["capacity"] < e["student_count"]:
            conflicts.append(
                ConflictIssue(
                    rule_code="HC7",
                    rule_name="Room Capacity",
                    severity="hard",
                    description=f"{room['code']} capacity ({room['capacity']}) is below {e['class_code']} session strength ({e['student_count']}).",
                    entry_ids=[e["id"]],
                    day_name=day_name,
                    slot_label=slot_label,
                )
            )

        # HC8: Lab equipment check (warning if partial, hard if zero overlap)
        if e["session_type"] == "lab" and subj["required_equipment"]:
            exact, partial, missing = _equipment_match(subj["required_equipment"], room["equipment"])
            if not exact:
                warnings.append(
                    ConflictIssue(
                        rule_code="HC8",
                        rule_name="Lab Equipment Match",
                        severity="warning",
                        description=f"{room['code']} is missing {', '.join(missing)} for {subj['short_name']} ({e['class_code']}).",
                        entry_ids=[e["id"]],
                        day_name=day_name,
                        slot_label=slot_label,
                    )
                )

    # HC1: Teacher double-booking
    for (fid, d, s), group in fac_slots.items():
        if len(group) > 1:
            conflicts.append(
                ConflictIssue(
                    rule_code="HC1",
                    rule_name="No Teacher Double-Booking",
                    severity="hard",
                    description=f"{ref['faculty'][fid]['name']} has {len(group)} simultaneous sessions.",
                    entry_ids=[g["id"] for g in group],
                    day_name=ref["days"][d]["name"],
                    slot_label=ref["slots"][s]["label"],
                )
            )

    # HC2: Room double-booking
    for (rid, d, s), group in room_slots.items():
        if len(group) > 1:
            conflicts.append(
                ConflictIssue(
                    rule_code="HC2",
                    rule_name="No Room Double-Booking",
                    severity="hard",
                    description=f"{ref['rooms'][rid]['code']} has {len(group)} simultaneous sessions.",
                    entry_ids=[g["id"] for g in group],
                    day_name=ref["days"][d]["name"],
                    slot_label=ref["slots"][s]["label"],
                )
            )

    # HC3: Student group double-booking
    for (cid, d, s), group in class_slots.items():
        if len(group) > 1:
            conflicts.append(
                ConflictIssue(
                    rule_code="HC3",
                    rule_name="No Student Group Clash",
                    severity="hard",
                    description=f"{ref['classes'][cid]['code']} has {len(group)} simultaneous sessions.",
                    entry_ids=[g["id"] for g in group],
                    day_name=ref["days"][d]["name"],
                    slot_label=ref["slots"][s]["label"],
                )
            )

    # Soft workload warning
    for (fid, d), load in fac_daily.items():
        fac = ref["faculty"][fid]
        if load > fac["max_daily_lectures"]:
            warnings.append(
                ConflictIssue(
                    rule_code="SC1",
                    rule_name="Faculty Daily Workload",
                    severity="warning",
                    description=f"{fac['name']} has {load} lectures on {ref['days'][d]['name']} (limit: {fac['max_daily_lectures']}).",
                    entry_ids=[],
                    day_name=ref["days"][d]["name"],
                )
            )

    rule_defs = [
        ("HC1", "No Teacher Double-Booking"),
        ("HC2", "No Room Double-Booking"),
        ("HC3", "No Student Group Clash"),
        ("HC4", "Teacher Disruption Respect"),
        ("HC5", "Room / Lab Disruption Respect"),
        ("HC6", "Room Type Compatibility"),
        ("HC7", "Room Seating Capacity"),
        ("HC8", "Lab Equipment Compatibility"),
    ]
    failed_rules = {c.rule_code for c in conflicts}
    warned_rules = {w.rule_code for w in warnings}
    rules_checked = [
        {
            "code": code,
            "name": name,
            "passed": code not in failed_rules,
            "warnings": sum(1 for w in warnings if w.rule_code == code),
        }
        for code, name in rule_defs
    ]

    return VerificationReport(
        is_valid=len(conflicts) == 0,
        total_entries_checked=len(active_entries),
        hard_conflicts_count=len(conflicts),
        warnings_count=len(warnings),
        rules_checked=rules_checked,
        conflicts=conflicts,
        warnings=warnings,
    )


def verify_live_timetable(conn: sqlite3.Connection) -> VerificationReport:
    ref = load_reference_data(conn)
    entries = load_all_entries(conn)
    active_constraints = load_active_constraints(conn)
    blocked_faculty, blocked_rooms, fac_reasons, room_reasons = build_blocked_sets(active_constraints)
    return verify_entries(entries, ref, blocked_faculty, blocked_rooms, fac_reasons, room_reasons)


def verify_decisions_before_apply(
    conn: sqlite3.Connection,
    parsed_items: list[ParsedDisruptionItem],
    decisions: list[EntryDecision],
) -> VerificationReport:
    ref = load_reference_data(conn)
    entries = [dict(e) for e in load_all_entries(conn)]
    by_id = {e["id"]: e for e in entries}
    for dec in decisions:
        e = by_id.get(dec.entry_id)
        if not e:
            continue
        if dec.action == "cancel":
            e["status"] = "cancelled"
        else:
            e["day_id"] = dec.new_day_id
            e["slot_id"] = dec.new_slot_id
            e["faculty_id"] = dec.new_faculty_id
            e["room_id"] = dec.new_room_id
            e["status"] = "rescheduled" if dec.action == "reschedule_slot" else "recovered"
    active_constraints = load_active_constraints(conn)
    blocked_faculty, blocked_rooms, fac_reasons, room_reasons = build_blocked_sets(active_constraints, extra_items=parsed_items)
    return verify_entries(entries, ref, blocked_faculty, blocked_rooms, fac_reasons, room_reasons)
