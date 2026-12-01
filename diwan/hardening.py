"""Reliability and security plumbing for Diwan: rate limits, request limits, error handling,
request IDs and logging, duplicate-submit protection, and a small response cache.

Everything here runs in-process with no extra services, which fits an on-premise install on one server.
Settings come from environment variables:

  DIWAN_DEMO=1          demo mode (default): persona picker and cookie-less access as user 1.
                        Set DIWAN_DEMO=0 in production; every API call then needs a signed-in session.
  DIWAN_DOCS=1          serve the OpenAPI docs at /api/docs (on in demo mode, off in production unless set).
  DIWAN_PANEL_TOKEN=... if set, door panels must send it in the X-Panel-Token header.
  DIWAN_RATE_LIMITS=0   switch rate limiting off (tests and load tests only).
  DIWAN_LOG_LEVEL=INFO  log level for the "diwan" logger.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
import uuid
from collections import deque

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

DEMO = os.environ.get("DIWAN_DEMO", "1") != "0"
DOCS = os.environ.get("DIWAN_DOCS", "1" if DEMO else "0") == "1"
PANEL_TOKEN = os.environ.get("DIWAN_PANEL_TOKEN", "")
RATE_LIMITS_ON = os.environ.get("DIWAN_RATE_LIMITS", "1") != "0"
MAX_BODY = 64 * 1024  # bytes; Diwan never needs more than a small JSON body

log = logging.getLogger("diwan")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    log.addHandler(h)
log.setLevel(os.environ.get("DIWAN_LOG_LEVEL", "INFO"))


# --------------------------------------------------------------------------- rate limiting

class SlidingWindow:
    """Counts hits per key over the last `window` seconds. Thread-safe, memory-bounded."""

    def __init__(self, limit: int, window: int):
        self.limit, self.window = limit, window
        self.hits: dict[str, deque] = {}
        self.lock = threading.Lock()

    def hit(self, key: str, now: float | None = None) -> tuple[bool, int]:
        now = now or time.monotonic()
        with self.lock:
            q = self.hits.setdefault(key, deque())
            while q and q[0] <= now - self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False, max(1, int(q[0] + self.window - now) + 1)
            q.append(now)
            if len(self.hits) > 50_000:  # forget idle clients so memory stays bounded
                for k in [k for k, v in self.hits.items() if not v][:10_000]:
                    del self.hits[k]
            return True, 0

    def reset(self) -> None:
        with self.lock:
            self.hits.clear()


# (name, matcher, limit per minute). First match wins.
LIMITS = [
    ("signin", lambda m, p: m == "POST" and p == "/api/me", SlidingWindow(10, 60)),
    # door panels poll every 2 s; count them per room, not per address, so a building behind one proxy still works
    ("panel", lambda m, p: m == "POST" and p.startswith("/api/panel/"), SlidingWindow(30, 60)),
    ("panel_read", lambda m, p: m == "GET" and p.startswith("/api/panel/"), SlidingWindow(120, 60)),
    ("write", lambda m, p: m in ("POST", "PUT", "PATCH", "DELETE") and p.startswith("/api/"), SlidingWindow(60, 60)),
    ("export", lambda m, p: p.startswith("/api/admin/export"), SlidingWindow(6, 60)),
    ("read", lambda m, p: p.startswith("/api/"), SlidingWindow(600, 60)),
]


def client_key(request: Request) -> str:
    # Behind a reverse proxy, the client IP comes from X-Forwarded-For (first hop); otherwise the socket.
    fwd = request.headers.get("x-forwarded-for", "")
    ip = fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "unknown")
    return ip


def reset_limits() -> None:
    for *_, w in LIMITS:
        w.reset()


# --------------------------------------------------------------------------- duplicate-submit protection

class Recent:
    """Remembers responses for a short time, keyed by an idempotency key or a request fingerprint."""

    def __init__(self, ttl: int):
        self.ttl = ttl
        self.store: dict[str, tuple[float, int, bytes]] = {}
        self.lock = threading.Lock()

    def get(self, key: str):
        with self.lock:
            v = self.store.get(key)
            if v and v[0] > time.monotonic():
                return v[1], v[2]
            self.store.pop(key, None)
            return None

    def put(self, key: str, status: int, body: bytes) -> None:
        with self.lock:
            now = time.monotonic()
            if len(self.store) > 10_000:
                for k in [k for k, v in self.store.items() if v[0] <= now]:
                    del self.store[k]
            self.store[key] = (now + self.ttl, status, body)

    def clear(self) -> None:
        with self.lock:
            self.store.clear()


IDEMPOTENT_PATHS = ("/api/bookings", "/api/visitors", "/api/quickbook", "/api/issues")
recent = Recent(ttl=600)


def dedupe_key(request: Request, body: bytes) -> str | None:
    if request.method != "POST" or request.url.path not in IDEMPOTENT_PATHS:
        return None
    who = request.cookies.get("uid", "") + "|" + client_key(request)
    explicit = request.headers.get("idempotency-key", "")[:80]
    if explicit:
        return f"k|{who}|{request.url.path}|{explicit}"
    # No key: treat an identical request from the same person within 10 seconds as a double submit.
    bucket = int(time.time() // 10)
    digest = hashlib.sha256(body + request.url.query.encode()).hexdigest()[:32]
    return f"f|{who}|{request.url.path}|{bucket}|{digest}"


# --------------------------------------------------------------------------- small cache

class TTLCache:
    def __init__(self):
        self.data: dict[str, tuple[float, object]] = {}
        self.lock = threading.Lock()

    def get_or_set(self, key: str, ttl: int, fn):
        now = time.monotonic()
        with self.lock:
            v = self.data.get(key)
            if v and v[0] > now:
                return v[1]
        val = fn()
        with self.lock:
            self.data[key] = (now + ttl, val)
        return val

    def clear(self) -> None:
        with self.lock:
            self.data.clear()


cache = TTLCache()


# --------------------------------------------------------------------------- middleware and handlers

def install(app) -> None:
    @app.middleware("http")
    async def guard(request: Request, call_next):
        rid = request.headers.get("x-request-id", "")[:64] or uuid.uuid4().hex[:16]
        request.state.rid = rid
        t0 = time.perf_counter()
        path, method = request.url.path, request.method

        # 1. request size
        cl = request.headers.get("content-length")
        if cl and cl.isdigit() and int(cl) > MAX_BODY:
            return _json(413, "Request too large", rid)

        # 2. rate limits
        if RATE_LIMITS_ON:
            for name, match, win in LIMITS:
                if match(method, path):
                    who = path if name.startswith("panel") else client_key(request)
                    ok, retry = win.hit(f"{name}|{who}")
                    if not ok:
                        log.warning("rate_limited rid=%s ip=%s rule=%s path=%s", rid, client_key(request), name, path)
                        r = _json(429, "Too many requests. Please wait a moment and try again.", rid)
                        r.headers["Retry-After"] = str(retry)
                        return r
                    break

        # 3. duplicate submits
        key = None
        if method == "POST" and path in IDEMPOTENT_PATHS:
            body = await request.body()
            if len(body) > MAX_BODY:
                return _json(413, "Request too large", rid)
            key = dedupe_key(request, body)
            hit = recent.get(key) if key else None
            if hit:
                status, payload = hit
                r = JSONResponse(json.loads(payload), status_code=status)
                r.headers["X-Idempotent-Replay"] = "true"
                r.headers["X-Request-ID"] = rid
                return r

        resp = await call_next(request)

        if key and 200 <= resp.status_code < 300:
            chunks = [c async for c in resp.body_iterator]
            payload = b"".join(chunks)
            recent.put(key, resp.status_code, payload)
            resp = JSONResponse(json.loads(payload), status_code=resp.status_code, headers={k: v for k, v in resp.headers.items() if k.lower() != "content-length"})

        resp.headers["X-Request-ID"] = rid
        ms = (time.perf_counter() - t0) * 1000
        if path.startswith("/api/"):
            log.info("req rid=%s %s %s %s %.0fms", rid, method, path, resp.status_code, ms)
        return resp

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
        r = _json(exc.status_code, detail, getattr(request.state, "rid", ""))
        for k, v in (exc.headers or {}).items():
            r.headers[k] = v
        return r

    @app.exception_handler(RequestValidationError)
    async def bad_input(request: Request, exc: RequestValidationError):
        fields = [".".join(str(x) for x in e.get("loc", [])[1:]) for e in exc.errors()]
        return _json(422, "Invalid input: " + ", ".join(f for f in fields if f) if fields else "Invalid input",
                     getattr(request.state, "rid", ""))

    @app.exception_handler(Exception)
    async def crash(request: Request, exc: Exception):
        rid = getattr(request.state, "rid", "")
        log.exception("unhandled rid=%s %s %s", rid, request.method, request.url.path)
        return _json(500, "Something went wrong on our side. Please try again.", rid)


def _json(status: int, detail: str, rid: str) -> JSONResponse:
    return JSONResponse({"detail": detail, "request_id": rid}, status_code=status, headers={"X-Request-ID": rid})
