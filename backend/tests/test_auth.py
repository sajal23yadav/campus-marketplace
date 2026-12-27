from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.config import get_settings

ACCOUNT = {"email": "Dev@Example.edu", "name": "Dev", "password": "correct horse"}


def test_register_then_login_ignores_email_case(api):
    assert api.post("/api/auth/register", json=ACCOUNT).status_code == 201
    r = api.post("/api/auth/login", json={"email": "dev@example.edu", "password": "correct horse"})
    assert r.status_code == 200
    me = api.get("/api/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.json()["email"] == "dev@example.edu"
    assert "password" not in me.text


def test_same_email_twice(api):
    api.post("/api/auth/register", json=ACCOUNT)
    assert api.post("/api/auth/register", json=ACCOUNT | {"email": "dev@example.edu"}).status_code == 409


def test_unknown_email_and_wrong_password_look_the_same(api):
    api.post("/api/auth/register", json=ACCOUNT)
    a = api.post("/api/auth/login", json={"email": "dev@example.edu", "password": "nope"})
    b = api.post("/api/auth/login", json={"email": "ghost@example.edu", "password": "nope"})
    assert (a.status_code, a.json()) == (b.status_code, b.json()) == (401, {"detail": "Wrong e-mail or password"})


def test_campus_only_signup(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "email_domains", ["example.edu"])
    assert api.post("/api/auth/register", json=ACCOUNT).status_code == 201
    for sneaky in ("x@gmail.com", "x@example.edu.evil.com", "x@notexample.edu"):
        assert api.post("/api/auth/register", json=ACCOUNT | {"email": sneaky}).status_code == 403


def test_login_is_throttled(api):
    bad = {"email": "dev@example.edu", "password": "guess"}
    codes = [api.post("/api/auth/login", json=bad).status_code for _ in range(9)]
    assert codes == [401] * 8 + [429]


def forged(secret=None, alg="HS256", **claims):
    base = {"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1)} | claims
    key = None if alg == "none" else secret or get_settings().jwt_secret
    return jwt.encode(base, key, algorithm=alg)


@pytest.mark.parametrize("token", [
    lambda: forged(secret="another-secret-another-secret-another"),
    lambda: forged(exp=datetime.now(UTC) - timedelta(seconds=1)),
    lambda: forged(alg="none"),
    lambda: "garbage",
])
def test_bad_tokens_are_rejected(api, seller, token):
    assert api.get("/api/auth/me", headers={"Authorization": f"Bearer {token()}"}).status_code == 401
