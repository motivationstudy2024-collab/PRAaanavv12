import json
import sqlite3
from typing import Any

from .db import drop_all_tables, init_schema

DAYS = [
    (1, "MON", "Monday"),
    (2, "TUE", "Tuesday"),
    (3, "WED", "Wednesday"),
    (4, "THU", "Thursday"),
    (5, "FRI", "Friday"),
]

TIME_SLOTS = [
    (1, 1, "09:00-10:00", "09:00", "10:00", "9:00 AM - 10:00 AM", "morning"),
    (2, 2, "10:00-11:00", "10:00", "11:00", "10:00 AM - 11:00 AM", "morning"),
    (3, 3, "11:15-12:15", "11:15", "12:15", "11:15 AM - 12:15 PM", "morning"),
    (4, 4, "12:15-13:15", "12:15", "13:15", "12:15 PM - 1:15 PM", "morning"),
    (5, 5, "14:00-15:00", "14:00", "15:00", "2:00 PM - 3:00 PM", "afternoon"),
    (6, 6, "15:00-16:00", "15:00", "16:00", "3:00 PM - 4:00 PM", "afternoon"),
    (7, 7, "16:00-17:00", "16:00", "17:00", "4:00 PM - 5:00 PM", "afternoon"),
]

ROOMS = [
    ("CR-201", "Classroom 201", "classroom", 65, "Academic Block B", 2, ["projector", "smartboard", "ac"], "SE-COMP-A Home Classroom"),
    ("CR-202", "Classroom 202", "classroom", 65, "Academic Block B", 2, ["projector", "whiteboard", "ac"], "SE-COMP-B Home Classroom"),
    ("CR-203", "Classroom 203", "classroom", 65, "Academic Block B", 2, ["projector", "smartboard", "ac"], "TE-COMP-A Home Classroom"),
    ("CR-204", "Classroom 204", "classroom", 60, "Academic Block B", 2, ["projector", "whiteboard"], "TE-COMP-B Home Classroom"),
    ("CR-301", "Classroom 301", "classroom", 70, "Academic Block B", 3, ["projector", "smartboard", "ac", "mic"], "BE-COMP-A Home Classroom"),
    ("CR-302", "Classroom 302", "classroom", 60, "Academic Block B", 3, ["projector", "whiteboard", "ac"], "BE-COMP-B Home Classroom"),
    ("CR-303", "Classroom 303", "classroom", 68, "Academic Block B", 3, ["projector", "whiteboard", "ac"], "Spare Tutorial / Overflow Classroom"),
    ("LAB-A1", "Computing Lab A1", "lab", 36, "CS Wing A", 1, ["linux", "python", "cpp", "projector"], "Programming & Systems Lab"),
    ("LAB-A2", "DBMS & Web Lab A2", "lab", 36, "CS Wing A", 1, ["dbms", "web", "linux", "projector"], "Database & Web Engineering Lab"),
    ("LAB-B1", "AI & ML Lab B1", "lab", 36, "CS Wing B", 2, ["gpu", "python", "ml", "linux", "projector"], "High-Compute AI/ML Laboratory"),
    ("LAB-B2", "Networks & IoT Lab B2", "lab", 36, "CS Wing B", 2, ["networking", "cisco", "iot", "linux", "projector"], "Computer Networks & IoT Lab"),
    ("LAB-C1", "Backup Systems Lab C1", "lab", 38, "CS Wing C", 2, ["linux", "python", "cpp", "dbms", "web", "ml", "networking", "projector"], "Multi-purpose Reserve Laboratory"),
    ("SH-101", "Seminar Hall 101", "seminar", 120, "Academic Block A", 1, ["projector", "smartboard", "ac", "mic", "audio"], "Department Seminar Hall (Backup Venue)"),
]

STUDENT_GROUPS = [
    ("SE-COMP-A", "SE", "A", 60, 30, "CR-201", "Sem IV"),
    ("SE-COMP-B", "SE", "B", 58, 29, "CR-202", "Sem IV"),
    ("TE-COMP-A", "TE", "A", 62, 31, "CR-203", "Sem VI"),
    ("TE-COMP-B", "TE", "B", 56, 28, "CR-204", "Sem VI"),
    ("BE-COMP-A", "BE", "A", 54, 27, "CR-301", "Sem VIII"),
    ("BE-COMP-B", "BE", "B", 52, 26, "CR-302", "Sem VIII"),
]

FACULTY = [
    ("FAC-01", "Prof. Rajesh Kulkarni", "Associate Professor", "r.kulkarni@rscoe.edu.in", "Computer Engineering", ["DSA", "DAA", "OS", "DSA-L"], 5, "RK", "#2563EB", "2101"),
    ("FAC-02", "Dr. Sneha Deshmukh", "Professor", "s.deshmukh@rscoe.edu.in", "Computer Engineering", ["DBMS", "DBMS-L", "DM", "SQL"], 5, "SD", "#7C3AED", "2102"),
    ("FAC-03", "Prof. Amit Joshi", "Assistant Professor", "a.joshi@rscoe.edu.in", "Computer Engineering", ["CN", "CN-L", "SEC", "IOT"], 5, "AJ", "#0891B2", "2103"),
    ("FAC-04", "Dr. Priya Patil", "Associate Professor", "p.patil@rscoe.edu.in", "AI & Data Science", ["AI", "ML", "ML-L", "DL"], 5, "PP", "#DB2777", "2104"),
    ("FAC-05", "Prof. Vikram Sawant", "Assistant Professor", "v.sawant@rscoe.edu.in", "Computer Engineering", ["OS", "OS-L", "SP", "DSA"], 5, "VS", "#EA580C", "2105"),
    ("FAC-06", "Prof. Neha Bhosale", "Assistant Professor", "n.bhosale@rscoe.edu.in", "Computer Engineering", ["SE", "AGILE", "CC", "WT"], 5, "NB", "#059669", "2106"),
    ("FAC-07", "Dr. Mahesh Shinde", "Professor", "m.shinde@rscoe.edu.in", "Computer Engineering", ["TOC", "CD", "DAA", "DM"], 5, "MS", "#4F46E5", "2107"),
    ("FAC-08", "Prof. Pooja Chavan", "Assistant Professor", "p.chavan@rscoe.edu.in", "Computer Engineering", ["DBMS", "DBMS-L", "WT", "WT-L"], 5, "PC", "#CA8A04", "2108"),
    ("FAC-09", "Prof. Rohan Gokhale", "Assistant Professor", "r.gokhale@rscoe.edu.in", "Computer Engineering", ["DSA", "DSA-L", "OOP", "OS"], 5, "RG", "#DC2626", "2109"),
    ("FAC-10", "Prof. Kavita Nair", "Assistant Professor", "k.nair@rscoe.edu.in", "AI & Data Science", ["AI", "ML", "ML-L", "DL", "CC"], 5, "KN", "#0D9488", "2110"),
    ("FAC-11", "Prof. Sanjay More", "Assistant Professor", "s.more@rscoe.edu.in", "Computer Engineering", ["CN", "CN-L", "IOT", "SEC"], 5, "SM", "#65A30D", "2111"),
    ("FAC-12", "Prof. Tanvi Kulkarni", "Assistant Professor", "t.kulkarni@rscoe.edu.in", "Computer Engineering", ["WT", "WT-L", "SE", "CC", "DBMS"], 5, "TK", "#9333EA", "2112"),
]

SUBJECTS = [
    ("DSA", "Data Structures & Algorithms", "DSA", "lecture", [], "Computer Engineering", "SE"),
    ("DSA-L", "DSA Lab", "DSA Lab", "lab", ["linux", "cpp", "python"], "Computer Engineering", "SE"),
    ("DBMS", "Database Management Systems", "DBMS", "lecture", [], "Computer Engineering", "SE"),
    ("DBMS-L", "DBMS Lab", "DBMS Lab", "lab", ["dbms", "linux"], "Computer Engineering", "SE"),
    ("OS", "Operating Systems", "OS", "lecture", [], "Computer Engineering", "SE"),
    ("OS-L", "OS & Systems Lab", "OS Lab", "lab", ["linux", "cpp"], "Computer Engineering", "SE"),
    ("OOP", "Object-Oriented Programming", "OOP", "lecture", [], "Computer Engineering", "SE"),
    ("CN", "Computer Networks", "CN", "lecture", [], "Computer Engineering", "TE"),
    ("CN-L", "Networks & IoT Lab", "CN Lab", "lab", ["networking", "linux"], "Computer Engineering", "TE"),
    ("WT", "Web Technology", "WT", "lecture", [], "Computer Engineering", "TE"),
    ("WT-L", "Web Technology Lab", "WT Lab", "lab", ["web", "linux"], "Computer Engineering", "TE"),
    ("TOC", "Theory of Computation", "TOC", "lecture", [], "Computer Engineering", "TE"),
    ("SE", "Software Engineering", "SE", "lecture", [], "Computer Engineering", "TE"),
    ("DAA", "Design & Analysis of Algorithms", "DAA", "lecture", [], "Computer Engineering", "TE"),
    ("AI", "Artificial Intelligence", "AI", "lecture", [], "AI & Data Science", "BE"),
    ("ML", "Machine Learning", "ML", "lecture", [], "AI & Data Science", "BE"),
    ("ML-L", "AI & ML Lab", "ML Lab", "lab", ["ml", "python"], "AI & Data Science", "BE"),
    ("CC", "Cloud Computing", "Cloud", "lecture", [], "Computer Engineering", "BE"),
    ("SEC", "Cyber Security", "Security", "lecture", [], "Computer Engineering", "BE"),
    ("DL", "Deep Learning", "DL", "lecture", [], "AI & Data Science", "BE"),
    ("CD", "Compiler Design", "Compiler", "lecture", [], "Computer Engineering", "BE"),
    ("IOT", "Internet of Things", "IoT", "lecture", [], "Computer Engineering", "BE"),
]

# Carefully crafted conflict-free weekly timetable (80 entries across Mon-Fri)
# Tuple: (day_id, slot_id, class_code, subject_code, faculty_code, room_code, batch_label)
TIMETABLE_SEED: list[tuple[int, int, str, str, str, str, str]] = [
    # ==================== MONDAY (Day 1) ====================
    # SE-COMP-A
    (1, 1, "SE-COMP-A", "DSA", "FAC-01", "CR-201", "All"),
    (1, 2, "SE-COMP-A", "DBMS", "FAC-02", "CR-201", "All"),
    (1, 3, "SE-COMP-A", "OS", "FAC-05", "CR-201", "All"),
    (1, 5, "SE-COMP-A", "DSA-L", "FAC-09", "LAB-A1", "Batch A1"),
    # SE-COMP-B
    (1, 1, "SE-COMP-B", "DBMS", "FAC-08", "CR-202", "All"),
    (1, 2, "SE-COMP-B", "OOP", "FAC-09", "CR-202", "All"),
    (1, 4, "SE-COMP-B", "DSA", "FAC-01", "CR-202", "All"),
    (1, 6, "SE-COMP-B", "DBMS-L", "FAC-02", "LAB-A2", "Batch B1"),
    # TE-COMP-A
    (1, 1, "TE-COMP-A", "CN", "FAC-03", "CR-203", "All"),
    (1, 2, "TE-COMP-A", "TOC", "FAC-07", "CR-203", "All"),
    (1, 3, "TE-COMP-A", "WT", "FAC-12", "CR-203", "All"),
    (1, 5, "TE-COMP-A", "CN-L", "FAC-03", "LAB-B2", "Batch A1"),
    # TE-COMP-B
    (1, 2, "TE-COMP-B", "SE", "FAC-06", "CR-204", "All"),
    (1, 3, "TE-COMP-B", "DAA", "FAC-07", "CR-204", "All"),
    (1, 4, "TE-COMP-B", "CN", "FAC-03", "CR-204", "All"),
    (1, 5, "TE-COMP-B", "WT-L", "FAC-08", "LAB-A2", "Batch B2"),
    # BE-COMP-A
    (1, 1, "BE-COMP-A", "AI", "FAC-04", "CR-301", "All"),
    (1, 3, "BE-COMP-A", "CC", "FAC-10", "CR-301", "All"),
    (1, 4, "BE-COMP-A", "SEC", "FAC-11", "CR-301", "All"),
    (1, 6, "BE-COMP-A", "ML-L", "FAC-04", "LAB-B1", "Batch A1"),
    # BE-COMP-B
    (1, 2, "BE-COMP-B", "ML", "FAC-04", "CR-302", "All"),
    (1, 3, "BE-COMP-B", "CD", "FAC-01", "CR-302", "All"),
    (1, 5, "BE-COMP-B", "CC", "FAC-06", "CR-302", "All"),
    (1, 6, "BE-COMP-B", "IOT", "FAC-11", "CR-302", "All"),

    # ==================== TUESDAY (Day 2) ====================
    # SE-COMP-A
    (2, 1, "SE-COMP-A", "OS", "FAC-05", "CR-201", "All"),
    (2, 2, "SE-COMP-A", "DSA", "FAC-01", "CR-201", "All"),
    (2, 3, "SE-COMP-A", "OOP", "FAC-09", "CR-201", "All"),
    (2, 5, "SE-COMP-A", "DBMS-L", "FAC-02", "LAB-A2", "Batch A2"),
    # SE-COMP-B
    (2, 1, "SE-COMP-B", "DSA", "FAC-09", "CR-202", "All"),
    (2, 2, "SE-COMP-B", "OS", "FAC-05", "CR-202", "All"),
    (2, 4, "SE-COMP-B", "DBMS", "FAC-08", "CR-202", "All"),
    (2, 6, "SE-COMP-B", "OS-L", "FAC-05", "LAB-A1", "Batch B1"),
    # TE-COMP-A
    (2, 1, "TE-COMP-A", "SE", "FAC-06", "CR-203", "All"),
    (2, 3, "TE-COMP-A", "DAA", "FAC-07", "CR-203", "All"),
    (2, 4, "TE-COMP-A", "WT", "FAC-12", "CR-203", "All"),
    (2, 5, "TE-COMP-A", "WT-L", "FAC-12", "LAB-C1", "Batch A2"),
    # TE-COMP-B
    (2, 2, "TE-COMP-B", "TOC", "FAC-07", "CR-204", "All"),
    (2, 3, "TE-COMP-B", "CN", "FAC-03", "CR-204", "All"),
    (2, 5, "TE-COMP-B", "CN-L", "FAC-11", "LAB-B2", "Batch B1"),
    # BE-COMP-A
    (2, 1, "BE-COMP-A", "ML", "FAC-10", "CR-301", "All"),
    (2, 2, "BE-COMP-A", "SEC", "FAC-11", "CR-301", "All"),
    (2, 4, "BE-COMP-A", "AI", "FAC-04", "CR-301", "All"),
    # BE-COMP-B
    (2, 1, "BE-COMP-B", "CC", "FAC-12", "CR-302", "All"),
    (2, 3, "BE-COMP-B", "DL", "FAC-10", "CR-302", "All"),
    (2, 5, "BE-COMP-B", "ML-L", "FAC-04", "LAB-B1", "Batch B2"),

    # ==================== WEDNESDAY (Day 3) ====================
    # SE-COMP-A
    (3, 1, "SE-COMP-A", "DBMS", "FAC-02", "CR-201", "All"),
    (3, 2, "SE-COMP-A", "OOP", "FAC-09", "CR-201", "All"),
    (3, 4, "SE-COMP-A", "OS-L", "FAC-05", "LAB-A1", "Batch A1"),
    # SE-COMP-B
    (3, 1, "SE-COMP-B", "OS", "FAC-05", "CR-202", "All"),
    (3, 3, "SE-COMP-B", "DBMS", "FAC-02", "CR-202", "All"),
    (3, 5, "SE-COMP-B", "DSA-L", "FAC-01", "LAB-A1", "Batch B2"),
    # TE-COMP-A
    (3, 2, "TE-COMP-A", "CN", "FAC-03", "CR-203", "All"),
    (3, 3, "TE-COMP-A", "SE", "FAC-06", "CR-203", "All"),
    (3, 5, "TE-COMP-A", "DAA", "FAC-07", "CR-203", "All"),
    # TE-COMP-B
    (3, 1, "TE-COMP-B", "WT", "FAC-08", "CR-204", "All"),
    (3, 3, "TE-COMP-B", "SE", "FAC-12", "CR-204", "All"),
    (3, 5, "TE-COMP-B", "CN", "FAC-11", "CR-204", "All"),
    # BE-COMP-A
    (3, 2, "BE-COMP-A", "AI", "FAC-04", "CR-301", "All"),
    (3, 3, "BE-COMP-A", "ML", "FAC-10", "CR-301", "All"),
    (3, 6, "BE-COMP-A", "SEC", "FAC-03", "CR-301", "All"),
    # BE-COMP-B
    (3, 1, "BE-COMP-B", "CD", "FAC-07", "CR-302", "All"),
    (3, 2, "BE-COMP-B", "CC", "FAC-06", "CR-302", "All"),
    (3, 5, "BE-COMP-B", "ML-L", "FAC-10", "LAB-B1", "Batch B1"),

    # ==================== THURSDAY (Day 4) ====================
    # SE-COMP-A
    (4, 1, "SE-COMP-A", "DSA", "FAC-01", "CR-201", "All"),
    (4, 3, "SE-COMP-A", "DBMS", "FAC-08", "CR-201", "All"),
    (4, 5, "SE-COMP-A", "OS", "FAC-05", "CR-201", "All"),
    # SE-COMP-B
    (4, 2, "SE-COMP-B", "DSA", "FAC-01", "CR-202", "All"),
    (4, 3, "SE-COMP-B", "OOP", "FAC-09", "CR-202", "All"),
    (4, 6, "SE-COMP-B", "DBMS-L", "FAC-08", "LAB-A2", "Batch B2"),
    # TE-COMP-A
    (4, 1, "TE-COMP-A", "TOC", "FAC-07", "CR-203", "All"),
    (4, 2, "TE-COMP-A", "WT", "FAC-12", "CR-203", "All"),
    (4, 5, "TE-COMP-A", "CN-L", "FAC-03", "LAB-B2", "Batch A2"),
    # TE-COMP-B
    (4, 1, "TE-COMP-B", "SE", "FAC-06", "CR-204", "All"),
    (4, 3, "TE-COMP-B", "WT", "FAC-12", "CR-204", "All"),
    (4, 4, "TE-COMP-B", "DAA", "FAC-01", "CR-204", "All"),
    # BE-COMP-A
    (4, 2, "BE-COMP-A", "DL", "FAC-10", "CR-301", "All"),
    (4, 3, "BE-COMP-A", "AI", "FAC-04", "CR-301", "All"),
    (4, 5, "BE-COMP-A", "CC", "FAC-06", "CR-301", "All"),
    # BE-COMP-B
    (4, 1, "BE-COMP-B", "SEC", "FAC-11", "CR-302", "All"),
    (4, 2, "BE-COMP-B", "ML", "FAC-04", "CR-302", "All"),
    (4, 5, "BE-COMP-B", "IOT", "FAC-11", "CR-302", "All"),

    # ==================== FRIDAY (Day 5) ====================
    # SE-COMP-A
    (5, 1, "SE-COMP-A", "OOP", "FAC-09", "CR-201", "All"),
    (5, 2, "SE-COMP-A", "OS", "FAC-05", "CR-201", "All"),
    (5, 4, "SE-COMP-A", "DSA-L", "FAC-01", "LAB-A1", "Batch A2"),
    # SE-COMP-B
    (5, 1, "SE-COMP-B", "DBMS", "FAC-02", "CR-202", "All"),
    (5, 3, "SE-COMP-B", "DSA", "FAC-09", "CR-202", "All"),
    (5, 5, "SE-COMP-B", "OS", "FAC-05", "CR-202", "All"),
    # TE-COMP-A
    (5, 1, "TE-COMP-A", "DAA", "FAC-07", "CR-203", "All"),
    (5, 2, "TE-COMP-A", "CN", "FAC-03", "CR-203", "All"),
    (5, 5, "TE-COMP-A", "SE", "FAC-06", "CR-203", "All"),
    # TE-COMP-B
    (5, 2, "TE-COMP-B", "TOC", "FAC-07", "CR-204", "All"),
    (5, 3, "TE-COMP-B", "CN", "FAC-03", "CR-204", "All"),
    (5, 5, "TE-COMP-B", "WT-L", "FAC-08", "LAB-A2", "Batch B1"),
    # BE-COMP-A
    (5, 1, "BE-COMP-A", "ML", "FAC-04", "CR-301", "All"),
    (5, 2, "BE-COMP-A", "CC", "FAC-12", "CR-301", "All"),
    (5, 5, "BE-COMP-A", "ML-L", "FAC-10", "LAB-B1", "Batch A2"),
    # BE-COMP-B
    (5, 1, "BE-COMP-B", "AI", "FAC-10", "CR-302", "All"),
    (5, 3, "BE-COMP-B", "SEC", "FAC-11", "CR-302", "All"),
    (5, 4, "BE-COMP-B", "CD", "FAC-07", "CR-302", "All"),
]


def seed_database(conn: sqlite3.Connection, reset: bool = False) -> dict[str, Any]:
    if reset:
        drop_all_tables(conn)
    init_schema(conn)

    # Check if already seeded
    existing_days = conn.execute("SELECT COUNT(*) FROM days").fetchone()[0]
    if existing_days > 0 and not reset:
        return {"seeded": False, "message": "Database already seeded."}

    conn.executemany(
        "INSERT INTO days (id, code, name) VALUES (?, ?, ?)",
        DAYS,
    )
    conn.executemany(
        """
        INSERT INTO time_slots (id, period_no, label, start_time, end_time, display_time, part_of_day)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        TIME_SLOTS,
    )
    conn.executemany(
        """
        INSERT INTO rooms (code, name, room_type, capacity, building, floor, equipment, description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (c, n, t, cap, b, f, json.dumps(eq), desc)
            for (c, n, t, cap, b, f, eq, desc) in ROOMS
        ],
    )
    room_map = {r["code"]: r["id"] for r in conn.execute("SELECT id, code FROM rooms")}

    conn.executemany(
        """
        INSERT INTO student_groups (code, year, division, strength, batch_strength, home_room_id, semester)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (c, y, d, s, bs, room_map[hr], sem)
            for (c, y, d, s, bs, hr, sem) in STUDENT_GROUPS
        ],
    )
    class_map = {
        r["code"]: (r["id"], r["strength"], r["batch_strength"])
        for r in conn.execute("SELECT id, code, strength, batch_strength FROM student_groups")
    }

    conn.executemany(
        """
        INSERT INTO faculty (code, name, title, email, department, qualified_subjects, max_daily_lectures, initials, avatar_color, phone_ext)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (c, n, t, e, d, json.dumps(q), m, ini, col, ext)
            for (c, n, t, e, d, q, m, ini, col, ext) in FACULTY
        ],
    )
    faculty_map = {r["code"]: r["id"] for r in conn.execute("SELECT id, code FROM faculty")}

    conn.executemany(
        """
        INSERT INTO subjects (code, name, short_name, session_type, required_equipment, department, year_level)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (c, n, sn, st, json.dumps(eq), d, yl)
            for (c, n, sn, st, eq, d, yl) in SUBJECTS
        ],
    )
    subject_map = {
        r["code"]: (r["id"], r["session_type"])
        for r in conn.execute("SELECT id, code, session_type FROM subjects")
    }

    entries_to_insert = []
    for day_id, slot_id, class_code, subject_code, faculty_code, room_code, batch_label in TIMETABLE_SEED:
        class_id, class_strength, batch_strength = class_map[class_code]
        subject_id, session_type = subject_map[subject_code]
        faculty_id = faculty_map[faculty_code]
        room_id = room_map[room_code]
        student_count = batch_strength if session_type == "lab" else class_strength
        entries_to_insert.append(
            (
                day_id,
                slot_id,
                class_id,
                subject_id,
                faculty_id,
                room_id,
                session_type,
                batch_label,
                student_count,
                "normal",
                day_id,
                slot_id,
                faculty_id,
                room_id,
                None,
                None,
            )
        )

    conn.executemany(
        """
        INSERT INTO timetable_entries (
            day_id, slot_id, class_id, subject_id, faculty_id, room_id,
            session_type, batch_label, student_count, status,
            orig_day_id, orig_slot_id, orig_faculty_id, orig_room_id,
            last_disruption_id, recovery_note
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        entries_to_insert,
    )

    conn.execute(
        """
        INSERT INTO audit_log (event_type, message, details_json)
        VALUES (?, ?, ?)
        """,
        (
            "demo_reset" if reset else "system_init",
            f"Initialized baseline timetable with {len(entries_to_insert)} conflict-free weekly sessions.",
            json.dumps({"entries": len(entries_to_insert), "faculty": len(FACULTY), "rooms": len(ROOMS)}),
        ),
    )

    return {
        "seeded": True,
        "entries": len(entries_to_insert),
        "faculty": len(FACULTY),
        "rooms": len(ROOMS),
        "classes": len(STUDENT_GROUPS),
    }
