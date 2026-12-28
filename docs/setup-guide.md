# EcoTrace Local Setup Guide

1. **Install Prerequisites:** Node.js 18+, Python 3.11+, Git.
2. **Environment Variables:** Copy `.env.example` to `backend/.env` and `frontend/.env`. Keep `GEMINI_API_KEY` solely in `backend/.env`.
3. **Run Backend (SQLite zero-setup default):**
   ```bash
   cd backend
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```
4. **Optional Standalone Worker:**
   ```bash
   python -m app.workers.queue_worker
   ```
5. **Run Frontend:**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
6. Open `http://localhost:5173`.
