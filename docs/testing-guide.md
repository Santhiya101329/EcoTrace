# EcoTrace Testing Guide

## Frontend (Vitest + React Testing Library)
```bash
cd frontend
npm run build
npm test
```

## Backend (pytest)
```bash
cd backend
pytest -v
```
Tests cover:
- Registration, login, and blocking admin self-registration.
- Role-based access control & IDOR customer isolation.
- Pickup creation, automated validation, and image mismatch routing to `needs_review`.
- Collector rejection and automatic reassignment.
- GPS geofence rejection/acceptance, wrong OTP, expired OTP, and valid OTP handover completion.
- Redacted public QR passports (no address/email leak).
- Recycler receipt, processing, and admin-only certificate verification.
- Complaints, SOS alerts (112 emergency number), and Gemini AI unconfigured graceful fallback.

## 100 Simultaneous Bookings Load Test
Start FastAPI locally, create/login a test customer, then run:
```bash
python backend/tests/load_test_100_pickups.py --email cust@test.dev --password YourPassword
```
This script prints actual measured HTTP 201 counts, failures, average latency, and P95 latency.
