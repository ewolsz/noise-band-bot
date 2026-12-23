#!/usr/bin/env python3
"""Scalp City live relay.

A small web server that sits between the towers bot and a live page.

    towers bot  --POST /push-->  this relay  --GET /state, /events-->  the live page

The bot sends what is new every couple of seconds (bars, trades, open trades, each bot's day so far).
The relay keeps today's picture in memory and hands it to whoever is watching. It places no orders, holds
no broker keys and never talks to Alpaca. Paper trading only.

Two secrets, both read from the environment and never printed:

    RELAY_PUSH_TOKEN   what the bot must show to send (Authorization: Bearer ...)
    VIEW_PASSWORD      what a person must type to watch (the browser asks once; any user name)

With either one missing the relay refuses to take or show anything.

Nothing is stored on disk. If the relay restarts, its answer to the bot's next push says it has nothing,
and the bot sends the day so far again.

Python standard library only.
"""
from __future__ import annotations

import base64
import hmac
import json
import os
import re
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAX_BODY = 2_000_000         # bytes in one push
MAX_BARS = 420               # one-minute bars in a session, with room to spare
MAX_TRADES = 3000
MAX_OPEN = 20
MAX_SYMBOLS = 6
MAX_STREAMS = 8              # people watching at once
KEEP_ALIVE = 15.0            # seconds between keep-alive lines on a quiet stream
LOCK_AFTER = 8               # wrong passwords from one address before it is locked out
LOCK_SECONDS = 300
SYMBOL = re.compile(r"[A-Z]{1,6}")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
CLOCK = re.compile(r"\d{2}:\d{2}:\d{2}")
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/app.css": ("app.css", "text/css; charset=utf-8")}
SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                               "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
}


# ---------------------------------------------------------------------------
# cleaning what arrives: only known fields, known types, bounded sizes
# ---------------------------------------------------------------------------

def num(x, lo=-1e9, hi=1e9):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    x = float(x)
    return round(x, 4) if lo <= x <= hi and x == x else None


def whole(x, lo=0, hi=10_000_000):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or x != x:
        return None
    x = int(x)
    return x if lo <= x <= hi else None


def text(x, n=32):
    return x[:n] if isinstance(x, str) else ""


def clock(x):
    return x if isinstance(x, str) and CLOCK.fullmatch(x) else ""


def bar(x):
    if not isinstance(x, (list, tuple)) or len(x) < 4:
        return None
    b = [num(v, 0, 1e7) for v in x[:4]]
    return None if any(v is None for v in b) else b


def bars_sum(bars: list) -> int:
    """A cheap fingerprint of a list of bars, worked out the same way by the bot and by the relay."""
    total = 0
    for i, b in enumerate(bars):
        total = (total * 31 + sum(int(round(v * 10000)) * (k + 1) for k, v in enumerate(b)) + i) % 4294967291
    return total


def trade(x):
    if not isinstance(x, dict):
        return None
    return {"bot": text(x.get("bot"), 12), "side": text(x.get("side"), 4), "contract": text(x.get("contract"), 24),
            "qty": whole(x.get("qty"), 0, 100000) or 0, "in": clock(x.get("in")), "out": clock(x.get("out")),
            "paid": num(x.get("paid"), 0, 1e6) or 0.0, "sold": num(x.get("sold"), 0, 1e6) or 0.0,
            "pnl": num(x.get("pnl")) or 0.0, "pct": num(x.get("pct"), -100, 100000) or 0.0,
            "why": text(x.get("why"), 24), "held": whole(x.get("held"), 0, 86400) or 0,
            "type": text(x.get("type"), 16)}


def open_trade(x):
    if not isinstance(x, dict):
        return None
    return {"bot": text(x.get("bot"), 12), "side": text(x.get("side"), 4), "contract": text(x.get("contract"), 24),
            "qty": whole(x.get("qty"), 0, 100000) or 0, "in": clock(x.get("in")),
            "paid": num(x.get("paid"), 0, 1e6) or 0.0, "bid": num(x.get("bid"), 0, 1e6),
            "u": num(x.get("u"), 0, 1e7)}


def bot_line(x):
    if not isinstance(x, dict):
        return None
    return {"id": text(x.get("id"), 12), "pnl": num(x.get("pnl")) or 0.0}


def meta(x):
    if not isinstance(x, dict):
        return {}
    rng = x.get("range")
    rng = [num(v, 0, 1e7) for v in rng[:2]] if isinstance(rng, (list, tuple)) and len(rng) >= 2 else None
    return {"level": num(x.get("level"), 0, 1e7), "range": rng if rng and None not in rng else None}


# ---------------------------------------------------------------------------
# today's picture
# ---------------------------------------------------------------------------

class Hub:
    """Holds the day in memory. One lock; people watching wait on it for the next change."""

    def __init__(self, now=time.time):
        self.now = now
        self.cond = threading.Condition()
        self.seq = 0                       # goes up by one with every push taken
        self.events: deque = deque(maxlen=400)
        self._reset("")

    def _reset(self, day: str):
        self.day, self.rule, self.t, self.note = day, "", "", ""
        self.watch_only = self.closed = False
        self.bars: dict = {}
        self.meta: dict = {}
        self.trades: list = []
        self.open: list = []
        self.bots: list = []
        self.received = 0.0

    def have(self) -> dict:
        return {"day": self.day, "bars": {s: len(b) for s, b in self.bars.items()}, "trades": len(self.trades)}

    def _extend(self, cur: list, part, clean, limit: int):
        """Add the new items if they start where ours end. Returns (first index added, items added, reset?)."""
        if not isinstance(part, dict):
            return len(cur), [], False
        add = [c for c in (clean(x) for x in (part.get("add") or [])[:limit]) if c is not None]
        frm, n = whole(part.get("from")), whole(part.get("n"))
        added, reset = [], False
        if frm == len(cur) and add:
            added = add[:max(0, limit - len(cur))]
            cur.extend(added)
        if n is not None and len(cur) > n:           # the sender has fewer than we do: ours is not its day
            cur.clear()
            added, reset = [], True
        return len(cur) - len(added), added, reset

    def push(self, body: dict) -> dict:
        day = body.get("day")
        if not isinstance(day, str) or not DAY.fullmatch(day):
            raise ValueError("day")
        with self.cond:
            full = False
            if day != self.day:
                self._reset(day)
                full = True
            ev = {"bars": {}, "trades": None}
            sent = body.get("bars") if isinstance(body.get("bars"), dict) else {}
            for sym, part in list(sent.items())[:MAX_SYMBOLS]:
                if not isinstance(sym, str) or not SYMBOL.fullmatch(sym):
                    continue
                if sym not in self.bars and len(self.bars) >= MAX_SYMBOLS:
                    continue
                cur = self.bars.setdefault(sym, [])
                frm, added, reset = self._extend(cur, part, bar, MAX_BARS)
                want = whole(part.get("sum"), 0, 2 ** 32) if isinstance(part, dict) else None
                n = whole(part.get("n")) if isinstance(part, dict) else None
                if want is not None and n == len(cur) and bars_sum(cur) != want:   # an earlier bar was corrected
                    cur.clear()
                    added, reset = [], True
                full = full or reset
                if added:
                    ev["bars"][sym] = {"from": frm, "add": added}
                if isinstance(part, dict) and "meta" in part:
                    self.meta[sym] = meta(part["meta"])
            frm, added, reset = self._extend(self.trades, body.get("trades"), trade, MAX_TRADES)
            full = full or reset
            if added:
                ev["trades"] = {"from": frm, "add": added}
            if isinstance(body.get("open"), list):
                self.open = [o for o in (open_trade(x) for x in body["open"][:MAX_OPEN]) if o]
            if isinstance(body.get("bots"), list):
                self.bots = [b for b in (bot_line(x) for x in body["bots"][:12]) if b]
            self.t = clock(body.get("t")) or self.t
            self.rule = text(body.get("rule"), 24) or self.rule
            self.note = text(body.get("note"), 300)
            self.watch_only = body.get("watch_only") is True
            self.closed = body.get("closed") is True
            self.received = self.now()
            self.seq += 1
            ev.update({"seq": self.seq, "t": self.t, "open": self.open, "bots": self.bots, "meta": self.meta,
                       "closed": self.closed, "note": self.note, "full": full})
            self.events.append(ev)
            self.cond.notify_all()
            return {"ok": True, "have": self.have()}

    def state(self) -> dict:
        with self.cond:
            return {"seq": self.seq, "day": self.day, "t": self.t, "rule": self.rule, "watch_only": self.watch_only,
                    "closed": self.closed, "note": self.note,
                    "age": round(self.now() - self.received, 1) if self.received else None,
                    "bars": {s: list(b) for s, b in self.bars.items()}, "meta": dict(self.meta),
                    "trades": list(self.trades), "open": list(self.open), "bots": list(self.bots)}

    def after(self, seq: int, wait: float):
        """Events newer than seq, waiting up to `wait` seconds for one. 'reload' if some were missed."""
        with self.cond:
            if self.seq <= seq:
                self.cond.wait(timeout=wait)
            if self.seq <= seq:
                return []
            got = [e for e in self.events if e["seq"] > seq]
            if not got or got[0]["seq"] != seq + 1:
                return "reload"
            return got


# ---------------------------------------------------------------------------
# the web server
# ---------------------------------------------------------------------------

class Guard:
    """Locks out an address after too many wrong passwords."""

    def __init__(self, now=time.time):
        self.now, self.lock, self.fails = now, threading.Lock(), {}

    def locked(self, who: str) -> bool:
        with self.lock:
            n, until = self.fails.get(who, (0, 0.0))
            return n >= LOCK_AFTER and self.now() < until

    def wrong(self, who: str):
        with self.lock:
            if len(self.fails) > 5000:
                self.fails.clear()
            n, until = self.fails.get(who, (0, 0.0))
            if self.now() >= until:
                n = 0
            self.fails[who] = (n + 1, self.now() + LOCK_SECONDS)

    def right(self, who: str):
        with self.lock:
            self.fails.pop(who, None)


def make_handler(hub: Hub, push_token: str, view_password: str, guard: Guard, static_dir: Path = HERE / "static"):
    streams = threading.BoundedSemaphore(MAX_STREAMS)

    class Handler(BaseHTTPRequestHandler):
        server_version = "scalp-city-relay"
        sys_version = ""
        protocol_version = "HTTP/1.1"

        # -- small helpers ---------------------------------------------------

        def log_message(self, fmt, *args):                 # method, path and status only: never a header
            try:
                print(f"{self.command} {self.path.split('?')[0][:40]} {args[1] if len(args) > 1 else ''}", flush=True)
            except Exception:
                pass

        def who(self) -> str:
            fwd = self.headers.get("X-Forwarded-For", "")
            return (fwd.split(",")[0].strip() or self.client_address[0])[:64]

        def send(self, status: int, body: bytes = b"", ctype: str = "text/plain; charset=utf-8", extra=None):
            self.send_response(status)
            for k, v in SECURITY_HEADERS.items():
                self.send_header(k, v)
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def send_json(self, status: int, obj, extra=None):
            self.send(status, json.dumps(obj, separators=(",", ":")).encode(), "application/json", extra)

        def ready(self) -> bool:
            if push_token and view_password:
                return True
            self.send(503, b"The relay is not set up yet.")
            return False

        def viewer(self) -> bool:
            """True if the person has typed the viewing password. Otherwise the answer has been sent."""
            if not self.ready():
                return False
            who = self.who()
            if guard.locked(who):
                self.send(429, b"Too many wrong passwords. Try again in a few minutes.", extra={"Retry-After": str(LOCK_SECONDS)})
                return False
            head = self.headers.get("Authorization", "")
            if head.startswith("Basic "):
                try:
                    given = base64.b64decode(head[6:].strip(), validate=True).decode("utf-8", "replace").partition(":")[2]
                except Exception:
                    given = ""
                if given and hmac.compare_digest(given.encode(), view_password.encode()):
                    guard.right(who)
                    return True
                guard.wrong(who)
            self.send(401, b"Password needed.", extra={"WWW-Authenticate": 'Basic realm="Scalp City live", charset="UTF-8"'})
            return False

        # -- routes ----------------------------------------------------------

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/healthz":
                return self.send(200, b"ok")
            if path in STATIC:
                if not self.viewer():
                    return
                name, ctype = STATIC[path]
                try:
                    return self.send(200, (static_dir / name).read_bytes(), ctype)
                except OSError:
                    return self.send(404, b"Not found.")
            if path == "/state":
                if self.viewer():
                    self.send_json(200, hub.state())
                return
            if path == "/events":
                if self.viewer():
                    self.stream()
                return
            self.send(404, b"Not found.")

        def do_HEAD(self):
            if self.path.split("?")[0] == "/healthz":
                return self.send(200, b"ok")
            self.send(405, b"", extra={"Allow": "GET, POST"})

        def do_POST(self):
            self.close_connection = True                   # one request per connection: an unread body is never
            if self.path.split("?")[0] != "/push":         # mistaken for the next request
                return self.send(404, b"Not found.")
            if not self.ready():
                return
            head = self.headers.get("Authorization", "")
            given = head[7:].strip() if head.startswith("Bearer ") else ""
            if not given or not hmac.compare_digest(given.encode(), push_token.encode()):
                return self.send(401, b"Not allowed.")
            try:
                size = int(self.headers.get("Content-Length", ""))
            except ValueError:
                return self.send(411, b"Length needed.")
            if size < 0 or size > MAX_BODY:
                return self.send(413, b"Too large.")
            try:
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    raise ValueError("not an object")
                reply = hub.push(body)
            except (ValueError, TypeError, AttributeError):
                return self.send(400, b"Not understood.")
            self.send_json(200, reply)

        def do_PUT(self):
            self.close_connection = True
            self.send(405, b"Not allowed.", extra={"Allow": "GET, POST"})

        do_DELETE = do_PATCH = do_PUT

        def stream(self):
            """Server-sent events: one line of JSON for each push taken, as it arrives."""
            if not streams.acquire(blocking=False):
                return self.send(503, b"Too many people are watching.")
            try:
                try:
                    seq = int(self.headers.get("Last-Event-ID") or self.path.partition("after=")[2] or hub.seq)
                except ValueError:
                    seq = hub.seq
                self.send_response(200)
                for k, v in SECURITY_HEADERS.items():
                    self.send_header(k, v)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("X-Accel-Buffering", "no")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
                self.wfile.write(b"retry: 2000\n\n")
                self.wfile.flush()
                end = time.monotonic() + 3300            # under an hour, then the browser reconnects by itself
                while time.monotonic() < end:
                    got = hub.after(seq, KEEP_ALIVE)
                    if got == "reload":
                        self.wfile.write(b"event: reload\ndata: {}\n\n")
                        seq = hub.seq
                    elif got:
                        for ev in got:
                            line = json.dumps(ev, separators=(",", ":"))
                            self.wfile.write(f"id: {ev['seq']}\ndata: {line}\n\n".encode())
                        seq = got[-1]["seq"]
                    else:
                        self.wfile.write(b": still here\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                streams.release()

    return Handler


class QuietServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):       # a dropped connection is not worth a traceback,
        print("[a connection ended early]", flush=True)     # and nothing about the request is printed


def make_server(host: str, port: int, push_token: str, view_password: str, hub: Hub | None = None,
                guard: Guard | None = None) -> ThreadingHTTPServer:
    hub = hub or Hub()
    srv = QuietServer((host, port), make_handler(hub, push_token.strip(), view_password.strip(),
                                                         guard or Guard()))
    srv.hub = hub
    return srv


def main():
    push_token = os.environ.get("RELAY_PUSH_TOKEN", "")
    view_password = os.environ.get("VIEW_PASSWORD", "")
    port = int(os.environ.get("PORT", "10000"))
    srv = make_server("0.0.0.0", port, push_token, view_password)      # a hosted service must listen on all interfaces
    missing = [n for n, v in (("RELAY_PUSH_TOKEN", push_token), ("VIEW_PASSWORD", view_password)) if not v.strip()]
    print(f"Scalp City live relay on port {port}." +
          (f" NOT SET UP: {', '.join(missing)} missing; nothing will be taken or shown." if missing else ""), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
