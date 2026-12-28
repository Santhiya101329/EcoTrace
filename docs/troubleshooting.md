# EcoTrace Troubleshooting Guide (Windows PowerShell)

## 1. Python / Virtualenv Issues
- **Symptom:** `python` opens Microsoft Store or is not found.
  - **Fix:** Use the installed Python 3.12 binary or the backend venv directly:
    ```powershell
    cd C:\Users\santh_z30x043\.gemini\antigravity\scratch\ecotrace\backend
    .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
    ```

## 2. PowerShell Execution Policy Blocks `npm`
- **Symptom:** `npm.ps1 cannot be loaded because running scripts is disabled`.
  - **Fix:** Use `npm.cmd` instead of `npm`:
    ```powershell
    cd C:\Users\santh_z30x043\.gemini\antigravity\scratch\ecotrace\frontend
    npm.cmd run dev
    ```

## 3. Supabase PostgreSQL Host Connection on IPv4 Networks
- **Symptom:** `could not translate host name "db.<ref>.supabase.co"` on an IPv4-only network or Render Free.
  - **Fix:** In Supabase Dashboard → **Connect → Connection String**, switch from **Direct connection** (often IPv6-only) to **Session pooler** or **Transaction pooler** URI (`aws-0-<region>.pooler.supabase.com:5432` or `:6543`) and paste that URI into `DATABASE_URL` in `backend/.env`.

## 4. Private Storage Bucket (`ecotrace-uploads`) Images Not Loading
- **Cause:** The bucket is intentionally private (`public = false`). Direct `/object/public/` URLs will fail.
  - **Fix:** EcoTrace stores `storage://ecotrace-uploads/...` references and generates short-lived signed URLs via `GET /api/files/signed-url` after checking user role and ownership. Ensure `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and `SUPABASE_STORAGE_BUCKET=ecotrace-uploads` are set in `backend/.env`.

## 5. Gemini AI Returns "Unconfigured" or "Quota Exhausted"
- **Fix:** Set a valid free-tier `GEMINI_API_KEY` in `backend/.env` only (never in `frontend/.env`). All core EcoTrace booking, handover, passport, and dashboard features remain 100% functional without Gemini.
