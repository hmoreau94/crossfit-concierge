"""Wiring shared by the routes and the scheduler: database, Deciplus access, clock.

Tests build Services with a fake `fetch_sessions` and a fixed clock, so nothing touches the network.
"""
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable
from zoneinfo import ZoneInfo

from . import settings
from .models import Session


def local_now() -> datetime:
    return datetime.now(ZoneInfo(settings.TIMEZONE))


@dataclass
class Services:
    db: sqlite3.Connection
    # (user row) -> list of raw Deciplus session dicts for the booking horizon; raises Deciplus* errors.
    fetch_sessions: Callable[[sqlite3.Row], list[dict]]
    now: Callable[[], datetime] = local_now
    user_email: str = "owner@local"  # only used by tests to seed a user
    user_name: str = "Owner"
    scheduler: object | None = None
    fetch_wod: Callable[[str], list[dict]] | None = None
    box: object | None = None  # secretbox.Box: encrypts the stored Deciplus passwords
    verify_login: Callable[[str, str], None] | None = None  # read-only Deciplus login check; raises Deciplus* errors
    has_credentials: Callable[[sqlite3.Row], bool] = lambda user: True  # users without Deciplus credentials are not synced
    # (user row, session id, waitlist) -> BookResult; raises Deciplus* errors. None means this build cannot book (tests, QA).
    book_session: Callable[[sqlite3.Row, int, bool], object] | None = None
    sleep: Callable[[float], None] = time.sleep  # tests replace it so a retry does not wait
    # (user row, session id) -> None; cancels one booking. None means this build cannot cancel (dry-run, tests, QA).
    cancel_session: Callable[[sqlite3.Row, int], None] | None = None
    extras: dict = field(default_factory=dict)

    def sessions_from(self, raw: list[dict]) -> list[Session]:
        return [Session.from_json(x) for x in raw]
