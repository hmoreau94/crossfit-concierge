"""Shared test setup: fixtures only, a temporary SQLite file, a fixed clock. No network, no credentials."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from concierge import db as dbmod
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
def no_credentials(monkeypatch):
    from concierge import settings

    monkeypatch.setattr(settings, "OWNER_EMAIL", "")
    monkeypatch.setattr(settings, "OWNER_PASSWORD", "")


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
    s = Services(db=db, fetch_sessions=lambda: RAW_SESSIONS, now=clock, user_email="me@example.test", user_name="Me")
    return s


@pytest.fixture
def client(services):
    return TestClient(create_app(services))
