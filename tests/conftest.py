"""Test setup. Everything here uses a separate local database."""
import os
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parent.parent

TEST_URL = (
    os.environ.get("TEST_DATABASE_URL")
    or dotenv_values(ROOT / ".env.test").get("TEST_DATABASE_URL")
)

if not TEST_URL:
    pytest.exit("Create .env.test with TEST_DATABASE_URL first.", returncode=2)

# Safety: the tests empty their tables, so they only accept a database
# on this computer whose name ends with _test. Supabase can never match.
_url = make_url(TEST_URL)

if _url.host not in ("localhost", "127.0.0.1") or not (
    _url.database or ""
).endswith("_test"):
    pytest.exit("STOP: tests need a local database ending in _test.", returncode=2)

# These values win over .env. They must be set before the app is imported.
os.environ.update({
    "APP_NAME": "Product Management API (tests)",
    "APP_VERSION": "test",
    "DATABASE_URL": TEST_URL,
    "SECRET_KEY": "only-for-tests-not-a-real-secret-0123456789",
    "ALGORITHM": "HS256",
    "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
    "REFRESH_TOKEN_EXPIRE_DAYS": "7",
    "RESET_TOKEN_EXPIRE_MINUTES": "15",
    "ENVIRONMENT": "development",
})

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.roles import Role  # noqa: E402
from app.database.database import SessionLocal, engine  # noqa: E402
from app.database.models import User  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "first-password-123"


@pytest.fixture(scope="session")
def alembic_config():
    return Config(str(ROOT / "alembic.ini"))


@pytest.fixture(scope="session", autouse=True)
def build_database(alembic_config):
    """Build the tables with the real migrations."""

    assert engine.url.database.endswith("_test")
    command.upgrade(alembic_config, "head")


@pytest.fixture(autouse=True)
def empty_tables(build_database):
    """Every test starts with empty tables."""

    with engine.begin() as connection:
        connection.execute(text(
            "TRUNCATE password_reset_tokens, refresh_tokens, "
            "products, users RESTART IDENTITY"
        ))


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def register(client):
    def _register(email, password=PASSWORD, **extra):
        return client.post("/api/auth/register", json={
            "name": "Test Person", "email": email, "password": password, **extra
        })

    return _register


@pytest.fixture
def login(client):
    def _login(email, password=PASSWORD):
        return client.post("/api/auth/login", data={
            "username": email, "password": password
        })

    return _login


@pytest.fixture
def make_user(register, login):
    """Register a user, give them a role, and log them in."""

    def _make_user(role=Role.VIEWER, email=None):
        email = email or f"{role.value}@example.com"
        created = register(email)
        assert created.status_code == 201, created.text

        with SessionLocal() as session:
            user = session.get(User, created.json()["id"])
            user.role = role
            session.commit()

        tokens = login(email)
        assert tokens.status_code == 200, tokens.text
        body = tokens.json()

        return {
            "id": created.json()["id"],
            "email": email,
            "headers": {"Authorization": f"Bearer {body['access_token']}"},
            "refresh_token": body["refresh_token"],
        }

    return _make_user
