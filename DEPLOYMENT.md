# ClassRescue — Production Deployment Guide (Vercel + Render)

This is the simplest, most reliable public deployment setup for a hackathon demo:
- **Frontend (React + Vite):** **Vercel** (free, instant HTTPS, global CDN)
- **Backend (FastAPI + SQLite):** **Render** (free tier for quick demo, or Starter + 1 GB Persistent Disk for guaranteed persistence across restarts/redeploys)

> Alternative backend hosts (**Railway**, **Fly.io**, or Docker-based platforms) are also supported via `backend/Dockerfile` and `backend/Procfile`.

---

## Step 1: Push Your Code to GitHub

From `c:\Users\ADMIN\Downloads\AIgnite` in PowerShell:

```powershell
git init
git add .
git status   # Confirm .env and *.db files are NOT listed (blocked by .gitignore)
git commit -m "Prepare ClassRescue for production deployment"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
git push -u origin main
```

---

## Step 2: Deploy the FastAPI Backend on Render

1. Go to [https://dashboard.render.com](https://dashboard.render.com) and sign in with GitHub.
2. Click **New +** → **Blueprint** (this automatically reads `render.yaml` from the repo root).
3. Select your ClassRescue GitHub repository and click **Connect**.
4. Review the service **`classrescue-api`** and fill in the prompted environment variables:
   - `GEMINI_API_KEY` — Paste your Google Gemini API key (or leave blank to run the built-in deterministic fallback NLP parser).
   - `ALLOWED_ORIGINS` — Leave blank for now (you will fill in your exact Vercel URL in Step 4). `ALLOWED_ORIGIN_REGEX` already permits `https://*.vercel.app` so it connects right away!
5. Click **Apply** / **Create Resources**.
6. Wait ~2 minutes for the build to complete until status shows **Live**.
7. Copy your backend URL from the top of the service page, e.g.:
   `https://classrescue-api.onrender.com`
8. Click that URL + `/api/health` in your browser to confirm:
   `{"status":"ok","app":"ClassRescue",...,"hard_conflicts":0,"is_conflict_free":true}`

### Backend Environment Variables Reference
| Variable | Value | Required |
|---|---|---|
| `PYTHON_VERSION` | `3.12.8` | Set by `render.yaml` |
| `GEMINI_API_KEY` | Your Gemini key (or blank for fallback NLP) | Optional |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Optional |
| `ALLOWED_ORIGINS` | `https://your-app.vercel.app` | Recommended after Step 3 |
| `ALLOWED_ORIGIN_REGEX` | `^https://.*\.vercel\.app$` | Clear once exact origin is set (optional) |
| `CLASSRESCUE_DB_PATH` | `/tmp/classrescue.db` (free) or `/var/data/classrescue.db` (with Disk) | Set by `render.yaml` |

### SQLite Persistence Note (Important for Judging)
- **On Render Free Plan (\$0):** The filesystem is ephemeral. Your timetable updates, stacked disruptions, and announcements persist while the container is awake, and if it restarts/redeploys the backend automatically re-seeds the 99 conflict-free baseline sessions cleanly. Also note free Render services sleep after ~15 min of inactivity (~30–50s wake-up on first click — **open the app 1 minute before judging!**).
- **For True Persistence Across Restarts (\$7/mo Starter + Disk):**
  1. In Render Dashboard → `classrescue-api` → **Settings** → **Instance Type** → choose **Starter**.
  2. Go to **Disks** → **Add Disk** → Name: `classrescue-data`, Mount Path: `/var/data`, Size: `1 GB` → **Save**.
  3. Go to **Environment** → update `CLASSRESCUE_DB_PATH` to `/var/data/classrescue.db` → **Save, rebuild, and deploy**.

---

## Step 3: Deploy the React + Vite Frontend on Vercel

1. Go to [https://vercel.com/new](https://vercel.com/new) and sign in with GitHub.
2. Click **Import** next to your ClassRescue GitHub repository.
3. On the **Configure Project** screen:
   - **Framework Preset:** `Vite` (auto-detected)
   - **Root Directory:** Click **Edit** → select **`frontend`** → **Continue** (very important!)
   - **Build Command:** `npm run build` (auto-detected from `frontend/vercel.json`)
   - **Output Directory:** `dist`
   - **Install Command:** `npm install`
4. Expand **Environment Variables** and add:
   - **Key:** `VITE_API_BASE`
   - **Value:** `https://classrescue-api.onrender.com/api` *(replace with your real Render URL from Step 2; with or without `/api` both work)*
5. Click **Deploy**.
6. Wait ~1 minute. Copy your live Vercel URL, e.g.:
   `https://classrescue.vercel.app`

---

## Step 4: Lock Down CORS on Render (Recommended)

1. Return to Render Dashboard → `classrescue-api` → **Environment**.
2. Set **`ALLOWED_ORIGINS`** to your exact Vercel URL (no trailing slash), e.g.:
   `https://classrescue.vercel.app`
3. *(Optional strict lock-down)* Clear **`ALLOWED_ORIGIN_REGEX`** if you don't need Vercel preview URLs.
4. Click **Save Changes** (Render automatically restarts cleanly).

---

## Step 5: Live Hackathon Smoke Test

Open your Vercel URL in an incognito browser tab and verify:
1. Top bar shows **`0 Conflicts · Verified`** and either **`Gemini AI`** or **`Fallback NLP`**.
2. Click Demo Chip **1** (*Prof. Amit Joshi absent Monday*) → **Apply Recovery Plan** → check emerald banner & WhatsApp announcement.
3. Click Demo Chip **2** (*LAB-B2 down Monday afternoon*) → verify **`Cascade from DIS-001`** badge → **Apply Recovery Plan**.
4. Open **Live Timetable** → **All Classes (Day)** → click a green **`RESCUED`** slot and verify stacked `DIS-001` + `DIS-002` history.
5. Open **Announcements** → confirm older CN Lab notice is tagged **`Superseded`**.
6. Open **Analytics** → verify all 3 Recharts charts render cleanly.
7. Click **Reset Demo Data** before handing the link to judges.
