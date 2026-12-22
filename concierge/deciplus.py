"""Deciplus HTTP client. Undocumented API: keep every call here, raise instead of exiting."""
from datetime import date

import requests

from . import settings
from .models import Session

BASE = "https://api.deciplus.pro"
HEADERS = {
    "Deciplus-Client-Type": "web_app",
    "Origin": "https://member-app.deciplus.pro",
    "Referer": f"https://member-app.deciplus.pro/{settings.DECIPLUS_DOMAIN}/signIn",
    "User-Agent": "Mozilla/5.0",
    "Content-Type": "application/json",
}


class DeciplusAuthError(Exception):
    """Login refused: wrong or changed password."""


class DeciplusError(Exception):
    """Any other failure talking to Deciplus (down, slow, unexpected answer)."""


class DeciplusRateLimited(DeciplusError):
    """Deciplus answered 429: back off before trying again."""


class DeciplusClient:
    def __init__(self, token: str, http: requests.Session | None = None):
        self.http = http or requests.Session()
        self.http.headers.update({**HEADERS, "x-access-token": token})

    @staticmethod
    def login(email: str, password: str) -> "DeciplusClient":
        """Try the current auth endpoint, then the legacy one."""
        http = requests.Session()
        attempts = [
            (f"{BASE}/deciplus-members/v1/authenticate",
             {"email": email, "password": password, "domain": settings.DECIPLUS_DOMAIN, "limitToDomain": True},
             lambda j: j["tokens"]["clubs"][settings.DECIPLUS_DOMAIN][0]["token"]),
            (f"{BASE}/members/v1/authenticate",
             {"login": email, "password": password, "domain": settings.DECIPLUS_DOMAIN},
             lambda j: j["token"]),
        ]
        refused = False
        for url, payload, pick in attempts:
            try:
                r = http.post(url, json=payload, headers=HEADERS, timeout=30)
            except requests.RequestException as e:
                raise DeciplusError(f"unreachable: {e}") from e
            if r.status_code == 429:
                raise DeciplusRateLimited("rate limited")
            if r.status_code in (400, 401, 403):
                refused = True
                continue
            if r.ok:
                try:
                    return DeciplusClient(pick(r.json()), http)
                except (KeyError, IndexError, ValueError):
                    continue
        if refused:
            raise DeciplusAuthError("login refused")
        raise DeciplusError("no auth endpoint worked")

    def sessions_raw(self, start: date, end: date) -> list[dict]:
        """Upcoming schedule as Deciplus sends it (nothing for past dates, ~6 weeks ahead at most). Read-only."""
        url = f"{BASE}/members/v1/sessions?zoneId={settings.DECIPLUS_ZONE_ID}&from={start}&to={end}"
        try:
            r = self.http.get(url, timeout=30)
        except requests.RequestException as e:
            raise DeciplusError(f"unreachable: {e}") from e
        if r.status_code == 429:
            raise DeciplusRateLimited("rate limited")
        if r.status_code in (401, 403):
            raise DeciplusAuthError("token refused")
        try:
            r.raise_for_status()
            data = r.json()
            [Session.from_json(x) for x in data]  # validate the shape before anyone stores it
            return data
        except (requests.RequestException, KeyError, ValueError, TypeError) as e:
            raise DeciplusError(f"unexpected answer: {e}") from e

    def sessions(self, start: date, end: date) -> list[Session]:
        return [Session.from_json(x) for x in self.sessions_raw(start, end)]
