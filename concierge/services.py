"""Wiring shared by the routes and the scheduler: database, Deciplus access, clock.

Tests build Services with a fake `fetch_sessions` and a fixed clock, so nothing touches the network.
"""
import sqlite3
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
    # () -> list of raw Deciplus session dicts for the booking horizon; raises Deciplus* errors.
    fetch_sessions: Callable[[], list[dict]]
    now: Callable[[], datetime] = local_now
    user_email: str = "owner@local"
    user_name: str = "Owner"
    scheduler: object | None = None
    fetch_wod: Callable[[str], list[dict]] | None = None
    extras: dict = field(default_factory=dict)

    def sessions_from(self, raw: list[dict]) -> list[Session]:
        return [Session.from_json(x) for x in raw]
