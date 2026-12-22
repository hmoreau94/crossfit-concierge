"""Read-only Deciplus access for the app: login + get sessions. Nothing here ever books or cancels."""
from datetime import timedelta
from typing import Callable

from . import settings
from .deciplus import DeciplusAuthError, DeciplusClient
from .secretbox import Box
from .services import local_now


def make_fetcher(box: Box) -> Callable[[object], list[dict]]:
    """Return a function that logs in as one user (password decrypted just now) and reads the upcoming schedule."""

    def fetch(user) -> list[dict]:
        if not user["deciplus_email"] or not user["deciplus_secret"]:
            raise DeciplusAuthError("no Deciplus credentials for this user")
        client = DeciplusClient.login(user["deciplus_email"], box.decrypt(user["deciplus_secret"]))
        today = local_now().date()
        return client.sessions_raw(today, today + timedelta(days=settings.HORIZON_DAYS))

    return fetch


def verify_login(email: str, password: str) -> None:
    """Check a login without keeping anything. Raises DeciplusAuthError when refused."""
    DeciplusClient.login(email, password)
