"""Tests run against a real PostgreSQL database, migrated the same way as production."""
import os

os.environ.setdefault("MARKET_DATABASE_URL", "postgresql+psycopg://market:market@localhost:5432/market_test")
os.environ["MARKET_JWT_SECRET"] = "test-secret-test-secret-test-secret-1234"

import io

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import text

from app.config import get_settings
from app.db import engine
from app.main import create_app
from app.security import login_throttle


@pytest.fixture(scope="session", autouse=True)
def schema():
    if "test" not in engine().url.database:
        pytest.exit("refusing to wipe a database whose name does not contain 'test'")
    cfg = Config("alembic.ini")
    with engine().begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(cfg, "head")
    yield
    command.downgrade(cfg, "base")                 # proves the downgrade works too


@pytest.fixture(autouse=True)
def clean(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "media_dir", tmp_path / "media")
    login_throttle.clear()
    with engine().begin() as c:
        c.execute(text("TRUNCATE users, listings, images, offers RESTART IDENTITY CASCADE"))


@pytest.fixture
def api():
    with TestClient(create_app()) as client:
        yield client


class Student:
    """A signed-in user with shortcuts for the calls tests make most."""

    def __init__(self, api, name):
        self.api, self.email = api, f"{name}@example.edu"
        r = api.post("/api/auth/register", json={"email": self.email, "name": name.title(),
                                                 "password": "correct horse"})
        assert r.status_code == 201, r.text
        self.headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

    def get(self, url, **kw):
        return self.api.get("/api" + url, headers=self.headers, **kw)

    def post(self, url, **kw):
        return self.api.post("/api" + url, headers=self.headers, **kw)

    def sell(self, title="Casio fx-991 calculator", price=700, category="electronics", **kw):
        r = self.post("/listings", json={"title": title, "price": price, "category": category,
                                         "condition": "good", **kw})
        assert r.status_code == 201, r.text
        return r.json()["id"]

    def offer(self, listing, amount=600):
        r = self.post(f"/listings/{listing}/offers", json={"amount": amount})
        assert r.status_code == 201, r.text
        return r.json()["id"]


@pytest.fixture
def seller(api):
    return Student(api, "asha")


@pytest.fixture
def buyer(api):
    return Student(api, "bilal")


@pytest.fixture
def rival(api):
    return Student(api, "chitra")


@pytest.fixture
def photo():
    def make(size=(800, 600), fmt="JPEG", **save):
        buf = io.BytesIO()
        Image.new("RGB", size, "teal").save(buf, fmt, **save)
        return buf.getvalue()
    return make
