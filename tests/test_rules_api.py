def rule(**kw):
    return {"weekday": 1, "time": "07:00", "type": "CrossFit", **kw}


def test_crud_roundtrip(client):
    r = client.post("/api/rules", json=rule())
    assert r.status_code == 201
    rid = r.json()["id"]
    assert r.json() == {"id": rid, "weekday": 1, "time": "07:00", "type": "CrossFit", "exact_name": None, "enabled": True}
    assert client.get("/api/rules").json()[0]["id"] == rid
    p = client.patch(f"/api/rules/{rid}", json={"enabled": False, "exact_name": "  Murph   day "})
    assert p.json()["enabled"] is False and p.json()["exact_name"] == "Murph day"
    assert client.patch(f"/api/rules/{rid}", json={"exact_name": None}).json()["exact_name"] is None
    assert client.delete(f"/api/rules/{rid}").status_code == 204
    assert client.get("/api/rules").json() == []


def test_validation_uses_the_mockup_error_format(client):
    cases = [({"time": "7h"}, "time", "07:00"), ({"weekday": 9}, "weekday", "Weekday"),
             ({"type": "Zumba"}, "type", "CrossFit")]
    for patch, field, hint in cases:
        r = client.post("/api/rules", json=rule(**patch))
        err = r.json()["error"]
        assert r.status_code == 422 and err["code"] == "invalid" and err["field"] == field and hint in err["message"]
        assert err["title"] == "Check your entry"
    missing = client.post("/api/rules", json={"weekday": 1}).json()["error"]
    assert missing["message"] == "This field is required."


def test_duplicate_and_unknown(client):
    client.post("/api/rules", json=rule())
    d = client.post("/api/rules", json=rule())
    assert d.status_code == 409 and d.json()["error"]["code"] == "duplicate"
    other = client.post("/api/rules", json=rule(time="08:00")).json()["id"]
    assert client.patch(f"/api/rules/{other}", json={"time": "07:00"}).status_code == 409
    assert client.patch("/api/rules/999", json={"enabled": False}).json()["error"]["code"] == "not_found"
    assert client.delete("/api/rules/999").status_code == 404


def test_pause_and_resume(client):
    assert client.get("/api/pause").json() == {"paused": False, "until": None}
    ok = client.put("/api/pause", json={"until": "2027-01-05"})
    assert ok.json() == {"paused": True, "until": "2027-01-05"} and client.get("/api/pause").json()["until"] == "2027-01-05"
    past = client.put("/api/pause", json={"until": "2026-12-22"})
    assert past.status_code == 422 and past.json()["error"]["field"] == "until"
    assert client.put("/api/pause", json={"until": None}).json() == {"paused": False, "until": None}
    assert client.put("/api/pause", json={"until": "nope"}).status_code == 422
