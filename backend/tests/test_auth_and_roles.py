"""Tests for authentication, password hashing, JWT verification, and RBAC guards."""

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.security import (
    create_access_token,
    decode_token_sub,
    hash_password,
    verify_password,
)
from app.deps.auth import normalize_role, require_admin, require_store_manager_or_admin
from app.main import app
from app.models.enums import UserRole
from app.models.user import User


def test_password_hashing_and_verification():
    raw_pwd = "SecurePassword123!"
    hashed = hash_password(raw_pwd)
    assert hashed != raw_pwd
    assert verify_password(raw_pwd, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_jwt_token_generation_and_decoding():
    email = "manager@store.com"
    token = create_access_token(subject=email)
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


def test_login_and_protected_me_endpoint():
    client = TestClient(app)

    # Missing credentials / invalid login
    resp = client.post("/auth/login", json={"email": "nonexistent@user.com", "password": "wrong"})
    assert resp.status_code in [400, 401]

    # Valid admin login using standard dev credentials
    resp = client.post("/auth/login", json={"email": "admin@gmail.com", "password": "Admin123!"})
    if resp.status_code == 200:
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        token = data["access_token"]

        # Access protected /auth/me
        me_resp = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me_resp.status_code == 200
        assert me_resp.json()["email"] == "admin@gmail.com"
        assert me_resp.json()["role"] == "admin"

    # Access /auth/me without token -> 401
    unauth_resp = client.get("/auth/me")
    assert unauth_resp.status_code == 401

    # Access /auth/me with invalid token -> 401
    bad_token_resp = client.get("/auth/me", headers={"Authorization": "Bearer badtoken123"})
    assert bad_token_resp.status_code == 401
