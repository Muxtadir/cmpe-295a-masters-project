"""
Bootstrap script to create or update an initial administrator user.

Security:
- Does NOT contain hardcoded credentials.
- Credentials must be passed via CLI arguments, environment variables, or interactive prompt.
- Passwords are encrypted with bcrypt via `app.core.security.hash_password`.

Usage:
    PYTHONPATH=. python scripts/bootstrap_admin.py --email admin@local.test --password <secret> [--full-name "Admin User"]

Environment Variables:
    INITIAL_ADMIN_EMAIL
    INITIAL_ADMIN_PASSWORD
    INITIAL_ADMIN_FULL_NAME
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

# Ensure backend root is in Python path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database import SessionLocal, engine, Base
from app.models.enums import UserRole
from app.models.user import User
from app.schema_ensure import ensure_auth_schema


def validate_email(email: str) -> str:
    s = str(email).strip().lower()
    if len(s) < 3 or len(s) > 255 or s.count("@") != 1:
        raise ValueError(f"Invalid email address: '{email}'")
    local, domain = s.split("@", 1)
    if not local or not domain:
        raise ValueError(f"Invalid email address: '{email}'")
    return s


def validate_password(password: str) -> str:
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if len(password) > 128:
        raise ValueError("Password cannot exceed 128 characters")
    return password


def bootstrap_admin(
    email: str,
    password: str,
    full_name: str | None = None,
    db: Session | None = None,
) -> User:
    """
    Programmatic helper to create or update an administrator user with hashed password.
    Safe to call in setup scripts and test suites.
    """
    clean_email = validate_email(email)
    clean_pw = validate_password(password)

    close_db_on_exit = False
    if db is None:
        db = SessionLocal()
        close_db_on_exit = True

    try:
        user = db.execute(
            select(User).where(func.lower(User.email) == clean_email)
        ).scalar_one_or_none()

        pw_hash = hash_password(clean_pw)

        if user is not None:
            user.hashed_password = pw_hash
            user.role = UserRole.ADMIN.value
            user.is_active = True
            if full_name:
                user.full_name = full_name
            db.commit()
            db.refresh(user)
            print(f"[BOOTSTRAP] Updated existing user '{user.email}' to role=admin (password updated).")
            return user

        new_user = User(
            email=clean_email,
            full_name=full_name or "System Administrator",
            hashed_password=pw_hash,
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        print(f"[BOOTSTRAP] Successfully created initial administrator '{new_user.email}' (role=admin).")
        return new_user
    finally:
        if close_db_on_exit:
            db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap the initial administrator user.")
    parser.add_argument(
        "--email",
        "-e",
        default=os.getenv("INITIAL_ADMIN_EMAIL"),
        help="Administrator email (defaults to INITIAL_ADMIN_EMAIL env var)",
    )
    parser.add_argument(
        "--password",
        "-p",
        default=os.getenv("INITIAL_ADMIN_PASSWORD"),
        help="Administrator password (defaults to INITIAL_ADMIN_PASSWORD env var)",
    )
    parser.add_argument(
        "--full-name",
        "-n",
        default=os.getenv("INITIAL_ADMIN_FULL_NAME", "System Administrator"),
        help="Full name for the administrator",
    )

    args = parser.parse_args()

    # Ensure tables exist
    Base.metadata.create_all(bind=engine)
    ensure_auth_schema(engine)

    email = args.email
    if not email:
        if sys.stdin.isatty():
            email = input("Enter admin email: ").strip()
        else:
            print("[ERROR] Email is required via --email, INITIAL_ADMIN_EMAIL, or interactive stdin.", file=sys.stderr)
            return 1

    password = args.password
    if not password:
        if sys.stdin.isatty():
            password = getpass.getpass("Enter admin password (min 8 chars): ")
        else:
            print("[ERROR] Password is required via --password, INITIAL_ADMIN_PASSWORD, or interactive stdin.", file=sys.stderr)
            return 1

    try:
        bootstrap_admin(email=email, password=password, full_name=args.full_name)
        return 0
    except ValueError as e:
        print(f"[ERROR] Validation error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"[ERROR] Failed to bootstrap administrator: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
