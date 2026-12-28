# EcoTrace Security Design

- **Authentication:** Validates HS256 local JWTs or Supabase Auth JWTs on every protected FastAPI endpoint.
- **Authorization (RBAC + RLS):** Authoritative role is fetched from the `users` table (never trusted from request payloads). Admin self-registration is blocked. Supabase RLS policies in `database/policies/002_rls_policies.sql` isolate data across all 20 tables.
- **IDOR Prevention:** Customers access only their own pickups/complaints; collectors access only assigned pickups/trips; recyclers access only records assigned to their facility.
- **OTP Handover Security:** Generated with Python `secrets`, salted SHA-256 hashed, expires in 10 minutes, max 5 attempts, single-use, never logged or returned to collectors.
- **Upload Security:** Strict MIME allowlist, 8 MB limit, magic-byte inspection, randomized filenames, path traversal protection.
- **Public Passport Privacy:** `GET /api/passports/{qr_id}` strips customer address, phone, email, exact coordinates, and OTPs.
- **Gemini AI Guardrails:** `GEMINI_API_KEY` stays strictly server-side; rate-limited; input length capped; read-only minimal context; never modifies DB records or bypasses confirmations.
- **Safety Honesty:** In-app SOS stores an admin alert and provides a direct `tel:112` dialer link. Clearly disclaims that SOS does not guarantee emergency service response.
