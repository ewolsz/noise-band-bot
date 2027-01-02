#!/usr/bin/env python3
"""Scalp City towers: momentum trading of options on QQQ and SPY, on an Alpaca
PAPER account. Rule file: towers/rules/towers_v4.json (from 4 January 2027:
towers_v3 with one profit target per bot in place of the small-profit lock.
towers_v3, from 29 December 2026: contracts that expire the next trading day,
sold the same day; no IWM bot).

    python3 towers/tower_bot.py session        # wait for the session, trade it, wrap up the day
    python3 towers/tower_bot.py status         # account, positions, switches
    python3 towers/tower_bot.py look           # one look right now, no orders
    python3 towers/tower_bot.py flatten        # sell every tower option position now
    python3 towers/tower_bot.py report         # results so far, per bot

Four bots: QQQ (low risk), QQQ OG (moderate), QQQ Trend (high), SPY (moderate); in the
phone note, the logs, Discord and the page they are named QQQ Low, QQQ Mod, QQQ High and SPY.
The bots in a tower see the same signals; they differ in loss budget, stop
distance and (QQQ High only) profit target. IWM's price is still read for the score's "other towers agree" points;
no IWM order is placed.

Safety:
  - Paper only. The trading URL is Alpaca's paper endpoint; no setting changes it.
  - master.watch_only in towers/config/toggles.json: signals are logged, no orders.
  - master.all_stop: sell everything and stop for the day.
  - It only buys calls or puts (loss limited to what was paid) and sells what it bought.
  - Alpaca is its memory for money: every order is tagged tw-YYYYMMDD-bot-n-B/S,
    so a new session knows each bot's result and open trade.

Keys: environment variables ALPACA_KEY and ALPACA_SECRET (the paper account this
repository already uses). Phone note: NTFY_TOPIC (one summary after the close).

This rule has never been backtested. Paper fills are better than real fills.
Not financial advice.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
import time as _time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tower_rules as R  # noqa: E402
import live_feed as LF  # noqa: E402
import live_relay as LR  # noqa: E402

ET = ZoneInfo("America/New_York")
TRADING_URL = "https://paper-api.alpaca.markets"     # paper. Do not change.
DATA_URL = "https://data.alpaca.markets"
RULE_FILE = HERE / "rules" / "towers_v4.json"
TOGGLES_FILE = HERE / "config" / "toggles.json"
VAULT = HERE / "vault"
TAG = "tw"

START_BEFORE_OPEN = timedelta(minutes=5)             # be up by 9:25
MAX_AHEAD = timedelta(hours=18)                      # do not wait for a session further off than this
MAX_NAP = timedelta(hours=5, minutes=20)             # one job may sleep this long, then hands over
JOB_LIMIT = timedelta(hours=5, minutes=35)           # a job hands over before GitHub's 6-hour cut
HANDOVER = "12:30"                                   # planned mid-day handover to a fresh job

TRADE_FIELDS = ["day", "rule", "bot", "tower", "entry_type", "side", "contract", "qty",
                "entry_time", "exit_time", "hold_sec", "entry_price", "exit_price",
                "pnl_usd", "pnl_pct", "pnl_usd_spread_charged", "exit_reason", "score",
                "score_parts", "direction", "level", "underlying_entry", "underlying_exit",
                "stop_gap", "max_loss", "entry_bid", "entry_ask", "exit_bid", "exit_ask",
                "toggles", "note"]
SIGNAL_FIELDS = ["day", "time", "rule", "tower", "bot", "direction", "entry_type", "score",
                 "action", "reason", "qty", "contract", "bid", "ask", "underlying", "level"]


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def now_et() -> datetime:
    return datetime.now(timezone.utc).astimezone(ET)


def parse_ts(s: str) -> datetime:
    s = s.replace("Z", "+00:00")
    if "." in s:
        head, rest = s.split(".", 1)
        tz_at = max(rest.find("+"), rest.find("-"))
        frac, tz = (rest[:tz_at], rest[tz_at:]) if tz_at >= 0 else (rest, "")
        s = f"{head}.{frac[:6]}{tz}"
    return datetime.fromisoformat(s).astimezone(ET)


def at(day: str, hhmm: str) -> datetime:
    h, m = map(int, hhmm.split(":"))
    y, mo, d = map(int, day.split("-"))
    return datetime(y, mo, d, h, m, tzinfo=ET)


def notify(title: str, body: str = "") -> None:
    print(f"[note] {title}" + (f"\n{body}" if body else ""), flush=True)
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        return
    try:
        req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=(body or title).encode(),
                                     headers={"Title": title.encode("ascii", "replace").decode()},
                                     method="POST")
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as e:                           # a note must never stop the bot
        print(f"[note not sent: {e}]", flush=True)


def summary(md: str) -> None:
    print(md, flush=True)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a") as f:
            f.write(md + "\n")


def load_rule(path: Path = RULE_FILE) -> dict:
    rule = json.loads(Path(path).read_text())
    if rule.get("paper") is not True:
        sys.exit("rule file: the towers are paper-only")
    return rule


def contract_day(symbol: str) -> str:
    """The expiry date inside an option symbol: QQQ261230C00676000 -> 2026-12-30."""
    m = re.search(r"(\d{6})[CP]\d{8}$", symbol)
    return f"20{m.group(1)[:2]}-{m.group(1)[2:4]}-{m.group(1)[4:6]}" if m else ""


def tag_key(bot_id: str) -> str:
    return bot_id.replace("-", "")


def make_tag(day: str, bot_id: str, seq: int, side: str) -> str:
    return f"{TAG}-{day.replace('-', '')}-{tag_key(bot_id)}-{seq}-{side}"


def parse_tag(cid: str):
    p = (cid or "").split("-")
    if len(p) != 5 or p[0] != TAG or len(p[1]) != 8 or p[4] not in ("B", "S"):
        return None
    try:
        d = p[1]
        return {"day": f"{d[:4]}-{d[4:6]}-{d[6:]}", "bot": p[2], "seq": int(p[3]), "side": p[4]}
    except ValueError:
        return None


def append_csv(path: Path, fields: list, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerow(row)


def read_csv(path: Path) -> list:
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def live_row(r: dict) -> dict:
    """One closed trade, cut down to what the live page shows."""
    return {"bot": r["bot"], "side": r["side"], "contract": r["contract"], "qty": int(float(r["qty"])),
            "in": r["entry_time"], "out": r["exit_time"], "paid": float(r["entry_price"]),
            "sold": float(r["exit_price"]), "pnl": float(r["pnl_usd"]), "pct": float(r["pnl_pct"]),
            "why": r["exit_reason"], "held": int(float(r["hold_sec"])), "type": r["entry_type"]}


def money(x: float) -> str:
    return f"{'+' if x >= 0 else '-'}${abs(x):,.2f}"


# ---------------------------------------------------------------------------
# Alpaca
# ---------------------------------------------------------------------------

class Alpaca:
    def __init__(self, key: str | None = None, secret: str | None = None):
        self.key = key or os.environ.get("ALPACA_KEY", "")
        self.secret = secret or os.environ.get("ALPACA_SECRET", "")
        if not self.key or not self.secret:
            sys.exit("ALPACA_KEY / ALPACA_SECRET are not set")

    def _call(self, method, base, path, params=None, body=None, tries=3):
        url = base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(tries):
            req = urllib.request.Request(url, data=data, method=method, headers={
                "APCA-API-KEY-ID": self.key, "APCA-API-SECRET-KEY": self.secret,
                "Content-Type": "application/json", "Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    raw = r.read()
                    return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as e:
                text = e.read().decode(errors="replace")[:300]
                if e.code in (429, 500, 502, 503, 504) and attempt + 1 < tries:
                    _time.sleep(2 * (attempt + 1))
                    continue
                raise RuntimeError(f"Alpaca {method} {path} -> {e.code}: {text}") from None
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt + 1 < tries:
                    _time.sleep(2 * (attempt + 1))
                    continue
                raise RuntimeError(f"Alpaca {method} {path} -> {e}") from None

    # trading
    def account(self):            return self._call("GET", TRADING_URL, "/v2/account")
    def positions(self):          return self._call("GET", TRADING_URL, "/v2/positions")
    def order(self, oid):         return self._call("GET", TRADING_URL, f"/v2/orders/{oid}")

    def cancel(self, oid):
        try:
            self._call("DELETE", TRADING_URL, f"/v2/orders/{oid}", tries=1)
        except RuntimeError:
            pass

    def calendar(self, start, end):
        return self._call("GET", TRADING_URL, "/v2/calendar", {"start": start, "end": end})

    def orders(self, after_iso):
        """Every order submitted after a time, oldest first (pages of 500)."""
        out, seen, after = [], set(), after_iso
        while True:
            page = self._call("GET", TRADING_URL, "/v2/orders",
                              {"status": "all", "after": after, "limit": 500, "direction": "asc"})
            fresh = [o for o in page if o["id"] not in seen]
            out += fresh
            seen.update(o["id"] for o in fresh)
            if len(page) < 500 or not fresh:
                return out
            after = page[-1]["submitted_at"]

    def contracts(self, underlying, expiry, kind, lo, hi):
        r = self._call("GET", TRADING_URL, "/v2/options/contracts", {
            "underlying_symbols": underlying, "expiration_date": expiry, "type": kind,
            "strike_price_gte": f"{lo:.2f}", "strike_price_lte": f"{hi:.2f}",
            "status": "active", "limit": 200})
        return r.get("option_contracts", [])

    def submit(self, symbol, qty, side, cid=None):
        body = {"symbol": symbol, "qty": str(qty), "side": side, "type": "market",
                "time_in_force": "day"}
        if cid:
            body["client_order_id"] = cid
        return self._call("POST", TRADING_URL, "/v2/orders", body=body, tries=1)

    # data
    def bars_multi(self, symbols, start: datetime, end: datetime, feed: str, timeframe="1Min"):
        out, token = {s: [] for s in symbols}, None
        while True:
            p = {"symbols": ",".join(symbols), "timeframe": timeframe,
                 "start": start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "end": end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "feed": feed, "limit": 10000, "adjustment": "raw"}
            if token:
                p["page_token"] = token
            r = self._call("GET", DATA_URL, "/v2/stocks/bars", p)
            for s, bs in (r.get("bars") or {}).items():
                out.setdefault(s, []).extend(bs)
            token = r.get("next_page_token")
            if not token:
                return out

    def latest_trades(self, symbols):
        r = self._call("GET", DATA_URL, "/v2/stocks/trades/latest",
                       {"symbols": ",".join(symbols), "feed": "iex"})
        return {s: float(t["p"]) for s, t in (r.get("trades") or {}).items() if t.get("p")}

    def option_quotes(self, symbols):
        r = self._call("GET", DATA_URL, "/v1beta1/options/quotes/latest",
                       {"symbols": ",".join(symbols), "feed": "indicative"})
        return {s: (float(q.get("bp") or 0), float(q.get("ap") or 0))
                for s, q in (r.get("quotes") or {}).items()}


# ---------------------------------------------------------------------------
# the engine
# ---------------------------------------------------------------------------

class Bot:
    def __init__(self, spec: dict):
        self.id, self.tower = spec["id"], spec["tower"]
        # The name Evan reads in the phone note and the logs: QQQ Low, QQQ Mod, QQQ High, SPY,
        # as on the page and in Discord (Evan, 2 January 2027). The rule file's ids are unchanged.
        self.name = LF.BOT_NAMES.get(spec["id"], spec["name"])
        self.risk, self.risk_pct, self.stop_atr = spec["risk"], spec["risk_pct"], spec["stop_atr"]
        self.profit_target = spec.get("profit_target")    # towers_v4: the gain at which the whole trade is sold
        self.start_book = float(spec["book"])
        self.book = self.start_book          # balance at the start of today
        self.day_pnl = 0.0                   # realized today
        self.pos = None
        self.seq = 1
        self.last_win_dir = 0
        self.limit_noted = False


class Tower:
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.sparse: dict = {}
        self.bars = None
        self.read = None
        self.avg_open_range = None
        self.contract_cache: dict = {}
        self.expiry = None                   # (day, expiry date) once found, for rules that trade a later expiry
        self.no_contract_noted = False


class Engine:
    def __init__(self, api, rule: dict | None = None, vault: Path = VAULT,
                 toggles_file: Path = TOGGLES_FILE, now_fn=now_et, sleep_fn=_time.sleep,
                 notify_fn=notify, fetch_toggles=None, feed="auto", relay="auto"):
        self.api = api
        if relay == "auto":                                # the real bot sends the day so far to the live relay
            relay = LR.RelaySink.from_env() if rule is None else LR.RelaySink(None, None)
        self.relay = relay
        self.live_rows: list = []                          # today's closed trades, as the live page shows them
        if feed == "auto":                                 # the real bot posts each trade as it happens; tests say
            feed = LF.LiveFeed.from_env() if rule is None else LF.LiveFeed(None)
        self.feed = feed
        self.rule = rule or load_rule()
        self.S = self.rule["settings"]
        self._exit_settings: dict = {}                     # per bot, see exit_settings
        self.vault = Path(vault)
        self.toggles_file = Path(toggles_file)
        self.now, self.sleep, self.notify = now_fn, sleep_fn, notify_fn
        self.fetch_toggles = fetch_toggles
        self.bots = [Bot(b) for b in self.rule["bots"]]
        # A watched tower has no bot: its price is read for the score only, and nothing is bought on it.
        self.towers = {s: Tower(s) for s in dict.fromkeys(
            [b.tower for b in self.bots] + list(self.rule.get("watch_towers", [])))}
        self.toggles = json.loads(self.toggles_file.read_text())
        self.toggles_at = None
        self.job_start = self.now()
        self.done_idx = -1
        self.errors = 0
        self.events: list = []

    # -- time ---------------------------------------------------------------

    def sleep_until(self, t: datetime):
        while True:
            s = (t - self.now()).total_seconds()
            if s <= 0:
                return
            self.sleep(min(s, 30))

    def elapsed(self) -> timedelta:
        return self.now() - self.job_start

    # -- toggles ------------------------------------------------------------

    def refresh_toggles(self, force=False):
        now = self.now()
        if not force and self.toggles_at and (now - self.toggles_at).total_seconds() < 60:
            return
        self.toggles_at = now
        try:
            fresh = self.fetch_toggles() if self.fetch_toggles else json.loads(self.toggles_file.read_text())
            if isinstance(fresh, dict) and "towers" in fresh and "master" in fresh:
                self.toggles = fresh
        except Exception as e:                       # keep the last good copy
            print(f"[toggles not refreshed: {e}]", flush=True)

    def tg(self, symbol: str, bot: str = None) -> dict:
        """A tower's switches, with any setting kept for one bot (toggles.json "bots") on top."""
        base = dict(self.toggles["towers"].get(symbol, {}))
        if bot:
            base.update((self.toggles.get("bots") or {}).get(bot, {}))
        return base

    def watch_only(self) -> bool:
        return bool(self.toggles["master"].get("watch_only"))

    # -- which session ------------------------------------------------------

    def wrapped(self, day: str) -> bool:
        return any(d.get("key") == day for d in self.load_days())

    def load_days(self) -> list:
        p = self.vault / "days.json"
        return json.loads(p.read_text()) if p.exists() else []

    def run(self) -> str:
        """One job. Returns 'again' (start another job now) or 'none'."""
        now = self.now()
        today = now.strftime("%Y-%m-%d")
        cal = self.api.calendar(today, (now + timedelta(days=10)).strftime("%Y-%m-%d"))
        normal = [c["date"] for c in cal if c["close"] in ("16:00", "1600")]
        early = [c["date"] for c in cal if c["close"] not in ("16:00", "1600")]
        if today in early:
            summary(f"{today} is an early-close day. The towers sit out.")
        if today in normal and now >= at(today, "09:30") - START_BEFORE_OPEN and not self.wrapped(today):
            self.trade(today)
            # Hand over or wrapped up: either way end this job now. Ending it saves the
            # Vault straight away; a fresh job does the waiting for the next session.
            return "again"
        nxt = None
        for d in normal:
            start = at(d, "09:30") - START_BEFORE_OPEN
            if start > now:
                nxt = start
                break
        if nxt is None:
            summary("No session found in the next 10 days.")
            return "none"
        wait = nxt - now
        if wait > MAX_AHEAD:
            summary(f"Next session starts {nxt:%a %b %d %H:%M} New York time, more than "
                    f"{MAX_AHEAD.total_seconds() / 3600:.0f} hours away. Stopping; a later start will pick it up.")
            return "none"
        nap = min(wait, MAX_NAP - self.elapsed())
        if nap.total_seconds() > 0:
            summary(f"Waiting for the session at {nxt:%a %b %d %H:%M} New York time "
                    f"({wait.total_seconds() / 3600:.1f} hours away).")
            self.sleep_until(self.now() + nap)
        if self.now() >= nxt and self.elapsed() < timedelta(minutes=30):
            return self.run()
        return "again"

    # -- state --------------------------------------------------------------

    def load_books(self):
        p = self.vault / "books.json"
        books = json.loads(p.read_text()) if p.exists() else {}
        for b in self.bots:
            b.book = float(books.get(b.id, b.start_book))

    def load_state(self, today: str):
        """Each bot's result and open trade today, from Alpaca's order list."""
        self.load_books()
        after = at(today, "00:00").astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        by_key = {tag_key(b.id): b for b in self.bots}
        cash = {b.id: 0.0 for b in self.bots}
        held: dict = {}
        for o in self.api.orders(after):
            tag = parse_tag(o.get("client_order_id"))
            fq = float(o.get("filled_qty") or 0)
            if not tag or tag["day"] != today or tag["bot"] not in by_key:
                continue
            b = by_key[tag["bot"]]
            b.seq = max(b.seq, tag["seq"] + 1)
            if fq <= 0:
                continue
            px = float(o["filled_avg_price"])
            h = held.setdefault((b.id, o["symbol"]), {"qty": 0, "px": px, "at": None})
            if o["side"] == "buy":
                cash[b.id] -= px * fq * 100
                h["qty"] += int(fq)
                h["px"], h["at"] = px, parse_ts(o["filled_at"]) if o.get("filled_at") else self.now()
            else:
                cash[b.id] += px * fq * 100
                h["qty"] -= int(fq)
        for b in self.bots:
            b.day_pnl, b.pos = cash[b.id], None
        for (bid, sym), h in held.items():
            if h["qty"] > 0:
                b = next(x for x in self.bots if x.id == bid)
                b.day_pnl += h["px"] * h["qty"] * 100            # still held: not a loss yet
                b.pos = {"contract": sym, "d": 0, "qty": h["qty"], "qty0": h["qty"],
                         "entry_px": h["px"], "entry_u": None, "best_u": None, "gap": 0.0,
                         "max_loss": b.risk_pct * b.book, "peak_bid": h["px"], "half_sold": False,
                         "opened": h["at"] or self.now(), "proceeds": 0.0, "sold": 0,
                         "score": "", "parts": {}, "etype": "recovered", "level": "",
                         "entry_bid": "", "entry_ask": "", "note": "picked up after a restart"}
        for row in read_csv(self.vault / "trades.csv"):
            if row["day"] != today:
                continue
            for b in self.bots:
                if b.id == row["bot"]:
                    b.last_win_dir = (1 if row["side"] == "call" else -1) if float(row["pnl_usd"]) > 0 else 0

    def load_history(self, today: str):
        """Average 9:30-9:45 range over the last sessions (full-market data)."""
        end = at(today, "00:00")
        try:
            raw = self.api.bars_multi(list(self.towers), end - timedelta(days=45), end, "sip", "15Min")
        except Exception as e:
            print(f"[history not loaded: {e}]", flush=True)
            raw = {}
        for sym, t in self.towers.items():
            ranges = []
            for b in raw.get(sym, []):
                ts = parse_ts(b["t"])
                if ts.hour == 9 and ts.minute == 30:
                    ranges.append(float(b["h"]) - float(b["l"]))
            ranges = ranges[-self.S["history_sessions"]:]
            t.avg_open_range = sum(ranges) / len(ranges) if len(ranges) >= 5 else None

    # -- bars ---------------------------------------------------------------

    def newest_settled(self, today: str) -> int:
        secs = (self.now() - at(today, "09:30")).total_seconds() - self.S["settle_seconds"]
        return min(int(math.floor(secs / 60.0)) - 1, R.N - 1)

    def pull_bars(self, today: str, newest: int) -> bool:
        now = self.now()
        open_t = at(today, "09:30")
        start = open_t + timedelta(minutes=max(0, self.done_idx - 2))
        raw = self.api.bars_multi(list(self.towers), start, now, "iex")
        missing = False
        for sym, t in self.towers.items():
            for b in raw.get(sym, []):
                ts = parse_ts(b["t"])
                if ts.strftime("%Y-%m-%d") != today:
                    continue
                i = (ts.hour - 9) * 60 + ts.minute - 30
                if 0 <= i <= newest:
                    t.sparse[i] = (float(b["o"]), float(b["h"]), float(b["l"]), float(b["c"]),
                                   float(b.get("v") or 0))
            if newest not in t.sparse:
                missing = True
        settled_for = (now - (open_t + timedelta(minutes=newest + 1))).total_seconds() - self.S["settle_seconds"]
        if missing and settled_for < 10:
            return False                              # give a late bar one more look
        for sym, t in self.towers.items():
            t.bars = R.fill_session(t.sparse, newest)
            if t.bars and t.read is None and newest >= self.S["open_minutes"] - 1:
                t.read = R.opening_read(t.bars, self.S["open_minutes"])
                self.log(sym, f"Day level {t.read['level']:.2f}. Opening range "
                              f"{t.read['low']:.2f} to {t.read['high']:.2f}.", "info")
        return True

    def log(self, unit: str, text: str, kind: str = "info"):
        self.events.append({"t": self.now().strftime("%H:%M:%S"), "unit": unit, "txt": text, "kind": kind})
        print(f"{self.now():%H:%M:%S} [{unit}] {text}", flush=True)

    def live_tick(self, today: str, closed: bool = False, note: str = ""):
        """Hand the live relay a picture of the day so far. Whatever goes wrong here, trading carries on."""
        try:
            if self.relay is None or not getattr(self.relay, "on", True):
                return
            towers = {}
            for sym, t in self.towers.items():
                towers[sym] = {"bars": t.bars or [], "level": t.read["level"] if t.read else None,
                               "range": [t.read["low"], t.read["high"]] if t.read else None}
            held = [{"bot": b.id, "side": "call" if b.pos["d"] > 0 else "put", "contract": b.pos["contract"],
                     "qty": b.pos["qty"], "in": b.pos["opened"].strftime("%H:%M:%S"), "paid": b.pos["entry_px"],
                     "bid": b.pos.get("last_bid"), "u": b.pos.get("last_u")} for b in self.bots if b.pos]
            self.relay.update({"day": today, "t": self.now().strftime("%H:%M:%S"), "rule": self.rule["rule"],
                               "watch_only": self.watch_only(), "closed": closed, "note": note, "towers": towers,
                               "open": held, "bots": [{"id": b.id, "pnl": round(b.day_pnl, 2)} for b in self.bots],
                               "trades": self.live_rows})
        except Exception as e:
            print(f"[live relay: {type(e).__name__}]", flush=True)

    def tell(self, make_line):
        """Put one line on the live feed. Whatever goes wrong here, the trade carries on."""
        try:
            if self.feed is not None and getattr(self.feed, "on", True):
                self.feed.post(make_line())
        except Exception as e:
            print(f"[live feed: {type(e).__name__}]", flush=True)

    # -- entries ------------------------------------------------------------

    def expiry_for(self, t: Tower, today: str, kind: str, price: float):
        """The expiry date the rule trades. towers_v1 and v2: today. towers_v3 and v4: the next
        trading day, found as the first day after today on which the exchange lists
        this fund's options (weekends and holidays have none). Looked up once a day."""
        if self.S.get("expiry", "today") == "today":
            return today
        if t.expiry and t.expiry[0] == today:
            return t.expiry[1]
        day = datetime.strptime(today, "%Y-%m-%d")
        for k in range(1, 8):
            cand = day + timedelta(days=k)
            if cand.weekday() >= 5:
                continue
            ymd = cand.strftime("%Y-%m-%d")
            if self.api.contracts(t.symbol, ymd, kind, price * 0.99, price * 1.01):
                t.expiry = (today, ymd)
                self.log(t.symbol, f"Trading contracts that expire {ymd} (the next trading day).", "info")
                return ymd
        return None

    def contract_for(self, t: Tower, today: str, d: int, price: float):
        kind = "call" if d > 0 else "put"
        c = t.contract_cache.get(kind)
        if not c or not (c["lo"] + 1 <= price <= c["hi"] - 1):
            expiry = self.expiry_for(t, today, kind, price)
            if not expiry:
                return None
            lo, hi = price * 0.97, price * 1.03
            c = {"lo": lo, "hi": hi, "list": self.api.contracts(t.symbol, expiry, kind, lo, hi)}
            t.contract_cache[kind] = c
        con = R.pick_contract(c["list"], price)
        if con and self.S.get("expiry", "today") != "today" and contract_day(con["symbol"]) <= today:
            return None                                    # never a contract that expires today on this rule
        return con

    def entries(self, today: str, i: int):
        S = self.S
        live = {s: t for s, t in self.towers.items() if t.bars and t.read}
        dirs = {s: R.direction(t.bars, t.read, i, S["open_minutes"]) for s, t in live.items()}
        for sym, t in live.items():
            d = dirs[sym]
            trig = R.triggers(t.bars, t.read, i, d, S)
            if not trig:
                continue
            tg = self.tg(sym)
            bots = [b for b in self.bots if b.tower == sym and not b.pos]
            wanted = []
            for b in bots:
                etype = R.entry_type(trig, i, b.last_win_dir, d, S)
                if etype:
                    wanted.append((b, etype))
            if not wanted:
                continue
            agree = sum(1 for o, od in dirs.items() if o != sym and od == d)
            sc, parts = R.score(t.bars, t.read, i, d, trig["run"], t.avg_open_range, agree, S)
            band = R.score_band(sc, S)
            atr = R.atr(t.bars, i, S["atr_bars"])
            price = t.bars[i][3]
            base = {"day": today, "time": self.now().strftime("%H:%M:%S"), "rule": self.rule["rule"],
                    "tower": sym, "direction": "up" if d > 0 else "down", "score": sc,
                    "underlying": f"{price:.2f}", "level": f"{t.read['level']:.2f}"}
            # The filters are the tower's; whether each one applies is each bot's own switch.
            chop_hit = R.is_chop(t.bars, t.read, i, t.avg_open_range, S)
            trend_hit = R.trend_5m(t.bars, i) != d
            wave_hit = R.wave_blocks(t.bars, i, d, S)

            def gate(btg):
                if btg.get("chop_filter", True) and chop_hit:
                    return "chop filter"
                if btg.get("trend_filter", True) and trend_hit:
                    return "trend filter"
                if btg.get("wave_gate", True) and wave_hit:
                    return "wave gate"
                if band is None:
                    return f"score below {S['skip_below_score']}"
                return None
            gates = {b.id: gate(self.tg(sym, b.id)) for b, _ in wanted}
            reason = None
            con = bid = ask = None
            if any(g is None for g in gates.values()):
                con = self.contract_for(t, today, d, price)
                if not con:
                    same_day = S.get("expiry", "today") == "today"
                    reason = "no same-day contract" if same_day else "no next-day contract"
                    if not t.no_contract_noted:
                        t.no_contract_noted = True
                        self.log(sym, f"No option expiring {'today' if same_day else 'on the next trading day'} "
                                      "was found. The tower sits out until one is.", "bad")
                else:
                    bid, ask = self.api.option_quotes([con["symbol"]]).get(con["symbol"], (0, 0))
                    mid = (bid + ask) / 2 if bid and ask else 0
                    if not ask or not bid or (ask - bid) / mid > S["max_spread_pct"]:
                        reason = "quote missing or spread too wide"
            for b, etype in wanted:
                tg = self.tg(sym, b.id)
                row = dict(base, bot=b.id, entry_type=etype)
                limit = S["daily_loss_pct"] * b.book
                room = limit + b.day_pnl if tg.get("daily_loss_limit", True) else float("inf")
                if room <= 0:
                    if not b.limit_noted:
                        b.limit_noted = True
                        self.log(b.id, f"Daily loss limit reached ({money(b.day_pnl)}). Stopped for the day.", "bad")
                        append_csv(self.vault / "signals.csv", SIGNAL_FIELDS,
                                   dict(row, action="skip", reason="daily loss limit"))
                    continue
                why_not = gates[b.id] or reason
                if why_not:
                    append_csv(self.vault / "signals.csv", SIGNAL_FIELDS, dict(row, action="skip", reason=why_not))
                    continue
                budget = min(b.risk_pct * b.book, room)
                gap = atr * b.stop_atr * band["gap"]
                qty = R.size(budget, band["size"], gap, bid, ask, b.book, S)
                row.update(qty=qty, contract=con["symbol"], bid=bid, ask=ask)
                if qty < 1:
                    append_csv(self.vault / "signals.csv", SIGNAL_FIELDS,
                               dict(row, action="skip", reason="one contract is over the loss budget"))
                    continue
                if self.watch_only() or not tg.get("auto_trading", True):
                    why = "watch only" if self.watch_only() else "auto trading off"
                    append_csv(self.vault / "signals.csv", SIGNAL_FIELDS, dict(row, action="watch", reason=why))
                    self.log(b.id, f"Signal ({etype}, score {sc}): would buy {qty} x {con['symbol']} "
                                   f"at about ${ask:.2f}. {why.capitalize()}.", "info")
                    continue
                append_csv(self.vault / "signals.csv", SIGNAL_FIELDS, dict(row, action="buy", reason=""))
                self.buy(today, b, t, con["symbol"], qty, d, gap, budget, sc, parts, etype, bid, ask, price)

    def wait_fill(self, oid, seconds=20):
        o = self.api.order(oid)
        for _ in range(seconds):
            if o["status"] in ("filled", "canceled", "rejected", "expired"):
                return o
            self.sleep(1)
            o = self.api.order(oid)
        if o["status"] != "filled":
            self.api.cancel(oid)
            self.sleep(1)
            o = self.api.order(oid)
        return o

    def buy(self, today, b: Bot, t: Tower, contract, qty, d, gap, budget, sc, parts, etype, bid, ask, price):
        try:
            u = self.api.latest_trades([t.symbol]).get(t.symbol) or price
            o = self.api.submit(contract, qty, "buy", make_tag(today, b.id, b.seq, "B"))
            b.seq += 1
            o = self.wait_fill(o["id"])
        except Exception as e:
            self.log(b.id, f"Buy order failed: {str(e)[:160]}", "bad")
            return
        fq = int(float(o.get("filled_qty") or 0))
        if fq < 1:
            self.log(b.id, f"Buy order not filled ({o['status']}).", "bad")
            return
        px = float(o["filled_avg_price"])
        b.pos = {"contract": contract, "d": d, "qty": fq, "qty0": fq, "entry_px": px, "entry_u": u,
                 "best_u": u, "gap": gap, "max_loss": budget, "peak_bid": px, "half_sold": False,
                 "opened": self.now(), "proceeds": 0.0, "sold": 0, "score": sc, "parts": parts,
                 "etype": etype, "level": t.read["level"], "entry_bid": bid, "entry_ask": ask, "note": ""}
        self.log(b.id, f"Bought {fq} x {contract} at ${px:.2f} ({'calls' if d > 0 else 'puts'}, "
                       f"{etype}, score {sc}). {t.symbol} {u:.2f}, stop gap {gap:.2f}.", "in")
        self.tell(lambda: LF.bought_line(b.id, fq, contract, px, self.now()))

    # -- exits --------------------------------------------------------------

    def open_bots(self) -> list:
        return [b for b in self.bots if b.pos]

    def exits(self, today: str, force: str | None = None):
        held = self.open_bots()
        if not held:
            return
        trades, quotes = {}, {}
        try:
            trades = self.api.latest_trades(sorted({b.tower for b in held}))
            quotes = self.api.option_quotes(sorted({b.pos["contract"] for b in held}))
        except Exception as e:
            print(f"[prices not read: {str(e)[:120]}]", flush=True)
        for b in held:
            p = b.pos
            u = trades.get(b.tower)
            bid, ask = quotes.get(p["contract"], (0, 0))
            p["last_bid"], p["last_u"] = (bid or None), (u or None)      # for the live page only
            if force:
                action, reason = "all", force
            else:
                secs = (self.now() - p["opened"]).total_seconds()
                action, reason = R.exit_check(p, u, bid, secs, self.tg(b.tower, b.id), self.exit_settings(b))
            if action == "all":
                self.sell(today, b, p["qty"], reason, bid, ask, u)
            elif action == "half":
                self.sell(today, b, p["qty"] // 2, reason, bid, ask, u)

    def exit_settings(self, b: Bot) -> dict:
        """The settings an open trade of this bot is checked against: the rule's, with the
        bot's own profit target beside them when it has one (towers_v4). A rule whose
        bots have no target (towers_v1 to v3) is checked against its settings as written."""
        if b.profit_target is None:
            return self.S
        if b.id not in self._exit_settings:
            self._exit_settings[b.id] = dict(self.S, profit_target=b.profit_target)
        return self._exit_settings[b.id]

    def sell(self, today, b: Bot, qty, reason, bid, ask, u):
        p = b.pos
        try:
            o = self.api.submit(p["contract"], qty, "sell", make_tag(today, b.id, b.seq, "S"))
            b.seq += 1
            o = self.wait_fill(o["id"])
        except Exception as e:
            p["sell_fails"] = p.get("sell_fails", 0) + 1
            self.log(b.id, f"Sell order failed: {str(e)[:160]}", "bad")
            if p["sell_fails"] == 3:
                self.notify("Towers: a sell keeps failing", f"{b.name}: {p['contract']}. Check the paper account.")
            return
        fq = int(float(o.get("filled_qty") or 0))
        if fq < 1:
            self.log(b.id, f"Sell order not filled ({o['status']}). Will try again.", "bad")
            return
        px = float(o["filled_avg_price"])
        p["proceeds"] += px * fq * 100
        p["sold"] += fq
        p["qty"] -= fq
        if p["qty"] > 0:
            p["half_sold"] = True
            self.log(b.id, f"Sold {fq} x {p['contract']} at ${px:.2f} ({reason}); {p['qty']} still held.", "out")
            self.tell(lambda: LF.sold_line(b.id, fq, p["contract"], px, reason, self.now(), still_held=p["qty"]))
            return
        cost = p["entry_px"] * p["qty0"] * 100
        pnl = p["proceeds"] - cost
        exit_px = p["proceeds"] / (p["qty0"] * 100)
        spread_in = (p["entry_ask"] - p["entry_bid"]) if p["entry_ask"] != "" else 0.0
        spread_out = (ask - bid) if ask and bid else 0.0
        charged = pnl - 0.5 * (spread_in + spread_out) * 100 * p["qty0"]
        now = self.now()
        side = "call" if p["d"] > 0 else "put" if p["d"] < 0 else ("call" if "C" in p["contract"][-9:] else "put")
        rec = {
            "day": today, "rule": self.rule["rule"], "bot": b.id, "tower": b.tower,
            "entry_type": p["etype"], "side": side, "contract": p["contract"], "qty": p["qty0"],
            "entry_time": p["opened"].strftime("%H:%M:%S"), "exit_time": now.strftime("%H:%M:%S"),
            "hold_sec": int((now - p["opened"]).total_seconds()),
            "entry_price": f"{p['entry_px']:.4f}", "exit_price": f"{exit_px:.4f}",
            "pnl_usd": f"{pnl:.2f}", "pnl_pct": f"{(exit_px / p['entry_px'] - 1) * 100:.1f}",
            "pnl_usd_spread_charged": f"{charged:.2f}", "exit_reason": reason, "score": p["score"],
            "score_parts": json.dumps(p["parts"], separators=(",", ":")),
            "direction": "up" if p["d"] > 0 else "down" if p["d"] < 0 else "",
            "level": f"{p['level']:.2f}" if p["level"] != "" else "",
            "underlying_entry": f"{p['entry_u']:.2f}" if p["entry_u"] else "",
            "underlying_exit": f"{u:.2f}" if u else "", "stop_gap": f"{p['gap']:.3f}",
            "max_loss": f"{p['max_loss']:.2f}", "entry_bid": p["entry_bid"], "entry_ask": p["entry_ask"],
            "exit_bid": bid or "", "exit_ask": ask or "",
            "toggles": json.dumps(self.tg(b.tower, b.id), separators=(",", ":")),
            "note": "; ".join(x for x in (R.path_note(p), p["note"]) if x)}
        append_csv(self.vault / "trades.csv", TRADE_FIELDS, rec)
        self.live_rows.append(live_row(rec))
        b.day_pnl += pnl
        b.last_win_dir = p["d"] if pnl > 0 else 0
        b.pos = None
        self.log(b.id, f"Sold {p['qty0']} x {p['contract']} at ${exit_px:.2f}: {money(pnl)} ({reason}).",
                 "good" if pnl > 0 else "bad")
        self.tell(lambda: LF.sold_line(b.id, p["qty0"], p["contract"], exit_px, reason, now, pnl=pnl,
                                       pct=(exit_px / p["entry_px"] - 1) * 100,
                                       held=int((now - p["opened"]).total_seconds())))

    def flatten(self, today: str, reason: str):
        for _ in range(4):
            if not self.open_bots():
                break
            self.exits(today, force=reason)
        left = [b.name for b in self.open_bots()]
        try:
            stray = [p for p in self.api.positions() if p.get("asset_class") == "us_option"
                     and any(p["symbol"].startswith(s) for s in self.towers)]
        except Exception as e:
            stray = []
            print(f"[positions not read: {e}]", flush=True)
        for p in stray:
            qty = abs(int(float(p["qty"])))
            try:
                self.wait_fill(self.api.submit(p["symbol"], qty, "sell")["id"])
            except Exception as e:
                left.append(p["symbol"])
                print(f"[stray sell failed: {e}]", flush=True)
        if stray or left:
            self.notify("Towers: check the paper account",
                        f"After the {reason} sell-off: positions that needed a second sell or are still open: "
                        f"{', '.join([p['symbol'] for p in stray] + left)}.")

    # -- the trading session -------------------------------------------------

    def trade(self, today: str) -> str:
        S = self.S
        flat_t = at(today, S["flat_at"])
        last_entry = R.minute_index(S["last_entry"])
        handover = at(today, HANDOVER) if self.job_start < at(today, "12:00") else None
        self.refresh_toggles(force=True)
        self.load_state(today)
        self.load_history(today)
        self.done_idx = -1
        try:                                               # after a handover the live page keeps the morning's trades
            self.live_rows = [live_row(r) for r in read_csv(self.vault / "trades.csv") if r["day"] == today]
        except Exception as e:
            self.live_rows = []
            print(f"[live relay: {type(e).__name__}]", flush=True)
        if self.now() >= flat_t:                      # the first start of the day came too late
            self.flatten(today, "end of day")
            self.wrap_up(today, note=f"NO SESSION RAN TODAY: the first start arrived at "
                                     f"{self.now():%H:%M} New York time, after the {S['flat_at']} cut-off.")
            return "wrapped"
        mode = "WATCH ONLY, no orders" if self.watch_only() else "paper orders on"
        summary(f"### Towers session {today} ({mode})\nRule {self.rule['rule']}. Started "
                f"{self.now():%H:%M:%S} New York time.")
        if self.open_bots():
            summary("Open trades picked up from Alpaca: " + ", ".join(b.name for b in self.open_bots()))
        while True:
            now = self.now()
            self.refresh_toggles()
            if self.toggles["master"].get("all_stop"):
                self.flatten(today, "all stop")
                self.wrap_up(today, note="Stopped by the all-stop switch.")
                return "wrapped"
            if now >= flat_t:
                self.flatten(today, "end of day")
                self.wrap_up(today)
                return "wrapped"
            ending = (handover is not None and now >= handover) or self.elapsed() >= JOB_LIMIT
            try:
                newest = self.newest_settled(today)
                if newest > self.done_idx and newest >= 0:
                    if self.pull_bars(today, newest):
                        self.done_idx = newest
                        if not ending and S["open_minutes"] <= newest <= last_entry:
                            self.entries(today, newest)
                self.exits(today)
                self.errors = 0
            except Exception as e:
                self.errors += 1
                print(f"[tick error {self.errors}: {str(e)[:200]}]", flush=True)
                if self.errors == 12:
                    self.notify("Towers: repeated errors", str(e)[:200])
            self.live_tick(today)
            if ending and not self.open_bots():
                self.save_feed(today)
                summary(f"Handing over to a fresh job at {self.now():%H:%M:%S}.")
                return "again"
            self.sleep(S["tick_seconds"])

    # -- end of day ---------------------------------------------------------

    def save_feed(self, today: str):
        """The day's bars, level, trades and log, for the Scalp City page."""
        p = self.vault / "feed" / f"{today}.json"
        old = json.loads(p.read_text()) if p.exists() else {}
        rows = [r for r in read_csv(self.vault / "trades.csv") if r["day"] == today]
        towers = {}
        for sym, t in self.towers.items():
            prev = (old.get("towers") or {}).get(sym, {})
            series = [{"t": i, "o": b[0], "h": b[1], "l": b[2], "c": b[3]} for i, b in enumerate(t.bars or [])]
            towers[sym] = {"series": series or prev.get("series", []),
                           "level": t.read["level"] if t.read else prev.get("level"),
                           "open_range": [t.read["low"], t.read["high"]] if t.read else prev.get("open_range")}
        units = []
        for b in self.bots:
            mine = [r for r in rows if r["bot"] == b.id]
            units.append({"id": b.id, "name": b.name, "tower": b.tower, "risk": b.risk,
                          "value": round(sum(float(r["pnl_usd"]) for r in mine), 2),
                          "events": len(mine), "good": sum(float(r["pnl_usd"]) > 0 for r in mine),
                          "book_start": round(b.book, 2),
                          "markers": [m for r in mine for m in (
                              {"t": r["entry_time"], "px": float(r["underlying_entry"] or 0), "kind": "in",
                               "side": "UP" if r["side"] == "call" else "DOWN"},
                              {"t": r["exit_time"], "px": float(r["underlying_exit"] or 0), "kind": "out",
                               "side": "UP" if r["side"] == "call" else "DOWN",
                               "good": float(r["pnl_usd"]) > 0})]})
        log = (old.get("log") or []) + self.events
        self.events = []
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"day": today, "rule": self.rule["rule"], "watch_only": self.watch_only(),
                                 "toggles": self.toggles, "towers": towers, "units": units, "log": log},
                                separators=(",", ":")))

    def wrap_up(self, today: str, note: str = ""):
        rows = [r for r in read_csv(self.vault / "trades.csv") if r["day"] == today]
        signals = [r for r in read_csv(self.vault / "signals.csv") if r["day"] == today]
        units, lines, hours = [], [], [0.0] * 7
        books, charged_all = {}, 0.0
        for b in self.bots:
            mine = [r for r in rows if r["bot"] == b.id]
            logged = sum(float(r["pnl_usd"]) for r in mine)
            wins = sum(float(r["pnl_usd"]) > 0 for r in mine)
            charged = sum(float(r["pnl_usd_spread_charged"]) for r in mine)
            charged_all += charged
            books[b.id] = round(b.book + b.day_pnl, 2)
            units.append({"id": b.id, "value": round(b.day_pnl, 2), "events": len(mine), "good": wins})
            line = (f"{b.name}: {len(mine)} trades, {wins} winners, {money(b.day_pnl)} "
                    f"({money(charged)} with the spread charged). Book ${books[b.id]:,.2f}.")
            if abs(logged - b.day_pnl) > 1.0:
                line += f" CHECK: the trade log says {money(logged)}, Alpaca's orders say {money(b.day_pnl)}."
            lines.append(line)
            for r in mine:
                h = int(r["exit_time"][:2]) - 9
                hours[min(max(h, 0), 6)] += float(r["pnl_usd"])
        total = sum(u["value"] for u in units)
        n, good = sum(u["events"] for u in units), sum(u["good"] for u in units)
        watched = sum(r["action"] == "watch" for r in signals)
        skipped = sum(r["action"] == "skip" for r in signals)
        days = [d for d in self.load_days() if d.get("key") != today]
        days.append({"key": today, "rule": self.rule["rule"], "watch_only": self.watch_only(),
                     "total": round(total, 2), "events": n, "good": good, "units": units,
                     "hours": [round(h, 2) for h in hours], "books": books,
                     "signals": {"watch": watched, "skip": skipped, "all": len(signals)},
                     "levels": {s: (round(t.read["level"], 2) if t.read else None) for s, t in self.towers.items()},
                     "note": note})
        self.vault.mkdir(parents=True, exist_ok=True)
        (self.vault / "days.json").write_text(json.dumps(days, indent=1))
        (self.vault / "books.json").write_text(json.dumps(books, indent=1))
        self.save_feed(today)
        if self.watch_only():
            head = f"Towers {today}: watch-only day, no orders"
            body = (f"{len(signals)} signal checks logged: {watched} would have bought, {skipped} were skipped "
                    f"by the filters or the score. Nothing was traded.")
        else:
            head = f"Towers {today}: {money(total)} on paper"
            body = (f"{n} trades, {good} winners.\n" + "\n".join(lines))
        if note:
            body += "\n" + note
        body += "\nPaper account. Fewer than 100 trades per bot is too few to judge. Not financial advice."
        summary(f"### {head}\n\n" + body.replace("\n", "\n\n"))
        self.notify(head, body)
        when = self.now()
        day_words = f"{when.strftime('%a')} {when.month}/{when.day}"
        if self.watch_only():
            self.tell(lambda: f"📊 **Towers {day_words}** (paper): watch-only day, no orders. {note}".strip())
        else:
            self.tell(lambda: LF.summary_lines(day_words, self.rule["rule"], units, charged_all, note))
        try:
            self.feed.flush()                              # let the last posts go out before the job ends
        except Exception as e:
            print(f"[live feed: {type(e).__name__}]", flush=True)
        self.live_tick(today, closed=True, note=note)
        try:
            self.relay.flush()
        except Exception as e:
            print(f"[live relay: {type(e).__name__}]", flush=True)


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------

def github_toggles():
    """The switches file as it is on GitHub right now (so a change takes effect mid-session)."""
    repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not repo or not token:
        return None

    def fetch():
        ref = os.environ.get("GITHUB_REF_NAME", "main")
        req = urllib.request.Request(
            f"https://api.github.com/repos/{repo}/contents/towers/config/toggles.json?ref={ref}",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github.raw+json",
                     "X-GitHub-Api-Version": "2022-11-28"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read())
    return fetch


def count_crash(vault: Path, day: str) -> int:
    """How many times a job has crashed today, counting this one."""
    p = vault / "crashes.json"
    data = json.loads(p.read_text()) if p.exists() else {}
    data = {day: int(data.get(day, 0)) + 1}
    vault.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data))
    return data[day]


def cmd_session(api):
    eng = Engine(api, fetch_toggles=github_toggles())
    failed = None
    try:
        nxt = eng.run()
    except Exception as e:                           # try a fresh job, three times a day at most
        failed = e
        n = count_crash(eng.vault, eng.now().strftime("%Y-%m-%d"))
        nxt = "again" if n <= 3 else "none"
        notify("Towers: the job crashed",
               f"{str(e)[:220]}\nCrash {n} today. " + ("A fresh job is starting." if nxt == "again" else
               "Not restarting again today. Any open option position should be checked in the paper account."))
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"next={nxt}\n")
    print(f"next={nxt}", flush=True)
    if failed:
        raise SystemExit(1)


def fills_today(api, now=None) -> str:
    """One line for the morning check: the tower orders Alpaca filled today, per bot.
    Read-only: it lists orders and places none."""
    now = now or datetime.now(ET)
    today = now.strftime("%Y-%m-%d")
    after = at(today, "00:00").astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    count: dict = {}
    last = None
    for o in api.orders(after):
        tag = parse_tag(o.get("client_order_id"))
        if not tag or tag["day"] != today or float(o.get("filled_qty") or 0) <= 0:
            continue
        c = count.setdefault(tag["bot"], {"buy": 0, "sell": 0})
        c["buy" if o["side"] == "buy" else "sell"] += 1
        when = parse_ts(o["filled_at"]) if o.get("filled_at") else None
        if when and (last is None or when > last[0]):
            last = (when, o["side"], o["symbol"])
    if not count:
        return f"Tower orders filled today ({today}): none."
    names = {tag_key(i): n for i, n in LF.BOT_NAMES.items()}
    per = ", ".join(f"{names.get(k, k)} {c['buy']} buys, {c['sell']} sells" for k, c in sorted(count.items()))
    out = (f"Tower orders filled today ({today}): {sum(c['buy'] for c in count.values())} buys, "
           f"{sum(c['sell'] for c in count.values())} sells. By bot: {per}.")
    if last:
        out += f" Last fill: {last[0].astimezone(ET).strftime('%H:%M:%S')} New York ({last[1]} {last[2]})."
    return out


def cmd_status(api, now=None):
    a = api.account()
    tg = json.loads(TOGGLES_FILE.read_text())
    summary(f"Paper account equity ${float(a['equity']):,.2f}, options level "
            f"{a.get('options_trading_level', '?')}, options buying power "
            f"${float(a.get('options_buying_power') or 0):,.2f}.")
    pos = api.positions()
    summary("Positions: " + (", ".join(f"{p['qty']} {p['symbol']}" for p in pos) or "none"))
    summary(f"Rule file: {load_rule()['rule']}.")
    summary(fills_today(api, now))
    summary(f"Watch only: {tg['master']['watch_only']}. All stop: {tg['master']['all_stop']}.")
    for s, t in tg["towers"].items():
        off = [k for k in R.TOGGLES if not t.get(k, True)]
        summary(f"{s}: " + ("all seven switches on" if not off else "OFF: " + ", ".join(off)))
    for b, own in (tg.get("bots") or {}).items():
        summary(f"Bot {b} has its own setting: " + ", ".join(f"{k} {'on' if v else 'off'}" for k, v in own.items()))


def cmd_look(api):
    eng = Engine(api)
    today = eng.now().strftime("%Y-%m-%d")
    newest = eng.newest_settled(today)
    if newest < eng.S["open_minutes"] - 1:
        summary("Before 9:45 New York time, or the market is closed. Nothing to read yet.")
        return
    eng.load_history(today)
    eng.done_idx = -1
    for _ in range(4):
        if eng.pull_bars(today, newest):
            break
        _time.sleep(5)
    for sym, t in eng.towers.items():
        if not t.bars or not t.read:
            summary(f"{sym}: no bars today.")
            continue
        d = R.direction(t.bars, t.read, newest, eng.S["open_minutes"])
        summary(f"{sym} {t.bars[newest][3]:.2f}. Day level {t.read['level']:.2f}, opening range "
                f"{t.read['low']:.2f} to {t.read['high']:.2f} (20-day average size "
                f"{t.avg_open_range and round(t.avg_open_range, 2)}). Direction: "
                f"{'up (calls)' if d > 0 else 'down (puts)' if d < 0 else 'none'}. No orders sent.")


def cmd_flatten(api):
    eng = Engine(api)
    today = eng.now().strftime("%Y-%m-%d")
    eng.load_state(today)
    eng.flatten(today, "manual flatten")
    summary("Flatten done. Positions now: "
            + (", ".join(f"{p['qty']} {p['symbol']}" for p in api.positions()) or "none"))


def cmd_report(out: Path):
    rows = read_csv(VAULT / "trades.csv")
    rule = load_rule()
    need = rule["pass_mark"]["first_verdict_at_trades_per_bot"]
    md = ["## Scalp City towers: results so far (paper)", ""]
    if not rows:
        md.append("No closed trades yet.")
    for b in rule["bots"]:
        mine = [r for r in rows if r["bot"] == b["id"] and r["rule"] == rule["rule"]]
        n = len(mine)
        if not n:
            md.append(f"- {b['name']}: 0 trades.")
            continue
        x = [float(r["pnl_usd_spread_charged"]) for r in mine]
        raw = sum(float(r["pnl_usd"]) for r in mine)
        mean = sum(x) / n
        sd = (sum((v - mean) ** 2 for v in x) / (n - 1)) ** 0.5 if n > 1 else 0.0
        half = 1.96 * sd / n ** 0.5 if n > 1 else float("nan")
        wins = sum(float(r["pnl_usd"]) > 0 for r in mine)
        md.append(f"- {b['name']}: {n} of {need} trades needed for a verdict. As filled {money(raw)}; "
                  f"with the spread charged {money(sum(x))}. Average per trade {money(mean)} "
                  f"(95% range {money(mean - half)} to {money(mean + half)}, {n} trades). "
                  f"Winners {wins} of {n}.")
    md += ["", f"Rule version {rule['rule']}. Below {rule['pass_mark']['working_check_only_until_trades_per_bot']} "
               "trades per bot these numbers are mostly noise. Paper fills are better than real fills. "
               "Not financial advice."]
    out.mkdir(parents=True, exist_ok=True)
    (out / "towers_report.md").write_text("\n".join(md) + "\n")
    summary("\n".join(md))


def opening_ranges(api, symbols, end: datetime, feed: str, days: int = 45) -> dict:
    """{symbol: {date: 9:30-9:45 high minus low}} from 15-minute bars of one data feed."""
    raw = api.bars_multi(list(symbols), end - timedelta(days=days), end, feed, "15Min")
    out = {}
    for sym in symbols:
        for b in raw.get(sym, []):
            ts = parse_ts(b["t"])
            if ts.hour == 9 and ts.minute == 30:
                out.setdefault(sym, {})[ts.strftime("%Y-%m-%d")] = float(b["h"]) - float(b["l"])
    return out


def cmd_ranges(api, sessions: int = 20):
    """Read-only check: the opening range on full-market data (what the 20-day average
    uses) against the one-exchange feed (what today's range uses), day by day."""
    syms = ["QQQ", "SPY", "IWM"]
    end = at(datetime.now(ET).strftime("%Y-%m-%d"), "00:00")
    sip, iex = opening_ranges(api, syms, end, "sip"), opening_ranges(api, syms, end, "iex")
    lines = ["Opening range (9:30 to 9:45), full market (SIP) against one exchange (IEX). No orders sent."]
    for sym in syms:
        days = sorted(set(sip.get(sym, {})) & set(iex.get(sym, {})))[-sessions:]
        if not days:
            lines.append(f"{sym}: no matching days.")
            continue
        a = [sip[sym][d] for d in days]
        b = [iex[sym][d] for d in days]
        ratios = sorted(y / x for x, y in zip(a, b) if x > 0)
        lines.append(f"{sym}: {len(days)} days. Average SIP {sum(a)/len(a):.2f}, IEX {sum(b)/len(b):.2f}. "
                     f"IEX as a share of SIP: median {ratios[len(ratios)//2]:.2f}, lowest {ratios[0]:.2f}, highest {ratios[-1]:.2f}.")
        for d in days:
            lines.append(f"  {d}  SIP {sip[sym][d]:.2f}  IEX {iex[sym][d]:.2f}")
    print("\n".join(lines), flush=True)
    return lines


def cmd_feed_test(feed=None, now_fn=now_et) -> bool:
    """Post one test line to the live feed. Touches no order and no account: it never talks to the broker."""
    feed = feed if feed is not None else LF.LiveFeed.from_env()
    if not feed.on:
        print("Live feed test: no link is saved (the secret DISCORD_WEBHOOK_URL is empty or missing).", flush=True)
        return False
    when = now_fn()
    feed.post(f"🧪 **Towers live feed test** · {LF.clock_words(when)} · the link works. "
              f"No trade was made; this line only checks the connection.")
    feed.flush(20)
    ok = feed.sent >= 1 and not feed.dropped
    print("Live feed test: " + ("the post was taken by Discord." if ok else "the post was NOT delivered."), flush=True)
    return ok


RELAY_TEST_HINTS = {"HTTPError 401": "the relay did not accept the token: RELAY_PUSH_TOKEN on GitHub and on the "
                                     "host are not the same",
                    "HTTPError 404": "nothing answers at that address: check RELAY_URL is the service's own address",
                    "HTTPError 503": "the relay is running but is missing RELAY_PUSH_TOKEN or VIEW_PASSWORD",
                    "URLError": "the address could not be reached: check RELAY_URL, and that the service is live"}


def cmd_relay_test(sink=None, now_fn=now_et) -> bool:
    """Send one empty picture to the live relay. Touches no order and no account: it never talks to the broker."""
    if sink is None:
        env = LR.RelaySink.from_env()
        sink = LR.RelaySink(env.url, env.token, background=False)
    if not sink.on:
        print("Live relay test: RELAY_URL or RELAY_PUSH_TOKEN is empty or missing.", flush=True)
        return False
    when = now_fn()
    sink.update({"day": when.strftime("%Y-%m-%d"), "t": when.strftime("%H:%M:%S"), "rule": load_rule()["rule"],
                 "watch_only": False, "closed": False, "towers": {}, "open": [], "bots": [], "trades": [],
                 "note": "Connection test from the bot: the relay is reachable. No trade was made."})
    ok = sink.sent >= 1
    if ok:
        print("Live relay test: the relay took the update.", flush=True)
    else:
        why = RELAY_TEST_HINTS.get(sink.last_error) or RELAY_TEST_HINTS.get(sink.last_error.split(" ")[0], "")
        print(f"Live relay test: the update was NOT taken ({sink.last_error or 'no answer'})."
              + (f" Likely cause: {why}." if why else ""), flush=True)
    return ok


def main(argv=None):
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("session", "status", "look", "flatten", "ranges", "feed-test", "relay-test"):
        sub.add_parser(name)
    rp = sub.add_parser("report")
    rp.add_argument("--out", default="report")
    a = p.parse_args(argv)
    if a.cmd == "report":
        return cmd_report(Path(a.out))
    if a.cmd == "feed-test":
        return cmd_feed_test()
    if a.cmd == "relay-test":
        return cmd_relay_test()
    api = Alpaca()
    if a.cmd == "session":
        return cmd_session(api)
    try:
        {"status": cmd_status, "look": cmd_look, "flatten": cmd_flatten, "ranges": cmd_ranges}[a.cmd](api)
    except Exception as e:
        notify("Towers: error", str(e)[:300])
        raise


if __name__ == "__main__":
    main()
