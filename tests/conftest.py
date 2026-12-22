"""Shared test setup: fixtures only, a temporary SQLite file, a fixed clock. No network, no credentials."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from cryptography.fernet import Fernet

from concierge import auth, db as dbmod, store
from concierge.secretbox import Box
from concierge.main import create_app
from concierge.services import Services

FIX = Path(__file__).parent / "fixtures"
RAW_SESSIONS = json.loads((FIX / "sessions.json").read_text())
NOW = datetime(2026, 12, 22, 9, 0, tzinfo=ZoneInfo("Europe/Paris"))


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Tests use recorded fixtures only: any attempt to open a socket fails the test."""
    import socket

    def blocked(*a, **k):
        raise RuntimeError("network access is not allowed in tests")

    real = socket.socket.connect
    monkeypatch.setattr(socket.socket, "connect", lambda self, addr, *a, **k: real(self, addr, *a, **k)
                        if self.family == socket.AF_UNIX or (isinstance(addr, tuple) and addr[0] in ("127.0.0.1", "::1", "localhost"))
                        else blocked())
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: blocked())


@pytest.fixture(autouse=True)
def fresh_rate_limit():
    from concierge import auth

    auth._FAILS.clear()


class Clock:
    def __init__(self, now=NOW):
        self.value = now

    def __call__(self):
        return self.value


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def services(tmp_path, clock):
    db = dbmod.connect(tmp_path / "c.db")
    s = Services(db=db, fetch_sessions=lambda user: RAW_SESSIONS, now=clock, user_email="me@example.test", user_name="Me",
                 box=Box(Fernet.generate_key()), verify_login=lambda email, password: None)
    return s


def sign_in(services, email="me@example.test", name="Me", admin=True, password="correct horse battery") -> TestClient:
    """A test client already signed in as a user (created on the spot)."""
    user = store.user_by_email(services.db, email) or store.create_user(services.db, email, name, auth.hash_password(password), admin)
    c = TestClient(create_app(services))
    c.cookies.set(auth.COOKIE, auth.create_session(services.db, user["id"]))
    return c


@pytest.fixture
def client(services):
    """Signed in as the admin 'me@example.test'."""
    return sign_in(services)


@pytest.fixture
def anon(services):
    return TestClient(create_app(services))
