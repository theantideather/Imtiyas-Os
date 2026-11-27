import os
import sqlite3
import tempfile
import time

os.environ["IMTIAZ_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")

import pytest
from fastapi.testclient import TestClient

from imtiaz import db, main


@pytest.fixture(scope="module")
def client():
    db.init(reset=True)
    with db.tx() as c:  # keep building hours open so tests pass at any time of day
        c.execute("UPDATE rules SET value='0' WHERE key='hours_start'")
        c.execute("UPDATE rules SET value='24' WHERE key='hours_end'")
    with TestClient(main.app) as c:
        yield c


def as_user(client, uid):
    client.cookies.set("uid", str(uid))


def free_room(client, start, end, cap=1):
    rooms = client.get(f"/api/rooms/search?start={start}&end={end}&capacity={cap}").json()
    return next(r for r in rooms if not r["requires_approval"])


def test_double_booking_is_blocked_by_database(client):
    as_user(client, 3)
    s = int(time.time()) + 3 * 86400
    s -= s % 3600
    room = free_room(client, s, s + 3600)
    r1 = client.post("/api/bookings", json={"kind": "room", "resource_id": room["id"], "start": s, "end": s + 3600})
    assert r1.status_code == 200, r1.text
    as_user(client, 4)
    r2 = client.post("/api/bookings", json={"kind": "room", "resource_id": room["id"], "start": s + 1800, "end": s + 5400})
    assert r2.status_code == 409
    # and directly in SQL, bypassing the app
    with pytest.raises(sqlite3.IntegrityError):
        with db.tx() as c:
            c.execute('INSERT INTO bookings (kind, resource_id, user_id, start, "end", status, created_at) VALUES (\'room\',?,?,?,?,\'confirmed\',0)',
                      (room["id"], 5, s + 600, s + 1200))


def test_one_desk_per_person(client):
    as_user(client, 6)
    s = int(time.time()) + 5 * 86400
    a = client.post("/api/bookings", json={"kind": "desk", "resource_id": 70, "start": s, "end": s + 3600})
    b = client.post("/api/bookings", json={"kind": "desk", "resource_id": 71, "start": s, "end": s + 3600})
    assert a.status_code == 200 and b.status_code == 409


def test_audit_log_is_append_only_and_chained(client):
    with pytest.raises(sqlite3.IntegrityError):
        with db.tx() as c:
            c.execute("UPDATE audit SET actor='x'")
    with pytest.raises(sqlite3.IntegrityError):
        with db.tx() as c:
            c.execute("DELETE FROM audit")
    as_user(client, 1)
    assert client.get("/api/admin/audit").json()["verify"]["ok"] is True


def test_auto_release_of_unchecked_booking(client):
    now = int(time.time())
    with db.tx() as c:
        c.execute('INSERT INTO bookings (kind, resource_id, user_id, start, "end", status, created_at) VALUES (\'room\', 9999, 2, ?, ?, \'confirmed\', 0)',
                  (now - 3600 * 24 * 20, now - 3600 * 24 * 20 + 60))  # far past, ends -> ended, not released
        cur = c.execute('INSERT INTO bookings (kind, resource_id, user_id, start, "end", status, created_at) VALUES (\'room\', 9998, 2, ?, ?, \'confirmed\', 0)',
                        (now - 1200, now + 1800))
        bid = cur.lastrowid
    main.sweep()
    with db.ro() as c:
        assert c.execute("SELECT status FROM bookings WHERE id=?", (bid,)).fetchone()[0] == "released"


def test_roles_enforced(client):
    as_user(client, 3)  # staff
    assert client.get("/api/admin/overview").status_code == 403
    as_user(client, 2)  # manager
    assert client.get("/api/admin/overview").status_code == 200
    assert client.put("/api/admin/rules", json={"soon_min": 20}).status_code == 403
    as_user(client, 1)  # admin
    assert client.put("/api/admin/rules", json={"soon_min": 20}).json()["soon_min"] == 20


def test_panel_walkin_extend_end(client):
    # find a room that is free now
    rid = next(r["id"] for f in (1, 2, 3) for r in client.get(f"/api/floors/{f}/live").json()["rooms"] if r["state"] == "free")
    d = client.post(f"/api/panel/{rid}/walkin?minutes=15").json()
    assert d["state"] == "busy"
    end0 = d["current"]["end"]
    r = client.post(f"/api/panel/{rid}/extend?minutes=15")
    if r.status_code == 200:
        assert r.json()["current"]["end"] == end0 + 900
    d = client.post(f"/api/panel/{rid}/end").json()
    assert d["state"] != "busy"


def test_beacon_presence_checks_in(client):
    now = int(time.time())
    rid = next(r["id"] for f in (1, 2, 3) for r in client.get(f"/api/floors/{f}/live").json()["rooms"] if r["state"] == "free")
    with db.tx() as c:
        c.execute('INSERT INTO bookings (kind, resource_id, user_id, start, "end", status, created_at) VALUES (\'room\',?,3,?,?,\'confirmed\',0)', (rid, now - 60, now + 600))
    assert client.get(f"/api/panel/{rid}").json()["state"] == "checkin"
    d = client.post(f"/api/beacon/{rid}/presence", json={"count": 3}).json()
    assert d["did"] == "auto_checkin" and d["state"] == "busy"
    v = client.post(f"/api/beacon/{rid}/voice", json={"text": "we're done"}).json()
    assert "freed" in v["say"]


def test_voice_unknown_command_helps(client):
    v = client.post("/api/beacon/1/voice", json={"text": "sing a song"}).json()
    assert v["say"].startswith("Try:")


def test_quickbook_and_qr_checkin(client):
    as_user(client, 7)
    r = client.post("/api/quickbook?minutes=30")
    assert r.status_code in (200, 409)
    if r.status_code == 200:
        mine = client.get("/api/bookings/mine").json()["bookings"]
        assert any(b["id"] == r.json()["id"] and b["status"] == "checked_in" for b in mine)
