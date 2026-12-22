"""Read-only Deciplus access for the app: login + get sessions. Nothing here ever books or cancels."""
from datetime import timedelta
from typing import Callable

from . import settings
from .deciplus import DeciplusAuthError, DeciplusClient
from .services import local_now


def make_fetcher(email: str | None = None, password: str | None = None) -> Callable[[], list[dict]]:
    """Return a function that logs in (credentials from the local .env) and reads the upcoming schedule."""
    email, password = email or settings.OWNER_EMAIL, password or settings.OWNER_PASSWORD

    def fetch() -> list[dict]:
        if not email or not password:
            raise DeciplusAuthError("no Deciplus credentials configured")
        client = DeciplusClient.login(email, password)
        today = local_now().date()
        return client.sessions_raw(today, today + timedelta(days=settings.HORIZON_DAYS))

    return fetch
