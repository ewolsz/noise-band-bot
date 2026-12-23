"""Live relay sink: sends the day so far to the Scalp City live relay while the bot trades.

Once a second the bot hands over a picture of the day (update). That call only stores the picture and
returns, so the relay can be slow, down or missing without delaying a trade, changing one or stopping the
bot. A background thread sends what the relay does not have yet: new one-minute bars, new closed trades,
and the small "right now" part (open trades, each bot's result, the clock).

The relay's answer says what it holds. If it restarted and holds nothing, the next send carries the whole
day again. Each send also carries a fingerprint of every tower's bars; if an earlier bar was corrected the
relay drops that tower's bars and they are sent again.

The relay's address and the sending token are secrets read from the environment (RELAY_URL and
RELAY_PUSH_TOKEN, GitHub secrets that Evan creates). They are never printed or written to a file. With
either one missing the sink is off and does nothing.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.request

MIN_GAP = 2.0               # seconds between sends when nothing has just happened
URGENT_GAP = 0.4            # after a buy or a sale, send as soon as this
BACK_OFF = (5.0, 15.0, 30.0)   # waits after failed sends


def bars_sum(bars: list) -> int:
    """The same fingerprint the relay works out (relay/server.py)."""
    total = 0
    for i, b in enumerate(bars):
        total = (total * 31 + sum(int(round(v * 10000)) * (k + 1) for k, v in enumerate(b)) + i) % 4294967291
    return total


def post_json(url: str, token: str, payload: dict) -> dict:
    req = urllib.request.Request(url.rstrip("/") + "/push", data=json.dumps(payload, separators=(",", ":")).encode(),
                                 method="POST", headers={"Content-Type": "application/json",
                                                         "Authorization": f"Bearer {token}",
                                                         "User-Agent": "scalp-city-towers/1.0"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read() or b"{}")


class RelaySink:
    """update() never blocks and never raises. Sending happens on a background thread."""

    def __init__(self, url: str | None = None, token: str | None = None, send=post_json, sleep=time.sleep,
                 clock=time.monotonic, background: bool = True):
        self.url, self.token = (url or "").strip(), (token or "").strip()
        self._send, self._sleep, self._clock, self._background = send, sleep, clock, background
        self._snap = None
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._thread = None
        self._have = {"day": "", "bars": {}, "trades": 0}
        self._seen = (0, ())            # (closed trades, open contracts) at the last send
        self._last = None               # when the last send was made
        self._fails = 0
        self._dirty = False
        self.sent = 0
        self.last_error = ""

    @classmethod
    def from_env(cls) -> "RelaySink":
        return cls(os.environ.get("RELAY_URL"), os.environ.get("RELAY_PUSH_TOKEN"))

    @property
    def on(self) -> bool:
        return bool(self.url and self.token)

    # -- called by the bot ---------------------------------------------------

    def update(self, snap: dict) -> None:
        if not self.on:
            return
        try:
            with self._lock:
                self._snap, self._dirty = snap, True
            if self._background:
                if self._thread is None or not self._thread.is_alive():
                    self._thread = threading.Thread(target=self._run, name="live-relay", daemon=True)
                    self._thread.start()
                self._wake.set()
            else:
                self.send_if_due()
        except Exception as e:                           # the relay must never stop the bot
            print(f"[live relay: {type(e).__name__}]", flush=True)

    # -- sending -------------------------------------------------------------

    def _mark(self, snap: dict) -> tuple:
        return len(snap.get("trades") or ()), tuple(sorted(o.get("contract", "") + o.get("bot", "")
                                                           for o in snap.get("open") or ()))

    def due(self) -> bool:
        with self._lock:
            snap, dirty = self._snap, self._dirty
        if snap is None or not dirty:
            return False
        if self._last is None:
            return True
        waited = self._clock() - self._last
        if self._fails:
            return waited >= BACK_OFF[min(self._fails, len(BACK_OFF)) - 1]
        urgent = self._mark(snap) != self._seen or snap.get("closed")
        return waited >= (URGENT_GAP if urgent else MIN_GAP)

    def payload(self, snap: dict) -> dict:
        same_day = self._have.get("day") == snap["day"]
        out = {"day": snap["day"], "t": snap.get("t", ""), "rule": snap.get("rule", ""),
               "watch_only": bool(snap.get("watch_only")), "closed": bool(snap.get("closed")),
               "note": snap.get("note", ""), "open": list(snap.get("open") or ()),
               "bots": list(snap.get("bots") or ()), "bars": {}}
        for sym, t in (snap.get("towers") or {}).items():
            bars = [[round(float(v), 4) for v in b[:4]] for b in (t.get("bars") or ())]
            have = int(self._have["bars"].get(sym, 0)) if same_day else 0
            have = have if have <= len(bars) else 0
            out["bars"][sym] = {"from": have, "add": bars[have:], "n": len(bars), "sum": bars_sum(bars),
                                "meta": {"level": t.get("level"), "range": t.get("range")}}
        trades = list(snap.get("trades") or ())
        have = int(self._have.get("trades", 0)) if same_day else 0
        have = have if have <= len(trades) else 0
        out["trades"] = {"from": have, "add": trades[have:], "n": len(trades)}
        return out

    def send_one(self) -> bool:
        """Send the newest picture now. True if the relay took it."""
        with self._lock:
            snap = self._snap
            self._dirty = False
        if snap is None:
            return False
        self._last = self._clock()
        try:
            reply = self._send(self.url, self.token, self.payload(snap))
            have = reply.get("have") if isinstance(reply, dict) else None
            if not isinstance(have, dict):
                raise ValueError("no answer")
            self._have = {"day": str(have.get("day", "")), "bars": dict(have.get("bars") or {}),
                          "trades": int(have.get("trades") or 0)}
            behind = (self._have["day"] != snap["day"]
                      or self._have["trades"] < len(snap.get("trades") or ())
                      or any(int(self._have["bars"].get(s, 0)) < len(t.get("bars") or ())
                             for s, t in (snap.get("towers") or {}).items()))
            self._seen, self._fails = self._mark(snap), 0
            self.sent += 1
            if behind:                                   # the relay restarted or dropped something: send again
                with self._lock:
                    self._dirty = True
                self._last = self._clock() - MIN_GAP + URGENT_GAP
            return True
        except Exception as e:
            self._fails += 1
            with self._lock:
                self._dirty = True                       # try again with the newest picture after a wait
            self.last_error = f"{type(e).__name__}" + (f" {e.code}" if isinstance(getattr(e, "code", None), int) else "")
            if self._fails in (1, 10) or self._fails % 100 == 0:           # the kind of error and its number only:
                print(f"[live relay: send not taken ({self.last_error}), {self._fails} in a row]", flush=True)   # never its text
            return False

    def send_if_due(self) -> bool:
        return self.send_one() if self.due() else False

    def _run(self) -> None:
        while True:
            self._wake.wait(timeout=1.0)
            self._wake.clear()
            try:
                self.send_if_due()
            except Exception as e:
                print(f"[live relay: {type(e).__name__}]", flush=True)

    def flush(self, seconds: float = 10.0) -> None:
        """At the end of the day: make sure the last picture went out. Never raises."""
        if not self.on:
            return
        try:
            if not self._background:
                with self._lock:
                    dirty = self._dirty
                if dirty:
                    self.send_one()
                    with self._lock:
                        again = self._dirty
                    if again:                              # the relay was behind: one more send brings it level
                        self.send_one()
                return
            self._fails, self._last = 0, None              # no waiting: the last picture goes now
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                with self._lock:
                    dirty = self._dirty
                if not dirty:
                    return
                self._wake.set()
                time.sleep(0.2)
        except Exception as e:
            print(f"[live relay: {type(e).__name__}]", flush=True)
