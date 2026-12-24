import sqlite3

from conftest import sign_in
from concierge import auth, db as dbmod, engine, store
from concierge.deciplus import DeciplusAuthError

PW = "correct horse battery"


def invite_and_join(services, admin, email="friend@example.test", name="Friend", password=PW):
    code = admin.post("/api/admin/invites", json={"email": email}).json()["code"]
    from fastapi.testclient import TestClient
    from concierge.main import create_app

    c = TestClient(create_app(services))
    r = c.post(f"/api/invites/{code}/accept", json={"name": name, "password": password})
    return c, r, code


def test_everything_needs_a_session(anon):
    for path in ("/api/rules", "/api/week", "/api/wod", "/api/timetable", "/api/pause", "/api/calendar", "/api/admin/users"):
        r = anon.get(path)
        assert r.status_code == 401 and r.json()["error"]["code"] == "signed_out", path
    assert anon.get("/api/session").json() == {"authenticated": False}
    h = anon.get("/api/health").json()
    assert h["ok"] is True and "last_sync" not in h and "note" not in h  # monitors only see up/down


def test_login_logout_and_wrong_password(services, anon):
    store.create_user(services.db, "a@example.test", "A", auth.hash_password(PW), False)
    bad = anon.post("/api/login", json={"email": "a@example.test", "password": "nope-nope-nope"})
    assert bad.status_code == 401 and bad.json()["error"]["code"] == "bad_login"
    unknown = anon.post("/api/login", json={"email": "who@example.test", "password": PW})
    assert unknown.status_code == 401 and unknown.json() == bad.json()  # same answer: no account probing
    ok = anon.post("/api/login", json={"email": "A@Example.test", "password": PW})
    assert ok.status_code == 200 and ok.json()["email"] == "a@example.test"
    cookie = ok.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert anon.get("/api/session").json()["authenticated"] is True
    assert anon.post("/api/logout").status_code == 204
    assert anon.get("/api/session").json() == {"authenticated": False}


def test_login_is_rate_limited(services, anon):
    store.create_user(services.db, "a@example.test", "A", auth.hash_password(PW), False)
    codes = [anon.post("/api/login", json={"email": "a@example.test", "password": "wrong-wrong"}).status_code for _ in range(10)]
    assert codes[:8] == [401] * 8 and codes[8:] == [429, 429]
    assert anon.post("/api/login", json={"email": "a@example.test", "password": PW}).status_code == 429


def test_session_tokens_are_stored_hashed_and_expire(services):
    user = store.create_user(services.db, "a@example.test", "A", auth.hash_password(PW), False)
    token = auth.create_session(services.db, user["id"])
    assert token not in str(services.db.execute("SELECT * FROM sessions").fetchall()[0]["token_hash"])
    assert auth.user_for_token(services.db, token)["id"] == user["id"]
    services.db.execute("UPDATE sessions SET expires_at = '2000-01-01T00:00:00+00:00'")
    assert auth.user_for_token(services.db, token) is None


def test_passwords_are_hashed(services):
    h = auth.hash_password(PW)
    assert PW not in h and h.startswith("scrypt$") and auth.verify_password(PW, h) and not auth.verify_password("x" * 12, h)


def test_invite_flow_admin_only_one_time_and_expiring(services, client):
    friend, r, code = invite_and_join(services, client)
    assert r.status_code == 200 and r.json()["is_admin"] is False and r.json()["email"] == "friend@example.test"
    assert friend.get("/api/rules").status_code == 200  # signed in right after joining
    assert friend.post("/api/admin/invites", json={"email": "x@example.test"}).status_code == 403  # members can't invite
    again = friend.post(f"/api/invites/{code}/accept", json={"name": "Other", "password": PW})
    assert again.status_code == 404 and again.json()["error"]["code"] == "invite_invalid"
    assert client.post("/api/admin/invites", json={"email": "friend@example.test"}).status_code == 409  # already a member
    code2 = client.post("/api/admin/invites", json={"email": "late@example.test"}).json()["code"]
    services.db.execute("UPDATE invites SET expires_at = '2000-01-01T00:00:00+00:00' WHERE code = ?", (code2,))
    services.db.commit()
    assert client.get(f"/api/invites/{code2}").status_code == 404


def test_invite_validation_and_revoke(services, client, anon):
    code = client.post("/api/admin/invites", json={"email": "x@example.test"}).json()["code"]
    assert anon.get(f"/api/invites/{code}").json()["email"] == "x@example.test"
    short = anon.post(f"/api/invites/{code}/accept", json={"name": "X", "password": "short"})
    assert short.status_code == 422 and short.json()["error"]["field"] == "password"
    assert [i["email"] for i in client.get("/api/admin/users").json()["invites"]] == ["x@example.test"]
    assert client.delete(f"/api/admin/invites/{code}").status_code == 204
    assert anon.get(f"/api/invites/{code}").status_code == 404


def test_users_cannot_see_each_others_rules_or_calendar(services, client):
    client.post("/api/rules", json={"weekday": 1, "time": "07:00", "type": "CrossFit"})
    friend, _, _ = invite_and_join(services, client)
    assert friend.get("/api/rules").json() == []
    mine = client.get("/api/rules").json()[0]["id"]
    assert friend.patch(f"/api/rules/{mine}", json={"enabled": False}).status_code == 404
    assert friend.delete(f"/api/rules/{mine}").status_code == 404
    friend.put("/api/pause", json={"from": "2026-12-28", "to": "2027-01-05"})
    assert client.get("/api/pause").json()["state"] == "none"
    assert friend.get("/api/calendar").json()["url"] != client.get("/api/calendar").json()["url"]


def test_deciplus_login_is_checked_then_stored_encrypted(services, client):
    seen = {}
    services.verify_login = lambda e, p: seen.update(e=e, p=p)
    r = client.post("/api/me/deciplus", json={"email": "Me@Deciplus.test", "password": "s3cret-pass!"})
    assert r.status_code == 200 and r.json()["has_deciplus"] is True and "s3cret" not in r.text
    assert seen == {"e": "me@deciplus.test", "p": "s3cret-pass!"}
    blob = services.db.execute("SELECT deciplus_secret FROM users").fetchone()[0]
    assert b"s3cret" not in blob and services.box.decrypt(blob) == "s3cret-pass!"
    dump = "".join(services.db.iterdump())  # nothing readable anywhere in the database
    assert "s3cret" not in dump
    assert client.get("/api/session").json()["deciplus_email"] == "me@deciplus.test"


def test_refused_deciplus_login_is_not_stored(services, client):
    def refuse(e, p):
        raise DeciplusAuthError("no")
    services.verify_login = refuse
    r = client.post("/api/me/deciplus", json={"email": "me@deciplus.test", "password": "wrong-pass-1"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "deciplus_refused" and r.json()["error"]["field"] == "password"
    assert services.db.execute("SELECT deciplus_secret FROM users").fetchone()[0] is None


def test_no_credentials_means_no_sync_and_a_clear_prompt(services, client):
    services.has_credentials = lambda u: store.has_credentials(u)
    called = []
    services.fetch_sessions = lambda u: called.append(u["id"]) or []
    h = client.get("/api/health").json()
    assert h["state"] == "login" and h["title"] == "Connect your Deciplus account"
    assert client.get("/api/week").json()["engine_state"] == "login"
    assert engine.tick(services) == [] and called == []  # Deciplus is never contacted without credentials


def test_each_user_syncs_with_their_own_login(services, client):
    services.has_credentials = lambda u: True
    who = []
    from conftest import RAW_SESSIONS
    services.fetch_sessions = lambda u: who.append(u["email"]) or RAW_SESSIONS
    friend, _, _ = invite_and_join(services, client)
    engine.tick(services)
    assert sorted(who) == ["friend@example.test", "me@example.test"]
    assert store.latest_snapshot(services.db, 1) and store.latest_snapshot(services.db, 2)


def test_one_users_failure_does_not_touch_another(services, client):
    from concierge.deciplus import DeciplusError
    from conftest import RAW_SESSIONS
    services.has_credentials = lambda u: True
    friend, _, _ = invite_and_join(services, client)
    services.fetch_sessions = lambda u: (_ for _ in ()).throw(DeciplusError("x")) if u["email"] == "friend@example.test" else RAW_SESSIONS
    engine.tick(services)
    assert client.get("/api/health").json()["state"] == "ok"
    assert friend.get("/api/health").json()["state"] == "retrying"


def test_removing_a_member_removes_their_data(services, client):
    friend, _, _ = invite_and_join(services, client)
    friend.post("/api/rules", json={"weekday": 1, "time": "07:00", "type": "CrossFit"})
    fid = store.user_by_email(services.db, "friend@example.test")["id"]
    assert client.delete(f"/api/admin/users/{fid}").status_code == 204
    assert services.db.execute("SELECT COUNT(*) FROM rules WHERE user_id = ?", (fid,)).fetchone()[0] == 0
    assert friend.get("/api/rules").status_code == 401  # their session is gone too
    assert client.delete("/api/admin/users/1").status_code == 422  # can't remove yourself


def test_change_password_signs_out_other_devices(services, client):
    other = sign_in(services)  # a second device
    r = client.post("/api/me/password", json={"current": PW, "new": "a brand new passphrase"})
    assert r.status_code == 204
    assert other.get("/api/rules").status_code == 401 and client.get("/api/rules").status_code == 200
    assert client.post("/api/me/password", json={"current": "wrong-wrong", "new": "another passphrase"}).status_code == 422


def test_forgetting_deciplus_keeps_rules(services, client):
    client.post("/api/rules", json={"weekday": 1, "time": "07:00", "type": "CrossFit"})
    client.post("/api/me/deciplus", json={"email": "me@deciplus.test", "password": "s3cret-pass!"})
    assert client.delete("/api/me/deciplus").status_code == 204
    assert client.get("/api/session").json()["has_deciplus"] is False and len(client.get("/api/rules").json()) == 1


def test_first_start_creates_one_admin_invite_that_adopts_existing_data(tmp_path):
    db = dbmod.connect(tmp_path / "c.db")
    owner = store.ensure_user(db, "owner@local", "Owner")  # the single-owner account from before sign-in existed
    store.insert_rule(db, owner["id"], 1, "07:00", "CrossFit", None, True)
    from concierge.main import create_app
    from concierge.services import Services
    from fastapi.testclient import TestClient
    s = Services(db=db, fetch_sessions=lambda u: [])
    c = TestClient(create_app(s))  # starting the app prints the first-admin link
    code = db.execute("SELECT code FROM invites WHERE used = 0 AND email IS NULL").fetchone()["code"]
    r = c.post(f"/api/invites/{code}/accept", json={"name": "Hugo", "email": "hugo@example.test", "password": PW})
    assert r.json()["is_admin"] is True and r.json()["id"] == owner["id"]
    assert len(c.get("/api/rules").json()) == 1  # their rules survived
    assert auth.bootstrap_invite(db) is None  # an account exists now: no more bootstrap links


def test_first_admin_link_lasts_one_hour_and_a_restart_replaces_it(tmp_path):
    from datetime import datetime, timezone
    db = dbmod.connect(tmp_path / "c.db")
    first = auth.bootstrap_invite(db)
    left = datetime.fromisoformat(auth.get_invite(db, first)["expires_at"]) - datetime.now(timezone.utc)
    assert 50 * 60 < left.total_seconds() <= 60 * 60
    second = auth.bootstrap_invite(db)  # a restart
    assert second != first and auth.get_invite(db, first) is None  # the old link is dead
    assert auth.get_invite(db, second) is not None
    assert db.execute("SELECT COUNT(*) FROM invites WHERE used = 0 AND email IS NULL").fetchone()[0] == 1


def test_an_expired_first_admin_link_is_replaced_on_restart(tmp_path):
    db = dbmod.connect(tmp_path / "c.db")
    old = auth.bootstrap_invite(db)
    db.execute("UPDATE invites SET expires_at = '2000-01-01T00:00:00+00:00' WHERE code = ?", (old,))
    db.commit()
    assert auth.get_invite(db, old) is None
    assert auth.get_invite(db, auth.bootstrap_invite(db)) is not None


def test_upgrade_from_0002_moves_snapshot_and_state_to_the_owner(tmp_path):
    raw = sqlite3.connect(tmp_path / "old.db")
    for name in ("0001_init.sql", "0002_rules_calendar_sync.sql"):
        raw.executescript((dbmod.MIGRATIONS / name).read_text())
    raw.execute("CREATE TABLE schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    raw.executemany("INSERT INTO schema_migrations VALUES (?, 'x')", [("0001_init.sql",), ("0002_rules_calendar_sync.sql",)])
    raw.execute("INSERT INTO users (name, email) VALUES ('Hugo', 'h@x')")
    raw.execute("INSERT INTO schedule_snapshots VALUES ('2026-12-22', '[1]')")
    raw.execute("INSERT INTO sync_state VALUES ('engine_state', 'ok')")
    raw.commit()
    raw.close()
    db = dbmod.connect(tmp_path / "old.db")
    assert store.latest_snapshot(db, 1) == [1] and store.get_state(db, "engine_state", None, 1) == "ok"


def test_rate_limit_uses_the_visitor_address_behind_the_tunnel(services, anon):
    services_email = "a@example.test"
    for _ in range(8):
        anon.post("/api/login", json={"email": services_email, "password": "wrong"}, headers={"cf-connecting-ip": "1.1.1.1"})
    blocked = anon.post("/api/login", json={"email": services_email, "password": "wrong"}, headers={"cf-connecting-ip": "1.1.1.1"})
    other = anon.post("/api/login", json={"email": services_email, "password": "wrong"}, headers={"cf-connecting-ip": "2.2.2.2"})
    assert blocked.status_code == 429 and other.status_code == 401  # another visitor behind the same tunnel is not locked out


def test_one_account_cannot_be_guessed_from_many_addresses(services, anon):
    codes = [anon.post("/api/login", json={"email": "a@example.test", "password": "wrong"}, headers={"cf-connecting-ip": f"9.9.9.{i}"}).status_code
             for i in range(32)]
    assert codes[:30] == [401] * 30 and codes[30:] == [429, 429]

def test_an_invite_can_only_be_claimed_once(services, client, anon):
    code = client.post("/api/admin/invites", json={"email": "new@example.test"}).json()["code"]
    body = {"name": "New", "password": "a long enough password"}
    # simulate the race: another request already claimed it after this one looked it up
    services.db.execute("UPDATE invites SET used = 1 WHERE code = ?", (code,))
    services.db.commit()
    assert anon.post(f"/api/invites/{code}/accept", json=body).status_code == 404


def test_a_refused_accept_leaves_the_invite_usable(services, client, anon):
    client_email = client.get("/api/session").json()["email"]
    code = auth.create_invite(services.db, None, None)  # open invite; the address typed in is already taken
    body = {"email": client_email, "name": "Dup", "password": "a long enough password"}
    assert anon.post(f"/api/invites/{code}/accept", json=body).status_code == 409
    assert services.db.execute("SELECT used FROM invites WHERE code = ?", (code,)).fetchone()[0] == 0


def test_a_reset_link_changes_only_the_password(services, client):
    friend, _, _ = invite_and_join(services, client)
    friend.post("/api/rules", json={"weekday": 1, "time": "07:00", "type": "CrossFit"})
    friend.post("/api/me/deciplus", json={"email": "f@deciplus.test", "password": "s3cret-pass!"})
    fid = friend.get("/api/session").json()["id"]
    assert friend.post(f"/api/admin/users/{fid}/reset").status_code == 403  # admins only
    first = client.post(f"/api/admin/users/{fid}/reset").json()["url"].split("/#/reset/")[1]
    code = client.post(f"/api/admin/users/{fid}/reset").json()["url"].split("/#/reset/")[1]
    assert client.get("/api/admin/users").json()["invites"] == []  # not shown as someone who has yet to join
    assert friend.get("/api/rules").status_code == 200  # nothing changes until the link is used

    from fastapi.testclient import TestClient
    from concierge.main import create_app
    phone = TestClient(create_app(services))
    assert phone.get(f"/api/invites/{first}").status_code == 404  # a newer link replaces it
    assert phone.get(f"/api/invites/{code}").json() == {"email": "friend@example.test", "name": "Friend", "is_admin": False, "reset": True}
    body = {"name": "Mallory", "email": "other@example.test", "password": "a brand new passphrase"}
    me = phone.post(f"/api/invites/{code}/accept", json=body).json()
    assert (me["id"], me["name"], me["email"], me["is_admin"], me["has_deciplus"]) == (fid, "Friend", "friend@example.test", False, True)
    assert len(phone.get("/api/rules").json()) == 1
    assert friend.get("/api/rules").status_code == 401  # their other devices are signed out
    assert phone.post(f"/api/invites/{code}/accept", json=body).status_code == 404  # works once
    login = lambda pw: phone.post("/api/login", json={"email": "friend@example.test", "password": pw}).status_code
    assert login(PW) == 401 and login("a brand new passphrase") == 200


def test_resetting_an_admin_keeps_them_admin(services, client):
    code = client.post("/api/admin/users/1/reset").json()["url"].split("/#/reset/")[1]
    assert client.post(f"/api/invites/{code}/accept", json={"name": "x", "password": "a brand new passphrase"}).json()["is_admin"] is True


def test_a_reset_link_dies_with_the_member_or_a_password_change(services, client):
    friend, _, _ = invite_and_join(services, client)
    fid = friend.get("/api/session").json()["id"]
    link = lambda: client.post(f"/api/admin/users/{fid}/reset").json()["url"].split("/#/reset/")[1]
    code = link()
    assert friend.post("/api/me/password", json={"current": PW, "new": "a brand new passphrase"}).status_code == 204
    assert client.get(f"/api/invites/{code}").status_code == 404
    code = link()
    client.delete(f"/api/admin/users/{fid}")
    _, joined, _ = invite_and_join(services, client, email="next@example.test", name="Next")  # may get the same id
    assert joined.status_code == 200 and client.get(f"/api/invites/{code}").status_code == 404
    assert client.post("/api/admin/users/999/reset").status_code == 404
