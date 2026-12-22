"""The QA mode must boot on fixtures and never touch real data."""
import pytest
from fastapi.testclient import TestClient

from concierge import qa
from concierge.main import create_app
from concierge.qa import QA_PW, ADMIN, MEMBER


@pytest.fixture
def qa_client(tmp_path):
    data = qa.prepare_data_dir(tmp_path / "qa")
    now = __import__("datetime").datetime.fromisoformat(qa.DEFAULT_NOW)
    return TestClient(create_app(qa.build_services(data, now)))


def test_admin_sees_week_wod_and_rules(qa_client):
    assert qa_client.post("/api/login", json={"email": ADMIN[0], "password": QA_PW}).status_code == 200
    week = qa_client.get("/api/week").json()
    assert week["dry_run"] is True and week["days"] and week["engine_state"] == "ok"
    assert len(qa_client.get("/api/rules").json()) == 3
    assert qa_client.get("/api/wod/2026-12-22").json()["published"] is True


def test_member_has_no_deciplus_and_is_not_admin(qa_client):
    r = qa_client.post("/api/login", json={"email": MEMBER[0], "password": QA_PW})
    assert r.status_code == 200 and r.json()["is_admin"] is False
    assert qa_client.get("/api/week").json()["engine_state"] == "login"


def test_refuses_a_directory_that_is_not_qa_data(tmp_path):
    (tmp_path / "concierge.db").write_text("real")
    with pytest.raises(SystemExit):
        qa.prepare_data_dir(tmp_path)
    assert (tmp_path / "concierge.db").exists()
