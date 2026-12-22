import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "classrescue.db"


def get_db_path() -> Path:
    custom = os.getenv("CLASSRESCUE_DB_PATH", "").strip()
    return Path(custom) if custom else DEFAULT_DB_PATH


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS days (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS time_slots (
    id INTEGER PRIMARY KEY,
    period_no INTEGER NOT NULL UNIQUE,
    label TEXT NOT NULL UNIQUE,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    display_time TEXT NOT NULL,
    part_of_day TEXT NOT NULL CHECK (part_of_day IN ('morning', 'afternoon'))
);

CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    room_type TEXT NOT NULL CHECK (room_type IN ('classroom', 'lab', 'seminar')),
    capacity INTEGER NOT NULL,
    building TEXT NOT NULL,
    floor INTEGER NOT NULL,
    equipment TEXT NOT NULL DEFAULT '[]',
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS student_groups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    year TEXT NOT NULL,
    division TEXT NOT NULL,
    strength INTEGER NOT NULL,
    batch_strength INTEGER NOT NULL,
    home_room_id INTEGER REFERENCES rooms(id),
    semester TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS faculty (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    title TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    department TEXT NOT NULL,
    qualified_subjects TEXT NOT NULL DEFAULT '[]',
    max_daily_lectures INTEGER NOT NULL DEFAULT 5,
    initials TEXT NOT NULL,
    avatar_color TEXT NOT NULL,
    phone_ext TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    short_name TEXT NOT NULL,
    session_type TEXT NOT NULL CHECK (session_type IN ('lecture', 'lab')),
    required_equipment TEXT NOT NULL DEFAULT '[]',
    department TEXT NOT NULL,
    year_level TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS disruptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    raw_text TEXT NOT NULL,
    parser_mode TEXT NOT NULL CHECK (parser_mode IN ('gemini', 'fallback')),
    parsed_payload TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'rolled_back')),
    affected_count INTEGER NOT NULL DEFAULT 0,
    recovered_count INTEGER NOT NULL DEFAULT 0,
    cancelled_count INTEGER NOT NULL DEFAULT 0,
    summary TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    rolled_back_at TEXT
);

CREATE TABLE IF NOT EXISTS timetable_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day_id INTEGER NOT NULL REFERENCES days(id),
    slot_id INTEGER NOT NULL REFERENCES time_slots(id),
    class_id INTEGER NOT NULL REFERENCES student_groups(id),
    subject_id INTEGER NOT NULL REFERENCES subjects(id),
    faculty_id INTEGER NOT NULL REFERENCES faculty(id),
    room_id INTEGER NOT NULL REFERENCES rooms(id),
    session_type TEXT NOT NULL CHECK (session_type IN ('lecture', 'lab')),
    batch_label TEXT NOT NULL DEFAULT 'All',
    student_count INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'normal' CHECK (status IN ('normal', 'recovered', 'rescheduled', 'cancelled')),
    orig_day_id INTEGER NOT NULL REFERENCES days(id),
    orig_slot_id INTEGER NOT NULL REFERENCES time_slots(id),
    orig_faculty_id INTEGER NOT NULL REFERENCES faculty(id),
    orig_room_id INTEGER NOT NULL REFERENCES rooms(id),
    last_disruption_id INTEGER REFERENCES disruptions(id),
    recovery_note TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS disruption_constraints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    disruption_id INTEGER NOT NULL REFERENCES disruptions(id) ON DELETE CASCADE,
    disruption_type TEXT NOT NULL CHECK (disruption_type IN ('teacher_absent', 'room_unavailable', 'lab_failure', 'class_reschedule')),
    faculty_id INTEGER REFERENCES faculty(id),
    room_id INTEGER REFERENCES rooms(id),
    class_id INTEGER REFERENCES student_groups(id),
    day_id INTEGER REFERENCES days(id),
    slot_ids TEXT NOT NULL DEFAULT '[]',
    reason TEXT NOT NULL DEFAULT '',
    severity TEXT NOT NULL DEFAULT 'high',
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS recovery_changes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    disruption_id INTEGER NOT NULL REFERENCES disruptions(id) ON DELETE CASCADE,
    entry_id INTEGER NOT NULL REFERENCES timetable_entries(id),
    action TEXT NOT NULL CHECK (action IN ('replace_teacher', 'replace_room', 'replace_both', 'reschedule_slot', 'cancel')),
    prev_day_id INTEGER NOT NULL REFERENCES days(id),
    prev_slot_id INTEGER NOT NULL REFERENCES time_slots(id),
    prev_faculty_id INTEGER NOT NULL REFERENCES faculty(id),
    prev_room_id INTEGER NOT NULL REFERENCES rooms(id),
    prev_status TEXT NOT NULL,
    prev_last_disruption_id INTEGER,
    prev_recovery_note TEXT,
    new_day_id INTEGER NOT NULL REFERENCES days(id),
    new_slot_id INTEGER NOT NULL REFERENCES time_slots(id),
    new_faculty_id INTEGER NOT NULL REFERENCES faculty(id),
    new_room_id INTEGER NOT NULL REFERENCES rooms(id),
    new_status TEXT NOT NULL,
    score REAL NOT NULL DEFAULT 0,
    reasons_json TEXT NOT NULL DEFAULT '[]',
    applied_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS announcements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    disruption_id INTEGER NOT NULL REFERENCES disruptions(id) ON DELETE CASCADE,
    entry_id INTEGER REFERENCES timetable_entries(id),
    class_code TEXT NOT NULL,
    title TEXT NOT NULL,
    whatsapp_text TEXT NOT NULL,
    email_subject TEXT NOT NULL,
    email_body TEXT NOT NULL,
    notice_text TEXT NOT NULL,
    tone TEXT NOT NULL DEFAULT 'concise',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    disruption_id INTEGER REFERENCES disruptions(id) ON DELETE SET NULL,
    message TEXT NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_entries_day_slot ON timetable_entries(day_id, slot_id);
CREATE INDEX IF NOT EXISTS idx_entries_faculty ON timetable_entries(faculty_id);
CREATE INDEX IF NOT EXISTS idx_entries_room ON timetable_entries(room_id);
CREATE INDEX IF NOT EXISTS idx_entries_class ON timetable_entries(class_id);
CREATE INDEX IF NOT EXISTS idx_constraints_active ON disruption_constraints(is_active, day_id);
CREATE INDEX IF NOT EXISTS idx_changes_disruption ON recovery_changes(disruption_id);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_SQL)


def drop_all_tables(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA foreign_keys = OFF;")
    tables = [
        "audit_log",
        "announcements",
        "recovery_changes",
        "disruption_constraints",
        "timetable_entries",
        "disruptions",
        "subjects",
        "faculty",
        "student_groups",
        "rooms",
        "time_slots",
        "days",
    ]
    for table in tables:
        conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.execute("PRAGMA foreign_keys = ON;")
