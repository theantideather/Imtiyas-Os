"""Reliability, limits and security checks (the launch checklist, parts 2 and 3)."""
import json
import os
import socket
import tempfile
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if "DIWAN_DB" not in os.environ:
    os.environ["DIWAN_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from diwan import db, main
from diwan import hardening as hd


@pytest.fixture(scope="module")
def client():
    db.init(reset=True)
    with db.tx() as c:
        c.execute("UPDATE rules SET value='0' WHERE key='hours_start'")
        c.execute("UPDATE rules SET value='24' WHERE key='hours_end'")
    with TestClient(main.app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture(autouse=True)
def fresh_limits():
    hd.reset_limits(); hd.recent.clear(); hd.cache.clear()
    on, demo, token = hd.RATE_LIMITS_ON, hd.DEMO, hd.PANEL_TOKEN
    yield
    hd.RATE_LIMITS_ON, hd.DEMO, hd.PANEL_TOKEN = on, demo, token
    hd.reset_limits(); hd.recent.clear()


def slot(days=5):
    s = int(time.time()) + days * 86400
    return s - s % 3600


def a_free_room(client, s, e):
    return next(r for r in client.get(f"/api/rooms/search?start={s}&end={e}").json() if not r["requires_approval"])


# ---------------------------------------------------------------- part 2: reliability and limits

def test_rate_limit_on_sign_in(client):
    hd.RATE_LIMITS_ON = True
    codes = [client.post("/api/me", json={"lang": "en"}).status_code for _ in range(12)]
    assert codes[:10] == [200] * 10 and codes[10] == 429
    r = client.post("/api/me", json={"lang": "en"})
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1 and "request_id" in r.json()


def test_rate_limit_on_writes(client):
    hd.RATE_LIMITS_ON = True
    codes = [client.post("/api/favourites/1").status_code for _ in range(62)]
    assert codes.count(429) == 2


def test_request_size_limit(client):
    r = client.post("/api/issues", content=b"x" * (hd.MAX_BODY + 1), headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_query_limits(client):
    now = int(time.time())
    assert client.get(f"/api/rooms/search?start={now}&end={now + 3 * 86400}").status_code == 400
    assert client.get("/api/admin/report?days=400").status_code == 400
    assert client.post("/api/quickbook?minutes=5000").status_code == 400
    assert client.get("/api/people?q=" + "a" * 100).status_code == 400
    assert client.get("/api/admin/audit?limit=5000").status_code == 400


def test_validation_errors_are_clear_json(client):
    s = slot()
    r = client.post("/api/bookings", json={"kind": "room", "resource_id": 1, "start": s, "end": s + 3600, "title": "x" * 500})
    assert r.status_code == 422 and r.json()["detail"].startswith("Invalid input") and "title" in r.json()["detail"]
    assert r.headers.get("X-Request-ID")


def test_unhandled_errors_hide_the_stack_trace(client):
    def boom():
        raise RuntimeError("secret internals")
    main.app.add_api_route("/api/_boom_test", boom)
    r = client.get("/api/_boom_test")
    assert r.status_code == 500
    assert "secret" not in r.text and "Traceback" not in r.text and r.json()["request_id"]


def test_double_submit_books_once(client):
    client.cookies.set("uid", "5")
    s = slot(6)
    room = a_free_room(client, s, s + 1800)
    body = {"kind": "room", "resource_id": room["id"], "start": s, "end": s + 1800, "title": "Double click"}
    r1 = client.post("/api/bookings", json=body)
    r2 = client.post("/api/bookings", json=body)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["ids"] == r2.json()["ids"] and r2.headers.get("X-Idempotent-Replay") == "true"
    with db.ro() as c:
        n = c.execute("SELECT COUNT(*) FROM bookings WHERE title='Double click'").fetchone()[0]
    assert n == 1


def test_idempotency_key(client):
    client.cookies.set("uid", "6")
    s = slot(7)
    room = a_free_room(client, s, s + 1800)
    body = {"kind": "room", "resource_id": room["id"], "start": s, "end": s + 1800}
    a = client.post("/api/bookings", json=body, headers={"Idempotency-Key": "abc-123"})
    time.sleep(0.01)
    b = client.post("/api/bookings", json=body, headers={"Idempotency-Key": "abc-123"})
    assert a.json() == b.json()


def test_gzip_and_cache_headers(client):
    r = client.get("/api/meta", headers={"Accept-Encoding": "gzip"})
    assert r.headers.get("content-encoding") == "gzip"
    assert r.headers.get("cache-control") == "no-store"


def test_pagination(client):
    client.cookies.set("uid", "1")  # the audit log is for managers and admins
    with db.tx() as c:
        for i in range(12):
            db.audit(c, "test", "page_test", f"item:{i}")
    first = client.get("/api/admin/audit?limit=5").json()
    assert len(first["rows"]) == 5 and first["next_before"]
    second = client.get(f"/api/admin/audit?limit=5&before={first['next_before']}").json()
    assert all(r["id"] < first["next_before"] for r in second["rows"])
    assert len(client.get("/api/people?limit=3").json()) == 3


def test_health_for_uptime_monitoring(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["database"] == "ok"


def test_backup_is_really_restored(client, tmp_path):
    report = db.backup(tmp_path / "b.db")
    assert report["integrity"] == "ok" and report["audit"]["ok"]
    before = report["counts"]["bookings"]
    client.cookies.set("uid", "7")
    s = slot(9)
    room = a_free_room(client, s, s + 1800)
    assert client.post("/api/bookings", json={"kind": "room", "resource_id": room["id"], "start": s, "end": s + 1800}).status_code == 200
    with db.ro() as c:
        assert c.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == before + 1
    after = db.restore(tmp_path / "b.db")
    assert after["counts"]["bookings"] == before and after["integrity"] == "ok" and after["audit"]["ok"]


def test_restore_refuses_a_damaged_backup(tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"not a database")
    with pytest.raises(Exception):
        db.restore(bad)


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def test_simultaneous_users_cannot_double_book():
    """A real server, 20 people pressing Book on the same room and slot at the same moment."""
    import uvicorn
    hd.RATE_LIMITS_ON = False
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=server.run, daemon=True); t.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    try:
        s = slot(11)
        with db.ro() as c:
            room = c.execute("SELECT id FROM rooms WHERE requires_approval=0 AND active=1 AND capacity>=1 ORDER BY id LIMIT 1").fetchone()["id"]
        body = json.dumps({"kind": "room", "resource_id": room, "start": s, "end": s + 3600}).encode()

        def book(uid):
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/bookings", data=body, method="POST",
                                         headers={"Content-Type": "application/json", "Cookie": f"uid={uid}"})
            try:
                return urllib.request.urlopen(req, timeout=20).status
            except urllib.error.HTTPError as e:
                return e.code

        with db.ro() as c:
            uids = [r[0] for r in c.execute("SELECT id FROM users ORDER BY id LIMIT 20")]
        with ThreadPoolExecutor(max_workers=20) as ex:
            codes = list(ex.map(book, uids))
        assert codes.count(200) == 1 and codes.count(409) == len(uids) - 1, codes

        def read(_):
            t0 = time.perf_counter()
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/floors/1/live", timeout=20).read()
            return time.perf_counter() - t0
        with ThreadPoolExecutor(max_workers=25) as ex:
            times = sorted(ex.map(read, range(100)))
        assert times[94] < 2.0, f"p95 {times[94]:.2f}s"
    finally:
        server.should_exit = True
        t.join(timeout=5)


# ---------------------------------------------------------------- part 3: security

def test_security_headers(client):
    r = client.get("/api/health")
    for h in ("Content-Security-Policy", "X-Content-Type-Options", "Referrer-Policy", "X-Frame-Options", "Permissions-Policy"):
        assert h in r.headers
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}


def test_production_mode_requires_sign_in(client):
    hd.DEMO = False
    client.cookies.clear()
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/bookings/mine").status_code == 401
    client.cookies.set("uid", "3")
    assert client.post("/api/me", json={"uid": 1}).status_code == 403   # no switching to the admin persona


def test_staff_cannot_touch_someone_elses_booking(client):
    client.cookies.set("uid", "3")
    s = slot(13)
    room = a_free_room(client, s, s + 1800)
    bid = client.post("/api/bookings", json={"kind": "room", "resource_id": room["id"], "start": s, "end": s + 1800}).json()["ids"][0]
    with db.ro() as c:
        other = c.execute("SELECT id FROM users WHERE role='staff' AND id != 3 LIMIT 1").fetchone()[0]
    client.cookies.set("uid", str(other))
    assert client.post(f"/api/bookings/{bid}/cancel").status_code == 403


def test_admin_routes_check_role_on_server(client):
    with db.ro() as c:
        staff = c.execute("SELECT id FROM users WHERE role='staff' LIMIT 1").fetchone()[0]
    client.cookies.set("uid", str(staff))
    assert client.get("/api/admin/overview").status_code == 403
    assert client.put("/api/admin/rules", json={"max_duration_min": 60}).status_code == 403


def test_rules_reject_out_of_range_values(client):
    client.cookies.set("uid", "1")
    assert client.put("/api/admin/rules", json={"max_duration_min": 999999}).status_code == 400
    assert client.put("/api/admin/rules", json={"not_a_rule": 1}).status_code == 400


def test_panel_token_when_configured(client):
    hd.PANEL_TOKEN = "panel-secret"
    assert client.get("/api/panel/1").status_code == 401
    assert client.get("/api/panel/1", headers={"X-Panel-Token": "panel-secret"}).status_code == 200


def test_people_search_treats_wildcards_as_text(client):
    assert client.get("/api/people?q=%25").json() == []
