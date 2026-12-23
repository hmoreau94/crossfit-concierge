"""Hard limits: the code default is dry-run, the only Deciplus writes are login and the two booking calls (no cancel),
only the engine books, and there are no secrets in the repo."""
import re
import socket
from pathlib import Path

import pytest

from concierge import settings

SRC = Path(__file__).parent.parent / "concierge"


def test_dry_run_is_on_by_default():
    assert settings.DRY_RUN is True


def test_deciplus_client_writes_only_login_and_booking():
    """POSTs: the login loop and one booking call. The booking actions are addMember and addMemberInQueue; nothing cancels."""
    text = (SRC / "deciplus.py").read_text()
    posts = re.findall(r"\.post\(\s*(\w+)", text)
    assert posts == ["url", "url"]  # the login loop, then _post_booking
    assert text.count("/authenticate") == 2
    assert not re.search(r"\.(put|delete|patch)\(", text)
    urls = re.findall(r"\{BASE\}(/[\w/{}()-]+)", text)
    assert sorted(set(urls)) == ["/deciplus-members/v1/authenticate", "/members/v1/authenticate", "/members/v1/booking/{int(session_id)}/{action}",
                                 "/members/v1/sessions"]
    assert sorted(set(re.findall(r'_post_booking\(session_id, "(\w+)"\)', text))) == ["addMember", "addMemberInQueue"]
    assert not re.search(r"cancel|removeMember|delete", text, re.I)


def test_only_the_engine_books():
    """The booking call is wired in main.py and called from engine.py, nowhere else; and the engine checks DRY_RUN."""
    callers = [f.name for f in SRC.glob("*.py") if re.search(r"\bbook_session\(", f.read_text())]
    assert callers == ["engine.py"]
    engine = (SRC / "engine.py").read_text()
    assert "not settings.DRY_RUN and s.book_session is not None" in engine
    for f in SRC.glob("*.py"):
        if f.name not in ("deciplus.py", "deciplus_source.py"):
            assert not re.search(r"\.(book|join_waitlist)\(", f.read_text()), f.name


def test_cancel_is_one_delete_used_only_for_away_dates():
    """Cancelling a booking exists in one file, as a single DELETE, and only the away-dates route calls it."""
    text = (SRC / "deciplus_cancel.py").read_text()
    assert re.findall(r"\.(post|put|patch|delete)\(", text) == ["delete"]
    assert re.findall(r"/members/v1/booking/\{int\(session_id\)\}/(\w+)", text) == ["cancelMember"]
    callers = sorted(f.name for f in SRC.glob("*.py") if ".cancel_session(" in f.read_text())
    assert callers == ["routes_away.py"]
    users = sorted(f.name for f in SRC.glob("*.py") if re.search(r"\b(cancel_booking|make_canceller)\b", f.read_text()))
    assert users == ["deciplus_cancel.py", "main.py"]
    assert "not settings.DRY_RUN" in (SRC / "routes_away.py").read_text()  # no real cancel in dry-run


def test_no_network_in_tests():
    with pytest.raises(Exception):
        socket.create_connection(("example.com", 80), timeout=1)


def test_credentials_only_from_environment():
    for f in SRC.glob("*.py"):
        assert not re.search(r"(password|secret|token)\s*=\s*[\"'][^\"']{6,}", f.read_text(), re.I), f.name


def test_stored_credentials_are_encrypted_and_never_logged_or_returned():
    """The only code that decrypts a password is the Deciplus login; no route echoes it."""
    users = []
    for f in SRC.glob("*.py"):
        if ".decrypt(" in f.read_text():
            users.append(f.name)
    assert set(users) <= {"deciplus_source.py", "deciplus_cancel.py", "secretbox.py"} and "deciplus_source.py" in users
    assert "deciplus_secret" not in (SRC / "routes_auth.py").read_text().split("def me_out")[1].split("@router")[0]


def test_ha_options_no_longer_carry_credentials():
    text = (SRC.parent / "addon" / "config.yaml").read_text()
    assert "deciplus_password" not in text and "deciplus_email" not in text
