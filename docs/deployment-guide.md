# EcoTrace Free-Tier Deployment & Account Setup Guide

> **Cost Rule:** Use FREE TIERS ONLY. Never activate billing, add payment cards, or use Render Free PostgreSQL (which expires). Use **Supabase Free PostgreSQL** for persistent data.

---

## Step 1: Supabase Free (Database, Auth & Storage)
1. Create a free account/project at **supabase.com** (Free plan).
2. **Run Schema & RLS Migrations:**
   - Open **SQL Editor → New Query**.
   - Run `database/migrations/001_initial_schema.sql`.
   - Run `database/policies/002_rls_policies.sql`.
   - *(Recommended security hardening — review before running)* Run `database/migrations/003_rls_transaction_context.sql`, then set `ENFORCE_DB_RLS=true` in Render Environment so FastAPI executes queries under the restricted `ecotrace_app` (`NOBYPASSRLS`) role with transaction-local identity.
3. **Create Storage Bucket:**
   - Open **Storage → New bucket** → Name: `ecotrace-uploads`.
   - Keep private or configure authenticated upload/read policies matching your needs.
4. **Copy Credentials (Dashboard Settings):**
   - **Project URL & Anon Key:** Open **Project Settings → API** → copy `Project URL` (`SUPABASE_URL` / `VITE_SUPABASE_URL`) and `anon public` key (`SUPABASE_ANON_KEY` / `VITE_SUPABASE_ANON_KEY`).
   - **Service Role Key (BACKEND ONLY):** On the same **API** page, copy `service_role` secret (`SUPABASE_SERVICE_ROLE_KEY`). **NEVER put this in `frontend/.env` or Vercel.**
   - **JWT Secret:** Open **Project Settings → API → JWT Settings** → copy `JWT Secret` (`SUPABASE_JWT_SECRET`).
   - **PostgreSQL Connection String:** Open **Project Settings → Database → Connection string (URI)** → copy URI (`DATABASE_URL`), replacing `[YOUR-PASSWORD]` with your database password and adding `?sslmode=require`.
5. **Authentication Callback URLs (for Google OAuth & Password Reset):**
   - Open **Authentication → URL Configuration**:
     - Site URL: `https://YOUR-VERCEL-APP.vercel.app` (and `http://localhost:5173` for local dev).
     - Redirect URLs: add `https://YOUR-VERCEL-APP.vercel.app/login` and `http://localhost:5173/login`.
   - Open **Authentication → Providers → Google** and add your Google OAuth Client ID & Secret if enabling Google Sign-In.

## Step 2: Optional Free-Tier Gemini API Key
1. Open **Google AI Studio** (`aistudio.google.com`) with a Google account where free-tier quota is available (do NOT enable paid billing).
2. Open **Get API key → Create API key**.
3. Paste into **backend only** as `GEMINI_API_KEY` (Render Environment / `backend/.env`).
4. Leave empty to run EcoTrace without AI; all core workflows continue normally.

## Step 3: GitHub Free (Source Control)
1. Create a new repository on GitHub.
2. Verify `.gitignore` excludes `.env`, `backend/.env`, `frontend/.env`, `.venv/`, `node_modules/`, `*.db`, and `uploads/`.
3. Initialize and push from `ecotrace/`:
   ```bash
   git init
   git add .
   git commit -m "EcoTrace full-stack e-waste platform"
   git remote add origin https://github.com/YOUR_USERNAME/ecotrace.git
   git push -u origin main
   ```

## Step 4: Render Free Web Service (Backend API)
1. Create a free account at **render.com** → **New + → Web Service** (or **Blueprint** using `render.yaml`).
2. Connect your GitHub repo with **Root Directory:** `backend`, **Plan:** `Free`.
3. **Build Command:** `pip install -r requirements.txt`
4. **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. **Health Check Path:** `/api/health`
6. Add Environment Variables in Render Dashboard (**Environment** tab):
   - `APP_ENV=production`
   - `DATABASE_URL` (Supabase Postgres URI)
   - `JWT_SECRET_KEY` (random 48+ char secret)
   - `CORS_ORIGINS=https://YOUR-VERCEL-APP.vercel.app`
   - `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`
   - `GEMINI_API_KEY` (optional, backend-only)
7. **Free-Tier Limitations:** Render Free spins down after ~15 minutes of inactivity (cold start ~30–60s) and local disk is ephemeral. EcoTrace handles this safely because:
   - Jobs are stored persistently in `background_jobs` in Supabase PostgreSQL.
   - On startup, FastAPI automatically drains queued jobs (`app/main.py` lifespan) and Admins can trigger `POST /api/admin/queue/drain`.
   - Uploads go to Supabase Storage when configured.

## Step 5: Vercel Hobby Free Tier (Frontend)
1. Create a free account at **vercel.com** → **Add New → Project**.
2. Import your GitHub repository with **Root Directory:** `frontend`.
3. **Build Command:** `npm run build` · **Output Directory:** `dist` (`frontend/vercel.json` handles SPA rewrites).
4. Add Environment Variables in Vercel (**Settings → Environment Variables**):
   - `VITE_API_BASE_URL=https://YOUR-RENDER-SERVICE.onrender.com/api`
   - `VITE_SUPABASE_URL`
   - `VITE_SUPABASE_ANON_KEY`
   - `VITE_APP_ENV=production`
5. Deploy and verify `https://YOUR-VERCEL-APP.vercel.app` and `https://YOUR-RENDER-SERVICE.onrender.com/api/health`.
