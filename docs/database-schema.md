# EcoTrace Database Schema (20 Tables)

Defined in `database/migrations/001_initial_schema.sql` with RLS in `database/policies/002_rls_policies.sql` and SQLAlchemy models in `backend/app/models/entities.py`.

1. `organizations` — Platform, recycler, and business entities.
2. `users` — EcoTrace user profiles with authoritative role (`customer`, `collector`, `recycler`, `admin`) and Supabase `auth_user_id`.
3. `collector_profiles` — Service city, radius, availability, capacity, workload, latest active-trip coords, check-in timestamps.
4. `recycler_profiles` — Authorized facility info, license number, accepted categories, admin authorization flag.
5. `pickup_requests` — Customer pickup requests (**no customer estimated-weight field**). Actual weight recorded separately.
6. `items` — E-Waste Digital Passports with unique `qr_id`.
7. `assignments` — Collector offers, acceptance/rejection, distance, score, reason, unique partial index preventing duplicate active assignments.
8. `trip_locations` — Active-trip GPS telemetry only.
9. `handovers` — GPS geofence verification, salted SHA-256 OTP hash, expiry, attempt count, dual confirmations, measured weight status.
10. `certificates` — Recycler processing certificates (only Admin may transition to `verified`).
11. `complaints` — Two-way complaints (customer/collector/recycler) with admin resolution workflow.
12. `alerts` — SOS, missed check-ins, unsafe situations, anomaly flags.
13. `notifications` — Stored in-app notifications with honest `delivery_status`.
14. `bulk_pickup_groups` — Proximity/category/slot route groups (default 2 km).
15. `bulk_pickup_group_members` — Ordered stops belonging to bulk groups.
16. `pickup_status_history` — Append-only pickup status transitions.
17. `audit_logs` — Security and administrative action logs.
18. `request_validation_results` — Automated 9-check validation audit outputs.
19. `background_jobs` — Persistent DB-backed job queue with idempotency keys & retries.
20. `trusted_contacts` — Collector emergency contacts.
