"""Read-only Deciplus access for the app: login + get sessions. Nothing here ever books or cancels."""
import time
from datetime import timedelta
from typing import Callable

from . import settings
from .deciplus import DeciplusAuthError, DeciplusClient
from .secretbox import Box
from .services import local_now


def make_fetcher(box: Box) -> Callable[[object], list[dict]]:
    """Return a function that reads one user's upcoming schedule.

    The Deciplus login token is kept in memory and reused (a login per read is the heaviest call and the one most
    likely to be rate limited). A refused token triggers one fresh login; changed credentials never reuse it.
    """
    cache: dict[int, tuple[tuple, DeciplusClient, float]] = {}

    def login(user) -> DeciplusClient:
        client = DeciplusClient.login(user["deciplus_email"], box.decrypt(user["deciplus_secret"]))
        cache[user["id"]] = ((user["deciplus_email"], user["deciplus_secret"]), client, time.monotonic() + settings.DECIPLUS_TOKEN_TTL_S)
        return client

    def fetch(user) -> list[dict]:
        if not user["deciplus_email"] or not user["deciplus_secret"]:
            raise DeciplusAuthError("no Deciplus credentials for this user")
        today = local_now().date()
        end = today + timedelta(days=settings.HORIZON_DAYS)
        hit = cache.get(user["id"])
        reusable = hit is not None and hit[0] == (user["deciplus_email"], user["deciplus_secret"]) and hit[2] > time.monotonic()
        if not reusable:
            return login(user).sessions_raw(today, end)
        try:
            return hit[1].sessions_raw(today, end)
        except DeciplusAuthError:  # the token expired: one fresh login, then the real answer
            cache.pop(user["id"], None)
            return login(user).sessions_raw(today, end)

    return fetch


def verify_login(email: str, password: str) -> None:
    """Check a login without keeping anything. Raises DeciplusAuthError when refused."""
    DeciplusClient.login(email, password)
