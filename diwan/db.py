"""SQLite storage for Diwan.

The database enforces the rules that matter most:
  * no two active bookings may overlap on the same room or desk (triggers)
  * one person cannot hold two desks at the same time (trigger)
  * the audit log is append-only and hash-chained (triggers + sha256)
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(os.environ.get("DIWAN_DB", Path(__file__).resolve().parent.parent / "data" / "diwan.db"))

ACTIVE = ("pending", "confirmed", "checked_in")

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS buildings (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, name_ar TEXT NOT NULL,
  city TEXT NOT NULL, tz TEXT NOT NULL DEFAULT 'Asia/Kolkata'
);
CREATE TABLE IF NOT EXISTS floors (
  id INTEGER PRIMARY KEY, building_id INTEGER NOT NULL REFERENCES buildings(id),
  name TEXT NOT NULL, name_ar TEXT NOT NULL, level INTEGER NOT NULL,
  width INTEGER NOT NULL DEFAULT 1000, height INTEGER NOT NULL DEFAULT 620
);
CREATE TABLE IF NOT EXISTS rooms (
  id INTEGER PRIMARY KEY, floor_id INTEGER NOT NULL REFERENCES floors(id),
  name TEXT NOT NULL, name_ar TEXT NOT NULL, capacity INTEGER NOT NULL,
  equipment TEXT NOT NULL DEFAULT '[]',
  x INTEGER NOT NULL, y INTEGER NOT NULL, w INTEGER NOT NULL, h INTEGER NOT NULL,
  requires_approval INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1,
  panel_lang TEXT NOT NULL DEFAULT 'en'
);
CREATE TABLE IF NOT EXISTS desks (
  id INTEGER PRIMARY KEY, floor_id INTEGER NOT NULL REFERENCES floors(id),
  label TEXT NOT NULL, zone TEXT NOT NULL, x INTEGER NOT NULL, y INTEGER NOT NULL,
  features TEXT NOT NULL DEFAULT '[]', active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, name_ar TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  role TEXT NOT NULL CHECK (role IN ('staff','manager','admin')),
  dept TEXT NOT NULL, lang TEXT NOT NULL DEFAULT 'en', numerals TEXT NOT NULL DEFAULT 'latn',
  favourites TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS bookings (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('room','desk')),
  resource_id INTEGER NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id),
  title TEXT NOT NULL DEFAULT '', start INTEGER NOT NULL, "end" INTEGER NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('pending','confirmed','checked_in','ended','released','cancelled','rejected')),
  attendees INTEGER NOT NULL DEFAULT 1, setup_min INTEGER NOT NULL DEFAULT 0,
  services TEXT NOT NULL DEFAULT '[]', series TEXT, source TEXT NOT NULL DEFAULT 'app',
  checked_in_at INTEGER, created_at INTEGER NOT NULL,
  CHECK ("end" > start)
);
CREATE INDEX IF NOT EXISTS ix_book_res ON bookings(kind, resource_id, start);
CREATE INDEX IF NOT EXISTS ix_book_user ON bookings(user_id, start);
CREATE INDEX IF NOT EXISTS ix_book_status_end ON bookings(status, "end");
CREATE INDEX IF NOT EXISTS ix_book_kind_start ON bookings(kind, start);

CREATE TRIGGER IF NOT EXISTS no_overlap_insert BEFORE INSERT ON bookings
WHEN NEW.status IN ('pending','confirmed','checked_in')
BEGIN
  SELECT RAISE(ABORT, 'overlap') WHERE EXISTS (
    SELECT 1 FROM bookings b WHERE b.kind = NEW.kind AND b.resource_id = NEW.resource_id
      AND b.status IN ('pending','confirmed','checked_in')
      AND b.start < NEW."end" AND NEW.start < b."end");
  SELECT RAISE(ABORT, 'one desk per person') WHERE NEW.kind = 'desk' AND EXISTS (
    SELECT 1 FROM bookings b WHERE b.kind = 'desk' AND b.user_id = NEW.user_id
      AND b.status IN ('pending','confirmed','checked_in')
      AND b.start < NEW."end" AND NEW.start < b."end");
END;

CREATE TRIGGER IF NOT EXISTS no_overlap_update BEFORE UPDATE OF start, "end", status, resource_id ON bookings
WHEN NEW.status IN ('pending','confirmed','checked_in')
BEGIN
  SELECT RAISE(ABORT, 'overlap') WHERE EXISTS (
    SELECT 1 FROM bookings b WHERE b.id <> NEW.id AND b.kind = NEW.kind AND b.resource_id = NEW.resource_id
      AND b.status IN ('pending','confirmed','checked_in')
      AND b.start < NEW."end" AND NEW.start < b."end");
END;

CREATE TABLE IF NOT EXISTS panels (
  id INTEGER PRIMARY KEY, room_id INTEGER NOT NULL UNIQUE REFERENCES rooms(id),
  name TEXT NOT NULL, last_seen INTEGER, battery INTEGER, version TEXT NOT NULL DEFAULT '1.0.0'
);
CREATE TABLE IF NOT EXISTS rules (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS issues (
  id INTEGER PRIMARY KEY, room_id INTEGER REFERENCES rooms(id), user_id INTEGER REFERENCES users(id),
  kind TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'open',
  created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS visitors (
  id INTEGER PRIMARY KEY, host_id INTEGER NOT NULL REFERENCES users(id), name TEXT NOT NULL,
  company TEXT NOT NULL DEFAULT '', arrive INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'expected',
  code TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_issues_status ON issues(status, created_at);
CREATE INDEX IF NOT EXISTS ix_visitors_host ON visitors(host_id, arrive);
CREATE INDEX IF NOT EXISTS ix_visitors_arrive ON visitors(arrive);
CREATE INDEX IF NOT EXISTS ix_desks_floor ON desks(floor_id);
CREATE INDEX IF NOT EXISTS ix_rooms_floor ON rooms(floor_id);
CREATE INDEX IF NOT EXISTS ix_panels_seen ON panels(last_seen);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
  entity TEXT NOT NULL, detail TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit
BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
"""

DEFAULT_RULES = {
    "checkin_window_min": "10",      # check in within N minutes of start, or the room is released
    "max_duration_min": "240",
    "advance_days": "30",
    "hours_start": "7",
    "hours_end": "22",
    "soon_min": "15",                # "next meeting soon" threshold for door colour
    "approval_capacity": "16",       # rooms this big need approval
    "desk_checkin_required": "1",
}

EQUIPMENT = ["screen", "video", "whiteboard", "phone", "accessible", "projector"]


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def tx():
    conn = connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


@contextmanager
def ro():
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def rows(cur) -> list[dict]:
    return [dict(r) for r in cur.fetchall()]


def rules(conn) -> dict[str, int]:
    return {r["key"]: int(r["value"]) for r in conn.execute("SELECT key, value FROM rules")}


def audit(conn, actor: str, action: str, entity: str, detail: dict | str = "") -> None:
    detail_s = detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False, sort_keys=True)
    prev = conn.execute("SELECT hash FROM audit ORDER BY id DESC LIMIT 1").fetchone()
    prev_hash = prev["hash"] if prev else "0" * 64
    ts = int(time.time())
    h = hashlib.sha256(f"{prev_hash}|{ts}|{actor}|{action}|{entity}|{detail_s}".encode()).hexdigest()
    conn.execute(
        "INSERT INTO audit (ts, actor, action, entity, detail, prev_hash, hash) VALUES (?,?,?,?,?,?,?)",
        (ts, actor, action, entity, detail_s, prev_hash, h),
    )


def verify_audit(conn) -> dict:
    prev_hash = "0" * 64
    n = 0
    for r in conn.execute("SELECT * FROM audit ORDER BY id"):
        h = hashlib.sha256(
            f"{prev_hash}|{r['ts']}|{r['actor']}|{r['action']}|{r['entity']}|{r['detail']}".encode()
        ).hexdigest()
        if r["prev_hash"] != prev_hash or r["hash"] != h:
            return {"ok": False, "broken_at": r["id"], "checked": n}
        prev_hash = h
        n += 1
    return {"ok": True, "checked": n}


# --------------------------------------------------------------------------- backup and restore

def backup(dest: str | Path) -> dict:
    """Copy the live database to `dest` with SQLite's online backup API (safe while Diwan is running)."""
    dest = Path(dest)
    if not DB_PATH.exists():
        raise FileNotFoundError(f"No Diwan database at {DB_PATH}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    src = connect()
    if not src.execute("SELECT 1 FROM sqlite_master WHERE name = 'bookings'").fetchone():
        src.close()
        raise ValueError(f"{DB_PATH} is not a Diwan database (no bookings table)")
    out = sqlite3.connect(dest)
    try:
        src.backup(out)
    finally:
        out.close()
        src.close()
    return check(dest)


def check(path: str | Path) -> dict:
    """Open a database file and report whether it is sound: integrity, row counts and the audit chain."""
    conn = sqlite3.connect(Path(path))
    conn.row_factory = sqlite3.Row
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("buildings", "floors", "rooms", "desks", "users", "bookings", "audit")}
        return {"integrity": integrity, "counts": counts, "audit": verify_audit(conn)}
    finally:
        conn.close()


def restore(src: str | Path) -> dict:
    """Replace the live database with a backup. Checks the backup first and refuses a damaged one."""
    report = check(src)
    if report["integrity"] != "ok" or not report["audit"]["ok"]:
        raise ValueError(f"Backup failed its checks: {report}")
    source = sqlite3.connect(Path(src))
    live = connect()
    try:
        source.backup(live)
    finally:
        live.close()
        source.close()
    return check(DB_PATH)


# --------------------------------------------------------------------------- seed

def init(reset: bool = False) -> None:
    if reset and DB_PATH.exists():
        for suffix in ("", "-wal", "-shm"):
            p = Path(str(DB_PATH) + suffix)
            if p.exists():
                p.unlink()
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        if conn.execute("SELECT COUNT(*) FROM buildings").fetchone()[0] == 0:
            conn.execute("BEGIN IMMEDIATE")
            _seed(conn)
            conn.execute("COMMIT")
    finally:
        conn.close()


def _seed(conn) -> None:
    rnd = random.Random(7)
    for k, v in DEFAULT_RULES.items():
        conn.execute("INSERT INTO rules VALUES (?,?)", (k, v))

    conn.execute("INSERT INTO buildings VALUES (1,'Headquarters','المقر الرئيسي','Pune','Asia/Kolkata')")
    conn.execute("INSERT INTO buildings VALUES (2,'Riverside Annex','ملحق النهر','Pune','Asia/Kolkata')")
    floors = [(1, 1, "Level 3", "الطابق ٣", 3), (2, 1, "Level 4", "الطابق ٤", 4), (3, 2, "Ground", "الأرضي", 0)]
    for f in floors:
        conn.execute("INSERT INTO floors (id, building_id, name, name_ar, level) VALUES (?,?,?,?,?)", f)

    # Rooms laid out around the perimeter of a 1000 x 620 plan.
    room_defs = [
        ("Saturn", "زحل", 4, ["screen", "whiteboard"], 30, 30, 170, 130),
        ("Neptune", "نبتون", 8, ["screen", "video"], 220, 30, 200, 130),
        ("Orion", "الجبار", 12, ["screen", "video", "whiteboard"], 440, 30, 230, 130),
        ("Atlas", "أطلس", 20, ["projector", "video", "accessible", "phone"], 690, 30, 280, 130),
        ("Focus 1", "تركيز ١", 2, ["phone"], 30, 460, 120, 130),
        ("Focus 2", "تركيز ٢", 2, ["phone", "screen"], 165, 460, 120, 130),
        ("Lyra", "القيثارة", 6, ["screen", "whiteboard", "accessible"], 690, 460, 280, 130),
    ]
    # Rooms are named after places in Oman (same naming as Diwan for iPhone)
    OMANI_ROOMS = [("Sur", "صور"), ("Sohar", "صحار"), ("Nizwa", "نزوى"), ("Al Jabal Al Akhdar", "الجبل الأخضر"), ("Bahla", "بهلاء"), ("Adam", "أدم"), ("Ibra", "إبراء"),
                   ("Khasab", "خصب"), ("Ibri", "عبري"), ("Rustaq", "الرستاق"), ("Musandam", "مسندم"), ("Mirbat", "مرباط"), ("Haima", "هيماء"), ("Sumail", "سمائل"),
                   ("Shinas", "شناص"), ("Barka", "بركاء"), ("Salalah", "صلالة"), ("Duqm", "الدقم"), ("Masirah", "مصيرة")]
    room_id = 0
    for fid in (1, 2, 3):
        for i, (n, na, cap, eq, x, y, w, h) in enumerate(room_defs):
            if fid == 3 and i >= 5:
                continue
            room_id += 1
            n, na = OMANI_ROOMS[room_id - 1]
            needs = 1 if cap >= 16 else 0
            conn.execute(
                "INSERT INTO rooms (id, floor_id, name, name_ar, capacity, equipment, x, y, w, h, requires_approval, panel_lang)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (room_id, fid, n, na, cap, json.dumps(eq), x, y, w, h, needs, "ar" if i % 3 == 2 else "en"),
            )
            conn.execute(
                "INSERT INTO panels (room_id, name, last_seen, battery) VALUES (?,?,?,?)",
                (room_id, f"Panel {n}", int(time.time()) - rnd.choice([5, 8, 12, 30, 3600 * 5]), rnd.randint(40, 100)),
            )

    # Desks in three neighbourhoods in the middle of the plan.
    desk_id = 0
    zones = [("A", 320, 220), ("B", 520, 220), ("C", 320, 340)]
    for fid in (1, 2, 3):
        for zone, zx, zy in zones:
            for row in range(2):
                for col in range(4):
                    desk_id += 1
                    feats = []
                    if col == 0:
                        feats.append("window")
                    if (row + col) % 2 == 0:
                        feats.append("dual_monitor")
                    if zone == "C" and row == 1:
                        feats.append("standing")
                    conn.execute(
                        "INSERT INTO desks (id, floor_id, label, zone, x, y, features) VALUES (?,?,?,?,?,?,?)",
                        (desk_id, fid, f"{fid}{zone}{row * 4 + col + 1:02d}", zone, zx + col * 42, zy + row * 52, json.dumps(feats)),
                    )

    people = [
        ("Imtiaz Khan", "امتياز خان", "imtiaz@example.org", "admin", "Operations"),
        ("Sara Haddad", "سارة حداد", "sara@example.org", "manager", "Facilities"),
        ("Arjun Mehta", "أرجون ميهتا", "arjun@example.org", "staff", "Engineering"),
        ("Layla Nasser", "ليلى ناصر", "layla@example.org", "staff", "Design"),
        ("Rohan Desai", "روهان ديساي", "rohan@example.org", "staff", "Finance"),
        ("Meera Iyer", "ميرا آيير", "meera@example.org", "staff", "Engineering"),
        ("Omar Farouk", "عمر فاروق", "omar@example.org", "staff", "Sales"),
        ("Priya Kulkarni", "بريا كولكارني", "priya@example.org", "staff", "People"),
        ("Yusuf Rahman", "يوسف رحمن", "yusuf@example.org", "manager", "Engineering"),
        ("Ananya Rao", "أنانيا راو", "ananya@example.org", "staff", "Legal"),
    ]
    for i, p in enumerate(people, 1):
        conn.execute("INSERT INTO users (id, name, name_ar, email, role, dept) VALUES (?,?,?,?,?,?)", (i, *p))

    _seed_bookings(conn, rnd, room_id, desk_id, len(people))
    audit(conn, "system", "seed", "database", {"rooms": room_id, "desks": desk_id, "users": len(people)})


def _seed_bookings(conn, rnd, n_rooms, n_desks, n_users) -> None:
    from zoneinfo import ZoneInfo
    from datetime import datetime, timedelta

    tz = ZoneInfo("Asia/Kolkata")
    now = int(time.time())
    today = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    titles = ["Weekly sync", "Design review", "1:1", "Hiring panel", "Sprint planning", "Client call",
              "Budget review", "Standup", "Workshop", "Roadmap", "Interview", "Retro"]

    def insert(kind, rid, uid, s, e, status, title="", att=1, ci=None, source="app"):
        try:
            conn.execute(
                'INSERT INTO bookings (kind, resource_id, user_id, title, start, "end", status, attendees, checked_in_at, created_at, source)'
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (kind, rid, uid, title, s, e, status, att, ci, s - 86400, source),
            )
        except sqlite3.IntegrityError:
            pass

    # 14 days of history for reports
    for d in range(14, 0, -1):
        day = today - timedelta(days=d)
        if day.weekday() >= 5:
            continue
        for rid in range(1, n_rooms + 1):
            hour = 8
            while hour < 19:
                if rnd.random() < 0.55:
                    dur = rnd.choice([30, 60, 60, 90])
                    s = int((day + timedelta(hours=hour, minutes=rnd.choice([0, 30]))).timestamp())
                    status = "released" if rnd.random() < 0.16 else "ended"
                    insert("room", rid, rnd.randint(1, n_users), s, s + dur * 60, status, rnd.choice(titles),
                           rnd.randint(1, 6), None if status == "released" else s + 120)
                hour += rnd.choice([1, 2])
        for did in rnd.sample(range(1, n_desks + 1), k=n_desks // 2):
            s = int((day + timedelta(hours=9)).timestamp())
            insert("desk", did, rnd.randint(1, n_users), s, s + 8 * 3600, "released" if rnd.random() < 0.1 else "ended")

    # Today: something happening right now on most rooms
    slot = now - now % 1800
    for rid in range(1, n_rooms + 1):
        pattern = rid % 6
        uid = (rid % n_users) + 1
        if pattern == 0:   # in use
            insert("room", rid, uid, slot, slot + 3600, "checked_in", rnd.choice(titles), 4, slot + 60)
        elif pattern == 1:  # waiting for check-in
            insert("room", rid, uid, now - 180, now - 180 + 1800, "confirmed", rnd.choice(titles), 3)
        elif pattern == 2:  # next meeting soon
            insert("room", rid, uid, now + 600, now + 600 + 3600, "confirmed", rnd.choice(titles), 5)
        elif pattern == 3:  # preparation
            conn.execute(
                'INSERT INTO bookings (kind, resource_id, user_id, title, start, "end", status, attendees, setup_min, created_at, services)'
                " VALUES ('room',?,?,?,?,?,'confirmed',10,20,?,?)",
                (rid, uid, "Board briefing", now + 480, now + 480 + 5400, now - 86400, json.dumps(["catering", "av"])),
            )
        # later today for all
        for k in range(2, 6):
            if rnd.random() < 0.6:
                s = slot + k * 3600
                insert("room", rid, rnd.randint(1, n_users), s, s + rnd.choice([1800, 3600]), "confirmed", rnd.choice(titles), 3)

    # desks: about a third taken today
    start = int((today + timedelta(hours=8)).timestamp())
    users = list(range(2, n_users + 1))
    for did in rnd.sample(range(1, n_desks + 1), k=min(len(users), n_desks)):
        if not users:
            break
        uid = users.pop()
        insert("desk", did, uid, start, start + 14 * 3600, rnd.choice(["checked_in", "confirmed"]), att=1,
               ci=start + 900)

    # a pending approval and a couple of visitors and issues
    big = conn.execute("SELECT id FROM rooms WHERE requires_approval = 1 LIMIT 1").fetchone()["id"]
    s = int((today + timedelta(days=1, hours=11)).timestamp())
    insert("room", big, 3, s, s + 7200, "pending", "All-hands rehearsal", 18)
    conn.execute("INSERT INTO visitors (host_id, name, company, arrive, status, code) VALUES (3,'Dana Kapoor','Northwind',?, 'expected','V7Q2')", (now + 3600,))
    conn.execute("INSERT INTO visitors (host_id, name, company, arrive, status, code) VALUES (4,'Tariq Aziz','Contoso',?, 'arrived','K9M4')", (now - 1200,))
    conn.execute("INSERT INTO issues (room_id, user_id, kind, note, created_at) VALUES (2, 4, 'screen', 'HDMI input flickers', ?)", (now - 7200,))
    conn.execute("INSERT INTO issues (room_id, user_id, kind, note, created_at) VALUES (5, 6, 'cleaning', 'Coffee spilled on table', ?)", (now - 1800,))


if __name__ == "__main__":
    init(reset=True)
    print("Seeded", DB_PATH)
