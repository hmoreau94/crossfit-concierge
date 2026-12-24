"""Deciplus HTTP client. Undocumented API: keep every call here, raise instead of exiting."""
import logging
import re
from dataclasses import dataclass
from datetime import date

import requests

from . import settings
from .models import Session

log = logging.getLogger("concierge.deciplus")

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


class DeciplusBookingRefused(DeciplusError):
    """Deciplus understood the booking and said no (no valid pass, quota reached, class closed...).

    Asking again will not help, unlike a timeout or a 5xx, so the caller does not retry it straight away.
    `code` is Deciplus's rule code (empty when it gave none).
    """

    def __init__(self, code: str, message: str):
        super().__init__(f"{code or 'refused'}: {message}" if message else (code or "refused"))
        self.code, self.message = code, message


class DeciplusSessionFull(DeciplusBookingRefused):
    """The last place went while we were booking (BOOKING_COMPLETE): the waitlist is the next step."""


def _reason(r: requests.Response, email: str) -> str:
    """Deciplus's own words for a failed login, for the log: only its message, never the email or the rest of the answer."""
    try:
        message = str(r.json()["message"])
    except (ValueError, KeyError, TypeError):
        return "no message"
    return repr(re.sub(re.escape(email), "<email>", message, flags=re.IGNORECASE)[:200])


@dataclass(frozen=True)
class BookResult:
    status: str  # "booked" | "waitlist"
    wait_index: int | None = None  # position on the waitlist, when Deciplus says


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
            path = url.removeprefix(BASE)
            if not r.ok:
                log.warning("login: %s answered HTTP %s: %s", path, r.status_code, _reason(r, email))
            if r.status_code == 429:
                raise DeciplusRateLimited("rate limited")
            if r.status_code in (400, 401, 403):
                refused = True
                continue
            if r.ok:
                try:
                    return DeciplusClient(pick(r.json()), http)
                except (KeyError, IndexError, ValueError, TypeError):
                    log.warning("login: %s accepted the password but gave no access to %s (account not linked to the gym?)",
                                path, settings.DECIPLUS_DOMAIN)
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

    def book(self, session_id: int) -> BookResult:
        """Take a place in a class (POST .../booking/<id>/addMember). Raises DeciplusSessionFull when it just filled up."""
        self._post_booking(session_id, "addMember")
        return BookResult("booked")

    def join_waitlist(self, session_id: int) -> BookResult:
        """Join the waitlist of a full class (POST .../booking/<id>/addMemberInQueue)."""
        data = self._post_booking(session_id, "addMemberInQueue")
        waiting = ((data.get("booking") or {}).get("awaitingMembers") if isinstance(data, dict) else None) or []
        return BookResult("waitlist", len(waiting) or None)

    def _post_booking(self, session_id: int, action: str) -> dict:
        """One booking POST, never repeated here: after a timeout we cannot know whether it went through, so the
        caller re-reads the schedule instead of guessing."""
        url = f"{BASE}/members/v1/booking/{int(session_id)}/{action}"
        try:
            r = self.http.post(url, timeout=(5, 20))
        except requests.RequestException as e:
            raise DeciplusError(f"unreachable or slow, the booking may or may not have gone through: {e}") from e
        if r.status_code == 429:
            raise DeciplusRateLimited("rate limited")
        try:
            body = r.json()
        except ValueError:
            body = None
        if r.ok:
            return body if isinstance(body, dict) else {}
        rule = next(iter(((body or {}).get("data") or {}).get("rules") or []), None) if isinstance(body, dict) else None
        code, message = (str(rule.get("code") or ""), str(rule.get("message") or "")) if isinstance(rule, dict) else ("", "")
        if code == "BOOKING_COMPLETE":
            raise DeciplusSessionFull(code, message)
        if r.status_code == 401:
            raise DeciplusAuthError("token refused")
        if 400 <= r.status_code < 500:
            raise DeciplusBookingRefused(code, message or f"HTTP {r.status_code}")
        raise DeciplusError(f"HTTP {r.status_code} while booking")
