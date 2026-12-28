"""Pytest fixtures creating an isolated SQLite database for every test run."""
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend root is importable
BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

os.environ["DATABASE_URL"] = "sqlite:///./test_ecotrace.db"
os.environ["GEMINI_API_KEY"] = ""
os.environ["JWT_SECRET_KEY"] = "test-secret-key-only"
os.environ["SUPABASE_URL"] = ""
os.environ["SUPABASE_ANON_KEY"] = ""
os.environ["SUPABASE_SERVICE_ROLE_KEY"] = ""
os.environ["SUPABASE_JWT_SECRET"] = ""

from app.core.database import Base, get_db  # noqa: E402
from app.core.rate_limit import rate_limiter  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.entities import CollectorProfile, RecyclerProfile, User  # noqa: E402

TEST_DB_URL = "sqlite:///./test_ecotrace.db"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(autouse=True)
def reset_db():
    rate_limiter.reset()
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture()
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db):
    app = create_app()

    def _override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc


@pytest.fixture()
def seeded_actors(db):
    """Creates customer, customer2, collector1, collector2, recycler, and admin users."""
    pw = hash_password("StrongPass123!")
    customer = User(email="cust1@test.dev", password_hash=pw, full_name="Cust One", role="customer", is_approved=True)
    customer2 = User(email="cust2@test.dev", password_hash=pw, full_name="Cust Two", role="customer", is_approved=True)
    collector1 = User(email="col1@test.dev", password_hash=pw, full_name="Collector One", role="collector", is_approved=True)
    collector2 = User(email="col2@test.dev", password_hash=pw, full_name="Collector Two", role="collector", is_approved=True)
    recycler_user = User(email="rec1@test.dev", password_hash=pw, full_name="Recycler Ops", role="recycler", is_approved=True)
    admin = User(email="admin@test.dev", password_hash=pw, full_name="Admin User", role="admin", is_approved=True)

    db.add_all([customer, customer2, collector1, collector2, recycler_user, admin])
    db.flush()

    db.add(CollectorProfile(
        user_id=collector1.id, service_city="Chennai", is_available=True,
        active_workload=0, max_capacity=5, current_latitude=13.0604, current_longitude=80.2496,
    ))
    db.add(CollectorProfile(
        user_id=collector2.id, service_city="Chennai", is_available=True,
        active_workload=0, max_capacity=5, current_latitude=13.0827, current_longitude=80.2707,
    ))
    rec_profile = RecyclerProfile(
        user_id=recycler_user.id, facility_name="Test GreenLoop", authorization_license_no="LIC-001",
        service_city="Chennai", address="Ambattur, Chennai", is_authorized=True,
        accepted_categories=["Laptop", "Smartphone", "Television"],
    )
    db.add(rec_profile)
    db.commit()

    def hdr(u):
        return {"Authorization": f"Bearer {create_access_token(u.id, u.role, u.email)}"}

    return {
        "customer": customer,
        "customer2": customer2,
        "collector1": collector1,
        "collector2": collector2,
        "recycler_user": recycler_user,
        "recycler_profile": rec_profile,
        "admin": admin,
        "headers": {
            "customer": hdr(customer),
            "customer2": hdr(customer2),
            "collector1": hdr(collector1),
            "collector2": hdr(collector2),
            "recycler": hdr(recycler_user),
            "admin": hdr(admin),
        },
        "tomorrow": str(date.today() + timedelta(days=1)),
    }
