"""Live trade feed: tells Evan about each buy and sell as it happens.

The bot calls post() with one line of text. The line is put in a queue and post() returns at once, so a slow
or broken feed can never delay a trade, change one or stop the bot. A background thread sends what is waiting
to a Discord channel through the channel's webhook link.

The link is a secret. It comes from the environment (DISCORD_WEBHOOK_URL, a GitHub secret that Evan creates
and stores himself) and is never printed or written to a file. With no link the feed is off and does nothing.

Discord allows a webhook about 30 posts a minute, and no more than 5 in 2 seconds. Lines that are waiting at
the same moment are sent together as one post, and posts are at least 2.2 seconds apart.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections import deque

BOT_NAMES = {"qqq": "QQQ Low", "qqq-og": "QQQ Mod", "qqq-trend": "QQQ High", "spy": "SPY", "iwm": "IWM"}
MAX_CHARS = 1900            # Discord refuses a post over 2,000 characters
MIN_GAP = 2.2               # seconds between posts: at most 27 a minute
MAX_WAITING = 400           # lines kept while Discord cannot be reached; older ones are dropped and counted
_CONTRACT = re.compile(r"([A-Z]+)(\d{6})([CP])(\d{8})")


def contract_words(contract: str) -> str:
    """QQQ261222P00667000 -> 'QQQ 667 PUT'. Anything else is returned as it is."""
    m = _CONTRACT.fullmatch(contract or "")
    if not m:
        return str(contract)
    strike = int(m.group(4)) / 1000.0
    return f"{m.group(1)} {strike:g} {'CALL' if m.group(3) == 'C' else 'PUT'}"


def clock_words(when) -> str:
    return f"{when.strftime('%a')} {when.month}/{when.day} · {when.strftime('%I:%M:%S %p').lstrip('0')} ET"


def dollars(x: float) -> str:
    return f"{'+' if x >= 0 else '-'}${abs(x):,.0f}"


def bought_line(bot_id: str, qty: int, contract: str, price: float, when) -> str:
    name = BOT_NAMES.get(bot_id, bot_id)
    return f"🔵 **{name}** BOUGHT {qty}× {contract_words(contract)} @ {price:.2f} · {clock_words(when)}"


def sold_line(bot_id: str, qty: int, contract: str, price: float, reason: str, when,
              pnl: float | None = None, pct: float | None = None, held: int | None = None,
              still_held: int = 0) -> str:
    """One sale. pnl, pct and held are given when the whole trade is closed; still_held when part of it is."""
    name = BOT_NAMES.get(bot_id, bot_id)
    if pnl is None:
        return (f"🟡 **{name}** SOLD {qty}× {contract_words(contract)} @ {price:.2f} · {reason} · "
                f"{still_held} still held · {clock_words(when)}")
    mark = "✅" if pnl > 0 else "🔻"
    return (f"{mark} **{name}** SOLD {qty}× {contract_words(contract)} @ {price:.2f} · "
            f"**{dollars(pnl)}** ({pct:+.1f}%) · {reason} · held {held}s · {clock_words(when)}")


def summary_lines(day_words: str, rule: str, units: list, charged_total: float, note: str = "") -> str:
    """The end-of-day post. units: [{'id', 'events', 'good', 'value'}], value = the day's result as filled."""
    out = [f"📊 **Towers {day_words}** (paper, {rule})"]
    for u in units:
        lost = u["events"] - u["good"]
        out.append(f"{BOT_NAMES.get(u['id'], u['id'])}: {u['events']} trades · {u['good']}W / {lost}L · "
                   f"{dollars(u['value'])}")
    n, good = sum(u["events"] for u in units), sum(u["good"] for u in units)
    total = sum(u["value"] for u in units)
    out.append(f"**Total: {n} trades · {good}W / {n - good}L · {dollars(total)} as filled · "
               f"{dollars(charged_total)} with the spread charged**")
    if note:
        out.append(note)
    out.append("Paper account. Not financial advice.")
    return "\n".join(out)


def send_to_discord(url: str, text: str) -> float:
    """Post text to the webhook. Returns 0 when it was taken, or the seconds Discord asks us to wait."""
    body = json.dumps({"content": text, "allowed_mentions": {"parse": []}}).encode()
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "scalp-city-towers/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            r.read()
        return 0.0
    except urllib.error.HTTPError as e:
        if e.code == 429:
            try:
                return max(0.5, float(json.loads(e.read() or b"{}").get("retry_after", 2.0)))
            except Exception:
                return 2.0
        raise RuntimeError(f"Discord answered {e.code}") from None


class LiveFeed:
    """post() never blocks and never raises. Sending happens on a background thread."""

    def __init__(self, url: str | None = None, send=send_to_discord, sleep=time.sleep,
                 background: bool = True):
        self.url = (url or "").strip()
        self._send, self._sleep, self._background = send, sleep, background
        self._lines: deque = deque()
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._idle = threading.Event()             # set while nothing is waiting or on its way
        self._idle.set()
        self._thread = None
        self.sent = 0               # posts Discord took
        self.dropped = 0            # lines given up on
        self._told = 0              # dropped lines already mentioned in a post

    @classmethod
    def from_env(cls) -> "LiveFeed":
        return cls(os.environ.get("DISCORD_WEBHOOK_URL"))

    @property
    def on(self) -> bool:
        return bool(self.url)

    def post(self, line: str) -> None:
        if not self.on:
            return
        try:
            with self._lock:
                self._lines.append(str(line))
                self._idle.clear()
                while len(self._lines) > MAX_WAITING:
                    self._lines.popleft()
                    self.dropped += 1
            if self._background:
                if self._thread is None or not self._thread.is_alive():
                    self._thread = threading.Thread(target=self._run, name="live-feed", daemon=True)
                    self._thread.start()
                self._wake.set()
        except Exception as e:                           # the feed must never stop the bot
            print(f"[live feed: {type(e).__name__}]", flush=True)

    def waiting(self) -> int:
        with self._lock:
            return len(self._lines)

    def _take(self) -> str:
        """The next post: as many waiting lines as fit, oldest first."""
        with self._lock:
            parts, size = [], 0
            if self._lines and self.dropped > self._told:   # said with the next line, never as a post of its own
                parts.append(f"({self.dropped - self._told} earlier lines were not delivered)")
                size = len(parts[0]) + 1
                self._told = self.dropped
            while self._lines and size + len(self._lines[0]) + 1 <= MAX_CHARS:
                line = self._lines.popleft()
                parts.append(line)
                size += len(line) + 1
            if not parts and self._lines:                # one line longer than a post allows
                parts.append(self._lines.popleft()[:MAX_CHARS])
            return "\n".join(parts)

    def send_one(self) -> bool:
        """Send one post now. True if there was something to send. Used by the thread and by the tests."""
        text = self._take()
        if not text:
            return False
        for _ in range(3):
            try:
                wait = self._send(self.url, text)
            except Exception as e:
                print(f"[live feed: post not delivered ({type(e).__name__})]", flush=True)      # never the error text: it can hold the link
                break
            if not wait:
                self.sent += 1
                return True
            self._sleep(min(wait, 10.0))
        with self._lock:
            self.dropped += text.count("\n") + 1
        return True

    def _run(self) -> None:
        last = 0.0
        while True:
            self._wake.wait(timeout=30)
            self._wake.clear()
            self._idle.clear()
            try:
                while self.waiting():
                    gap = MIN_GAP - (time.monotonic() - last)
                    if gap > 0:
                        self._sleep(gap)                   # lines that arrive meanwhile join this post
                    self.send_one()
                    last = time.monotonic()
            except Exception as e:
                print(f"[live feed: {type(e).__name__}]", flush=True)
            finally:
                with self._lock:
                    if not self._lines:
                        self._idle.set()

    def flush(self, seconds: float = 20.0) -> None:
        """Give waiting lines a chance to go out, at the end of the day. Never raises."""
        if not self.on:
            return
        try:
            if not self._background:
                while self.send_one():
                    pass
                self._idle.set()
                return
            self._wake.set()
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                if not self.waiting() and self._idle.is_set():
                    break
                time.sleep(0.1)
        except Exception as e:
            print(f"[live feed: {type(e).__name__}]", flush=True)
