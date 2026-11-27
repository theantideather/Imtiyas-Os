"""Diwan: rooms, desks, door panels, Beacon units and an admin console, in one FastAPI app."""
from __future__ import annotations

import asyncio
import csv
import io
import json
import random
import re
import sqlite3
import string
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from . import db

HERE = Path(__file__).resolve().parent
app = FastAPI(title="Diwan", version="0.1.0", docs_url="/api/docs", redoc_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")

ACTIVE = db.ACTIVE


# --------------------------------------------------------------------------- lifecycle

@app.on_event("startup")
async def _startup() -> None:
    db.init()

    async def sweeper():
        while True:
            try:
                sweep()
            except Exception:  # never let the sweeper die
                pass
            await asyncio.sleep(30)

    asyncio.get_event_loop().create_task(sweeper())


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; media-src 'self'; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self'; frame-ancestors 'none'"
    )
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "same-origin"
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
    uid = request.cookies.get("uid") or "1"
    with db.ro() as c:
        u = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        if not u:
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
    "/beacon": "beacon_pick.html",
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


@app.get("/beacon/{room_id}", response_class=HTMLResponse, include_in_schema=False)
async def beacon_page(request: Request, room_id: int):
    return templates.TemplateResponse(request, "beacon.html", {"room_id": room_id})


@app.get("/c/{kind}/{rid}", response_class=HTMLResponse, include_in_schema=False)
async def qr_checkin_page(request: Request, kind: str, rid: int):
    return templates.TemplateResponse(request, "checkin.html", {"kind": kind, "rid": rid, "user": current_user(request)})


# --------------------------------------------------------------------------- shared API

@app.get("/api/health")
def health():
    with db.ro() as c:
        last = c.execute("SELECT MAX(last_seen) FROM panels").fetchone()[0]
        offline = c.execute("SELECT COUNT(*) FROM panels WHERE last_seen < ?", (int(time.time()) - 120,)).fetchone()[0]
    return {"app": "ok", "database": "ok", "scheduler": "ok", "panels_offline": offline, "last_panel_seen": last}


@app.get("/api/me")
def me(user: dict = Depends(current_user)):
    return user


class Prefs(BaseModel):
    uid: int | None = None
    lang: str | None = Field(default=None, pattern="^(en|ar)$")
    numerals: str | None = Field(default=None, pattern="^(latn|arab)$")


@app.post("/api/me")
def set_me(p: Prefs, request: Request):
    user = current_user(request)
    resp = JSONResponse({"ok": True})
    if p.uid:
        resp.set_cookie("uid", str(p.uid), httponly=True, samesite="lax")
        user = {"id": p.uid}
    with db.tx() as c:
        if p.lang:
            c.execute("UPDATE users SET lang = ? WHERE id = ?", (p.lang, user["id"]))
        if p.numerals:
            c.execute("UPDATE users SET numerals = ? WHERE id = ?", (p.numerals, user["id"]))
    return resp


@app.get("/api/meta")
def meta():
    with db.ro() as c:
        return {
            "buildings": db.rows(c.execute("SELECT * FROM buildings")),
            "floors": db.rows(c.execute("SELECT * FROM floors ORDER BY building_id, level")),
            "users": db.rows(c.execute("SELECT id, name, name_ar, role, dept FROM users ORDER BY id")),
            "rules": db.rules(c),
            "equipment": db.EQUIPMENT,
            "now": int(time.time()),
        }


@app.get("/api/floors/{floor_id}/live")
def floor_live(floor_id: int, at: int | None = None, until: int | None = None):
    now = at or int(time.time())
    end = until or now + 1800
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
        desks = []
        for row in c.execute("SELECT * FROM desks WHERE floor_id = ? ORDER BY id", (floor_id,)).fetchall():
            d = dict(row)
            d["features"] = json.loads(d["features"])
            b = c.execute(
                "SELECT b.id, b.status, b.user_id, u.name, u.name_ar, u.dept FROM bookings b JOIN users u ON u.id = b.user_id"
                " WHERE b.kind='desk' AND b.resource_id=? AND b.status IN ('pending','confirmed','checked_in')"
                ' AND b.start < ? AND b."end" > ?', (d["id"], end, now)).fetchone()
            d["booking"] = dict(b) if b else None
            desks.append(d)
        return {"floor": dict(floor), "rooms": rooms, "desks": desks, "now": now}


@app.get("/api/rooms/search")
def search_rooms(start: int, end: int, capacity: int = 1, equipment: str = "", building: int | None = None,
                 user: dict = Depends(current_user)):
    need = [e for e in equipment.split(",") if e]
    with db.ro() as c:
        q = ("SELECT r.*, f.name AS floor, f.name_ar AS floor_ar, f.building_id FROM rooms r JOIN floors f ON f.id = r.floor_id"
             " WHERE r.active = 1 AND r.capacity >= ?")
        args: list = [capacity]
        if building:
            q += " AND f.building_id = ?"
            args.append(building)
        out = []
        for row in c.execute(q + " ORDER BY r.capacity, r.name", args).fetchall():
            room = room_row(row)
            if not all(e in room["equipment"] for e in need):
                continue
            clash = c.execute(
                "SELECT 1 FROM bookings WHERE kind='room' AND resource_id=? AND status IN ('pending','confirmed','checked_in')"
                ' AND start < ? AND "end" > ?', (room["id"], end, start)).fetchone()
            if clash:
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
    title: str = ""
    attendees: int = Field(default=1, ge=1, le=500)
    services: list[str] = []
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
    return _act(bid, user, action, minutes)


@app.post("/api/checkin/{kind}/{rid}")
def qr_checkin(kind: str, rid: int, user: dict = Depends(current_user)):
    """QR sticker check-in: finds your booking on this room or desk that is open for check-in."""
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
def people(q: str = ""):
    now = int(time.time())
    with db.ro() as c:
        rows = db.rows(c.execute(
            "SELECT id, name, name_ar, dept, role FROM users WHERE name LIKE ? OR name_ar LIKE ? OR dept LIKE ? ORDER BY name",
            (f"%{q}%", f"%{q}%", f"%{q}%")))
        for p in rows:
            d = c.execute(
                "SELECT d.label, d.zone, d.floor_id, f.name floor, f.name_ar floor_ar, b.status FROM bookings b JOIN desks d ON d.id=b.resource_id"
                " JOIN floors f ON f.id=d.floor_id WHERE b.kind='desk' AND b.user_id=? AND b.status IN ('confirmed','checked_in')"
                ' AND b.start <= ? AND b."end" > ?', (p["id"], now + 3600, now)).fetchone()
            m = c.execute(
                "SELECT r.name, r.name_ar, b.\"end\" FROM bookings b JOIN rooms r ON r.id=b.resource_id WHERE b.kind='room' AND b.user_id=?"
                " AND b.status='checked_in' AND b.start <= ? AND b.\"end\" > ?", (p["id"], now, now)).fetchone()
            p["desk"] = dict(d) if d else None
            p["meeting"] = dict(m) if m else None
        return rows


class VisitorIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    company: str = ""
    arrive: int


@app.get("/api/visitors")
def visitors(user: dict = Depends(current_user)):
    with db.ro() as c:
        q = "SELECT v.*, u.name host FROM visitors v JOIN users u ON u.id = v.host_id"
        if user["role"] == "staff":
            return db.rows(c.execute(q + " WHERE host_id = ? ORDER BY arrive DESC", (user["id"],)))
        return db.rows(c.execute(q + " ORDER BY arrive DESC"))


@app.post("/api/visitors")
def add_visitor(v: VisitorIn, user: dict = Depends(current_user)):
    code = "".join(random.choices("ABCDEFGHJKLMNPQRSTUVWXYZ23456789", k=4))
    with db.tx() as c:
        c.execute("INSERT INTO visitors (host_id, name, company, arrive, code) VALUES (?,?,?,?,?)",
                  (user["id"], v.name, v.company, v.arrive, code))
        db.audit(c, user["email"], "visitor_invite", "visitor", {"name": v.name, "arrive": v.arrive})
    return {"code": code}


class IssueIn(BaseModel):
    room_id: int
    kind: str = Field(pattern="^(screen|video|cleaning|temperature|furniture|other)$")
    note: str = ""


@app.post("/api/issues")
def add_issue(i: IssueIn, request: Request):
    user = current_user(request)
    with db.tx() as c:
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


@app.get("/api/panel/{room_id}")
def panel_get(room_id: int):
    with db.tx() as c:
        return panel_payload(c, room_id)


@app.post("/api/panel/{room_id}/{action}")
def panel_action(room_id: int, action: str, minutes: int = 30):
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


# --------------------------------------------------------------------------- Beacon (holographic door unit, concept)

class Presence(BaseModel):
    count: int = Field(ge=0, le=200)


@app.post("/api/beacon/{room_id}/presence")
def beacon_presence(room_id: int, p: Presence):
    """On-device sensing reports only a head count. No image ever leaves the unit.
    Someone present during check-in time checks the booking in; an empty room for 10
    minutes into a checked-in meeting ends it and frees the room."""
    now = int(time.time())
    with db.tx() as c:
        st = panel_payload(c, room_id)
        cur = st["current"]
        did = None
        if cur and cur["status"] == "confirmed" and p.count > 0:
            c.execute("UPDATE bookings SET status='checked_in', checked_in_at=? WHERE id=?", (now, cur["id"]))
            did = "auto_checkin"
        elif cur and cur["status"] == "checked_in" and p.count == 0 and now - (cur["checked_in_at"] or now) > 600:
            c.execute('UPDATE bookings SET status=\'ended\', "end"=? WHERE id=?', (now, cur["id"]))
            did = "auto_end_empty"
        if did:
            db.audit(c, f"beacon:{room_id}", did, f"booking:{cur['id']}", {"count": p.count})
        out = panel_payload(c, room_id)
        out["did"] = did
        out["count"] = p.count
        return out


class Voice(BaseModel):
    text: str = Field(max_length=200)
    lang: str = Field(default="en", pattern="^(en|ar)$")


NUM_WORDS = {"fifteen": 15, "thirty": 30, "forty five": 45, "sixty": 60, "an hour": 60, "one hour": 60,
             "half an hour": 30, "two hours": 120, "ninety": 90,
             "ربع ساعة": 15, "نصف ساعة": 30, "ساعتين": 120, "ساعة": 60}
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

SAY = {
    "en": {
        "booked": "Done. The room is yours until {t}.", "booked_plain": "Booked.",
        "extended": "Extended by {m} minutes. You now have until {t}.",
        "ended": "Meeting ended. I have freed the room for others.",
        "checked": "You are checked in. Have a good meeting.",
        "free_until": "Free now, until {t}.", "free_day": "Free for the rest of the day.",
        "busy_next": "Busy. Next booking at {t}.", "busy_until": "In use until {t}, then free.", "closed": "Closed for today.",
        "issue": "Thanks. Facilities has the report.",
        "help": "Try: book for 30 minutes, extend by 15, we're done, when is it free, or the screen is not working.",
    },
    "ar": {
        "booked": "تم. القاعة لكم حتى {t}.", "booked_plain": "تم الحجز.",
        "extended": "تم التمديد {m} دقيقة. القاعة لكم حتى {t}.",
        "ended": "انتهى الاجتماع، وأصبحت القاعة متاحة للآخرين.",
        "checked": "تم تسجيل حضوركم. اجتماعًا موفقًا.",
        "free_until": "متاحة الآن حتى {t}.", "free_day": "متاحة لبقية اليوم.",
        "busy_next": "مشغولة. الحجز التالي الساعة {t}.", "busy_until": "مشغولة حتى {t}، ثم تصبح متاحة.", "closed": "مغلقة لبقية اليوم.",
        "issue": "شكرًا. وصل البلاغ إلى فريق المرافق.",
        "help": "جرّب: احجز ٣٠ دقيقة، مدّد ١٥ دقيقة، انتهينا، متى تصبح متاحة، أو الشاشة لا تعمل.",
    },
}


def parse_minutes(t: str, default: int = 30) -> int:
    t = t.translate(AR_DIGITS)
    m = re.search(r"(\d+)\s*(min|minute|minutes|h|hour|hours|دقيقة|دقائق|ساعة|ساعات)?", t)
    if m:
        n = int(m.group(1))
        unit = m.group(2) or ""
        return n * 60 if unit.startswith("h") or unit.startswith("ساع") else n
    for w, n in NUM_WORDS.items():
        if w in t:
            return n
    return default


def _has(t: str, *words: str) -> bool:
    return any(w in t for w in words)


@app.post("/api/beacon/{room_id}/voice")
def beacon_voice(room_id: int, v: Voice):
    """A small, predictable command grammar in English and Arabic. The wake phrase is handled on the unit."""
    t = v.text.lower().strip()
    S = SAY[v.lang]
    with db.ro() as c:
        st = panel_payload(c, room_id)
    try:
        if _has(t, "book", "walk in", "use this room", "احجز", "حجز"):
            mins = min(parse_minutes(t), 120)
            st = panel_action(room_id, "walkin", mins)
            say = S["booked"].format(t=_hhmm(st["current"]["end"], st["tz"])) if st["current"] else S["booked_plain"]
        elif _has(t, "extend", "more time", "more minutes", "مدد", "مدّد", "تمديد", "وقت إضافي"):
            mins = parse_minutes(t, 15)
            st = panel_action(room_id, "extend", mins)
            say = S["extended"].format(m=mins, t=_hhmm(st["current"]["end"], st["tz"]))
        elif _has(t, "we're done", "we are done", "finish", "release", "end the", "end meeting", "انتهينا", "أنه", "إنهاء", "انتهى"):
            st = panel_action(room_id, "end")
            say = S["ended"]
        elif _has(t, "check in", "check-in", "we're here", "we are here", "وصلنا", "سجل", "سجّل"):
            st = panel_action(room_id, "checkin")
            say = S["checked"]
        elif _has(t, "next", "free", "available", "متى", "متاحة", "متاح", "التالي"):
            if st["state"] in ("free", "soon"):
                say = S["free_until"].format(t=_hhmm(st["free_until"], st["tz"])) if st["free_until"] else S["free_day"]
            elif st["next"]:
                say = S["busy_next"].format(t=_hhmm(st["next"]["start"], st["tz"]))
            elif st["current"]:
                say = S["busy_until"].format(t=_hhmm(st["current"]["end"], st["tz"]))
            else:
                say = S["closed"]
        elif _has(t, "broken", "not working", "issue", "problem", "dirty", "cold", "hot", "لا تعمل", "معطل", "مشكلة", "متسخ", "بارد", "حار"):
            kind = ("screen" if _has(t, "screen", "display", "hdmi", "الشاشة", "شاشة") else
                    "cleaning" if _has(t, "dirty", "متسخ") else
                    "temperature" if _has(t, "cold", "hot", "بارد", "حار") else "other")
            with db.tx() as c:
                c.execute("INSERT INTO issues (room_id, user_id, kind, note, created_at) VALUES (?,?,?,?,?)",
                          (room_id, None, kind, f"Voice report: {v.text[:160]}", int(time.time())))
                db.audit(c, f"beacon:{room_id}", "issue_report", f"room:{room_id}", {"kind": kind})
            say = S["issue"]
        else:
            say = S["help"]
    except HTTPException as e:
        say = str(e.detail)
        with db.ro() as c:
            st = panel_payload(c, room_id)
    st["say"] = say
    return st


def _hhmm(ts, tz):
    if not ts:
        return ""
    return datetime.fromtimestamp(ts, ZoneInfo(tz)).strftime("%H:%M")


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


@app.put("/api/admin/rules")
def put_rules(new: dict[str, int], user: dict = Depends(admin_only)):
    with db.tx() as c:
        old = db.rules(c)
        changed = {k: [old[k], v] for k, v in new.items() if k in old and old[k] != v}
        for k, (_, v) in changed.items():
            c.execute("UPDATE rules SET value=? WHERE key=?", (str(int(v)), k))
        if changed:
            db.audit(c, user["email"], "rules_change", "rules", changed)
        return db.rules(c)


class RoomPatch(BaseModel):
    name: str | None = None
    name_ar: str | None = None
    capacity: int | None = Field(default=None, ge=1, le=500)
    equipment: list[str] | None = None
    x: int | None = None
    y: int | None = None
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
    with db.tx() as c:
        c.execute(f"UPDATE rooms SET {', '.join(f'{k}=?' for k in data)} WHERE id=?", (*data.values(), room_id))
        db.audit(c, user["email"], "room_update", f"room:{room_id}", {k: v for k, v in data.items()})
        return room_row(c.execute("SELECT * FROM rooms WHERE id=?", (room_id,)).fetchone())


class RoomNew(BaseModel):
    floor_id: int
    name: str = Field(min_length=1)
    name_ar: str = ""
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
    x: int | None = None
    y: int | None = None
    active: bool | None = None


@app.put("/api/admin/desks/{desk_id}")
def patch_desk(desk_id: int, p: DeskPatch, user: dict = Depends(admin_only)):
    data = p.model_dump(exclude_none=True)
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
def issues(user: dict = Depends(manager_up)):
    with db.ro() as c:
        return db.rows(c.execute(
            "SELECT i.*, r.name room, u.name reporter FROM issues i LEFT JOIN rooms r ON r.id=i.room_id LEFT JOIN users u ON u.id=i.user_id"
            " ORDER BY i.status='resolved', i.created_at DESC"))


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
def audit_log(limit: int = 200, user: dict = Depends(manager_up)):
    with db.ro() as c:
        return {"rows": db.rows(c.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (min(limit, 1000),))),
                "verify": db.verify_audit(c)}


@app.get("/api/qr.svg")
def qr_svg(data: str):
    import qrcode
    import qrcode.image.svg

    if len(data) > 300:
        raise HTTPException(400)
    img = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return Response(buf.getvalue(), media_type="image/svg+xml")
