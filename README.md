# EcoTrace — Old devices out. Full proof back.

Smart E-Waste Collection, Verification, and Tracking Platform built as an end-to-end full-stack portfolio project using free-tier-first open-source technologies.

## Live Website

[Open EcoTrace](https://eco-trace-alpha.vercel.app)

> **Disclaimer:** This project separates clearly labeled **Sample Preview Data** from live PostgreSQL/SQLite records. No paid plans, paid SMS APIs, or paid queues are required to run locally.

---

## Problem Statement

Households and organizations struggle to arrange trustworthy e-waste pickups and verify whether discarded electronics actually reach authorized recyclers. Common risks include fake item submissions, duplicate requests, incorrect handovers, unauthorized collection, and lack of transparent recycling proof.

## Solution

EcoTrace manages the complete chain of custody (no repair services):

`Customer Request → Automated Validation → Smart Collector Assignment → GPS Geofence Check → OTP Handover → QR Digital Passport → Recycler Receipt → Processing Verification → Admin-Verified Certificate`

---

## Key Features & Honest Implementation Status

| Feature | Status | Notes |
|---|---|---|
| Screenshot-aligned Design System (Plus Jakarta Sans, `#0B2E22` / `#0F7A4F` / `#B7F36B`) | **Implemented** | Reusable UI kit, responsive public & role dashboards |
| 4 Role Portals (Customer, Collector, Recycler, Admin) | **Implemented** | Distinct sidebars, protected routes, server-enforced RBAC |
| Booking without Mandatory Estimated Weight | **Implemented** | Actual weight recorded later by collector/recycler |
| PostgreSQL / Supabase 20-Table Schema + RLS Policies | **Implemented** | `database/migrations/001_initial_schema.sql`, `database/policies/002_rls_policies.sql` (`003_rls_transaction_context.sql` prepared, pending approval/apply) |
| Smart Request Validation Engine (9 checks) | **Implemented** | Duplicate requests, dHash duplicate images, area/coord checks |
| AI-Assisted Image Mismatch Detection | **Partially Implemented** | Perceptual hash + heuristic fallback (`needs_review` on uncertainty); heavy local ML model optional |
| Rule-Based Smart Collector Assignment + Reassignment | **Implemented** | Haversine distance, workload, capacity, city, priority |
| Persistent DB-Backed Job Queue & Worker | **Implemented** | `background_jobs` table, idempotent claiming, retries |
| GPS Geofencing + Salted SHA-256 OTP Handover | **Implemented** | Requires GPS + OTP + mutual confirmation together |
| Redacted Public QR Digital Passports | **Implemented** | Never leaks customer address, email, phone, or exact coords |
| Recycler Receipt, Processing & Admin-Only Cert Verification | **Implemented** | Recyclers cannot self-verify certificates |
| Two-Way Complaints, SOS, Check-Ins & Trusted Contacts | **Implemented** | Includes direct `tel:112` India emergency dialer link & clear non-guarantee notice |
| Bulk Pickup Route Grouping (2 km default) | **Implemented** | Category, slot, city, proximity clustering |
| Environmental Impact Analytics (Recharts) | **Implemented** | CO2 estimate strictly labeled & uses verified actual weight only |
| Gemini AI Chatbot + Browser Web Speech Voice Assistant | **Implemented** | Backend-only `GEMINI_API_KEY`, role-aware live read context, English + Tamil where supported, graceful fallback when key missing/exhausted |
| Production Cloud Deployment | **Deployed (Auth Config In Progress)** | Frontend on Vercel, FastAPI on Render (`/api/health` 200), Supabase PostgreSQL & private Storage |

---

## Technology Stack (Free-Tier First)

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, React Router, Recharts, React Hook Form, Zod, Lucide React, Leaflet + OpenStreetMap, `qrcode.react`, `html5-qrcode`, Browser Web Speech API (`SpeechRecognition` & `SpeechSynthesis`).
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, REST APIs, `httpx`, `qrcode`, Pillow.
- **Database & Auth:** Supabase PostgreSQL, Supabase Auth (Google OAuth + Email), Row Level Security (RLS), Supabase Storage, local SQLite fallback for zero-setup dev/testing.
- **AI (Optional):** Gemini REST API via backend only (`GEMINI_API_KEY`).

---

## Folder Structure

```
ecotrace/
  frontend/       # React + TypeScript + Vite SPA
  backend/        # FastAPI API, services, worker & pytest suite
  database/       # 001_initial_schema.sql, 002_rls_policies.sql, 003_rls_transaction_context.sql, seed.sql
  docs/           # Architecture, security, API, setup, deployment & testing guides
  .env.example    # Placeholder environment variables only
  render.yaml     # Free-tier Render backend deployment blueprint
```

---

## Local Setup

1. Copy `.env.example` to `backend/.env` and `frontend/.env` (never commit real secrets).
2. **Backend (requires Python 3.11+):**
   ```bash
   cd backend
   python -m venv .venv
   # Activate venv, then:
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```
   Optional standalone worker:
   ```bash
   python -m app.workers.queue_worker
   ```
3. **Frontend (requires Node 18+):**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
4. Open `http://localhost:5173`. You can sign in via a live backend/Supabase session OR click **Portfolio Preview Mode** on the login page to inspect all 4 dashboards with clearly labeled sample data.

---

## Testing

```bash
# Frontend build & Vitest unit/UI tests
cd frontend
npm run build
npm test

# Backend pytest suite (requires Python environment)
cd backend
pytest -v

# 100 simultaneous bookings load test
python tests/load_test_100_pickups.py --email cust@test.dev --password YourPassword
```

---

## Security Highlights

- Roles are never trusted from the frontend; every protected endpoint verifies JWT + DB user role.
- Admin self-registration is blocked; recycler facilities require admin approval.
- Public QR passports redact address, email, phone, and exact coordinates.
- OTPs are generated via CSPRNG (`secrets`), salted & SHA-256 hashed, expire automatically, limit attempts, and cannot be reused.
- `GEMINI_API_KEY` stays strictly in backend environment variables—never in React or network requests.
- Gemini cannot mutate database records, verify OTPs, assign collectors, or verify certificates.
- Image/certificate uploads validate MIME type, file size, and magic bytes.

---

## Technical Deployment Information

- **Frontend (Vercel):** https://eco-trace-alpha.vercel.app
- **Backend (Render):** https://ecotrace-api-0ldm.onrender.com
- **API Health Check:** https://ecotrace-api-0ldm.onrender.com/api/health
- **API Documentation (Swagger):** https://ecotrace-api-0ldm.onrender.com/docs
- **Database & Private Storage:** Supabase PostgreSQL (`ecotrace-uploads` private bucket)

```
GitHub (Santhiya101329/EcoTrace, branch: main)
  ├── Vercel Hobby (frontend/)   → React + Vite SPA + SPA rewrites (frontend/vercel.json)
  └── Render Free  (backend/)    → FastAPI + SQLAlchemy (render.yaml, /api/health)
                                      ↓
                        Supabase (PostgreSQL + Auth + Private Bucket `ecotrace-uploads`)
```

Full step-by-step free-tier deployment instructions are in [docs/deployment-guide.md](docs/deployment-guide.md).

### Required Environment Variable Names (No Secrets)

- **Backend (Render — `backend/`):**
  - `APP_ENV`, `PYTHON_VERSION`, `DATABASE_URL`, `JWT_SECRET_KEY`, `CORS_ORIGINS`
  - `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `SUPABASE_STORAGE_BUCKET`
  - `ENFORCE_DB_RLS` *(keep `false` until `003_rls_transaction_context.sql` is applied on Supabase)*
  - Optional AI: `GEMINI_API_KEY`, `GEMINI_MODEL`
- **Frontend (Vercel — `frontend/`):**
  - `VITE_API_BASE_URL` *(Render backend URL + `/api`)*
  - `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_APP_ENV`
  - **Never** expose `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `JWT_SECRET_KEY`, `DATABASE_URL`, or `GEMINI_API_KEY` in Vercel or frontend code.

### Known Limitations

- **Render Free Tier Cold Starts:** Free Web Services sleep after ~15 minutes of inactivity (~30–60s cold start); queued validation/assignment jobs persist in PostgreSQL `background_jobs` and drain automatically at startup.
- **Database RLS Role Context:** Currently the backend connects as `postgres` with `ENFORCE_DB_RLS=false` (application-layer JWT + RBAC checks enforce isolation). Apply `database/migrations/003_rls_transaction_context.sql` before setting `ENFORCE_DB_RLS=true`.
- **Google OAuth Provider:** Requires enabling the Google provider in Supabase Authentication with Google Cloud OAuth Web Client credentials and adding `https://eco-trace-alpha.vercel.app` to Supabase Site URL & Redirect URLs.
- **Optional AI:** `GEMINI_API_KEY` is optional; when absent or quota-exhausted, the chatbot falls back gracefully without affecting core pickup workflows.
