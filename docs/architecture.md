# EcoTrace System Architecture

```mermaid
flowchart LR
  C["React + TypeScript SPA (Vercel)"] -->|JWT REST API| F["FastAPI Backend (Render)"]
  F --> DB["Supabase PostgreSQL / SQLite"]
  F --> Q["DB-Backed Job Queue"]
  W["Background Worker"] -->|Claims idempotent jobs| Q
  W --> V["Smart Validation Engine"]
  W --> A["Rule-Based Assignment Engine"]
  F --> G["Gemini REST API (Backend Only)"]
  C -->|Web Speech STT / TTS| C
  C -->|OSM Tiles| OSM["OpenStreetMap / Leaflet"]
```

## Key Flows

1. **Booking → Validation → Auto Assignment:**
   - `POST /api/pickups` validates input (no customer estimated weight), persists pickup + QR item passport, enqueues `validate_and_assign_pickup` in `background_jobs`, and runs the 9-check validation engine + rule-based Haversine collector ranker.
2. **GPS + OTP Handover:**
   - Collector shares GPS only during active trip (`on_the_way`). Backend enforces `distance <= GEOFENCE_RADIUS_METERS` and `accuracy <= MAX_GPS_ACCURACY_METERS`.
   - Customer generates a CSPRNG 6-digit OTP stored as salted SHA-256 hash.
   - `POST /api/assignments/{id}/complete` requires GPS verified + OTP verified + mutual confirmation.
3. **Recycler Processing & Certificate Verification:**
   - Recyclers acknowledge physical receipt and upload certificate metadata/file (always initialized to `pending_verification`).
   - Only `admin` can transition certificates to `verified` or `rejected`.
4. **Role-Aware Gemini AI Assistant:**
   - `/api/ai/chat` and `/api/ai/voice-query` build minimal read-only context scoped strictly to the authenticated user's role & ownership.
   - Errors, missing keys, or free-tier quota exhaustion return friendly messages without breaking core features.
