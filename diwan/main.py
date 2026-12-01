"""Diwan: rooms, desks, door panels and an admin console, in one FastAPI app."""
from __future__ import annotations

import asyncio
import csv
import io
import json
import random
import secrets
import sqlite3
import string
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from . import db
from . import hardening as hd

HERE = Path(__file__).resolve().parent
# API docs only when asked for (DIWAN_DOCS=1); never by default in production.
app = FastAPI(title="Diwan", version="0.1.0", docs_url="/api/docs" if hd.DOCS else None,
              openapi_url="/api/openapi.json" if hd.DOCS else None, redoc_url=None)
hd.install(app)
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")

ACTIVE = db.ACTIVE


# --------------------------------------------------------------------------- lifecycle

@asynccontextmanager
async def lifespan(_app):
    db.init()

    async def sweeper():
        while True:
            try:
                sweep()
            except Exception:  # never let the sweeper die, but say what went wrong
                hd.log.exception("sweeper failed")
            await asyncio.sleep(30)

    task = asyncio.get_running_loop().create_task(sweeper())
    yield
    task.cancel()


app.router.lifespan_context = lifespan


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; media-src 'self'; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self'; frame-ancestors 'none'"
    )
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "same-origin"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    if request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https":
        resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    path = request.url.path
    if path.startswith("/api/"):
        resp.headers.setdefault("Cache-Control", "no-store")
    elif path.startswith(("/static/", "/media/")):
        resp.headers.setdefault("Cache-Control", "public, max-age=86400")
    return resp


def sweep(now: int | None = None) -> int:
    """Release bookings nobody checked into, and close out finished ones."""
    now = now or int(time.time())
    with db.tx() as c:
        r = db.rules(c)
        window = r["checkin_window_min"] * 60
        stale = db.rows(c.execute(
            "SELECT id, kind, resource_id FROM bookings WHERE status = 'confirmed' AND start + ? < ? AND \"end\" > ?"
            " AND (kind = 'room' OR ? = 1)",
            (window, now, now - 86400, r["desk_checkin_required"]),
        ))
        for b in stale:
            c.execute("UPDATE bookings SET status = 'released' WHERE id = ?", (b["id"],))
            db.audit(c, "system", "auto_release", f"booking:{b['id']}", {"kind": b["kind"], "resource": b["resource_id"]})
        c.execute("UPDATE bookings SET status = 'ended' WHERE status IN ('checked_in','confirmed') AND \"end\" <= ?", (now,))
        return len(stale)


# --------------------------------------------------------------------------- identity (demo)
# Real deployments sign in with OpenID Connect. The demo lets you pick a persona; roles are
# still enforced on the server for every call.

def current_user(request: Request) -> dict:
    uid = request.cookies.get("uid")
    if not uid and not hd.DEMO:
        raise HTTPException(401, "Please sign in")
    uid = uid or "1"
    with db.ro() as c:
        u = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        if not u:
            if not hd.DEMO:
                raise HTTPException(401, "Please sign in")
            u = c.execute("SELECT * FROM users WHERE id = 1").fetchone()
    u = dict(u)
    u["favourites"] = json.loads(u["favourites"])
    return u


def require(*roles):
    def dep(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "Your role cannot do this")
        return user
    return dep


admin_only = require("admin")
manager_up = require("manager", "admin")


# --------------------------------------------------------------------------- helpers

def tz_of_floor(c, floor_id: int) -> ZoneInfo:
    r = c.execute("SELECT b.tz FROM floors f JOIN buildings b ON b.id = f.building_id WHERE f.id = ?", (floor_id,)).fetchone()
    return ZoneInfo(r["tz"] if r else "Asia/Kolkata")


def room_row(r) -> dict:
    d = dict(r)
    d["equipment"] = json.loads(d["equipment"])
    return d


def room_state(c, room: dict, now: int, rules: dict) -> dict:
    """Six states, the same on every door: free, soon, checkin, busy, prep, closed."""
    tz = tz_of_floor(c, room["floor_id"])
    local = datetime.fromtimestamp(now, tz)
    bookings = db.rows(c.execute(
        'SELECT b.*, u.name AS host, u.name_ar AS host_ar FROM bookings b JOIN users u ON u.id = b.user_id'
        " WHERE b.kind = 'room' AND b.resource_id = ? AND b.status IN ('pending','confirmed','checked_in')"
        ' AND b."end" > ? ORDER BY b.start LIMIT 6',
        (room["id"], now),
    ))
    current = next((b for b in bookings if b["start"] <= now < b["end"] and b["status"] != "pending"), None)
    nxt = next((b for b in bookings if b["start"] > now and b["status"] != "pending"), None)
    if not room["active"] or not (rules["hours_start"] <= local.hour < rules["hours_end"]):
        state = "closed"
    elif current and current["status"] == "checked_in":
        state = "busy"
    elif current:
        state = "checkin"
    elif nxt and nxt["setup_min"] and nxt["start"] - nxt["setup_min"] * 60 <= now:
        state = "prep"
    elif nxt and nxt["start"] - now <= rules["soon_min"] * 60:
        state = "soon"
    else:
        state = "free"
    free_until = nxt["start"] if nxt else None
    return {"state": state, "current": current, "next": nxt, "free_until": free_until}


def day_bounds(tz: ZoneInfo, ts: int) -> tuple[int, int]:
    d = datetime.fromtimestamp(ts, tz).replace(hour=0, minute=0, second=0, microsecond=0)
    return int(d.timestamp()), int((d + timedelta(days=1)).timestamp())


def insert_booking(c, *, kind, resource_id, user, start, end, title="", attendees=1, services=(), series=None,
                   source="app", status=None, setup_min=0) -> int:
    r = db.rules(c)
    now = int(time.time())
    if end <= start:
        raise HTTPException(400, "End must be after start")
    if (end - start) > r["max_duration_min"] * 60 and kind == "room":
        raise HTTPException(400, f"Bookings are limited to {r['max_duration_min']} minutes")
    if start > now + r["advance_days"] * 86400:
        raise HTTPException(400, f"You can book up to {r['advance_days']} days ahead")
    if end < now:
        raise HTTPException(400, "That time has already passed")
    if kind == "room":
        room = c.execute("SELECT * FROM rooms WHERE id = ?", (resource_id,)).fetchone()
        if not room or not room["active"]:
            raise HTTPException(404, "Room not available")
        if attendees > room["capacity"]:
            raise HTTPException(400, f"{room['name']} seats {room['capacity']}")
        if status is None:
            status = "pending" if room["requires_approval"] and user["role"] == "staff" else "confirmed"
    else:
        desk = c.execute("SELECT * FROM desks WHERE id = ?", (resource_id,)).fetchone()
        if not desk or not desk["active"]:
            raise HTTPException(404, "Desk not available")
        status = status or "confirmed"
    try:
        cur = c.execute(
            'INSERT INTO bookings (kind, resource_id, user_id, title, start, "end", status, attendees, services, series, source, created_at, setup_min, checked_in_at)'
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (kind, resource_id, user["id"], title.strip()[:120], start, end, status, attendees, json.dumps(list(services)),
             series, source, now, setup_min, now if status == "checked_in" else None),
        )
    except sqlite3.IntegrityError as e:
        msg = str(e)
        if "one desk" in msg:
            raise HTTPException(409, "You already have a desk at that time")
        raise HTTPException(409, "Someone booked that slot a moment ago")
    bid = cur.lastrowid
    db.audit(c, user["email"], "book", f"booking:{bid}", {"kind": kind, "resource": resource_id, "start": start, "end": end, "status": status, "source": source})
    return bid


def own_booking(c, bid: int, user: dict) -> dict:
    b = c.execute("SELECT * FROM bookings WHERE id = ?", (bid,)).fetchone()
    if not b:
        raise HTTPException(404, "Booking not found")
    if b["user_id"] != user["id"] and user["role"] == "staff":
        raise HTTPException(403, "Not your booking")
    return dict(b)


# --------------------------------------------------------------------------- pages

PAGES = {
    "/app": "staff.html",
    "/panel": "panel_pick.html",
    "/console": "console.html",
    "/guide": "guide.html",
}


def page(name: str):
    async def view(request: Request):
        return templates.TemplateResponse(request, name, {"user": current_user(request)})
    return view


for path, tpl in PAGES.items():
    app.add_api_route(path, page(tpl), methods=["GET"], response_class=HTMLResponse, include_in_schema=False)


DIST = HERE.parent / "dist"


def _ensure_showcase() -> None:
    if not (DIST / "index.html").exists():
        import runpy
        runpy.run_path(str(HERE.parent / "showcase" / "build.py"))


_ensure_showcase()
app.mount("/media", StaticFiles(directory=DIST / "media"), name="media")


@app.get("/", include_in_schema=False)
async def showcase():
    return FileResponse(DIST / "index.html")


@app.get("/showcase.css", include_in_schema=False)
async def showcase_css():
    return FileResponse(DIST / "showcase.css", media_type="text/css")


@app.get("/showcase.js", include_in_schema=False)
async def showcase_js():
    return FileResponse(DIST / "showcase.js", media_type="text/javascript")


@app.get("/panel/{room_id}", response_class=HTMLResponse, include_in_schema=False)
async def panel_page(request: Request, room_id: int):
    return templates.TemplateResponse(request, "panel.html", {"room_id": room_id})


@app.get("/c/{kind}/{rid}", response_class=HTMLResponse, include_in_schema=False)
async def qr_checkin_page(request: Request, kind: str, rid: int):
    return templates.TemplateResponse(request, "checkin.html", {"kind": kind, "rid": rid, "user": current_user(request)})


# --------------------------------------------------------------------------- shared API

@app.get("/api/health")
def health():
    """For uptime monitoring: 200 when the database answers, 503 when it does not."""
    try:
        with db.ro() as c:
            c.execute("SELECT 1").fetchone()
            last = c.execute("SELECT MAX(last_seen) FROM panels").fetchone()[0]
            offline = c.execute("SELECT COUNT(*) FROM panels WHERE last_seen < ?", (int(time.time()) - 120,)).fetchone()[0]
    except Exception:
        hd.log.exception("health check: database unavailable")
        return JSONResponse({"app": "ok", "database": "down"}, status_code=503)
    return {"app": "ok", "database": "ok", "scheduler": "ok", "panels_offline": offline, "last_panel_seen": last}


@app.get("/api/me")
def me(user: dict = Depends(current_user)):
    return user


class Prefs(BaseModel):
    uid: int | None = Field(default=None, ge=1)
    lang: str | None = Field(default=None, pattern="^(en|ar)$")
    numerals: str | None = Field(default=None, pattern="^(latn|arab)$")


@app.post("/api/me")
def set_me(p: Prefs, request: Request):
    user = current_user(request)
    resp = JSONResponse({"ok": True})
    if p.uid:
        # Switching persona is a demo feature only. Production signs in with OpenID Connect.
        if not hd.DEMO:
            raise HTTPException(403, "Persona switching is only available in the demo")
        with db.ro() as c:
            if not c.execute("SELECT 1 FROM users WHERE id = ?", (p.uid,)).fetchone():
                raise HTTPException(404, "No such user")
        secure = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
        resp.set_cookie("uid", str(p.uid), httponly=True, samesite="lax", secure=secure, max_age=12 * 3600)
        user = {"id": p.uid}
    with db.tx() as c:
        if p.lang:
            c.execute("UPDATE users SET lang = ? WHERE id = ?", (p.lang, user["id"]))
        if p.numerals:
            c.execute("UPDATE users SET numerals = ? WHERE id = ?", (p.numerals, user["id"]))
    return resp


def _meta():
    with db.ro() as c:
        return {
            "buildings": db.rows(c.execute("SELECT * FROM buildings")),
            "floors": db.rows(c.execute("SELECT * FROM floors ORDER BY building_id, level")),
            "users": db.rows(c.execute("SELECT id, name, name_ar, role, dept FROM users ORDER BY id")),
            "rules": db.rules(c),
            "equipment": db.EQUIPMENT,
        }


@app.get("/api/meta")
def meta():
    # Buildings, floors and rules change rarely: cache for 30 seconds; edits clear the cache.
    return {**hd.cache.get_or_set("meta", 30, _meta), "now": int(time.time())}


@app.get("/api/floors/{floor_id}/live")
def floor_live(floor_id: int, at: int | None = None, until: int | None = None):
    now = at or int(time.time())
    end = until or now + 1800
    if end <= now or end - now > 86400:
        raise HTTPException(400, "The time window must be between 1 second and 24 hours")
    with db.ro() as c:
        floor = c.execute("SELECT * FROM floors WHERE id = ?", (floor_id,)).fetchone()
        if not floor:
            raise HTTPException(404, "No such floor")
        r = db.rules(c)
        rooms = []
        for row in c.execute("SELECT * FROM rooms WHERE floor_id = ? ORDER BY id", (floor_id,)).fetchall():
            room = room_row(row)
            room.update(room_state(c, room, now, r))
            room["available"] = not c.execute(
                "SELECT 1 FROM bookings WHERE kind='room' AND resource_id=? AND status IN ('pending','confirmed','checked_in')"
                ' AND start < ? AND "end" > ?', (room["id"], end, now)).fetchone() and room["state"] != "closed"
            rooms.append(room)
        # one query for every desk booking on the floor, instead of one per desk
        taken = {}
        for b in c.execute(
                "SELECT b.resource_id, b.id, b.status, b.user_id, u.name, u.name_ar, u.dept FROM bookings b"
                " JOIN users u ON u.id = b.user_id JOIN desks d ON d.id = b.resource_id"
                " WHERE b.kind='desk' AND d.floor_id = ? AND b.status IN ('pending','confirmed','checked_in')"
                ' AND b.start < ? AND b."end" > ? ORDER BY b.start', (floor_id, end, now)):
            taken.setdefault(b["resource_id"], {k: b[k] for k in ("id", "status", "user_id", "name", "name_ar", "dept")})
        desks = []
        for row in c.execute("SELECT * FROM desks WHERE floor_id = ? ORDER BY id", (floor_id,)).fetchall():
            d = dict(row)
            d["features"] = json.loads(d["features"])
            d["booking"] = taken.get(d["id"])
            desks.append(d)
        return {"floor": dict(floor), "rooms": rooms, "desks": desks, "now": now}


@app.get("/api/rooms/search")
def search_rooms(start: int, end: int, capacity: int = 1, equipment: str = "", building: int | None = None,
                 user: dict = Depends(current_user)):
    if end <= start or end - start > 86400:
        raise HTTPException(400, "Search a window of up to 24 hours")
    if not 1 <= capacity <= 500 or len(equipment) > 200:
        raise HTTPException(400, "Invalid search")
    need = [e for e in equipment.split(",") if e]
    with db.ro() as c:
        q = ("SELECT r.*, f.name AS floor, f.name_ar AS floor_ar, f.building_id FROM rooms r JOIN floors f ON f.id = r.floor_id"
             " WHERE r.active = 1 AND r.capacity >= ?")
        args: list = [capacity]
        if building:
            q += " AND f.building_id = ?"
            args.append(building)
        busy = {r[0] for r in c.execute(
            "SELECT DISTINCT resource_id FROM bookings WHERE kind='room' AND status IN ('pending','confirmed','checked_in')"
            ' AND start < ? AND "end" > ?', (end, start))}
        out = []
        for row in c.execute(q + " ORDER BY r.capacity, r.name", args).fetchall():
            room = room_row(row)
            if not all(e in room["equipment"] for e in need):
                continue
            if room["id"] in busy:
                continue
            room["favourite"] = room["id"] in user["favourites"]
            # "fit" score: smallest room that fits, favourites first
            room["score"] = (0 if room["favourite"] else 1, room["capacity"] - capacity)
            out.append(room)
        out.sort(key=lambda r: r["score"])
        return out


class BookingIn(BaseModel):
    kind: str = Field(pattern="^(room|desk)$")
    resource_id: int
    start: int
    end: int
    title: str = Field(default="", max_length=120)
    attendees: int = Field(default=1, ge=1, le=500)
    services: list[str] = Field(default=[], max_length=10)
    repeat: str = Field(default="none", pattern="^(none|daily|weekly)$")
    count: int = Field(default=1, ge=1, le=12)


@app.post("/api/bookings")
def create_booking(b: BookingIn, user: dict = Depends(current_user)):
    created, skipped = [], []
    series = "".join(random.choices(string.ascii_lowercase, k=8)) if b.repeat != "none" else None
    step = {"none": 0, "daily": 86400, "weekly": 7 * 86400}[b.repeat]
    n = b.count if b.repeat != "none" else 1
    for i in range(n):
        s, e = b.start + i * step, b.end + i * step
        try:
            with db.tx() as c:
                created.append(insert_booking(c, kind=b.kind, resource_id=b.resource_id, user=user, start=s, end=e,
                                              title=b.title, attendees=b.attendees, services=b.services, series=series))
        except HTTPException as ex:
            if i == 0:
                raise
            skipped.append({"start": s, "reason": ex.detail})
    with db.ro() as c:
        status = c.execute("SELECT status FROM bookings WHERE id = ?", (created[0],)).fetchone()["status"]
    return {"ids": created, "skipped": skipped, "status": status}


@app.post("/api/quickbook")
def quick_book(minutes: int = 30, capacity: int = 1, user: dict = Depends(current_user)):
    """Book the smallest free room that fits, starting now. One tap from the home screen."""
    if not 15 <= minutes <= 240 or not 1 <= capacity <= 500:
        raise HTTPException(400, "Quick booking is 15 to 240 minutes")
    now = int(time.time())
    start = now - now % 60
    rooms = search_rooms(start, start + minutes * 60, capacity, "", None, user)
    for room in rooms:
        if room["requires_approval"]:
            continue
        try:
            with db.tx() as c:
                bid = insert_booking(c, kind="room", resource_id=room["id"], user=user, start=start,
                                     end=start + minutes * 60, title="Quick booking", attendees=capacity,
                                     status="checked_in", source="quick")
            return {"id": bid, "room": room}
        except HTTPException:
            continue
    raise HTTPException(409, "No room is free right now")


@app.get("/api/bookings/mine")
def my_bookings(user: dict = Depends(current_user)):
    now = int(time.time())
    with db.ro() as c:
        rows = db.rows(c.execute(
            "SELECT b.*, CASE b.kind WHEN 'room' THEN r.name ELSE d.label END AS place,"
            " CASE b.kind WHEN 'room' THEN r.name_ar ELSE d.label END AS place_ar,"
            " COALESCE(rf.name, df.name) AS floor, COALESCE(rf.name_ar, df.name_ar) AS floor_ar"
            " FROM bookings b LEFT JOIN rooms r ON b.kind='room' AND r.id = b.resource_id"
            " LEFT JOIN floors rf ON rf.id = r.floor_id"
            " LEFT JOIN desks d ON b.kind='desk' AND d.id = b.resource_id LEFT JOIN floors df ON df.id = d.floor_id"
            ' WHERE b.user_id = ? AND (b."end" > ? OR b.id IN (SELECT id FROM bookings WHERE user_id = ? AND "end" <= ?'
            ' ORDER BY start DESC LIMIT 15)) ORDER BY b.start LIMIT 100', (user["id"], now, user["id"], now)))
        for r in rows:
            r["services"] = json.loads(r["services"])
        stats = c.execute(
            "SELECT COUNT(*) n, SUM(status='released') ns FROM bookings WHERE user_id = ? AND start > ?",
            (user["id"], now - 30 * 86400)).fetchone()
        return {"bookings": rows, "stats": {"total": stats["n"], "no_shows": stats["ns"] or 0}, "now": now,
                "window": db.rules(c)["checkin_window_min"]}


def _act(bid: int, user: dict, action: str, minutes: int = 15) -> dict:
    now = int(time.time())
    with db.tx() as c:
        b = own_booking(c, bid, user)
        r = db.rules(c)
        if action == "checkin":
            if b["status"] != "confirmed":
                raise HTTPException(400, "This booking cannot be checked in")
            if not (b["start"] - r["checkin_window_min"] * 60 <= now <= b["end"]):
                raise HTTPException(400, "Check-in opens shortly before the start time")
            c.execute("UPDATE bookings SET status='checked_in', checked_in_at=? WHERE id=?", (now, bid))
        elif action == "cancel":
            if b["status"] not in ACTIVE:
                raise HTTPException(400, "Already closed")
            c.execute("UPDATE bookings SET status='cancelled' WHERE id=?", (bid,))
        elif action == "end":
            if b["status"] not in ("checked_in", "confirmed"):
                raise HTTPException(400, "Nothing to end")
            c.execute('UPDATE bookings SET status=\'ended\', "end"=? WHERE id=?', (max(now, b["start"] + 60), bid))
        elif action == "extend":
            try:
                c.execute('UPDATE bookings SET "end" = "end" + ? WHERE id=?', (minutes * 60, bid))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "The next meeting starts before then")
        db.audit(c, user["email"], action, f"booking:{bid}", {"minutes": minutes} if action == "extend" else {})
        return dict(c.execute("SELECT * FROM bookings WHERE id=?", (bid,)).fetchone())


@app.post("/api/bookings/{bid}/{action}")
def booking_action(bid: int, action: str, minutes: int = 15, user: dict = Depends(current_user)):
    if action not in ("checkin", "cancel", "end", "extend"):
        raise HTTPException(404)
    if not 5 <= minutes <= 240:
        raise HTTPException(400, "Extend by 5 to 240 minutes")
    return _act(bid, user, action, minutes)


@app.post("/api/checkin/{kind}/{rid}")
def qr_checkin(kind: str, rid: int, user: dict = Depends(current_user)):
    """QR sticker check-in: finds your booking on this room or desk that is open for check-in."""
    if kind not in ("room", "desk"):
        raise HTTPException(404)
    now = int(time.time())
    with db.ro() as c:
        w = db.rules(c)["checkin_window_min"] * 60
        b = c.execute("SELECT id FROM bookings WHERE kind=? AND resource_id=? AND user_id=? AND status='confirmed'"
                      ' AND start - ? <= ? AND "end" > ? ORDER BY start LIMIT 1', (kind, rid, user["id"], w, now, now)).fetchone()
    if not b:
        raise HTTPException(404, "You have no booking here to check in right now")
    return _act(b["id"], user, "checkin")


@app.post("/api/favourites/{room_id}")
def toggle_fav(room_id: int, user: dict = Depends(current_user)):
    favs = set(user["favourites"])
    favs ^= {room_id}
    with db.tx() as c:
        c.execute("UPDATE users SET favourites=? WHERE id=?", (json.dumps(sorted(favs)), user["id"]))
    return {"favourites": sorted(favs)}


@app.get("/api/people")
def people(q: str = "", limit: int = 100, offset: int = 0, user: dict = Depends(current_user)):
    if len(q) > 60 or not 1 <= limit <= 200 or offset < 0:
        raise HTTPException(400, "Invalid search")
    now = int(time.time())
    like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    with db.ro() as c:
        rows = db.rows(c.execute(
            "SELECT id, name, name_ar, dept, role FROM users WHERE name LIKE ? ESCAPE '\\' OR name_ar LIKE ? ESCAPE '\\'"
            " OR dept LIKE ? ESCAPE '\\' ORDER BY name LIMIT ? OFFSET ?", (like, like, like, limit, offset)))
        ids = [p["id"] for p in rows] or [0]
        marks = ",".join("?" * len(ids))
        # two queries for the whole page of people, instead of two per person
        desks = {r["user_id"]: {k: r[k] for k in ("label", "zone", "floor_id", "floor", "floor_ar", "status")} for r in c.execute(
            "SELECT b.user_id, d.label, d.zone, d.floor_id, f.name floor, f.name_ar floor_ar, b.status FROM bookings b"
            " JOIN desks d ON d.id=b.resource_id JOIN floors f ON f.id=d.floor_id WHERE b.kind='desk'"
            f" AND b.user_id IN ({marks}) AND b.status IN ('confirmed','checked_in') AND b.start <= ? AND b.\"end\" > ?",
            (*ids, now + 3600, now))}
        meets = {r["user_id"]: {k: r[k] for k in ("name", "name_ar", "end")} for r in c.execute(
            "SELECT b.user_id, r.name, r.name_ar, b.\"end\" FROM bookings b JOIN rooms r ON r.id=b.resource_id WHERE b.kind='room'"
            f" AND b.user_id IN ({marks}) AND b.status='checked_in' AND b.start <= ? AND b.\"end\" > ?", (*ids, now, now))}
        for p in rows:
            p["desk"] = desks.get(p["id"])
            p["meeting"] = meets.get(p["id"])
        return rows


class VisitorIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    company: str = Field(default="", max_length=80)
    arrive: int


@app.get("/api/visitors")
def visitors(limit: int = 100, offset: int = 0, user: dict = Depends(current_user)):
    if not 1 <= limit <= 500 or offset < 0:
        raise HTTPException(400, "Invalid page")
    with db.ro() as c:
        q = "SELECT v.*, u.name host FROM visitors v JOIN users u ON u.id = v.host_id"
        if user["role"] == "staff":
            return db.rows(c.execute(q + " WHERE host_id = ? ORDER BY arrive DESC LIMIT ? OFFSET ?", (user["id"], limit, offset)))
        return db.rows(c.execute(q + " ORDER BY arrive DESC LIMIT ? OFFSET ?", (limit, offset)))


@app.post("/api/visitors")
def add_visitor(v: VisitorIn, user: dict = Depends(current_user)):
    now = int(time.time())
    if not now - 86400 <= v.arrive <= now + 90 * 86400:
        raise HTTPException(400, "Arrival must be within the next 90 days")
    code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
    with db.tx() as c:
        c.execute("INSERT INTO visitors (host_id, name, company, arrive, code) VALUES (?,?,?,?,?)",
                  (user["id"], v.name, v.company, v.arrive, code))
        db.audit(c, user["email"], "visitor_invite", "visitor", {"name": v.name, "arrive": v.arrive})
    return {"code": code}


class IssueIn(BaseModel):
    room_id: int
    kind: str = Field(pattern="^(screen|video|cleaning|temperature|furniture|other)$")
    note: str = Field(default="", max_length=300)


@app.post("/api/issues")
def add_issue(i: IssueIn, request: Request):
    user = current_user(request)
    with db.tx() as c:
        if not c.execute("SELECT 1 FROM rooms WHERE id = ?", (i.room_id,)).fetchone():
            raise HTTPException(404, "No such room")
        c.execute("INSERT INTO issues (room_id, user_id, kind, note, created_at) VALUES (?,?,?,?,?)",
                  (i.room_id, user["id"], i.kind, i.note[:300], int(time.time())))
        db.audit(c, user["email"], "issue_report", f"room:{i.room_id}", {"kind": i.kind})
    return {"ok": True}


# --------------------------------------------------------------------------- door panel API

def panel_payload(c, room_id: int) -> dict:
    now = int(time.time())
    row = c.execute("SELECT r.*, f.name floor, f.name_ar floor_ar FROM rooms r JOIN floors f ON f.id=r.floor_id WHERE r.id=?",
                    (room_id,)).fetchone()
    if not row:
        raise HTTPException(404, "No such room")
    room = room_row(row)
    r = db.rules(c)
    st = room_state(c, room, now, r)
    tz = tz_of_floor(c, room["floor_id"])
    d0, d1 = day_bounds(tz, now)
    today = db.rows(c.execute(
        'SELECT b.id, b.title, b.start, b."end", b.status, b.attendees, u.name host, u.name_ar host_ar FROM bookings b'
        " JOIN users u ON u.id=b.user_id WHERE b.kind='room' AND b.resource_id=? AND b.status IN ('pending','confirmed','checked_in','ended')"
        ' AND b.start < ? AND b."end" > ? ORDER BY b.start', (room_id, d1, d0)))
    c.execute("UPDATE panels SET last_seen=? WHERE room_id=?", (now, room_id))
    return {"room": room, **st, "today": today, "now": now, "rules": r, "tz": str(tz),
            "day": [d0 + r["hours_start"] * 3600, d0 + r["hours_end"] * 3600]}


PANEL_USER = {"id": 0, "email": "door-panel", "role": "manager", "favourites": []}


def panel_device(request: Request) -> None:
    """Door panels are devices, not people. When DIWAN_PANEL_TOKEN is set, each must present it."""
    if hd.PANEL_TOKEN and not secrets.compare_digest(request.headers.get("x-panel-token", ""), hd.PANEL_TOKEN):
        raise HTTPException(401, "Unknown door panel")


@app.get("/api/panel/{room_id}", dependencies=[Depends(panel_device)])
def panel_get(room_id: int):
    with db.tx() as c:
        return panel_payload(c, room_id)


@app.post("/api/panel/{room_id}/{action}", dependencies=[Depends(panel_device)])
def panel_action(room_id: int, action: str, minutes: int = 30):
    if action not in ("walkin", "checkin", "extend", "end"):
        raise HTTPException(404)
    if not 5 <= minutes <= 240:
        raise HTTPException(400, "5 to 240 minutes")
    now = int(time.time())
    with db.tx() as c:
        st = panel_payload(c, room_id)
        cur = st["current"]
        actor = f"panel:{room_id}"
        if action == "walkin":
            if st["state"] not in ("free", "soon"):
                raise HTTPException(409, "Room is not free")
            end = now + minutes * 60
            if st["free_until"]:
                end = min(end, st["free_until"])
            host = c.execute("SELECT * FROM users WHERE id = 1").fetchone()
            insert_booking(c, kind="room", resource_id=room_id, user={**dict(host), "role": "admin"}, start=now, end=end,
                           title="Walk-in", status="checked_in", source="panel")
        elif action == "checkin" and cur and cur["status"] == "confirmed":
            c.execute("UPDATE bookings SET status='checked_in', checked_in_at=? WHERE id=?", (now, cur["id"]))
        elif action == "extend" and cur:
            try:
                c.execute('UPDATE bookings SET "end" = "end" + ? WHERE id=?', (minutes * 60, cur["id"]))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "The next meeting starts before then")
        elif action == "end" and cur:
            c.execute('UPDATE bookings SET status=\'ended\', "end"=? WHERE id=?', (max(now, cur["start"] + 60), cur["id"]))
        else:
            raise HTTPException(400, "Nothing to do")
        db.audit(c, actor, f"panel_{action}", f"room:{room_id}", {"minutes": minutes})
        return panel_payload(c, room_id)


# --------------------------------------------------------------------------- admin console API

@app.get("/api/admin/overview")
def overview(user: dict = Depends(manager_up)):
    now = int(time.time())
    with db.ro() as c:
        r = db.rules(c)
        states: dict[str, int] = {}
        for row in c.execute("SELECT * FROM rooms").fetchall():
            s = room_state(c, room_row(row), now, r)["state"]
            states[s] = states.get(s, 0) + 1
        desks_total = c.execute("SELECT COUNT(*) FROM desks WHERE active=1").fetchone()[0]
        desks_taken = c.execute(
            "SELECT COUNT(DISTINCT resource_id) FROM bookings WHERE kind='desk' AND status IN ('confirmed','checked_in')"
            ' AND start <= ? AND "end" > ?', (now, now)).fetchone()[0]
        since = now - 14 * 86400
        tot = c.execute("SELECT COUNT(*) n, SUM(status='released') ns FROM bookings WHERE kind='room' AND start > ? AND start < ?"
                        " AND status IN ('ended','released','checked_in')", (since, now)).fetchone()
        return {
            "rooms": states,
            "rooms_total": sum(states.values()),
            "desks": {"total": desks_total, "taken": desks_taken},
            "no_show_rate": round((tot["ns"] or 0) / tot["n"], 3) if tot["n"] else 0,
            "bookings_14d": tot["n"],
            "pending": c.execute("SELECT COUNT(*) FROM bookings WHERE status='pending'").fetchone()[0],
            "issues": c.execute("SELECT COUNT(*) FROM issues WHERE status='open'").fetchone()[0],
            "panels_offline": c.execute("SELECT COUNT(*) FROM panels WHERE last_seen < ?", (now - 120,)).fetchone()[0],
            "visitors_today": c.execute("SELECT COUNT(*) FROM visitors WHERE arrive BETWEEN ? AND ?", (now - 43200, now + 43200)).fetchone()[0],
            "released_saved_hours": round(c.execute(
                "SELECT COALESCE(SUM(\"end\" - start), 0) FROM bookings WHERE status='released' AND start > ?", (since,)).fetchone()[0] / 3600, 1),
        }


@app.get("/api/admin/report")
def report(days: int = 14, user: dict = Depends(manager_up)):
    if not 1 <= days <= 90:
        raise HTTPException(400, "Report on 1 to 90 days")
    now = int(time.time())
    since = now - days * 86400
    with db.ro() as c:
        hours = db.rules(c)
        tz = ZoneInfo("Asia/Kolkata")
        span = (hours["hours_end"] - hours["hours_start"]) * 3600
        workdays = sum(1 for d in range(days) if datetime.fromtimestamp(now - d * 86400, tz).weekday() < 5) or 1
        per_room = []
        for r in c.execute("SELECT r.id, r.name, r.name_ar, r.capacity, f.name floor FROM rooms r JOIN floors f ON f.id=r.floor_id ORDER BY r.id"):
            row = c.execute(
                'SELECT COALESCE(SUM(CASE WHEN status IN (\'ended\',\'checked_in\') THEN MIN("end", ?) - start END),0) used,'
                " SUM(status='released') ns, COUNT(*) n, AVG(attendees) att FROM bookings WHERE kind='room' AND resource_id=?"
                " AND start > ? AND start < ? AND status IN ('ended','released','checked_in')",
                (now, r["id"], since, now)).fetchone()
            per_room.append({**dict(r), "utilisation": round(row["used"] / (span * workdays), 3), "bookings": row["n"],
                             "no_shows": row["ns"] or 0, "avg_attendees": round(row["att"] or 0, 1),
                             "fit": round((row["att"] or 0) / r["capacity"], 2)})
        heat = [[0] * 24 for _ in range(7)]
        for b in c.execute("SELECT start, \"end\" FROM bookings WHERE kind='room' AND status IN ('ended','checked_in') AND start > ?", (since,)):
            t = b["start"]
            while t < b["end"]:
                d = datetime.fromtimestamp(t, tz)
                heat[d.weekday()][d.hour] += 1
                t += 1800
        return {"rooms": per_room, "heatmap": heat, "days": days, "hours": [hours["hours_start"], hours["hours_end"]]}


@app.get("/api/admin/export.csv")
def export_csv(user: dict = Depends(manager_up)):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "kind", "resource_id", "user", "title", "start_utc", "end_utc", "status", "attendees", "source"])
    with db.ro() as c:
        for b in c.execute('SELECT b.*, u.email FROM bookings b JOIN users u ON u.id=b.user_id ORDER BY b.start DESC LIMIT 5000'):
            w.writerow([b["id"], b["kind"], b["resource_id"], b["email"], b["title"],
                        datetime.utcfromtimestamp(b["start"]).isoformat(), datetime.utcfromtimestamp(b["end"]).isoformat(),
                        b["status"], b["attendees"], b["source"]])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=diwan-bookings.csv"})


@app.get("/api/admin/approvals")
def approvals(user: dict = Depends(manager_up)):
    with db.ro() as c:
        return db.rows(c.execute(
            'SELECT b.*, r.name room, r.capacity, u.name host, u.dept FROM bookings b JOIN rooms r ON r.id=b.resource_id'
            " JOIN users u ON u.id=b.user_id WHERE b.status='pending' ORDER BY b.start"))


@app.post("/api/admin/approvals/{bid}/{decision}")
def decide(bid: int, decision: str, user: dict = Depends(manager_up)):
    if decision not in ("approve", "reject"):
        raise HTTPException(404)
    with db.tx() as c:
        b = c.execute("SELECT * FROM bookings WHERE id=? AND status='pending'", (bid,)).fetchone()
        if not b:
            raise HTTPException(404, "Nothing pending")
        c.execute("UPDATE bookings SET status=? WHERE id=?", ("confirmed" if decision == "approve" else "rejected", bid))
        db.audit(c, user["email"], decision, f"booking:{bid}", {})
    return {"ok": True}


@app.get("/api/admin/rules")
def get_rules(user: dict = Depends(manager_up)):
    with db.ro() as c:
        return db.rules(c)


RULE_BOUNDS = {"checkin_window_min": (1, 60), "max_duration_min": (15, 1440), "advance_days": (1, 365),
               "hours_start": (0, 23), "hours_end": (1, 24), "soon_min": (0, 120), "approval_capacity": (1, 500),
               "desk_checkin_required": (0, 1)}


@app.put("/api/admin/rules")
def put_rules(new: dict[str, int], user: dict = Depends(admin_only)):
    for k, v in new.items():
        lo, hi = RULE_BOUNDS.get(k, (None, None))
        if lo is None or not lo <= v <= hi:
            raise HTTPException(400, f"Invalid value for {k}")
    with db.tx() as c:
        old = db.rules(c)
        changed = {k: [old[k], v] for k, v in new.items() if k in old and old[k] != v}
        for k, (_, v) in changed.items():
            c.execute("UPDATE rules SET value=? WHERE key=?", (str(int(v)), k))
        if changed:
            db.audit(c, user["email"], "rules_change", "rules", changed)
            hd.cache.clear()
        return db.rules(c)


class RoomPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    name_ar: str | None = Field(default=None, max_length=60)
    capacity: int | None = Field(default=None, ge=1, le=500)
    equipment: list[str] | None = Field(default=None, max_length=10)
    x: int | None = Field(default=None, ge=0, le=5000)
    y: int | None = Field(default=None, ge=0, le=5000)
    w: int | None = Field(default=None, ge=40)
    h: int | None = Field(default=None, ge=40)
    requires_approval: bool | None = None
    active: bool | None = None
    panel_lang: str | None = Field(default=None, pattern="^(en|ar)$")


@app.put("/api/admin/rooms/{room_id}")
def patch_room(room_id: int, p: RoomPatch, user: dict = Depends(admin_only)):
    data = p.model_dump(exclude_none=True)
    if "equipment" in data:
        data["equipment"] = json.dumps(data["equipment"])
    if not data:
        raise HTTPException(400, "Nothing to change")
    if "equipment" in p.model_dump(exclude_none=True) and not set(p.equipment or []) <= set(db.EQUIPMENT):
        raise HTTPException(400, "Unknown equipment")
    with db.tx() as c:
        if not c.execute("SELECT 1 FROM rooms WHERE id=?", (room_id,)).fetchone():
            raise HTTPException(404, "No such room")
        c.execute(f"UPDATE rooms SET {', '.join(f'{k}=?' for k in data)} WHERE id=?", (*data.values(), room_id))
        db.audit(c, user["email"], "room_update", f"room:{room_id}", {k: v for k, v in data.items()})
        return room_row(c.execute("SELECT * FROM rooms WHERE id=?", (room_id,)).fetchone())


class RoomNew(BaseModel):
    floor_id: int
    name: str = Field(min_length=1, max_length=60)
    name_ar: str = Field(default="", max_length=60)
    capacity: int = Field(ge=1, le=500)
    x: int = 400
    y: int = 400
    w: int = 140
    h: int = 110


@app.post("/api/admin/rooms")
def new_room(p: RoomNew, user: dict = Depends(admin_only)):
    with db.tx() as c:
        cur = c.execute("INSERT INTO rooms (floor_id, name, name_ar, capacity, x, y, w, h) VALUES (?,?,?,?,?,?,?,?)",
                        (p.floor_id, p.name, p.name_ar or p.name, p.capacity, p.x, p.y, p.w, p.h))
        c.execute("INSERT INTO panels (room_id, name, last_seen, battery) VALUES (?,?,NULL,100)", (cur.lastrowid, f"Panel {p.name}"))
        db.audit(c, user["email"], "room_create", f"room:{cur.lastrowid}", p.model_dump())
        return {"id": cur.lastrowid}


class DeskPatch(BaseModel):
    x: int | None = Field(default=None, ge=0, le=5000)
    y: int | None = Field(default=None, ge=0, le=5000)
    active: bool | None = None


@app.put("/api/admin/desks/{desk_id}")
def patch_desk(desk_id: int, p: DeskPatch, user: dict = Depends(admin_only)):
    data = p.model_dump(exclude_none=True)
    if not data:
        raise HTTPException(400, "Nothing to change")
    with db.tx() as c:
        c.execute(f"UPDATE desks SET {', '.join(f'{k}=?' for k in data)} WHERE id=?", (*data.values(), desk_id))
        db.audit(c, user["email"], "desk_update", f"desk:{desk_id}", data)
    return {"ok": True}


@app.get("/api/admin/panels")
def panels(user: dict = Depends(manager_up)):
    now = int(time.time())
    with db.ro() as c:
        rows = db.rows(c.execute(
            "SELECT p.*, r.name room, r.panel_lang, f.name floor FROM panels p JOIN rooms r ON r.id=p.room_id JOIN floors f ON f.id=r.floor_id ORDER BY p.id"))
    for r in rows:
        r["online"] = bool(r["last_seen"] and now - r["last_seen"] < 120)
    return rows


@app.get("/api/admin/issues")
def issues(limit: int = 200, offset: int = 0, user: dict = Depends(manager_up)):
    if not 1 <= limit <= 500 or offset < 0:
        raise HTTPException(400, "Invalid page")
    with db.ro() as c:
        return db.rows(c.execute(
            "SELECT i.*, r.name room, u.name reporter FROM issues i LEFT JOIN rooms r ON r.id=i.room_id LEFT JOIN users u ON u.id=i.user_id"
            " ORDER BY i.status='resolved', i.created_at DESC LIMIT ? OFFSET ?", (limit, offset)))


@app.post("/api/admin/issues/{iid}/resolve")
def resolve(iid: int, user: dict = Depends(manager_up)):
    with db.tx() as c:
        c.execute("UPDATE issues SET status='resolved' WHERE id=?", (iid,))
        db.audit(c, user["email"], "issue_resolve", f"issue:{iid}", {})
    return {"ok": True}


@app.post("/api/admin/visitors/{vid}/arrive")
def visitor_arrive(vid: int, user: dict = Depends(manager_up)):
    with db.tx() as c:
        c.execute("UPDATE visitors SET status='arrived' WHERE id=?", (vid,))
        db.audit(c, user["email"], "visitor_arrive", f"visitor:{vid}", {})
    return {"ok": True}


@app.get("/api/admin/audit")
def audit_log(limit: int = 200, before: int | None = None, user: dict = Depends(manager_up)):
    """Newest first. Pass ?before=<id> with the last id you have to read the next page."""
    if not 1 <= limit <= 1000:
        raise HTTPException(400, "Invalid page")
    with db.ro() as c:
        rows = db.rows(c.execute("SELECT * FROM audit WHERE id < ? ORDER BY id DESC LIMIT ?", (before or 2**62, limit)))
        return {"rows": rows, "next_before": rows[-1]["id"] if len(rows) == limit else None, "verify": db.verify_audit(c)}


@app.get("/api/qr.svg")
def qr_svg(data: str):
    import qrcode
    import qrcode.image.svg

    if not data or len(data) > 300:
        raise HTTPException(400, "Invalid QR content")
    img = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return Response(buf.getvalue(), media_type="image/svg+xml")
