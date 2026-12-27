# SchedResQ Public Deployment Guide (GitHub + Render + PostgreSQL)

## 1. Push to GitHub

```powershell
git init
git add .
git commit -m "Initial SchedResQ AIgnite 2026 release"
git branch -M main
git remote add origin https://github.com/<your-username>/SchedResQ.git
git push -u origin main
```

## 2. Deploy on Render

1. Log in to [Render](https://render.com) and click **New +** → **Blueprint**.
2. Connect your GitHub repository containing `render.yaml`.
3. Render automatically provisions:
   - **Web Service (`schedresq`)** running `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60`
   - **PostgreSQL Database (`schedresq-db`)** wired to `DATABASE_URL`
   - Health check on `/health`
4. Optional: In the Render Dashboard → **Environment**, add `GEMINI_API_KEY` if you want Gemini NL extraction enabled alongside the deterministic fallback.

## 3. Post-Deployment Verification Checklist

- `GET https://<your-app>.onrender.com/health` returns `{"status": "ok", "app": "SchedResQ", "db": "connected"}`
- Dashboard loads with live counts and Version 1
- Coordinator login works
- Disruption submission, impact analysis, solver, validation, approval, notices, and history persist across service restarts
