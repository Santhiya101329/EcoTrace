# EcoTrace REST API Documentation

All API routes are mounted under `/api` (interactive Swagger docs at `/docs` when FastAPI is running).

## Auth & Profiles
- `POST /api/auth/register` — Register customer/collector/recycler (admin self-registration blocked).
- `POST /api/auth/login` — Authenticate and receive JWT.
- `GET /api/me` / `GET /api/profiles/me` — Fetch authenticated user profile.
- `PATCH /api/profiles/me` — Update name, phone, or preferred language (`en`/`ta`).
- `GET /api/notifications` · `POST /api/notifications/{id}/read`

## Pickups
- `POST /api/pickups` — Create booking (no estimated weight field), generate QR passport, queue validation & auto-assignment.
- `GET /api/pickups` — Role-scoped listing.
- `GET /api/pickups/{id}` — Full detail with history & validation results (IDOR-protected).
- `POST /api/pickups/{id}/cancel` — Cancel valid status with reason.

## Collector & Trips
- `GET /api/collector/assignments`
- `POST /api/assignments/{id}/accept` · `POST /api/assignments/{id}/reject` (triggers automatic reassignment)
- `POST /api/assignments/{id}/start-trip`
- `POST /api/assignments/{id}/location` (active trips only)
- `POST /api/assignments/{id}/arrived` (server-side Haversine geofence + GPS accuracy check)
- `POST /api/assignments/{id}/complete` (requires GPS + OTP + mutual confirmation)

## Verification & Public Passports
- `POST /api/validation/image` — Magic-byte check, perceptual hash duplicate detection, heuristic/ML mismatch review flag.
- `POST /api/handovers/{id}/generate-otp` — CSPRNG 6-digit OTP (salted SHA-256 stored; raw OTP returned only to owning customer).
- `POST /api/handovers/{id}/verify-otp` — Rate-limited, expiry/attempt-checked verification.
- `GET /api/passports/{qr_id}` — Redacted public QR passport (no PII).

## Recycler
- `GET /api/recycler/records`
- `POST /api/recycler/records/{id}/receive`
- `POST /api/recycler/records/{id}/processing`
- `POST /api/recycler/records/{id}/certificate` · `POST /api/recycler/records/{id}/certificate-file` (forced to `pending_verification`)

## Admin
- `GET /api/admin/dashboard` · `POST /api/admin/queue/drain`
- `GET /api/admin/requests` · `POST /api/admin/pickups/{id}/approve|reject|assign`
- `GET /api/admin/collectors` · `GET /api/admin/recyclers` · `POST /api/admin/recyclers/{id}/authorize`
- `GET /api/admin/certificates` · `POST /api/admin/certificates/{id}/verify`
- `GET /api/admin/audit-logs`

## Complaints, Safety, Bulk & Impact
- `POST /api/complaints` · `GET /api/complaints` · `PATCH /api/admin/complaints/{id}`
- `POST /api/safety/sos` · `POST /api/safety/check-in` · `GET/POST /api/safety/trusted-contacts`
- `GET /api/admin/safety-alerts` · `POST /api/admin/safety-alerts/{id}/resolve`
- `GET /api/admin/bulk-groups` · `POST /api/admin/bulk-groups/generate` · `POST /api/admin/bulk-groups/{id}/approve`
- `GET /api/dashboard/impact`

## Gemini AI Assistant
- `GET /api/ai/health`
- `POST /api/ai/chat`
- `POST /api/ai/voice-query`
