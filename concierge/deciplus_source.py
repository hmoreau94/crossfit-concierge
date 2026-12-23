"""Deciplus access for the app: login, read the schedule, book. Nothing here decides anything: the engine does."""
import time
from datetime import timedelta
from typing import Callable

from . import settings
from .deciplus import BookResult, DeciplusAuthError, DeciplusClient
from .secretbox import Box
from .services import local_now


class DeciplusSource:
    """One Deciplus login per member, kept in memory and shared by reads and bookings.

    The login token is reused (a login per call is the heaviest request and the one most likely to be rate
    limited). A refused token triggers one fresh login; changed credentials never reuse it.
    """

    def __init__(self, box: Box):
        self.box = box
        self.cache: dict[int, tuple[tuple, DeciplusClient, float]] = {}

    def _login(self, user) -> DeciplusClient:
        client = DeciplusClient.login(user["deciplus_email"], self.box.decrypt(user["deciplus_secret"]))
        self.cache[user["id"]] = ((user["deciplus_email"], user["deciplus_secret"]), client, time.monotonic() + settings.DECIPLUS_TOKEN_TTL_S)
        return client

    def _call(self, user, fn: Callable[[DeciplusClient], object]):
        if not user["deciplus_email"] or not user["deciplus_secret"]:
            raise DeciplusAuthError("no Deciplus credentials for this user")
        hit = self.cache.get(user["id"])
        reusable = hit is not None and hit[0] == (user["deciplus_email"], user["deciplus_secret"]) and hit[2] > time.monotonic()
        if not reusable:
            return fn(self._login(user))
        try:
            return fn(hit[1])
        except DeciplusAuthError:  # the token expired: one fresh login, then the real answer (a refused call did nothing)
            self.cache.pop(user["id"], None)
            return fn(self._login(user))

    def fetch(self, user) -> list[dict]:
        """One user's upcoming schedule, raw. Read-only."""
        today = local_now().date()
        end = today + timedelta(days=settings.HORIZON_DAYS)
        return self._call(user, lambda c: c.sessions_raw(today, end))  # type: ignore[return-value]

    def book(self, user, session_id: int, waitlist: bool) -> BookResult:
        """Take a place (or a waitlist spot) for this member. Only the engine calls this, and only when not in dry-run."""
        return self._call(user, lambda c: c.join_waitlist(session_id) if waitlist else c.book(session_id))  # type: ignore[return-value]


def make_source(box: Box) -> DeciplusSource:
    return DeciplusSource(box)


def make_fetcher(box: Box) -> Callable[[object], list[dict]]:
    """A function that reads one user's upcoming schedule."""
    return DeciplusSource(box).fetch


def verify_login(email: str, password: str) -> None:
    """Check a login without keeping anything. Raises DeciplusAuthError when refused."""
    DeciplusClient.login(email, password)
