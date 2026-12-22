"""Hard limits of this phase: Deciplus is read-only, dry-run is the default, no secrets in the repo."""
import re
import socket
from pathlib import Path

import pytest

from concierge import settings

SRC = Path(__file__).parent.parent / "concierge"


def test_dry_run_is_on_by_default():
    assert settings.DRY_RUN is True


def test_deciplus_client_only_reads():
    """Only login (POST /authenticate) and sessions (GET) are used: no booking or cancel endpoint exists."""
    text = (SRC / "deciplus.py").read_text()
    posts = re.findall(r"\.post\(\s*(\w+)", text)
    assert posts == ["url"]  # the login loop
    assert text.count("/authenticate") == 2
    assert not re.search(r"\.(put|delete|patch)\(", text)
    urls = re.findall(r"\{BASE\}(/[\w/-]+)", text)
    assert sorted(set(urls)) == ["/deciplus-members/v1/authenticate", "/members/v1/authenticate", "/members/v1/sessions"]


def test_no_booking_endpoint_called_anywhere():
    for f in SRC.glob("*.py"):
        assert not re.search(r"v1/(bookings|reservations|booking|cancel)", f.read_text()), f.name


def test_no_network_in_tests():
    with pytest.raises(Exception):
        socket.create_connection(("example.com", 80), timeout=1)


def test_credentials_only_from_environment():
    for f in SRC.glob("*.py"):
        assert not re.search(r"(password|secret|token)\s*=\s*[\"'][^\"']{6,}", f.read_text(), re.I), f.name
