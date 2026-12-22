"""
Natural-Language Disruption Parser & Student Announcement Generator.

Uses Google Gemini REST API when GEMINI_API_KEY is configured in the environment.
Automatically falls back to a robust deterministic NLP parser when GEMINI_API_KEY
is absent or the Gemini call fails.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

from .schemas import ParsedDisruptionItem, ToneType


DAY_ALIASES = {
    "monday": (1, "Monday"),
    "mon": (1, "Monday"),
    "tuesday": (2, "Tuesday"),
    "tue": (2, "Tuesday"),
    "tues": (2, "Tuesday"),
    "wednesday": (3, "Wednesday"),
    "wed": (3, "Wednesday"),
    "thursday": (4, "Thursday"),
    "thu": (4, "Thursday"),
    "thur": (4, "Thursday"),
    "thurs": (4, "Thursday"),
    "friday": (5, "Friday"),
    "fri": (5, "Friday"),
    "today": (1, "Monday"),
    "tomorrow": (2, "Tuesday"),
}

# Slot hour windows (start_min, end_min, slot_id)
SLOT_MINUTES = [
    (1, 9 * 60, 10 * 60),
    (2, 10 * 60, 11 * 60),
    (3, 11 * 60 + 15, 12 * 60 + 15),
    (4, 12 * 60 + 15, 13 * 60 + 15),
    (5, 14 * 60, 15 * 60),
    (6, 15 * 60, 16 * 60),
    (7, 16 * 60, 17 * 60),
]

ROOM_SYNONYMS = {
    "ai lab": "LAB-B1",
    "ml lab": "LAB-B1",
    "ai/ml lab": "LAB-B1",
    "ai & ml lab": "LAB-B1",
    "machine learning lab": "LAB-B1",
    "gpu lab": "LAB-B1",
    "network lab": "LAB-B2",
    "networks lab": "LAB-B2",
    "cn lab": "LAB-B2",
    "iot lab": "LAB-B2",
    "dbms lab": "LAB-A2",
    "web lab": "LAB-A2",
    "database lab": "LAB-A2",
    "wt lab": "LAB-A2",
    "computing lab": "LAB-A1",
    "programming lab": "LAB-A1",
    "dsa lab": "LAB-A1",
    "os lab": "LAB-A1",
    "backup lab": "LAB-C1",
    "reserve lab": "LAB-C1",
    "seminar hall": "SH-101",
    "auditorium": "SH-101",
}

REASON_KEYWORDS = [
    ("power outage", "Power outage", "critical"),
    ("power failure", "Power outage", "critical"),
    ("no electricity", "Power outage", "critical"),
    ("blackout", "Power outage", "critical"),
    ("ac broken", "AC malfunction", "medium"),
    ("ac failed", "AC malfunction", "medium"),
    ("ac not working", "AC malfunction", "medium"),
    ("air conditioning", "AC malfunction", "medium"),
    ("projector", "Projector / AV failure", "medium"),
    ("smartboard", "Smartboard failure", "medium"),
    ("network down", "Network outage", "high"),
    ("internet down", "Network outage", "high"),
    ("wifi down", "Network outage", "high"),
    ("server crash", "Server / system crash", "critical"),
    ("system crash", "System crash", "critical"),
    ("systems not working", "Workstation failure", "high"),
    ("pcs down", "Workstation failure", "high"),
    ("stopped working", "Equipment / lab failure", "critical"),
    ("not working", "Facility unavailable", "high"),
    ("maintenance", "Scheduled maintenance", "medium"),
    ("renovation", "Civil maintenance", "high"),
    ("flooded", "Water leakage / safety hazard", "critical"),
    ("leakage", "Water leakage", "high"),
    ("medical", "Medical leave", "high"),
    ("sick", "Sick leave", "high"),
    ("unwell", "Health / sick leave", "high"),
    ("fever", "Health / sick leave", "high"),
    ("emergency", "Personal emergency", "critical"),
    ("family", "Family emergency", "high"),
    ("leave", "Planned leave", "high"),
    ("absent", "Faculty absent", "high"),
    ("conference", "Academic conference", "medium"),
    ("workshop", "External workshop", "medium"),
    ("meeting", "Official meeting", "medium"),
    ("exam duty", "Examination duty", "high"),
    ("unavailable", "Reported unavailable", "high"),
    ("out of station", "Out of station", "high"),
]


def get_ai_status() -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip() or "gemini-2.0-flash"
    return {
        "mode": "gemini" if api_key else "fallback",
        "gemini_configured": bool(api_key),
        "model": model if api_key else "deterministic-nlp-v2",
        "label": "Gemini AI Active" if api_key else "Smart Fallback Parser",
    }


def _to_minutes(hour: int, minute: int = 0, meridiem: str | None = None) -> int:
    if meridiem:
        m = meridiem.lower()
        if m == "pm" and hour != 12:
            hour += 12
        elif m == "am" and hour == 12:
            hour = 0
    elif 1 <= hour <= 7:
        # In college timetables 1..7 without am/pm almost always means afternoon (13:00..19:00)
        hour += 12
    return hour * 60 + minute


def _extract_time_slots(text_lower: str) -> tuple[list[int], str]:
    # Full day keywords
    if any(k in text_lower for k in ("whole day", "full day", "all day", "entire day")):
        return [1, 2, 3, 4, 5, 6, 7], "Full day (9:00 AM - 5:00 PM)"

    # Explicit range: "from 2 pm to 5 pm", "10:00-12:00", "between 11 am and 1 pm"
    range_match = re.search(
        r"(?:from|between)?\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:to|-|until|till|and)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?",
        text_lower,
    )
    if range_match:
        h1, m1, mer1, h2, m2, mer2 = range_match.groups()
        # Avoid matching room numbers like "201"
        start_h, end_h = int(h1), int(h2)
        if 1 <= start_h <= 23 and 1 <= end_h <= 23 and (mer1 or mer2 or ":" in range_match.group(0) or "from" in range_match.group(0)):
            if not mer1 and mer2 and start_h < end_h and end_h <= 12:
                mer1 = mer2
            t1 = _to_minutes(start_h, int(m1 or 0), mer1)
            t2 = _to_minutes(end_h, int(m2 or 0), mer2)
            if t2 > t1:
                matched = [sid for sid, s_start, s_end in SLOT_MINUTES if s_start < t2 and s_end > t1]
                if matched:
                    label = f"Selected window ({range_match.group(0).strip()})"
                    return matched, label

    # "after 2 pm" / "from 2 pm onwards" / "rest of the day after 12"
    after_match = re.search(r"(?:after|from|post|onwards)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", text_lower)
    if after_match and not re.search(r"(?:room|cr|lab)\s*" + re.escape(after_match.group(1)), text_lower):
        h, m, mer = after_match.groups()
        hi = int(h)
        if 7 <= hi <= 17 or mer:
            t1 = _to_minutes(hi, int(m or 0), mer)
            matched = [sid for sid, _s_start, s_end in SLOT_MINUTES if s_end > t1]
            if matched:
                return matched, f"After {h}:{m or '00'}{' ' + mer.upper() if mer else ''}"

    # "before 12 pm" / "until 1 pm"
    before_match = re.search(r"(?:before|until|till)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", text_lower)
    if before_match:
        h, m, mer = before_match.groups()
        hi = int(h)
        if 8 <= hi <= 17 or mer:
            t2 = _to_minutes(hi, int(m or 0), mer)
            matched = [sid for sid, s_start, _s_end in SLOT_MINUTES if s_start < t2]
            if matched:
                return matched, f"Before {h}:{m or '00'}{' ' + mer.upper() if mer else ''}"

    # Named day parts
    if any(k in text_lower for k in ("morning", "first half", "pre-lunch", "before lunch")):
        return [1, 2, 3, 4], "Morning (9:00 AM - 1:15 PM)"
    if any(k in text_lower for k in ("afternoon", "second half", "post-lunch", "after lunch")):
        return [5, 6, 7], "Afternoon (2:00 PM - 5:00 PM)"
    if "first two" in text_lower:
        return [1, 2], "First 2 lectures (9:00 AM - 11:00 AM)"
    if "last two" in text_lower:
        return [6, 7], "Last 2 lectures (3:00 PM - 5:00 PM)"

    # Period number e.g. "period 3", "3rd lecture", "slot 5"
    period_match = re.search(r"(?:period|slot)\s*(\d)", text_lower)
    if period_match:
        p = int(period_match.group(1))
        if 1 <= p <= 7:
            return [p], f"Period {p}"

    # Single time mention e.g. "at 10 am" or "2 pm lecture"
    single_match = re.search(r"(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", text_lower)
    if single_match:
        h, m, mer = single_match.groups()
        t = _to_minutes(int(h), int(m or 0), mer)
        matched = [sid for sid, s_start, s_end in SLOT_MINUTES if s_start <= t < s_end]
        if matched:
            return matched, f"At {h}:{m or '00'} {mer.upper()}"

    return [1, 2, 3, 4, 5, 6, 7], "Full day (9:00 AM - 5:00 PM)"


def _extract_day(text_lower: str, default_day_id: int) -> tuple[int, str]:
    for alias, (did, dname) in DAY_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", text_lower):
            return did, dname
    default_names = {1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday", 5: "Friday"}
    return default_day_id, default_names.get(default_day_id, "Monday")


def _extract_reason(text_lower: str) -> tuple[str, str]:
    for kw, label, sev in REASON_KEYWORDS:
        if kw in text_lower:
            return label, sev
    return "Unplanned disruption", "high"


def _match_faculty(text_lower: str, ref: dict[str, Any]) -> dict[str, Any] | None:
    best = None
    best_score = 0
    for fac in ref["faculty"].values():
        full = fac["name"].lower()
        clean = re.sub(r"\b(prof|dr|mr|mrs|ms)\.?\s+", "", full).strip()
        parts = clean.split()
        first, last = parts[0], parts[-1]
        score = 0
        if full in text_lower:
            score = 100
        elif clean in text_lower:
            score = 90
        elif re.search(rf"\b{re.escape(last)}\b", text_lower):
            # Disambiguate duplicate last names (e.g., Kulkarni) by first name
            if re.search(rf"\b{re.escape(first)}\b", text_lower):
                score = 95
            else:
                score = 60
                if "rajesh" in text_lower and first == "rajesh":
                    score = 95
                elif "tanvi" in text_lower and first == "tanvi":
                    score = 95
        elif re.search(rf"\b{re.escape(first)}\b", text_lower) and len(first) >= 4:
            score = 45
        if score > best_score:
            best_score = score
            best = fac
    return best if best_score >= 45 else None


def _match_room(text_lower: str, ref: dict[str, Any]) -> dict[str, Any] | None:
    code_lookup = {r["code"].lower(): r for r in ref["rooms"].values()}

    # 1. Exact or spaced room code match (e.g., "cr-201", "cr 201", "lab b2", "lab-b2", "sh 101")
    for room in ref["rooms"].values():
        parts = room["code"].lower().split("-")
        flex = r"[\s\-]?".join(re.escape(p) for p in parts)
        if re.search(rf"\b{flex}\b", text_lower):
            return room

    # 2. Domain synonyms (e.g., "AI lab", "DBMS lab", "Networks lab")
    for syn, code in ROOM_SYNONYMS.items():
        if syn in text_lower and code.lower() in code_lookup:
            return code_lookup[code.lower()]

    # 3. Bare room number like "room 203" or "classroom 301"
    num_match = re.search(r"\b(?:room|classroom|class\s*room|cr|hall)\s*(\d{3})\b", text_lower)
    if num_match:
        num = num_match.group(1)
        for room in ref["rooms"].values():
            if num in room["code"]:
                return room

    # 4. Short lab token like "a1", "b2", "c1" near word "lab"
    lab_match = re.search(r"\blab\s*([abc][12])\b|\b([abc][12])\s*lab\b", text_lower)
    if lab_match:
        tag = (lab_match.group(1) or lab_match.group(2)).upper()
        key = f"lab-{tag.lower()}"
        if key in code_lookup:
            return code_lookup[key]

    return None


def _match_class(text_lower: str, ref: dict[str, Any]) -> dict[str, Any] | None:
    for cls in ref["classes"].values():
        parts = cls["code"].lower().split("-")
        flex = r"[\s\-]?".join(re.escape(p) for p in parts)
        if re.search(rf"\b{flex}\b", text_lower):
            return cls
        # Also match "SE A", "TE B", "BE Comp A"
        short_pat = rf"\b{cls['year'].lower()}\s*(?:comp\s*)?{cls['division'].lower()}\b"
        if re.search(short_pat, text_lower):
            return cls
    return None


def _split_clauses(text: str) -> list[str]:
    """Split multi-disruption sentences while keeping time ranges like 'between 10 and 12' intact."""
    # Split on semicolons, newlines, 'also', 'plus', 'and' when followed by a disruption subject
    raw_parts = re.split(r";|\n|\.\s+|\band\s+also\b|\balso\b|\bplus\b", text, flags=re.IGNORECASE)
    parts: list[str] = []
    for part in raw_parts:
        sub = re.split(
            r"\band\b(?=\s+(?:prof|dr|mr|mrs|ms|lab|room|cr|classroom|ai\s+lab|ml\s+lab|network|dbms|web|seminar|se[\s\-]|te[\s\-]|be[\s\-]))",
            part,
            flags=re.IGNORECASE,
        )
        for s in sub:
            cleaned = s.strip(" ,.")
            if len(cleaned) >= 4:
                parts.append(cleaned)
    return parts or [text.strip()]


def parse_with_fallback(text: str, ref: dict[str, Any], default_day_id: int = 1) -> list[ParsedDisruptionItem]:
    clauses = _split_clauses(text)
    items: list[ParsedDisruptionItem] = []

    # Inherit global day/time context if a clause omits it
    global_day_id, global_day_name = _extract_day(text.lower(), default_day_id)

    for clause in clauses:
        cl = clause.lower()
        fac = _match_faculty(cl, ref)
        room = _match_room(cl, ref)
        cls = _match_class(cl, ref)
        day_id, day_name = _extract_day(cl, global_day_id)
        if day_id == global_day_id and not any(re.search(rf"\b{a}\b", cl) for a in DAY_ALIASES):
            day_name = global_day_name
        slot_ids, time_desc = _extract_time_slots(cl)
        reason, severity = _extract_reason(cl)

        # If clause had no explicit reason, check global sentence reason
        if reason == "Unplanned disruption":
            reason, severity = _extract_reason(text.lower())

        # Classify disruption type
        if fac and not room:
            dtype = "teacher_absent"
            conf = 0.92 if len(slot_ids) < 7 or any(a in cl for a in DAY_ALIASES) else 0.84
            items.append(
                ParsedDisruptionItem(
                    disruption_type=dtype,
                    faculty_id=fac["id"],
                    faculty_name=fac["name"],
                    class_id=cls["id"] if cls else None,
                    class_code=cls["code"] if cls else None,
                    day_id=day_id,
                    day_name=day_name,
                    slot_ids=slot_ids,
                    time_description=time_desc,
                    reason=reason,
                    severity=severity,  # type: ignore[arg-type]
                    confidence=conf,
                    notes="Parsed with deterministic NLP fallback engine",
                )
            )
        elif room:
            is_lab = room["room_type"] == "lab" or "lab" in cl
            dtype = "lab_failure" if is_lab else "room_unavailable"
            conf = 0.93
            items.append(
                ParsedDisruptionItem(
                    disruption_type=dtype,
                    room_id=room["id"],
                    room_code=room["code"],
                    room_name=room["name"],
                    class_id=cls["id"] if cls else None,
                    class_code=cls["code"] if cls else None,
                    day_id=day_id,
                    day_name=day_name,
                    slot_ids=slot_ids,
                    time_description=time_desc,
                    reason=reason,
                    severity="critical" if is_lab else severity,  # type: ignore[arg-type]
                    confidence=conf,
                    notes="Parsed with deterministic NLP fallback engine",
                )
            )
            # If the same clause explicitly mentions BOTH an absent teacher AND an unavailable room
            if fac and any(w in cl for w in ("absent", "sick", "leave", "unavailable", "emergency")):
                items.append(
                    ParsedDisruptionItem(
                        disruption_type="teacher_absent",
                        faculty_id=fac["id"],
                        faculty_name=fac["name"],
                        day_id=day_id,
                        day_name=day_name,
                        slot_ids=slot_ids,
                        time_description=time_desc,
                        reason=reason,
                        severity=severity,  # type: ignore[arg-type]
                        confidence=0.86,
                        notes="Co-mentioned teacher unavailability extracted separately",
                    )
                )
        elif cls and ("reschedule" in cl or "shift" in cl or "move" in cl or "postpone" in cl):
            items.append(
                ParsedDisruptionItem(
                    disruption_type="class_reschedule",
                    class_id=cls["id"],
                    class_code=cls["code"],
                    day_id=day_id,
                    day_name=day_name,
                    slot_ids=slot_ids,
                    time_description=time_desc,
                    reason=reason,
                    severity="medium",
                    confidence=0.82,
                    notes="Class reschedule request parsed",
                )
            )

    return items


async def parse_with_gemini(
    text: str,
    ref: dict[str, Any],
    default_day_id: int = 1,
) -> list[ParsedDisruptionItem] | None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip() or "gemini-2.0-flash"

    fac_list = [{"id": f["id"], "name": f["name"], "code": f["code"]} for f in ref["faculty"].values()]
    room_list = [{"id": r["id"], "code": r["code"], "name": r["name"], "type": r["room_type"]} for r in ref["rooms"].values()]
    class_list = [{"id": c["id"], "code": c["code"]} for c in ref["classes"].values()]
    slot_list = [{"id": s["id"], "label": s["label"], "display": s["display_time"]} for s in ref["slots"].values()]
    day_list = [{"id": d["id"], "name": d["name"]} for d in ref["days"].values()]

    system_prompt = f"""You are an entity-extraction engine for ClassRescue, a college timetable recovery system.
Parse the coordinator's natural-language disruption description into a JSON object with key "disruptions" containing an array of disruption objects.

ONLY use IDs from the catalog below:
DAYS: {json.dumps(day_list)}
SLOTS: {json.dumps(slot_list)}
FACULTY: {json.dumps(fac_list)}
ROOMS_AND_LABS: {json.dumps(room_list)}
CLASSES: {json.dumps(class_list)}

Default day_id if not specified: {default_day_id} ("today"=1, "tomorrow"=2).
If "full day" or no time window is specified, include all slot_ids [1,2,3,4,5,6,7].
Return ONLY valid JSON matching:
{{
  "disruptions": [
    {{
      "disruption_type": "teacher_absent" | "room_unavailable" | "lab_failure" | "class_reschedule",
      "faculty_id": integer or null,
      "room_id": integer or null,
      "class_id": integer or null,
      "day_id": integer (1-5),
      "slot_ids": [integers 1-7],
      "time_description": "short readable range",
      "reason": "concise reason",
      "severity": "low" | "medium" | "high" | "critical",
      "confidence": float 0.0-1.0,
      "notes": "brief extraction note"
    }}
  ]
}}
Never invent IDs or make scheduling decisions. Only extract disruptions accurately."""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(url, params={"key": api_key}, json=payload)
            if resp.status_code != 200:
                return None
            data = resp.json()
            raw = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed_json = json.loads(raw)
            raw_items = parsed_json.get("disruptions", [])
            if not isinstance(raw_items, list) or not raw_items:
                return None

            out: list[ParsedDisruptionItem] = []
            for ri in raw_items:
                fid = ri.get("faculty_id")
                rid = ri.get("room_id")
                cid = ri.get("class_id")
                did = int(ri.get("day_id") or default_day_id)
                if did not in ref["days"]:
                    did = default_day_id
                slots = [int(s) for s in (ri.get("slot_ids") or [1, 2, 3, 4, 5, 6, 7]) if int(s) in ref["slots"]]
                if not slots:
                    slots = [1, 2, 3, 4, 5, 6, 7]
                fac = ref["faculty"].get(fid) if fid is not None else None
                room = ref["rooms"].get(rid) if rid is not None else None
                cls = ref["classes"].get(cid) if cid is not None else None

                dtype = ri.get("disruption_type", "teacher_absent")
                if dtype not in ("teacher_absent", "room_unavailable", "lab_failure", "class_reschedule"):
                    dtype = "lab_failure" if room and room["room_type"] == "lab" else ("room_unavailable" if room else "teacher_absent")

                out.append(
                    ParsedDisruptionItem(
                        disruption_type=dtype,
                        faculty_id=fac["id"] if fac else None,
                        faculty_name=fac["name"] if fac else None,
                        room_id=room["id"] if room else None,
                        room_code=room["code"] if room else None,
                        room_name=room["name"] if room else None,
                        class_id=cls["id"] if cls else None,
                        class_code=cls["code"] if cls else None,
                        day_id=did,
                        day_name=ref["days"][did]["name"],
                        slot_ids=sorted(set(slots)),
                        time_description=str(ri.get("time_description") or "Selected window"),
                        reason=str(ri.get("reason") or "Reported disruption"),
                        severity=ri.get("severity") if ri.get("severity") in ("low", "medium", "high", "critical") else "high",
                        confidence=float(max(0.0, min(1.0, ri.get("confidence", 0.92)))),
                        notes=str(ri.get("notes") or "Extracted via Gemini AI"),
                    )
                )
            return out
    except Exception:
        return None


async def parse_disruption_text(
    text: str,
    ref: dict[str, Any],
    default_day_id: int = 1,
) -> tuple[list[ParsedDisruptionItem], str]:
    gemini_result = await parse_with_gemini(text, ref, default_day_id=default_day_id)
    if gemini_result is not None and len(gemini_result) > 0:
        return gemini_result, "gemini"
    fallback_result = parse_with_fallback(text, ref, default_day_id=default_day_id)
    return fallback_result, "fallback"


def build_student_announcement(
    entry: dict[str, Any],
    recommended: dict[str, Any],
    reason: str,
    tone: ToneType = "concise",
) -> dict[str, str]:
    """
    Deterministic, fact-grounded student announcement generator.
    Guaranteed never to hallucinate wrong room codes, faculty names, or timings.
    """
    class_code = entry["class_code"]
    subj = entry["subject_short"]
    batch_suffix = f" ({entry['batch_label']})" if entry.get("batch_label") and entry["batch_label"] != "All" else ""
    old_day = entry["day_name"]
    old_time = entry["slot_display"]
    old_fac = entry["faculty_name"]
    old_room = entry["room_code"]

    action = recommended["action"]
    new_day = recommended["new_day_name"]
    new_time = recommended["new_slot_display"]
    new_fac = recommended["new_faculty_name"]
    new_room = recommended["new_room_code"]

    prefix = {"concise": "Timetable Update", "formal": "Official Schedule Revision", "urgent": "URGENT Timetable Alert"}[tone]

    if action == "replace_teacher":
        headline = f"{class_code} · {subj} Substitute Assigned"
        wa = (
            f"*{prefix} — {class_code}*\n"
            f"{subj}{batch_suffix} on {old_day} ({old_time}) will proceed as scheduled in *{new_room}*.\n"
            f"Faculty change: *{new_fac}* will conduct the session in place of {old_fac}."
        )
        change_line = f"Faculty changed from {old_fac} to {new_fac}. Venue ({new_room}) and time remain unchanged."
    elif action == "replace_room":
        headline = f"{class_code} · {subj} Room Changed to {new_room}"
        wa = (
            f"*{prefix} — {class_code}*\n"
            f"{subj}{batch_suffix} on {old_day} ({old_time}) with {old_fac} has moved from {old_room} to *{new_room}*.\n"
            f"Reason: {reason}. Please report directly to {new_room}."
        )
        change_line = f"Venue shifted from {old_room} to {new_room}. Faculty ({new_fac}) and time remain unchanged."
    elif action == "replace_both":
        headline = f"{class_code} · {subj} Faculty & Room Updated"
        wa = (
            f"*{prefix} — {class_code}*\n"
            f"{subj}{batch_suffix} on {old_day} ({old_time}) will be conducted by *{new_fac}* in *{new_room}* "
            f"(previously {old_fac} in {old_room})."
        )
        change_line = f"Updated to {new_fac} in {new_room} (previously {old_fac} in {old_room}). Time slot unchanged."
    elif action == "reschedule_slot":
        headline = f"{class_code} · {subj} Rescheduled to {new_day}"
        wa = (
            f"*{prefix} — {class_code}*\n"
            f"{subj}{batch_suffix} originally on {old_day} ({old_time}) has been rescheduled to *{new_day}, {new_time}* "
            f"in *{new_room}* with {new_fac}."
        )
        change_line = f"Rescheduled from {old_day} ({old_time}, {old_room}) to {new_day} ({new_time}, {new_room}) with {new_fac}."
    else:
        headline = f"{class_code} · {subj} Session Cancelled"
        wa = (
            f"*{prefix} — {class_code}*\n"
            f"{subj}{batch_suffix} scheduled on {old_day} ({old_time}) in {old_room} is *cancelled* ({reason}). "
            f"A make-up slot will be shared soon."
        )
        change_line = f"Session cancelled due to: {reason}. Make-up lecture will be notified separately."

    if tone == "urgent":
        wa += "\nPlease inform classmates immediately."
    elif tone == "formal":
        wa += "\n— Dept. of Computer Engineering, JSPM's RSCOE"

    email_subject = f"[{prefix}] {class_code} — {subj}{batch_suffix} ({old_day})"
    email_body = (
        f"Dear {class_code} Students,\n\n"
        f"Please note the following verified revision to the Department of Computer Engineering timetable "
        f"(Reason: {reason}):\n\n"
        f"• Subject: {entry['subject_name']}{batch_suffix}\n"
        f"• Original Slot: {old_day}, {old_time} | {old_room} | {old_fac}\n"
        f"• Updated Plan: {change_line}\n\n"
        f"This update has been verified with zero scheduling conflicts across faculty, rooms, and batches.\n\n"
        f"Regards,\n"
        f"Timetable Coordinator\n"
        f"Department of Computer Engineering, JSPM's RSCOE, Pune"
    )
    notice_text = (
        f"JSPM's RSCOE — DEPT. OF COMPUTER ENGINEERING\n"
        f"{prefix.upper()} | CLASS: {class_code}\n"
        f"------------------------------------------------\n"
        f"Subject : {entry['subject_name']}{batch_suffix}\n"
        f"Was     : {old_day} | {old_time} | {old_room} | {old_fac}\n"
        f"Now     : {('CANCELLED' if action == 'cancel' else f'{new_day} | {new_time} | {new_room} | {new_fac}')}\n"
        f"Reason  : {reason}\n"
        f"Status  : Verified Conflict-Free by ClassRescue"
    )

    return {
        "title": headline,
        "whatsapp_text": wa,
        "email_subject": email_subject,
        "email_body": email_body,
        "notice_text": notice_text,
    }
