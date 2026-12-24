"""A refused Deciplus login leaves enough in the log to explain it, and never the password or the email."""
import logging

import pytest
import requests

from concierge import deciplus
from concierge.deciplus import DeciplusAuthError, DeciplusClient

from test_auth import PW

EMAIL, SECRET = "someone@example.test", "s3cret-pass!"


@pytest.fixture
def logs(caplog, monkeypatch):
    monkeypatch.setattr(logging.getLogger("concierge"), "propagate", True)
    caplog.set_level(logging.INFO)
    return caplog


def answers(monkeypatch, *replies):
    todo = list(replies)

    def post(self, url, **kw):
        r = requests.Response()
        r.status_code, r._content = todo.pop(0)
        return r
    monkeypatch.setattr(deciplus.requests.Session, "post", post)


def test_refusal_logs_what_deciplus_said(monkeypatch, logs):
    answers(monkeypatch, (403, b'{"message": "Bad password for Someone@example.test"}'), (403, b"<html>"))
    with pytest.raises(DeciplusAuthError):
        DeciplusClient.login(EMAIL, SECRET)
    assert "/deciplus-members/v1/authenticate answered HTTP 403: 'Bad password for <email>'" in logs.text
    assert "/members/v1/authenticate answered HTTP 403: no message" in logs.text
    assert SECRET not in logs.text and EMAIL not in logs.text.lower()


@pytest.mark.parametrize("body", [b'{"tokens": {"clubs": {}}}', b'{"tokens": {"clubs": null}}'])
def test_account_not_linked_to_the_gym_is_told_apart(monkeypatch, logs, body):
    answers(monkeypatch, (200, body), (403, b"{}"))
    with pytest.raises(DeciplusAuthError):
        DeciplusClient.login(EMAIL, SECRET)
    assert "accepted the password but gave no access" in logs.text


@pytest.mark.parametrize("password, same", [(PW, "yes"), (SECRET, "no")])
def test_log_says_when_the_phone_filled_in_this_apps_password(services, client, logs, password, same):
    def refuse(e, p):
        raise DeciplusAuthError("no")
    services.verify_login = refuse
    assert client.post("/api/me/deciplus", json={"email": EMAIL, "password": password}).status_code == 422
    assert f"password typed is this app's own: {same}" in logs.text
    assert password not in logs.text and EMAIL not in logs.text
