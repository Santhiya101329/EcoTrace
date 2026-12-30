"""Backend end-to-end tests covering auth, RBAC, validation, assignment,
geofence + OTP handover, QR passport redaction, recycler certificates,
complaints, safety alerts, bulk grouping, and Gemini AI assistant fallback.
"""
from datetime import datetime, timedelta, timezone
import io
from unittest.mock import AsyncMock, patch
from PIL import Image
from app.models.entities import Assignment, AuditLog, Handover, PickupRequest
from app.services.assignment_engine import auto_assign_collector
from app.services.gemini_service import _build_safe_live_context


def _sample_pickup(tomorrow: str, **overrides):
    data = {
        "category": "Laptop",
        "item_name": "Dell Latitude 5490",
        "quantity": 1,
        "address_line": "18 Anna Salai, Teynampet",
        "city": "Chennai",
        "latitude": 13.0418,
        "longitude": 80.2518,
        "preferred_date": tomorrow,
        "preferred_time_slot": "11:00 - 13:00",
    }
    data.update(overrides)
    return data


def test_register_login_and_role_protection(client, seeded_actors):
    # Admin & Recycler self-registration are blocked by schema Literal
    for forbidden_role in ("admin", "recycler"):
        res = client.post(
            "/api/auth/register",
            json={
                "email": f"hack_{forbidden_role}@test.dev",
                "password": "StrongPassword123!",
                "full_name": "Unauthorized Attempt",
                "requested_role": forbidden_role,
            },
        )
        assert res.status_code == 422

    # Collector self-application starts pending admin approval (is_approved=False)
    col_app = client.post(
        "/api/auth/register",
        json={
            "email": "pendingcol@test.dev",
            "password": "StrongPassword123!",
            "full_name": "Pending Collector",
            "requested_role": "collector",
            "service_city": "Chennai",
        },
    )
    assert col_app.status_code == 201
    assert col_app.json()["user"]["is_approved"] is False
    pending_col_token = col_app.json()["access_token"]
    assert (
        client.get("/api/collector/assignments", headers={"Authorization": f"Bearer {pending_col_token}"}).status_code
        == 403
    )

    # Valid customer registration
    res = client.post(
        "/api/auth/register",
        json={
            "email": "newcust@test.dev",
            "password": "StrongPassword123!",
            "full_name": "New Customer",
            "requested_role": "customer",
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    assert res.json()["user"]["role"] == "customer"

    # Customer cannot access admin dashboard
    admin_res = client.get("/api/admin/dashboard", headers={"Authorization": f"Bearer {token}"})
    assert admin_res.status_code == 403


def test_customer_booking_validation_and_isolation(client, seeded_actors):
    hdr1 = seeded_actors["headers"]["customer"]
    hdr2 = seeded_actors["headers"]["customer2"]

    res = client.post("/api/pickups", json=_sample_pickup(seeded_actors["tomorrow"]), headers=hdr1)
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "assigned"  # Auto-validated & auto-assigned!
    assert body["validation_status"] == "valid"
    pickup_id = body["id"]

    # Another customer CANNOT view customer1's pickup (IDOR protection)
    idor_res = client.get(f"/api/pickups/{pickup_id}", headers=hdr2)
    assert idor_res.status_code == 403

    # Image mismatch sends request to needs_review (NOT auto-rejected)
    mismatch_res = client.post(
        "/api/pickups",
        json=_sample_pickup(
            seeded_actors["tomorrow"],
            item_name="Old HP Laptop",
            preferred_time_slot="14:00 - 16:00",
            image_predicted_label="Television",
            image_confidence=0.82,
        ),
        headers=hdr1,
    )
    assert mismatch_res.status_code == 201
    assert mismatch_res.json()["status"] == "needs_review"


def test_full_end_to_end_handover_passport_and_certificate(client, db, seeded_actors):
    hdr_cust = seeded_actors["headers"]["customer"]
    hdr_col1 = seeded_actors["headers"]["collector1"]
    hdr_rec = seeded_actors["headers"]["recycler"]
    hdr_admin = seeded_actors["headers"]["admin"]

    # 1. Book pickup
    created = client.post("/api/pickups", json=_sample_pickup(seeded_actors["tomorrow"]), headers=hdr_cust).json()
    pickup_id = created["id"]
    qr_id = created["items"][0]["qr_id"]

    # 2. Collector checks assignment & starts trip
    assignments = client.get("/api/collector/assignments", headers=hdr_col1).json()
    assert len(assignments) == 1
    asg_id = assignments[0]["id"]
    assert client.post(f"/api/assignments/{asg_id}/accept", headers=hdr_col1).status_code == 200
    assert client.post(f"/api/assignments/{asg_id}/start-trip", headers=hdr_col1).status_code == 200

    # 3. Removed OTP & separate arrival routes return 404; outside geofence / bad image / spoofed MIME rejected
    img = Image.new("RGB", (64, 64), color=(15, 122, 79))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    valid_png = buf.getvalue()

    assert client.post(f"/api/assignments/{asg_id}/arrived", json={"latitude": 13.0419, "longitude": 80.2519, "accuracy_meters": 10}, headers=hdr_col1).status_code == 404
    assert client.post(f"/api/assignments/{asg_id}/send-otp", headers=hdr_col1).status_code == 404

    far = client.post(
        f"/api/assignments/{asg_id}/collect-proof",
        data={"latitude": "13.2000", "longitude": "80.2518", "accuracy_meters": "50"},
        files={"file": ("proof.png", valid_png, "image/png")},
        headers=hdr_col1,
    )
    assert far.status_code == 400
    assert "outside geofence" in far.json()["detail"].lower()

    # Complete endpoint without photo+GPS proof MUST fail (400)
    assert client.post(f"/api/assignments/{asg_id}/complete", json={"collector_confirmed": True, "customer_confirmed": True}, headers=hdr_col1).status_code == 400

    # 4. Inside geofence + 50m GPS accuracy + valid in-app photo proof completes collection cleanly
    done = client.post(
        f"/api/assignments/{asg_id}/collect-proof",
        data={"latitude": "13.0419", "longitude": "80.2519", "accuracy_meters": "50", "actual_measured_weight_kg": "2.4"},
        files={"file": ("proof.png", valid_png, "image/png")},
        headers=hdr_col1,
    )
    assert done.status_code == 200
    done_json = done.json()
    assert done_json["status"] == "collected"
    assert done_json["message"] == "E-waste collection completed successfully"
    assert done_json["gps_verified"] is True
    assert done_json["accuracy_meters"] == 50.0
    assert done_json["evidence_photo_url"].startswith("/uploads/evidence/")

    # 9. Public QR passport never leaks private address/email
    passport = client.get(f"/api/passports/{qr_id}").json()
    assert passport["current_status"] == "collected"
    assert "Anna Salai" not in str(passport)
    assert "cust1@test.dev" not in str(passport)

    # 10. Recycler confirms receipt & processes
    item_id = created["items"][0]["id"]
    rec_rx = client.post(
        f"/api/recycler/records/{item_id}/receive",
        json={"received_quantity": 1, "actual_measured_weight_kg": 2.35},
        headers=hdr_rec,
    )
    assert rec_rx.status_code == 200
    assert rec_rx.json()["weight_verified"] is True

    proc = client.post(
        f"/api/recycler/records/{item_id}/processing",
        json={"processing_notes": "Battery safely isolated and PCB sent to authorized smelter."},
        headers=hdr_rec,
    )
    assert proc.status_code == 200

    # 11. Certificate upload defaults to pending_verification; ONLY Admin can verify
    cert_res = client.post(
        f"/api/recycler/records/{item_id}/certificate",
        json={"file_url": "/uploads/certs/demo.pdf", "file_name": "demo.pdf"},
        headers=hdr_rec,
    )
    assert cert_res.status_code == 200
    assert cert_res.json()["status"] == "pending_verification"
    cert_id = cert_res.json()["id"]

    # Recycler blocked from verifying own certificate
    assert client.post(
        f"/api/admin/certificates/{cert_id}/verify",
        json={"decision": "verified"},
        headers=hdr_rec,
    ).status_code == 403

    # Admin verifies certificate
    assert client.post(
        f"/api/admin/certificates/{cert_id}/verify",
        json={"decision": "verified", "verification_notes": "Matched facility manifest."},
        headers=hdr_admin,
    ).status_code == 200

    # Audit logs exist
    assert db.query(AuditLog).count() >= 4


def test_collector_rejection_triggers_reassignment(client, seeded_actors):
    hdr_cust = seeded_actors["headers"]["customer"]
    hdr_col1 = seeded_actors["headers"]["collector1"]
    hdr_col2 = seeded_actors["headers"]["collector2"]

    client.post("/api/pickups", json=_sample_pickup(seeded_actors["tomorrow"]), headers=hdr_cust)
    col1_asg = client.get("/api/collector/assignments", headers=hdr_col1).json()[0]
    rej = client.post(
        f"/api/assignments/{col1_asg['id']}/reject",
        json={"reason": "Vehicle maintenance"},
        headers=hdr_col1,
    )
    assert rej.status_code == 200
    assert rej.json()["reassigned"] is True

    col2_asgs = client.get("/api/collector/assignments", headers=hdr_col2).json()
    assert len(col2_asgs) == 1
    assert col2_asgs[0]["is_active"] is True


def test_complaints_sos_and_ai_unconfigured_graceful_fallback(client, seeded_actors):
    hdr_cust = seeded_actors["headers"]["customer"]
    hdr_col = seeded_actors["headers"]["collector1"]
    hdr_admin = seeded_actors["headers"]["admin"]

    # Complaint flow
    c_res = client.post(
        "/api/complaints",
        json={"category": "Other issue", "subject": "Late arrival", "description": "Collector delayed by 20 mins."},
        headers=hdr_cust,
    )
    assert c_res.status_code == 201
    cid = c_res.json()["id"]
    assert client.patch(
        f"/api/admin/complaints/{cid}",
        json={"status": "resolved", "resolution_notes": "Apologized and resolved."},
        headers=hdr_admin,
    ).status_code == 200

    # SOS alert
    sos = client.post("/api/safety/sos", json={"message": "Need help urgently"}, headers=hdr_col)
    assert sos.status_code == 201
    assert sos.json()["emergency_number_india"] == "112"

    # Gemini AI health & chat when key is missing (never breaks app!)
    health = client.get("/api/ai/health").json()
    assert health["status"] == "unconfigured"

    chat = client.post("/api/ai/chat", json={"message": "Where is my pickup?", "language": "en"}, headers=hdr_cust)
    assert chat.status_code == 200
    assert chat.json()["provider"] == "unconfigured"


def test_image_validation_duplicate_detection_and_bulk_grouping(client, db, seeded_actors):
    hdr_cust = seeded_actors["headers"]["customer"]
    hdr_cust2 = seeded_actors["headers"]["customer2"]
    hdr_admin = seeded_actors["headers"]["admin"]

    # Create valid in-memory PNG image
    img = Image.new("RGB", (64, 64), color=(15, 122, 79))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    png_bytes = buf.getvalue()

    # Upload laptop image (filename mismatch with Television -> needs_review, not rejected)
    val_res = client.post(
        "/api/validation/image",
        data={"category": "Laptop", "item_name": "Test Device"},
        files={"file": ("smart_tv.png", png_bytes, "image/png")},
        headers=hdr_cust,
    )
    assert val_res.status_code == 200
    val_body = val_res.json()
    assert val_body["match_status"] == "mismatch"
    assert val_body["outcome"] == "needs_review"

    # Reject malicious spoofed MIME file
    bad_file = client.post(
        "/api/validation/image",
        data={"category": "Laptop", "item_name": "Bad"},
        files={"file": ("evil.png", b"NOT_A_PNG_SCRIPT", "image/png")},
        headers=hdr_cust,
    )
    assert bad_file.status_code == 400

    # Book two compatible nearby pickups -> test bulk grouping (<= 2 km)
    r1 = client.post(
        "/api/pickups",
        json=_sample_pickup(seeded_actors["tomorrow"], item_name="Laptop A", photo_hash=val_body["photo_hash"]),
        headers=hdr_cust,
    )
    r2 = client.post(
        "/api/pickups",
        json=_sample_pickup(seeded_actors["tomorrow"], item_name="Laptop B", latitude=13.0422, longitude=80.2521),
        headers=hdr_cust2,
    )
    assert r1.status_code == 201 and r2.status_code == 201

    # Duplicate image hash submitted by cust2 should be flagged for review (not auto-rejected)
    dup_img_res = client.post(
        "/api/pickups",
        json=_sample_pickup(
            seeded_actors["tomorrow"],
            item_name="Laptop C",
            preferred_time_slot="14:00 - 16:00",
            photo_hash=val_body["photo_hash"],
        ),
        headers=hdr_cust2,
    )
    assert dup_img_res.status_code == 201
    assert dup_img_res.json()["status"] == "needs_review"

    # Admin bulk pickup grouping
    gen = client.post("/api/admin/bulk-groups/generate", json={"distance_threshold_km": 2.0}, headers=hdr_admin)
    assert gen.status_code == 200
    assert gen.json()["created_count"] >= 1
    groups = client.get("/api/admin/bulk-groups", headers=hdr_admin).json()
    assert len(groups) >= 1
    assert client.post(f"/api/admin/bulk-groups/{groups[0]['id']}/approve", json={}, headers=hdr_admin).status_code == 200


def test_assignment_race_guard_admin_provisioning_and_impact_metrics(client, db, seeded_actors):
    hdr_cust = seeded_actors["headers"]["customer"]
    hdr_admin = seeded_actors["headers"]["admin"]

    # Booking creates 1 active assignment; calling auto_assign_collector again returns the same active assignment (no duplicate)
    created = client.post("/api/pickups", json=_sample_pickup(seeded_actors["tomorrow"]), headers=hdr_cust).json()
    pickup = db.query(PickupRequest).filter(PickupRequest.id == created["id"]).first()
    first_asg = db.query(Assignment).filter(Assignment.pickup_request_id == pickup.id, Assignment.is_active.is_(True)).all()
    assert len(first_asg) == 1

    second_call = auto_assign_collector(db, pickup, actor_role="system")
    assert second_call.id == first_asg[0].id
    assert db.query(Assignment).filter(Assignment.pickup_request_id == pickup.id, Assignment.is_active.is_(True)).count() == 1

    # Admin can provision a new Authorized Recycler & approve a pending collector
    rec_create = client.post(
        "/api/admin/recyclers",
        json={
            "email": "newrec@test.dev",
            "password": "StrongPassword123!",
            "full_name": "New Recycler Ops",
            "facility_name": "EcoRecycle South",
            "authorization_license_no": "TNPCB-999",
            "service_city": "Chennai",
            "address": "Guindy, Chennai",
        },
        headers=hdr_admin,
    )
    assert rec_create.status_code == 201
    assert rec_create.json()["is_authorized"] is True

    # Impact dashboard returns honest zeroed/documented response
    impact = client.get("/api/dashboard/impact").json()
    assert "verified_actual_weight_kg" in impact
    assert "ESTIMATE" in impact["impact_estimate_note"]


def test_gemini_ai_quota_invalid_key_and_role_data_isolation(client, db, seeded_actors, monkeypatch):
    from app.core.config import settings

    hdr_cust1 = seeded_actors["headers"]["customer"]
    hdr_cust2 = seeded_actors["headers"]["customer2"]

    # Customer 1 creates a pickup; Customer 2 creates a different pickup
    client.post("/api/pickups", json=_sample_pickup(seeded_actors["tomorrow"], item_name="SecretLaptopCust1"), headers=hdr_cust1)
    client.post("/api/pickups", json=_sample_pickup(seeded_actors["tomorrow"], item_name="SecretPhoneCust2", category="Smartphone"), headers=hdr_cust2)

    # Role-scoped context MUST isolate customer1 from customer2
    ctx1, used1 = _build_safe_live_context(db, seeded_actors["customer"])
    assert used1 is True
    assert "SecretLaptopCust1" in ctx1
    assert "SecretPhoneCust2" not in ctx1

    # Simulate configured Gemini key returning 429 Quota Exhausted & 401 Invalid Key
    monkeypatch.setattr(settings, "gemini_api_key", "fake-test-key")

    class MockResp:
        def __init__(self, status_code, data=None):
            self.status_code = status_code
            self._data = data or {}

        def json(self):
            return self._data

    with patch("app.services.gemini_service.httpx.AsyncClient.post", new=AsyncMock(return_value=MockResp(429))):
        r429 = client.post("/api/ai/chat", json={"message": "Where is my pickup?", "language": "en"}, headers=hdr_cust1)
        assert r429.status_code == 200
        assert "quota" in r429.json()["reply"].lower()

    with patch("app.services.gemini_service.httpx.AsyncClient.post", new=AsyncMock(return_value=MockResp(401))):
        r401 = client.post("/api/ai/voice-query", json={"transcript": "என் பொருள் எங்கே?", "language": "ta"}, headers=hdr_cust1)
        assert r401.status_code == 200
        assert "authorized" in r401.json()["reply"].lower()

    ok_payload = {"candidates": [{"content": {"parts": [{"text": "Your Dell/SecretLaptopCust1 is currently assigned."}]}}]}
    with patch("app.services.gemini_service.httpx.AsyncClient.post", new=AsyncMock(return_value=MockResp(200, ok_payload))):
        r200 = client.post("/api/ai/chat", json={"message": "Status?", "language": "en"}, headers=hdr_cust1)
        assert r200.status_code == 200
        assert r200.json()["live_data_used"] is True
        assert "assigned" in r200.json()["reply"].lower()


def test_private_storage_signed_url_access_and_admin_user_management(client, db, seeded_actors):
    from app.core.config import settings

    hdr_cust1 = seeded_actors["headers"]["customer"]
    hdr_cust2 = seeded_actors["headers"]["customer2"]
    hdr_admin = seeded_actors["headers"]["admin"]

    # Create pickup with private storage:// photo reference
    created = client.post(
        "/api/pickups",
        json=_sample_pickup(seeded_actors["tomorrow"], photo_url="storage://ecotrace-uploads/items/test123.png"),
        headers=hdr_cust1,
    ).json()
    pickup_id = created["id"]

    # Mock Supabase storage signing endpoint
    class SignMockResp:
        status_code = 200

        def json(self):
            return {"signedURL": "/object/sign/ecotrace-uploads/items/test123.png?token=signed-demo-tok"}

    with patch("app.integrations.supabase_client.settings.supabase_url", "https://demo.supabase.co"), patch(
        "app.integrations.supabase_client.settings.supabase_service_role_key", "srv-demo"
    ), patch("app.integrations.supabase_client.httpx.AsyncClient.post", new=AsyncMock(return_value=SignMockResp())):
        # Customer 2 MUST be denied (403)
        denied = client.get(f"/api/files/signed-url?pickup_id={pickup_id}", headers=hdr_cust2)
        assert denied.status_code == 403

        # Owning customer gets signed URL
        ok = client.get(f"/api/files/signed-url?pickup_id={pickup_id}", headers=hdr_cust1)
        assert ok.status_code == 200
        assert "token=signed-demo-tok" in ok.json()["signed_url"]

    # Admin user management: list & toggle customer2 active state
    users = client.get("/api/admin/users", headers=hdr_admin)
    assert users.status_code == 200
    assert len(users.json()) >= 5

    cust2_id = seeded_actors["customer2"].id
    toggled = client.post(f"/api/admin/users/{cust2_id}/toggle-active", headers=hdr_admin)
    assert toggled.status_code == 200
    assert toggled.json()["is_active"] is False

    # Deactivated user cannot access protected routes
    assert client.get("/api/me", headers=hdr_cust2).status_code == 401
    assert settings.supabase_storage_bucket == "ecotrace-uploads"


def test_pagination_admin_user_patch_and_customer_impact_isolation(client, db, seeded_actors):
    hdr_cust1 = seeded_actors["headers"]["customer"]
    hdr_cust2 = seeded_actors["headers"]["customer2"]
    hdr_col1 = seeded_actors["headers"]["collector1"]
    hdr_rec = seeded_actors["headers"]["recycler"]
    hdr_admin = seeded_actors["headers"]["admin"]

    # Create 3 pickups for customer1
    created_ids = []
    slots = ["09:00 - 11:00", "11:00 - 13:00", "14:00 - 16:00"]
    for i, slot in enumerate(slots):
        res = client.post(
            "/api/pickups",
            json=_sample_pickup(seeded_actors["tomorrow"], item_name=f"PagedLaptop-{i}", preferred_time_slot=slot),
            headers=hdr_cust1,
        )
        assert res.status_code == 201
        created_ids.append(res.json())

    # Paginated listing check: page=1, page_size=2 -> 2 items, 3 total, 2 pages
    p1 = client.get("/api/pickups?paginated=true&page=1&page_size=2", headers=hdr_cust1)
    assert p1.status_code == 200
    assert len(p1.json()["items"]) == 2
    assert p1.json()["total_records"] == 3
    assert p1.json()["total_pages"] == 2

    p2 = client.get("/api/pickups?paginated=true&page=2&page_size=2", headers=hdr_cust1)
    assert p2.status_code == 200
    assert len(p2.json()["items"]) == 1

    # Out-of-bounds page returns empty items cleanly, invalid page=0 returns 422
    p_empty = client.get("/api/pickups?paginated=true&page=5&page_size=2", headers=hdr_cust1)
    assert p_empty.status_code == 200
    assert p_empty.json()["items"] == []
    assert client.get("/api/pickups?paginated=true&page=0&page_size=2", headers=hdr_cust1).status_code == 422

    # Admin user PATCH updates name & blocks non-admin + blocks self-demotion
    cust2_id = seeded_actors["customer2"].id
    assert client.patch(f"/api/admin/users/{cust2_id}", json={"full_name": "Hack"}, headers=hdr_cust1).status_code == 403
    upd = client.patch(
        f"/api/admin/users/{cust2_id}",
        json={"full_name": "Updated Customer Two", "phone": "+919900000002"},
        headers=hdr_admin,
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Updated Customer Two"

    admin_id = seeded_actors["admin"].id
    assert client.patch(f"/api/admin/users/{admin_id}", json={"role": "customer"}, headers=hdr_admin).status_code == 400

    # Complete handover + recycler verification for customer1's first item ONLY
    asgs = client.get("/api/collector/assignments", headers=hdr_col1).json()
    target_asg = next(a for a in asgs if a["pickup_request_id"] == created_ids[0]["id"])
    client.post(f"/api/assignments/{target_asg['id']}/accept", headers=hdr_col1)
    client.post(f"/api/assignments/{target_asg['id']}/start-trip", headers=hdr_col1)
    img = Image.new("RGB", (48, 48), color=(15, 122, 79))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    done_proof = client.post(
        f"/api/assignments/{target_asg['id']}/collect-proof",
        data={"latitude": "13.0418", "longitude": "80.2518", "accuracy_meters": "10", "actual_measured_weight_kg": "2.0"},
        files={"file": ("proof2.png", buf.getvalue(), "image/png")},
        headers=hdr_col1,
    )
    assert done_proof.status_code == 200
    item_id = created_ids[0]["items"][0]["id"]
    client.post(
        f"/api/recycler/records/{item_id}/receive",
        json={"received_quantity": 1, "actual_measured_weight_kg": 2.0},
        headers=hdr_rec,
    )

    # Customer 1 impact reflects their completed pickup; Customer 2 impact stays strictly isolated at 0!
    imp1 = client.get("/api/dashboard/impact", headers=hdr_cust1).json()
    imp2 = client.get("/api/dashboard/impact", headers=hdr_cust2).json()
    assert imp1["scope"] == "customer"
    assert imp1["total_collected_items"] == 1
    assert imp1["verified_actual_weight_kg"] == 2.0
    assert imp2["scope"] == "customer"
    assert imp2["has_completed_pickups"] is False
    assert imp2["total_collected_items"] == 0


def test_production_cors_rls_context_and_health_endpoints(client, db, monkeypatch):
    from app.core.config import Settings
    from app.core.rls import apply_rls_context
    from app.core import rls as rls_mod

    # 1. CORS normalization strips whitespace and trailing slashes
    cfg = Settings(
        cors_origins="https://ecotrace.vercel.app/, http://localhost:5173/ , ",
        enforce_db_rls=False,
    )
    assert cfg.cors_origin_list == ["https://ecotrace.vercel.app", "http://localhost:5173"]

    # 2. Health and OpenAPI endpoints work cleanly
    assert client.get("/api/health").status_code == 200
    assert client.get("/docs").status_code == 200

    # 3. On SQLite or when enforce_db_rls=False, apply_rls_context stores session metadata without Postgres SET LOCAL
    assert apply_rls_context(db, "00000000-0000-0000-0000-000000000001", "customer") is False
    assert db.info["rls_user_id"] == "00000000-0000-0000-0000-000000000001"
    assert db.info["rls_role"] == "customer"

    # 4. When enforce_db_rls=True and dialect is postgresql, parameterized SET LOCAL statements run
    executed = []

    class DummyDialect:
        name = "postgresql"

    class DummyConn:
        dialect = DummyDialect()

        def execute(self, stmt, params=None):
            executed.append((str(stmt), params))

    monkeypatch.setattr(rls_mod.settings, "enforce_db_rls", True)
    dummy = DummyConn()
    rls_mod._exec_local_rls(dummy, "11111111-1111-1111-1111-111111111111", "collector")
    assert executed[0][0] == "SET LOCAL ROLE ecotrace_app"
    assert "set_config('app.current_user_id', :uid, true)" in executed[1][0]
    assert executed[1][1] == {"uid": "11111111-1111-1111-1111-111111111111"}
    assert "set_config('app.current_user_role', :role, true)" in executed[2][0]
    assert executed[2][1] == {"role": "collector"}

    # 5. Production mode omits static /uploads mount and empty supabase_url short-circuits JWKS safely
    from app.core import security as sec_mod
    from app import main as main_mod

    monkeypatch.setattr(sec_mod.settings, "supabase_url", "")
    assert sec_mod._get_supabase_jwks_keys() == []

    monkeypatch.setattr(main_mod.settings, "app_env", "production")
    prod_app = main_mod.create_app()
    assert not any(getattr(r, "path", None) == "/uploads" for r in prod_app.routes)

    # 6. JWKS cache supports force_refresh on key rotation without failing
    sec_mod._jwks_cache.update({"url": "", "expires_at": 0.0, "keys": []})
    calls = []

    class DummyResp:
        def __init__(self, keys):
            self._keys = keys

        def raise_for_status(self):
            return None

        def json(self):
            return {"keys": self._keys}

    def fake_get(url, timeout=5.0):
        calls.append(url)
        return DummyResp([{"kid": f"kid-{len(calls)}", "kty": "EC", "alg": "ES256"}])

    monkeypatch.setattr(sec_mod.settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(sec_mod.httpx, "get", fake_get)
    assert sec_mod._get_supabase_jwks_keys()[0]["kid"] == "kid-1"
    assert sec_mod._get_supabase_jwks_keys()[0]["kid"] == "kid-1"  # cached
    assert len(calls) == 1
    assert sec_mod._get_supabase_jwks_keys(force_refresh=True)[0]["kid"] == "kid-2"
    assert len(calls) == 2


def test_first_admin_bootstrap_and_manual_city_entry(client, db, monkeypatch):
    from app.core.config import settings
    from app.core.security import hash_password
    from app.models.entities import AuditLog, User

    # Seed existing customer accounts (no admin exists yet)
    existing_cust = User(
        email="existing_cust@test.dev",
        password_hash=hash_password("CustomerPass123!"),
        full_name="Existing Customer",
        role="customer",
        is_active=True,
        is_approved=True,
    )
    inactive_cust = User(
        email="inactive@test.dev",
        password_hash=hash_password("CustomerPass123!"),
        full_name="Inactive User",
        role="customer",
        is_active=False,
        is_approved=True,
    )
    db.add_all([existing_cust, inactive_cust])
    db.commit()

    # 1. Bootstrap endpoint disabled when token is unconfigured
    monkeypatch.setattr(settings, "admin_bootstrap_token", "")
    res_disabled = client.post(
        "/api/auth/bootstrap-admin",
        json={
            "email": "firstadmin@test.dev",
            "password": "AdminStrongPass123!",
            "full_name": "First Admin",
            "city": "Tiruchirappalli",
        },
        headers={"X-Bootstrap-Token": "some-invalid-token"},
    )
    assert res_disabled.status_code == 403

    # 2. Configure valid token -> wrong token still rejected
    bootstrap_tok = "ecotrace-one-time-bootstrap-token-987654321"
    monkeypatch.setattr(settings, "admin_bootstrap_token", bootstrap_tok)
    res_wrong = client.post(
        "/api/auth/bootstrap-admin",
        json={
            "email": "firstadmin@test.dev",
            "password": "AdminStrongPass123!",
            "full_name": "First Admin",
        },
        headers={"X-Bootstrap-Token": "wrong-token-value"},
    )
    assert res_wrong.status_code == 403

    # 3. Cannot convert existing Customer account
    res_existing = client.post(
        "/api/auth/bootstrap-admin",
        json={
            "email": "existing_cust@test.dev",
            "password": "AdminStrongPass123!",
            "full_name": "Attempt Overwrite",
        },
        headers={"X-Bootstrap-Token": bootstrap_tok},
    )
    assert res_existing.status_code == 409

    # 4. Provision first Admin successfully with manual city + audit log recorded
    res_ok = client.post(
        "/api/auth/bootstrap-admin",
        json={
            "email": "firstadmin@test.dev",
            "password": "AdminStrongPass123!",
            "full_name": "First Admin",
            "city": "  Tiruchirappalli  ",
        },
        headers={"X-Bootstrap-Token": bootstrap_tok},
    )
    assert res_ok.status_code == 201
    assert res_ok.json()["user"]["role"] == "admin"
    assert res_ok.json()["user"]["city"] == "Tiruchirappalli"

    audit_entry = db.query(AuditLog).filter(AuditLog.action == "first_admin_bootstrapped").first()
    assert audit_entry is not None
    assert audit_entry.actor_role == "system"

    # Existing customer stays customer
    db.refresh(existing_cust)
    assert existing_cust.role == "customer"

    # 5. Repeated bootstrap attempt permanently refused once Admin exists
    res_repeat = client.post(
        "/api/auth/bootstrap-admin",
        json={
            "email": "secondadmin@test.dev",
            "password": "AdminStrongPass123!",
            "full_name": "Second Admin",
        },
        headers={"X-Bootstrap-Token": bootstrap_tok},
    )
    assert res_repeat.status_code == 409

    # 6. Provisioned Admin logs in and accesses Admin endpoint; existing Customer is rejected (403)
    adm_login = client.post(
        "/api/auth/login",
        json={"email": "firstadmin@test.dev", "password": "AdminStrongPass123!"},
    )
    assert adm_login.status_code == 200
    adm_hdr = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}
    assert client.get("/api/admin/users", headers=adm_hdr).status_code == 200

    cust_login = client.post(
        "/api/auth/login",
        json={"email": "existing_cust@test.dev", "password": "CustomerPass123!"},
    )
    assert cust_login.status_code == 200
    cust_hdr = {"Authorization": f"Bearer {cust_login.json()['access_token']}"}
    assert client.get("/api/admin/users", headers=cust_hdr).status_code == 403

    # Incorrect password and inactive account rejections
    assert (
        client.post("/api/auth/login", json={"email": "existing_cust@test.dev", "password": "WrongPassword!"}).status_code
        == 401
    )
    assert (
        client.post("/api/auth/login", json={"email": "inactive@test.dev", "password": "CustomerPass123!"}).status_code
        == 403
    )

    # 7. Free-text arbitrary city registration + profile update & persistence
    reg_city = client.post(
        "/api/auth/register",
        json={
            "email": "trichy_cust@test.dev",
            "password": "CustomerPass123!",
            "full_name": "Trichy User",
            "requested_role": "customer",
            "city": "  Tiruchirappalli  ",
        },
    )
    assert reg_city.status_code == 201
    assert reg_city.json()["user"]["city"] == "Tiruchirappalli"
    trichy_hdr = {"Authorization": f"Bearer {reg_city.json()['access_token']}"}

    upd = client.patch(
        "/api/profiles/me",
        json={"city": "  Nagercoil  "},
        headers=trichy_hdr,
    )
    assert upd.status_code == 200
    assert upd.json()["city"] == "Nagercoil"
    assert client.get("/api/me", headers=trichy_hdr).json()["city"] == "Nagercoil"

    # Invalid short city rejected
    assert client.patch("/api/profiles/me", json={"city": "A"}, headers=trichy_hdr).status_code == 422


def test_admin_bootstrap_concurrency_and_complete_admin_dashboard_apis(client, db, seeded_actors, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from fastapi import HTTPException
    from tests.conftest import TestingSessionLocal
    from app.services import admin_bootstrap as ab_mod
    from app.models.entities import User

    # 1. Remove seeded admin temporarily to test concurrent bootstrap race safety
    db.query(User).filter(User.role == "admin").delete()
    db.commit()

    def attempt_bootstrap(idx: int):
        local_db = TestingSessionLocal()
        try:
            u = ab_mod.bootstrap_first_admin(
                local_db,
                email=f"race_admin_{idx}@test.dev",
                password="StrongRacePassword123!",
                full_name=f"Race Admin {idx}",
                city="Madurai",
            )
            return ("created", u.email)
        except HTTPException as exc:
            return ("rejected", exc.status_code)
        finally:
            local_db.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(attempt_bootstrap, range(4)))

    created = [o for o in outcomes if o[0] == "created"]
    rejected = [o for o in outcomes if o[0] == "rejected"]
    assert len(created) == 1
    assert len(rejected) == 3
    assert all(code == 409 for _, code in rejected)
    assert db.query(User).filter(User.role == "admin").count() == 1

    # Postgres advisory lock executes when dialect is postgresql
    lock_calls = []

    class PgDialect:
        name = "postgresql"

    class DummyPgSession:
        def get_bind(self):
            class Bind:
                dialect = PgDialect()

            return Bind()

        def execute(self, stmt, params=None):
            lock_calls.append((str(stmt), params))

    ab_mod._acquire_bootstrap_lock(DummyPgSession())
    assert len(lock_calls) == 1 and "pg_advisory_xact_lock" in lock_calls[0][0]

    # Log in as the race-winner admin and verify enhanced Admin Dashboard & Operations APIs
    adm_login = client.post(
        "/api/auth/login",
        json={"email": created[0][1], "password": "StrongRacePassword123!"},
    )
    assert adm_login.status_code == 200
    hdr_admin = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}
    hdr_cust = seeded_actors["headers"]["customer"]

    # Create a pickup so dashboard, requests, history, assignment, and analytics have data
    pk = client.post(
        "/api/pickups",
        json=_sample_pickup(seeded_actors["tomorrow"], item_name="AdminTestMonitor"),
        headers=hdr_cust,
    )
    assert pk.status_code == 201
    pickup_id = pk.json()["id"]

    # Admin dashboard overview includes user, pickup, approval, weight, and activity metrics
    dash = client.get("/api/admin/dashboard", headers=hdr_admin)
    assert dash.status_code == 200
    d = dash.json()
    for field in (
        "total_customers",
        "total_collectors",
        "total_recyclers",
        "total_pickups",
        "pending_requests",
        "completed_pickups",
        "pending_collector_approvals",
        "pending_recycler_approvals",
        "total_ewaste_collected_kg",
        "recent_activity",
    ):
        assert field in d
    assert d["total_customers"] >= 2
    assert d["total_pickups"] >= 1

    # User search & role filter
    filtered = client.get("/api/admin/users?role=collector&search=Collector%20One&paginated=true", headers=hdr_admin)
    assert filtered.status_code == 200
    assert filtered.json()["total_records"] == 1

    # Pickup search, customer enrichment, manual reassignment, and history
    reqs = client.get("/api/admin/requests?search=AdminTestMonitor&paginated=true", headers=hdr_admin).json()
    assert reqs["total_records"] == 1
    assert reqs["items"][0]["customer_email"] == "cust1@test.dev"
    col2_id = seeded_actors["collector2"].id
    reasg = client.post(
        f"/api/admin/pickups/{pickup_id}/assign",
        json={"collector_id": col2_id, "reason": "Load balancing check"},
        headers=hdr_admin,
    )
    assert reasg.status_code == 200
    assert reasg.json()["collector_id"] == col2_id

    hist = client.get(f"/api/admin/pickups/{pickup_id}/history", headers=hdr_admin)
    assert hist.status_code == 200
    assert len(hist.json()["history"]) >= 2

    # Collector & Recycler reject/re-approve endpoints
    col1_id = seeded_actors["collector1"].id
    assert client.post(f"/api/admin/collectors/{col1_id}/reject", headers=hdr_admin).json()["is_approved"] is False
    assert client.post(f"/api/admin/collectors/{col1_id}/approve", headers=hdr_admin).json()["is_approved"] is True

    rec_id = seeded_actors["recycler_profile"].id
    assert client.post(f"/api/admin/recyclers/{rec_id}/reject", headers=hdr_admin).json()["is_authorized"] is False
    assert client.post(f"/api/admin/recyclers/{rec_id}/authorize", headers=hdr_admin).json()["is_authorized"] is True

    # Analytics & enriched Audit Logs
    analytics = client.get("/api/admin/analytics", headers=hdr_admin)
    assert analytics.status_code == 200
    an = analytics.json()
    assert len(an["status_distribution"]) >= 1
    assert len(an["role_distribution"]) >= 3
    assert len(an["collector_activity"]) >= 2
    assert len(an["recycler_activity"]) >= 1

    logs = client.get("/api/admin/audit-logs?paginated=true", headers=hdr_admin)
    assert logs.status_code == 200
    assert logs.json()["total_records"] >= 3


def test_bootstrap_admin_403_causes_and_token_normalization(client, db, monkeypatch, caplog):
    import logging
    from app.core.config import settings
    from app.core.rate_limit import rate_limiter

    rate_limiter.reset()
    caplog.set_level(logging.WARNING, logger="ecotrace.auth")

    payload = {
        "email": "norm_admin@test.dev",
        "password": "AdminStrongPass123!",
        "full_name": "Normalized Admin",
        "city": "Coimbatore",
    }

    # 1. Server token too short (<24 chars) -> 403 disabled detail + safe length log
    monkeypatch.setattr(settings, "admin_bootstrap_token", "short-12-chr")
    r_short = client.post("/api/auth/bootstrap-admin", json=payload, headers={"X-Bootstrap-Token": "short-12-chr"})
    assert r_short.status_code == 403
    assert "not enabled" in r_short.json()["detail"].lower()

    # 2. Missing X-Bootstrap-Token header -> 403 invalid/missing detail
    raw_secret = "ecotrace-bootstrap-secret-token-2026-abcdef"
    monkeypatch.setattr(settings, "admin_bootstrap_token", f'  "{raw_secret}"  ')
    r_missing = client.post("/api/auth/bootstrap-admin", json=payload)
    assert r_missing.status_code == 403
    assert r_missing.json()["detail"] == "Invalid or missing bootstrap token."

    # 3. Wrong token -> 403 mismatch (logs lengths only, never raw secret)
    r_wrong = client.post(
        "/api/auth/bootstrap-admin",
        json=payload,
        headers={"X-Bootstrap-Token": "totally-different-token-value-123456"},
    )
    assert r_wrong.status_code == 403
    assert r_wrong.json()["detail"] == "Invalid or missing bootstrap token."
    assert raw_secret not in caplog.text

    # 4. Quote-wrapped / Bearer-prefixed header matches quote-wrapped env token -> 201 Created
    r_ok = client.post(
        "/api/auth/bootstrap-admin",
        json=payload,
        headers={"X-Bootstrap-Token": f"Bearer '{raw_secret}'"},
    )
    assert r_ok.status_code == 201
    assert r_ok.json()["user"]["role"] == "admin"
    assert r_ok.json()["user"]["email"] == "norm_admin@test.dev"


def test_audit_uuid_serialization_and_assignment_rollback_atomicity(client, db, seeded_actors, monkeypatch):
    from datetime import date, datetime, timezone
    from decimal import Decimal
    from enum import Enum
    import uuid
    import pytest
    from app.models.entities import Assignment, AuditLog, CollectorProfile, PickupRequest, PickupStatusHistory
    from app.repositories.audit_repo import record_audit_log, record_status_change
    from app.services import assignment_engine as ae_mod

    class SampleStage(str, Enum):
        ASSIGNED = "assigned"

    cust = seeded_actors["customer"]
    col1 = seeded_actors["collector1"]

    # Create pickup to test status history + audit log with actual uuid.UUID instances
    pk_res = client.post(
        "/api/pickups",
        json=_sample_pickup(seeded_actors["tomorrow"], item_name="UuidAuditMonitor"),
        headers=seeded_actors["headers"]["customer"],
    )
    assert pk_res.status_code == 201
    pickup_id = pk_res.json()["id"]

    u_actor = uuid.UUID(cust.id)
    u_entity = uuid.UUID(pickup_id)
    u_collector = uuid.UUID(col1.id)
    entry = record_audit_log(
        db,
        actor_id=u_actor,
        actor_role="admin",
        action="uuid_nested_payload_check",
        entity_type="assignment",
        entity_id=u_entity,
        details={
            "collector_id": u_collector,
            "nested": [{"ids": (u_actor, u_entity), "stage": SampleStage.ASSIGNED}],
            "when": datetime(2026, 12, 29, 10, 30, tzinfo=timezone.utc),
            "day": date(2026, 12, 29),
            "weight": Decimal("3.25"),
        },
    )
    hist = record_status_change(
        db,
        pickup_request_id=u_entity,
        from_status="approved",
        to_status="assigned",
        changed_by=u_actor,
        actor_role="admin",
        metadata={"collector_id": u_collector},
    )
    db.commit()
    db.refresh(entry)
    db.refresh(hist)
    assert entry.actor_id == str(u_actor)
    assert entry.entity_id == str(u_entity)
    assert entry.details_json["collector_id"] == str(u_collector)
    assert entry.details_json["nested"][0]["stage"] == "assigned"
    assert entry.details_json["weight"] == 3.25
    assert hist.metadata_json["collector_id"] == str(u_collector)

    # Simulate an audit persistence crash inside auto_assign_collector -> workload + assignment must rollback cleanly
    db.query(Assignment).delete()
    db.query(CollectorProfile).update({"active_workload": 0})
    pickup_obj = db.query(PickupRequest).filter(PickupRequest.id == pickup_id).first()
    pickup_obj.status = "approved"
    db.commit()

    def failing_audit(*args, **kwargs):
        raise RuntimeError("Simulated audit write error")

    monkeypatch.setattr(ae_mod, "record_audit_log", failing_audit)
    with pytest.raises(RuntimeError):
        ae_mod.auto_assign_collector(db, pickup_obj, actor_id=cust.id, actor_role="admin")

    db.expire_all()
    prof = db.query(CollectorProfile).filter(CollectorProfile.user_id == col1.id).first()
    assert prof.active_workload == 0
    assert db.query(Assignment).filter(Assignment.pickup_request_id == pickup_id, Assignment.is_active.is_(True)).count() == 0
    assert db.query(PickupRequest).filter(PickupRequest.id == pickup_id).first().status == "approved"


def test_admin_filters_reject_guards_and_gemini_normalization(client, db, seeded_actors, monkeypatch):
    from app.core.config import settings
    from app.core.rate_limit import rate_limiter

    hdr_cust = seeded_actors["headers"]["customer"]
    hdr_admin = seeded_actors["headers"]["admin"]
    tomorrow = seeded_actors["tomorrow"]

    # Create pickup needing review so Admin must approve/reject manually
    p_rev = client.post(
        "/api/pickups",
        json=_sample_pickup(tomorrow, item_name="Smart TV OLED", category="Laptop"),
        headers=hdr_cust,
    ).json()
    p_rev_id = p_rev["id"]
    assert p_rev["status"] == "needs_review"

    # Admin filters by date + customer email search
    res_search = client.get(
        f"/api/admin/requests?paginated=true&search=cust1@test.dev&date_from={tomorrow}&date_to={tomorrow}",
        headers=hdr_admin,
    )
    assert res_search.status_code == 200
    assert res_search.json()["total_records"] >= 1

    # Blank reject reason rejected with 422
    assert (
        client.post(f"/api/admin/pickups/{p_rev_id}/reject", json={"reason": "   "}, headers=hdr_admin).status_code
        == 422
    )

    # Admin rejects request with valid reason -> persisted; duplicate reject returns 409
    rej_ok = client.post(
        f"/api/admin/pickups/{p_rev_id}/reject",
        json={"reason": "Duplicate or mismatched item image"},
        headers=hdr_admin,
    )
    assert rej_ok.status_code == 200
    assert rej_ok.json()["status"] == "rejected"
    assert (
        client.post(
            f"/api/admin/pickups/{p_rev_id}/reject",
            json={"reason": "Second reject attempt"},
            headers=hdr_admin,
        ).status_code
        == 409
    )

    # Gemini blanks/oversized rejected cleanly; dynamic ListModels fallback selects active model + normalizes history
    from app.services import gemini_service as gem_mod

    gem_mod._MODEL_CACHE.update({"model": None, "candidates": [], "expires_at": None})
    rate_limiter.reset()
    assert client.post("/api/ai/chat", json={"message": "   ", "language": "en"}).status_code == 422
    assert client.post("/api/ai/chat", json={"message": "x" * 1001, "language": "en"}).status_code == 422

    monkeypatch.setattr(settings, "gemini_api_key", "fake-gemini-key")
    monkeypatch.setattr(settings, "gemini_model", "gemini-2.0-flash")

    captured_calls = []

    class RespMock:
        def __init__(self, status_code, data=None):
            self.status_code = status_code
            self._data = data or {}

        def json(self):
            return self._data

    async def fake_get(self, url, headers=None, **kwargs):
        assert headers and headers.get("x-goog-api-key") == "fake-gemini-key"
        return RespMock(
            200,
            {
                "models": [
                    {"name": "models/gemini-embedding-001", "supportedGenerationMethods": ["embedContent"]},
                    {"name": "models/gemini-live-active-flash", "supportedGenerationMethods": ["generateContent"]},
                ]
            },
        )

    async def fake_post(self, url, headers=None, params=None, json=None, **kwargs):
        assert "key=" not in url
        assert headers and headers.get("x-goog-api-key") == "fake-gemini-key"
        captured_calls.append((url, json))
        if "gemini-live-active-flash" not in url:
            return RespMock(404, {"error": {"message": "Model not found"}})
        return RespMock(
            200,
            {"candidates": [{"content": {"parts": [{"text": "EcoTrace assigns approved collectors via Haversine distance."}]}}]},
        )

    with patch("app.services.gemini_service.httpx.AsyncClient.get", new=fake_get), patch(
        "app.services.gemini_service.httpx.AsyncClient.post", new=fake_post
    ):
        chat_res = client.post(
            "/api/ai/chat",
            json={
                "message": "How are collectors assigned?",
                "language": "en",
                "history": [
                    {"role": "assistant", "content": "Hello! I'm EcoTrace AI Assistant."},
                    {"role": "user", "content": "How are collectors assigned?"},
                ],
            },
            headers=hdr_cust,
        )
    assert chat_res.status_code == 200
    body = chat_res.json()
    assert body["provider"] == "gemini"
    assert body["model"] == "gemini-live-active-flash"
    assert len(captured_calls) >= 2
    sent_contents = captured_calls[-1][1]["contents"]
    assert len(sent_contents) == 1
    assert sent_contents[0]["role"] == "user"


def test_collection_proof_photo_and_auto_gps_geofence_workflow(client, db, seeded_actors):
    from app.models.entities import AuditLog, Handover, Notification, PickupRequest, TripLocation

    hdr_cust = seeded_actors["headers"]["customer"]
    hdr_col1 = seeded_actors["headers"]["collector1"]
    hdr_col2 = seeded_actors["headers"]["collector2"]
    hdr_admin = seeded_actors["headers"]["admin"]
    tomorrow = seeded_actors["tomorrow"]

    # Create valid in-memory PNG proof
    img = Image.new("RGB", (64, 64), color=(11, 46, 34))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    valid_png = buf.getvalue()

    # 1. Legacy OTP & arrival endpoints are completely removed (404)
    assert client.post("/api/handovers/demo/generate-otp", headers=hdr_cust).status_code == 404
    assert client.post("/api/handovers/demo/verify-otp", json={"otp": "123456"}, headers=hdr_col1).status_code == 404
    assert client.post("/api/assignments/demo/send-otp", headers=hdr_col1).status_code == 404
    assert client.post("/api/assignments/demo/arrived", json={"latitude": 13.0, "longitude": 80.2, "accuracy_meters": 10}, headers=hdr_col1).status_code == 404

    # 2. Customer creates pickup requiring manual admin approval ("needs_review"), Admin approves & auto-assigns collector1
    pk_res = client.post(
        "/api/pickups",
        json=_sample_pickup(tomorrow, item_name="Smart TV 4K", category="Laptop"),
        headers=hdr_cust,
    )
    assert pk_res.status_code == 201
    pickup_id = pk_res.json()["id"]
    assert pk_res.json()["status"] == "needs_review"

    adm_app = client.post(f"/api/admin/pickups/{pickup_id}/approve", headers=hdr_admin)
    assert adm_app.status_code == 200
    assert adm_app.json()["assigned"] is True
    asg_id = adm_app.json()["assignment_id"]

    # 3. Authorization: Customer and unassigned collector2 cannot submit collection proof (403)
    assert (
        client.post(
            f"/api/assignments/{asg_id}/collect-proof",
            data={"latitude": "13.0418", "longitude": "80.2518", "accuracy_meters": "12"},
            files={"file": ("proof.png", valid_png, "image/png")},
            headers=hdr_cust,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/assignments/{asg_id}/collect-proof",
            data={"latitude": "13.0418", "longitude": "80.2518", "accuracy_meters": "12"},
            files={"file": ("proof.png", valid_png, "image/png")},
            headers=hdr_col2,
        ).status_code
        == 403
    )

    # 4. Spoofed MIME file rejected cleanly (400) without completing collection
    spoof = client.post(
        f"/api/assignments/{asg_id}/collect-proof",
        data={"latitude": "13.0418", "longitude": "80.2518", "accuracy_meters": "12"},
        files={"file": ("evil.png", b"NOT_AN_IMAGE", "image/png")},
        headers=hdr_col1,
    )
    assert spoof.status_code == 400
    assert db.query(PickupRequest).filter(PickupRequest.id == pickup_id).first().status == "assigned"

    # 5. Valid in-app photo + automatic GPS within geofence with 323m accuracy -> succeeds & stores 323m as evidence
    ok = client.post(
        f"/api/assignments/{asg_id}/collect-proof",
        data={"latitude": "13.0420", "longitude": "80.2519", "accuracy_meters": "323", "actual_measured_weight_kg": "5.2"},
        files={"file": ("collection_proof.png", valid_png, "image/png")},
        headers=hdr_col1,
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["status"] == "collected"
    assert body["message"] == "E-waste collection completed successfully"
    assert body["gps_verified"] is True
    assert body["accuracy_meters"] == 323.0

    # 6. Evidence, GPS location, audit log, Customer & Admin views all updated cleanly
    handover = db.query(Handover).filter(Handover.pickup_request_id == pickup_id).first()
    assert handover is not None
    assert handover.gps_verified is True
    assert handover.verified_accuracy_meters == 323.0
    assert handover.evidence_photo_url.startswith("/uploads/evidence/")
    trip_loc = db.query(TripLocation).filter(TripLocation.assignment_id == asg_id, TripLocation.within_geofence.is_(True)).first()
    assert trip_loc is not None and trip_loc.accuracy_meters == 323.0
    assert db.query(AuditLog).filter(AuditLog.action == "collection_proof_completed", AuditLog.entity_id == pickup_id).count() == 1
    assert db.query(Notification).filter(Notification.user_id == seeded_actors["customer"].id, Notification.related_entity_id == pickup_id).count() >= 1

    cust_pickups = client.get("/api/pickups", headers=hdr_cust).json()
    collected_cust = next(p for p in cust_pickups if p["id"] == pickup_id)
    assert collected_cust["status"] == "collected"
    assert collected_cust["gps_verified"] is True
    assert collected_cust["evidence_photo_url"]

    adm_reqs = client.get(f"/api/admin/requests?search={collected_cust['request_code']}", headers=hdr_admin).json()
    assert adm_reqs[0]["status"] == "collected"
    assert adm_reqs[0]["evidence_photo_url"]

    # Signed URL access succeeds for customer, assigned collector, admin; rejected for unrelated customer2 (403)
    assert client.get(f"/api/files/signed-url?pickup_id={pickup_id}&kind=evidence", headers=hdr_cust).status_code == 200
    assert client.get(f"/api/files/signed-url?pickup_id={pickup_id}&kind=evidence", headers=hdr_col1).status_code == 200
    assert client.get(f"/api/files/signed-url?pickup_id={pickup_id}&kind=evidence", headers=hdr_admin).status_code == 200
    assert client.get(f"/api/files/signed-url?pickup_id={pickup_id}&kind=evidence", headers=seeded_actors["headers"]["customer2"]).status_code == 403

    # Replay attempt rejected (409)
    replay = client.post(
        f"/api/assignments/{asg_id}/collect-proof",
        data={"latitude": "13.0420", "longitude": "80.2519", "accuracy_meters": "14"},
        files={"file": ("collection_proof.png", valid_png, "image/png")},
        headers=hdr_col1,
    )
    assert replay.status_code == 409


def test_notifications_read_unread_persistence_and_four_role_isolation(client, db, seeded_actors):
    from app.models.entities import Notification
    from app.services.notification_service import create_notification

    hdrs = seeded_actors["headers"]
    roles_targets = [
        ("customer", "customer", seeded_actors["customer"].id, "status_update", "pickup_request", "p-1"),
        ("collector", "collector1", seeded_actors["collector1"].id, "assignment", "pickup_request", "p-2"),
        ("recycler", "recycler", seeded_actors["recycler_user"].id, "certificate", "certificate", "c-3"),
        ("admin", "admin", seeded_actors["admin"].id, "safety_sos", "alert", "a-4"),
    ]

    created_ids = {}
    for role, _hdr_key, uid, ntype, etype, eid in roles_targets:
        n1 = create_notification(
            db,
            user_id=uid,
            title=f"{role} alert 1",
            body=f"Actionable update for {role}",
            notification_type=ntype,
            related_entity_type=etype,
            related_entity_id=eid,
        )
        n2 = create_notification(
            db,
            user_id=uid,
            title=f"{role} alert 2",
            body=f"Second update for {role}",
            notification_type="account",
        )
        db.flush()
        created_ids[role] = (n1.id, n2.id)
    db.commit()

    # Cross-user isolation: customer cannot mark collector's notification as read
    col_n1, _ = created_ids["collector"]
    assert client.post(f"/api/notifications/{col_n1}/read", headers=hdrs["customer"]).status_code == 404
    assert client.post("/api/notifications/not-a-valid-id/read", headers=hdrs["customer"]).status_code == 404

    for role, hdr_key, _uid, _ntype, etype, eid in roles_targets:
        h = hdrs[hdr_key]
        n1_id, n2_id = created_ids[role]
        initial = client.get("/api/notifications", headers=h)
        assert initial.status_code == 200
        items = initial.json()
        mine_n1 = next(x for x in items if x["id"] == n1_id)
        assert mine_n1["is_read"] is False
        assert mine_n1["related_entity_type"] == etype
        assert mine_n1["related_entity_id"] == eid

        # Mark first notification read and confirm DB persistence across fresh GET
        marked = client.post(f"/api/notifications/{n1_id}/read", headers=h)
        assert marked.status_code == 200
        assert marked.json()["is_read"] is True
        assert marked.json()["delivery_status"] == "delivered"

        refreshed = client.get("/api/notifications", headers=h).json()
        assert next(x for x in refreshed if x["id"] == n1_id)["is_read"] is True
        assert next(x for x in refreshed if x["id"] == n2_id)["is_read"] is False

        # Mark all read clears remaining unread for that role only
        read_all = client.post("/api/notifications/read-all", headers=h)
        assert read_all.status_code == 200
        assert read_all.json()["unread_count"] == 0
        after_all = client.get("/api/notifications", headers=h).json()
        assert all(x["is_read"] is True for x in after_all if x["id"] in (n1_id, n2_id))





