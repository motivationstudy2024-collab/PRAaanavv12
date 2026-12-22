# ClassRescue — AI-Powered Intelligent Timetable Recovery System

Built for **AIgnite 2026** organized by **ACES, Department of Computer Engineering, JSPM's RSCOE, Pune**.

ClassRescue lets timetable coordinators describe real-world campus disruptions in everyday English (absent faculty, unavailable classrooms, lab equipment failures, compound multi-issue reports) and automatically computes, verifies, and applies **100% conflict-free** timetable recoveries — updating a live SQLite database and generating fact-grounded student announcements.

---

## Core Architecture

```text
Coordinator Natural Language Input
        │
        ▼
┌─────────────────────────────────────────┐
│  AI / NLP Extraction Layer              │
│  • Google Gemini API (when key is set)  │
│  • Deterministic Smart Fallback Parser  │
└─────────────────────────────────────────┘
        │  Structured Disruption Spec (JSON)
        ▼
┌─────────────────────────────────────────┐
│  Deterministic Scheduling Engine        │  ← ZERO AI dependency
│  • HC1–HC8 Hard Constraints             │
│  • Multi-Disruption Cascade Stacking    │
│  • Soft Scoring & Ranked Alternatives   │
│  • Independent Pre- & Post-Apply Gate   │
└─────────────────────────────────────────┘
        │  Atomic SQLite Transaction
        ▼
Live Timetable Updated  +  Audit Diff / Rollback  +  Student Announcements
```

**Guaranteed Separation of Concerns:** Even if `GEMINI_API_KEY` is used for natural-language understanding, the scheduling engine **never** delegates conflict detection, room capacity checks, lab equipment matching, or teacher availability verification to an LLM.

---

## Tech Stack

- **Frontend:** React 18, Vite, Tailwind CSS v4, Lucide React, Recharts
- **Backend:** Python FastAPI, SQLite (`WAL` mode + foreign keys), Pydantic v2, HTTPX
- **AI / NLP:** Google Gemini REST API (`GEMINI_API_KEY`) with built-in deterministic smart fallback parser

---

## Quick Start (Windows PowerShell)

### 1. Start the Backend API (port `8000`)

```powershell
cd backend
.\.venv\Scripts\uvicorn.exe backend.main:app --reload --port 8000
```

*(Run from the repository root so `backend.main` resolves cleanly:)*

```powershell
backend\.venv\Scripts\uvicorn.exe backend.main:app --reload --port 8000
```

### 2. Optional: Enable Live Gemini AI Parsing

Copy `backend\.env.example` to `backend\.env` and add your Gemini API key:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.0-flash
```

When `GEMINI_API_KEY` is omitted, ClassRescue automatically switches to its deterministic smart fallback NLP parser and displays a **Fallback NLP** indicator in the UI.

### 3. Start the Frontend Dev Server (port `5173`)

```powershell
cd frontend
npm.cmd run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api` requests automatically to `http://127.0.0.1:8000`.

### 4. Run Automated Backend Tests

```powershell
backend\.venv\Scripts\pytest.exe backend\test_classrescue.py -v
```

---

## Key Features

- **Natural-Language Rescue Desk:** Report single or compound disruptions in plain English (e.g. *"Dr. Priya Patil is on medical leave on Monday and CR-301 projector failed on Monday morning"*).
- **Ranked Conflict-Free Alternatives:** Inspect exact Before → After changes, score explanations, and hard-constraint proof pills (`No teacher clash`, `No room clash`, `No class clash`, `Capacity OK`, `Room type OK`, `Lab spec OK`), and swap to alternate candidates before applying.
- **Consecutive Multi-Disruption Stacking:** Active disruptions persist in SQLite. Subsequent disruptions respect every earlier constraint and automatically detect **cascading re-recoveries** (e.g. `LAB-B2` failing right after `Prof. Amit Joshi` was substituted on the same CN Lab).
- **Independent Conflict Audit (HC1–HC8):** Live header status pill opens a full hard-constraint verification report scanning every active weekly session.
- **Live Timetable Views:** Weekly Grid (filter by Class, Faculty, or Room/Lab) + All-Classes Day View with visual break dividers, recovery badges, and slide-over audit drawer.
- **Cascade-Safe Rollback & Demo Reset:** Undo recovery plans safely (blocking out-of-order rollbacks that would break later dependent cascades) or reset the database to the clean baseline in one click.
- **Student Announcements Hub:** Auto-generates fact-grounded **WhatsApp**, **Email**, and **Notice Board** updates with tone switching (`Concise`, `Formal`, `Urgent`) and one-click copy.
- **Analytics & Resource Directory:** Recharts visualizations for faculty workload (Baseline vs Current), room/lab utilization, and day-wise schedule health.

---

## Hackathon Demo Script (60 Seconds)

1. Click **Demo Scenario 1** (*Prof. Amit Joshi absent Monday*) → Inspect ranked substitutes & **0 Hard Conflicts** dry-run badge → Click **Apply Recovery Plan** → Show instant WhatsApp announcement.
2. Click **Demo Scenario 2** (*LAB-B2 down Monday afternoon*) → Highlight the **Cascade from DIS-001** badge on CN Lab proving consecutive disruption awareness → Click **Apply**.
3. Click **Demo Scenario 3** (*Dr. Patil leave + CR-301 projector*) → Show compound multi-entity parsing in one sentence.
4. Open **Live Timetable** → Switch to **All Classes (Day)** view for Monday and click a green **Rescued** slot to show the baseline vs current audit drawer.
5. Click the **0 Conflicts · Verified** badge in the top bar to show all 8 hard constraints passing.
6. Open **Analytics** to show updated faculty load & room utilization charts.
