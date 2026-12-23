"""Cancel one booking on Deciplus (used only for the member's away dates, and never in dry-run).

Kept apart from deciplus.py on purpose. Checked by hand on a real account: DELETE .../booking/<session id>/cancelMember
answers 200 and the class is free again on the next schedule read. It works for a waitlist spot too.
"""
import requests

from .deciplus import BASE, DeciplusAuthError, DeciplusClient, DeciplusError, DeciplusRateLimited
from .secretbox import Box


class DeciplusCancelUnsure(DeciplusError):
    """The DELETE may or may not have gone through (timeout, dropped connection)."""


def cancel_booking(client: DeciplusClient, session_id: int) -> None:
    """One DELETE, never repeated: after a timeout the caller re-reads the schedule instead of guessing."""
    try:
        r = client.http.delete(f"{BASE}/members/v1/booking/{int(session_id)}/cancelMember", timeout=30)
    except requests.RequestException as e:
        raise DeciplusCancelUnsure(f"unreachable or slow, the cancellation may or may not have gone through: {e}") from e
    if r.status_code == 429:
        raise DeciplusRateLimited("rate limited")
    if r.status_code in (401, 403):
        raise DeciplusAuthError("token refused")
    if not r.ok:
        raise DeciplusError(f"HTTP {r.status_code} while cancelling")


def make_canceller(box: Box):
    """(user row, session id) -> None. One login per call: cancelling is rare, so no token is kept around."""
    def cancel(user, session_id: int) -> None:
        if not user["deciplus_email"] or not user["deciplus_secret"]:
            raise DeciplusAuthError("no Deciplus credentials for this user")
        cancel_booking(DeciplusClient.login(user["deciplus_email"], box.decrypt(user["deciplus_secret"])), session_id)
    return cancel
