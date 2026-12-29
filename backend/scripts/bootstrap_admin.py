"""Controlled CLI script to provision the first EcoTrace Admin account once.

Usage (interactive password prompt — never pass secrets in shell history):
  cd backend
  .\\.venv\\Scripts\\python.exe scripts\\bootstrap_admin.py --email admin@example.com --full-name "EcoTrace Admin" --city "Chennai"
"""
import argparse
import getpass
import os
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))
os.chdir(BACKEND_ROOT)

from fastapi import HTTPException  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.services.admin_bootstrap import bootstrap_first_admin  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="One-time EcoTrace initial Admin provisioning")
    parser.add_argument("--email", required=True, help="Email for the new Admin account")
    parser.add_argument("--full-name", required=True, help="Full name of the initial Admin")
    parser.add_argument("--phone", default=None, help="Optional contact phone number")
    parser.add_argument("--city", default=None, help="Optional city name")
    args = parser.parse_args()

    password = os.environ.get("ECOTRACE_INITIAL_ADMIN_PASSWORD") or getpass.getpass(
        "Enter initial Admin password (min 10 characters): "
    )
    if len(password) < 10:
        print("Error: Admin password must be at least 10 characters.", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        admin = bootstrap_first_admin(
            db,
            email=args.email,
            password=password,
            full_name=args.full_name,
            phone=args.phone,
            city=args.city,
            source="cli_script",
        )
        print(f"Initial Admin created successfully: id={admin.id}, email={admin.email}, role={admin.role}")
        return 0
    except HTTPException as exc:
        print(f"Refused ({exc.status_code}): {exc.detail}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
