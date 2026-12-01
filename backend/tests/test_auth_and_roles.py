"""Tests for authentication, password hashing, JWT verification, and RBAC guards."""

import uuid
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.security import (
    create_access_token,
    decode_token_sub,
    hash_password,
    verify_password,
)
from app.database import SessionLocal
from app.deps.auth import normalize_role, require_admin, require_store_manager_or_admin
from app.main import app
from app.models.enums import UserRole
from app.models.user import User
from scripts.bootstrap_admin import bootstrap_admin


def test_password_hashing_and_verification():
    raw_pwd = "SecureTestPassword123!"
    hashed = hash_password(raw_pwd)
    assert hashed != raw_pwd
    assert not hashed.startswith(raw_pwd)
    # Ensure plaintext is not stored
    assert raw_pwd not in hashed
    assert verify_password(raw_pwd, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_jwt_token_generation_and_decoding():
    email = "manager@store.com"
    token = create_access_token(subject=email, extra_claims={"role": "store_manager"})
    assert isinstance(token, str)
    assert len(token) > 20

    sub = decode_token_sub(token)
    assert sub == email

    invalid_sub = decode_token_sub("invalid.jwt.token")
    assert invalid_sub is None


def test_role_normalization():
    assert normalize_role("admin") == UserRole.ADMIN
    assert normalize_role("store_manager") == UserRole.STORE_MANAGER
    assert normalize_role("analyst") == UserRole.STORE_MANAGER
    assert normalize_role("viewer") == UserRole.STORE_MANAGER

    with pytest.raises(HTTPException) as exc_info:
        normalize_role("unknown_role")
    assert exc_info.value.status_code == 403


def test_rbac_guard_functions():
    admin_user = User(
        email="admin@test.com",
        hashed_password="pw",
        role="admin",
        is_active=True,
    )
    manager_user = User(
        email="mgr@test.com",
        hashed_password="pw",
        role="store_manager",
        is_active=True,
    )

    # require_admin
    assert require_admin(admin_user) == admin_user
    with pytest.raises(HTTPException) as exc_info:
        require_admin(manager_user)
    assert exc_info.value.status_code == 403
    assert "Administrator access required" in exc_info.value.detail

    # require_store_manager_or_admin
    assert require_store_manager_or_admin(admin_user) == admin_user
    assert require_store_manager_or_admin(manager_user) == manager_user


def test_bootstrap_admin_mechanism():
    """Verify administrator bootstrap via scripts.bootstrap_admin."""
    unique_email = f"bootstrap_test_{uuid.uuid4().hex[:8]}@test.local"
    test_pwd = f"BootstrapPw_{uuid.uuid4().hex[:10]}!"

    db = SessionLocal()
    try:
        user = bootstrap_admin(
            email=unique_email,
            password=test_pwd,
            full_name="Bootstrap Admin Tester",
            db=db,
        )
        assert user.email == unique_email
        assert user.role == UserRole.ADMIN.value
        assert user.is_active is True
        # Plaintext password is never saved in the database
        assert user.hashed_password != test_pwd
        assert verify_password(test_pwd, user.hashed_password) is True
    finally:
        db.close()


def test_public_registration_cannot_self_assign_admin():
    """Verify public registration cannot self-assign the admin role."""
    client = TestClient(app)
    unique_email = f"attacker_{uuid.uuid4().hex[:8]}@test.local"

    resp = client.post(
        "/auth/register",
        json={
            "email": unique_email,
            "password": "Password123!",
            "full_name": "Privilege Escalation Attempt",
            "role": "admin",
        },
    )
    assert resp.status_code == 403
    assert "cannot assign administrator privileges" in resp.json()["detail"].lower()


def test_public_registration_creates_store_manager():
    """Verify public registration successfully creates store_manager accounts."""
    client = TestClient(app)
    unique_email = f"user_{uuid.uuid4().hex[:8]}@test.local"
    test_pwd = "UserValidPassword123!"

    resp = client.post(
        "/auth/register",
        json={
            "email": unique_email,
            "password": test_pwd,
            "full_name": "Normal Store Manager",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == unique_email
    assert data["role"] == "store_manager"

    # Verify database state
    db = SessionLocal()
    try:
        user = db.execute(select(User).where(User.email == unique_email)).scalar_one()
        assert user.role == "store_manager"
        assert user.hashed_password != test_pwd
        assert verify_password(test_pwd, user.hashed_password) is True
    finally:
        db.close()


def test_duplicate_email_registration_rejected():
    """Verify registering an already existing email returns 400 Bad Request."""
    client = TestClient(app)
    unique_email = f"dup_{uuid.uuid4().hex[:8]}@test.local"

    resp1 = client.post(
        "/auth/register",
        json={"email": unique_email, "password": "Password123!"},
    )
    assert resp1.status_code == 201

    resp2 = client.post(
        "/auth/register",
        json={"email": unique_email, "password": "DifferentPassword123!"},
    )
    assert resp2.status_code == 400
    assert "already registered" in resp2.json()["detail"].lower()


def test_admin_can_register_new_admin_and_manager():
    """Verify an authenticated administrator can invite/register admins and store managers."""
    client = TestClient(app)
    admin_email = f"admin_{uuid.uuid4().hex[:8]}@test.local"
    admin_pwd = "AdminAuthPassword123!"

    # Bootstrap admin
    db = SessionLocal()
    try:
        bootstrap_admin(email=admin_email, password=admin_pwd, db=db)
    finally:
        db.close()

    # Login to get admin token
    login_resp = client.post("/auth/login", json={"email": admin_email, "password": admin_pwd})
    assert login_resp.status_code == 200
    admin_token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    # Admin registers another admin
    new_admin_email = f"new_admin_{uuid.uuid4().hex[:8]}@test.local"
    resp_admin = client.post(
        "/auth/register",
        headers=headers,
        json={"email": new_admin_email, "password": "NewAdminPassword123!", "role": "admin"},
    )
    assert resp_admin.status_code == 201
    assert resp_admin.json()["role"] == "admin"

    # Admin registers a store manager
    new_mgr_email = f"new_mgr_{uuid.uuid4().hex[:8]}@test.local"
    resp_mgr = client.post(
        "/auth/register",
        headers=headers,
        json={"email": new_mgr_email, "password": "NewMgrPassword123!", "role": "store_manager"},
    )
    assert resp_mgr.status_code == 201
    assert resp_mgr.json()["role"] == "store_manager"


def test_store_manager_cannot_access_admin_endpoint():
    """Verify store_manager cannot access admin-only /users endpoint."""
    client = TestClient(app)
    mgr_email = f"mgr_{uuid.uuid4().hex[:8]}@test.local"
    mgr_pwd = "ManagerPassword123!"

    # Register store manager publicly
    reg_resp = client.post("/auth/register", json={"email": mgr_email, "password": mgr_pwd})
    assert reg_resp.status_code == 201

    # Login
    login_resp = client.post("/auth/login", json={"email": mgr_email, "password": mgr_pwd})
    assert login_resp.status_code == 200
    mgr_token = login_resp.json()["access_token"]

    # Attempt to access /users (admin only)
    users_resp = client.get("/users", headers={"Authorization": f"Bearer {mgr_token}"})
    assert users_resp.status_code == 403
    assert "Administrator access required" in users_resp.json()["detail"]


def test_admin_can_access_admin_endpoint():
    """Verify admin can access admin-only /users endpoint."""
    client = TestClient(app)
    admin_email = f"admin_{uuid.uuid4().hex[:8]}@test.local"
    admin_pwd = "AdminAccessPassword123!"

    db = SessionLocal()
    try:
        bootstrap_admin(email=admin_email, password=admin_pwd, db=db)
    finally:
        db.close()

    login_resp = client.post("/auth/login", json={"email": admin_email, "password": admin_pwd})
    assert login_resp.status_code == 200
    admin_token = login_resp.json()["access_token"]

    users_resp = client.get("/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert users_resp.status_code == 200
    users_list = users_resp.json()
    assert isinstance(users_list, list)
    assert any(u["email"] == admin_email for u in users_list)


def test_login_and_protected_me_endpoint():
    client = TestClient(app)

    # Missing credentials / invalid login
    resp = client.post("/auth/login", json={"email": "nonexistent@user.com", "password": "wrong"})
    assert resp.status_code in [400, 401]

    # Valid user created dynamically for test
    test_email = f"dynamic_user_{uuid.uuid4().hex[:8]}@test.local"
    test_pwd = "DynamicUserPassword123!"

    reg_resp = client.post("/auth/register", json={"email": test_email, "password": test_pwd})
    assert reg_resp.status_code == 201

    resp = client.post("/auth/login", json={"email": test_email, "password": test_pwd})
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    token = data["access_token"]

    # Access protected /auth/me
    me_resp = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == test_email
    assert me_resp.json()["role"] == "store_manager"

    # Access /auth/me without token -> 401
    unauth_resp = client.get("/auth/me")
    assert unauth_resp.status_code == 401

    # Access /auth/me with invalid token -> 401
    bad_token_resp = client.get("/auth/me", headers={"Authorization": "Bearer badtoken123"})
    assert bad_token_resp.status_code == 401
