#!/usr/bin/env python3
"""Scalp City towers: news log from X (read-only, paper project).

Once a day, after the towers wrap up, this reads the day's public posts from the
accounts Evan approved and logs when each was posted, by which account, and
which watched topics it mentions. It is shown and logged only. It never affects
a trade and the trading job never reads it.

What is stored: post ID, time, account, topic flags. The words of a post are
NOT stored. This repository is public, and X's developer policy says post
content obtained through its API must not be made publicly available (post IDs
may be shared). The page links each entry to the post on X.

Key:  X_BEARER_TOKEN, a GitHub secret Evan created (read-only, public data).
      It is never printed and never written to a file.
Cost: X charges per post read. The daily cap in towers/config/news.json stops
      reading for the day once reached. Every charge is counted in the ledger.

Commands
  auto              run by the workflow: logs today once the towers have wrapped up
  day [YYYY-MM-DD]  log one day now (X's search reaches back 7 days)
  test              check the key, look up the accounts, read 10 recent posts
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

API = "https://api.x.com/2"
ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "config" / "news.json"
VAULT = ROOT / "vault"
ET = ZoneInfo("America/New_York")
MIN_PAGE = 10        # X's smallest page for recent search
MAX_PAGE = 100
MAX_QUERY = 512      # X's query length limit on self-serve access
DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class XError(Exception):
    """A refusal or failure from X. Carries no key material."""

    def __init__(self, status: int, detail: str):
        super().__init__(f"X answered {status}: {detail}" if status else f"X could not be reached: {detail}")
        self.status = status
        self.detail = detail


class XApi:
    def __init__(self, token: str | None = None, sleep=time.sleep):
        self.token = (os.environ.get("X_BEARER_TOKEN", "") if token is None else token).strip()
        self.sleep = sleep

    def get(self, path: str, params: dict, tries: int = 3) -> dict:
        req = Request(API + path + "?" + urlencode(params),
                      headers={"Authorization": "Bearer " + self.token,
                               "User-Agent": "scalp-city-news/1"})
        for n in range(tries):
            last = n == tries - 1
            try:
                with urlopen(req, timeout=30) as r:
                    return json.load(r)
            except HTTPError as e:
                detail = _detail(e.read(2000))
                if e.code in (500, 502, 503, 504) and not last:
                    self.sleep(5 * (n + 1))
                    continue
                raise XError(e.code, detail) from None
            except (URLError, TimeoutError, OSError) as e:
                if not last:
                    self.sleep(5 * (n + 1))
                    continue
                raise XError(0, type(e).__name__) from None
        raise XError(0, "no answer")


def _detail(body: bytes) -> str:
    """The short reason X gave. Never echoes request headers."""
    try:
        j = json.loads(body.decode("utf-8", "replace"))
    except ValueError:
        return "no reason given"
    parts = [str(j.get(k)) for k in ("title", "detail", "reason") if j.get(k)]
    for e in j.get("errors") or []:
        if isinstance(e, dict) and e.get("message"):
            parts.append(str(e["message"]))
    return ("; ".join(dict.fromkeys(parts)) or "no reason given")[:300]


# ---------------------------------------------------------------- small helpers

def now_et() -> datetime:
    return datetime.now(ET)


def at(day: str, hhmm: str) -> datetime:
    h, m = hhmm.split(":")
    y, mo, d = (int(x) for x in day.split("-"))
    return datetime(y, mo, d, int(h), int(m), tzinfo=ET)


def iso_utc(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=False) + "\n")
    tmp.replace(path)


def load_config(path: Path = CONFIG) -> dict:
    cfg = json.loads(path.read_text())
    for a in cfg["accounts"]:
        if not re.fullmatch(r"[A-Za-z0-9_]{1,15}", a):
            raise ValueError(f"not an X handle: {a!r}")
    for x in cfg.get("exclude", []):
        if x not in ("retweet", "reply", "quote"):
            raise ValueError(f"unknown exclude: {x!r}")
    if len(build_query(cfg)) > MAX_QUERY:
        raise ValueError("too many accounts for one search; the list must be split")
    return cfg


def build_query(cfg: dict) -> str:
    q = "(" + " OR ".join("from:" + a for a in cfg["accounts"]) + ")"
    for x in cfg.get("exclude", []):
        q += " -is:" + x
    return q


def mentions(text: str, watch: dict) -> list:
    t = html.unescape(text or "")
    return [label for label, pattern in watch.items() if re.search(pattern, t, re.I)]


# ----------------------------------------------------------------------- ledger

class Ledger:
    """This job's own count of what it has read, per New York date."""

    def __init__(self, news_dir: Path, cfg: dict, key: str):
        self.path = news_dir / "ledger.json"
        self.cfg = cfg
        self.key = key
        self.data = read_json(self.path, {})
        self.data.setdefault(key, {"posts": 0, "users": 0, "usd": 0.0})

    @property
    def row(self) -> dict:
        return self.data[self.key]

    def left_usd(self) -> float:
        return round(self.cfg["daily_cap_usd"] - self.row["usd"], 4)

    def posts_left(self) -> int:
        return max(0, int(self.left_usd() / self.cfg["price_post_usd"] + 1e-9))

    def charge(self, posts: int = 0, users: int = 0) -> None:
        self.row["posts"] += posts
        self.row["users"] += users
        self.row["usd"] = round(self.row["usd"] + posts * self.cfg["price_post_usd"]
                                + users * self.cfg["price_user_usd"], 4)
        write_json(self.path, self.data)


# --------------------------------------------------------------------- accounts

def ensure_accounts(api: XApi, cfg: dict, news_dir: Path, ledger: Ledger) -> dict:
    """Account IDs, looked up once and kept. Returns {user id: handle}."""
    path = news_dir / "accounts.json"
    cache = read_json(path, {})
    missing = [a for a in cfg["accounts"] if a.lower() not in cache]
    if missing:
        if len(missing) * cfg["price_user_usd"] > ledger.left_usd():
            raise XError(0, "daily cap reached before the accounts could be looked up")
        res = api.get("/users/by", {"usernames": ",".join(missing), "user.fields": "username"})
        found = res.get("data") or []
        ledger.charge(users=len(found))
        for u in found:
            cache[u["username"].lower()] = {"id": u["id"], "username": u["username"]}
        for a in missing:
            cache.setdefault(a.lower(), {"id": None, "username": a, "problem": "not found on X"})
        write_json(path, cache)
    return {v["id"]: v["username"] for k, v in cache.items()
            if v.get("id") and k in {a.lower() for a in cfg["accounts"]}}


def not_found(cfg: dict, news_dir: Path) -> list:
    cache = read_json(news_dir / "accounts.json", {})
    return [a for a in cfg["accounts"] if a.lower() in cache and not cache[a.lower()].get("id")]


# ---------------------------------------------------------------------- collect

def windows(day: str, cfg: dict, until: datetime | None = None) -> list:
    a, end = at(day, cfg["day_start"]), at(day, cfg["day_end"])
    if until is not None:
        end = min(end, until)
    out, step = [], timedelta(minutes=cfg["window_minutes"])
    while a < end:
        out.append((a, min(a + step, end)))
        a += step
    return out


def collect(api: XApi, cfg: dict, day: str, news_dir: Path, ledger: Ledger,
            now: datetime | None = None) -> dict:
    """Read the day's posts, oldest hour first, until done or the cap is reached."""
    now = now or now_et()
    rec = {"day": day, "window": [cfg["day_start"], cfg["day_end"]],
           "fetched_at": now.isoformat(timespec="seconds"), "accounts": list(cfg["accounts"]),
           "exclude": list(cfg.get("exclude", [])), "complete": False, "capped": False,
           "covered_until": cfg["day_start"], "posts": []}
    seen, posts = set(), []
    try:
        who = ensure_accounts(api, cfg, news_dir, ledger)
        query = build_query(cfg)
        # X only searches up to about 10 seconds before the request.
        for a, b in windows(day, cfg, until=now - timedelta(seconds=15)):
            token = None
            while True:
                room = ledger.posts_left()
                if room < MIN_PAGE:
                    rec["capped"] = True
                    break
                params = {"query": query, "start_time": iso_utc(a), "end_time": iso_utc(b),
                          "max_results": min(MAX_PAGE, room), "tweet.fields": "created_at,author_id"}
                if token:
                    params["next_token"] = token
                res = api.get("/tweets/search/recent", params)
                data = res.get("data") or []
                ledger.charge(posts=len(data))
                for p in data:
                    if p["id"] in seen:
                        continue
                    seen.add(p["id"])
                    t = datetime.fromisoformat(p["created_at"].replace("Z", "+00:00")).astimezone(ET)
                    posts.append({"id": p["id"], "t": t.isoformat(timespec="seconds"),
                                  "account": who.get(p.get("author_id"), "id:" + str(p.get("author_id"))),
                                  "mentions": mentions(p.get("text", ""), cfg["watch"])})
                token = (res.get("meta") or {}).get("next_token")
                if not token:
                    break
            if rec["capped"]:
                break
            rec["covered_until"] = b.strftime("%H:%M")
        else:
            rec["complete"] = True
    except XError as e:
        rec["error"] = str(e)
    posts.sort(key=lambda p: (p["t"], p["id"]))
    rec["posts"] = posts
    rec["count"] = len(posts)
    by = {}
    for p in posts:
        by[p["account"]] = by.get(p["account"], 0) + 1
    rec["by_account"] = dict(sorted(by.items(), key=lambda kv: (-kv[1], kv[0])))
    rec["not_found"] = not_found(cfg, news_dir)
    rec["ledger_today"] = dict(ledger.row)
    return rec


def due(now: datetime, cfg: dict, vault: Path) -> tuple:
    """Is it time to log today's news? Returns (yes or no, reason)."""
    day = now.strftime("%Y-%m-%d")
    if now.weekday() >= 5:
        return False, "weekend"
    if now < at(day, cfg["day_end"]):
        return False, "the trading day is not over"
    old = read_json(vault / "news" / f"{day}.json", None)
    if old is not None and not old.get("error"):
        return False, "today is already logged"
    days = read_json(vault / "days.json", [])
    if not any(isinstance(d, dict) and d.get("key") == day for d in days):
        return False, "the towers have no record for today"
    return True, "due"


def log_day(api: XApi, cfg: dict, day: str, vault: Path, now: datetime | None = None) -> dict:
    now = now or now_et()
    news_dir = vault / "news"
    ledger = Ledger(news_dir, cfg, now.strftime("%Y-%m-%d"))
    rec = collect(api, cfg, day, news_dir, ledger, now)
    write_json(news_dir / f"{day}.json", rec)
    return rec


def describe(rec: dict) -> str:
    lines = [f"News log {rec['day']}: {rec['count']} posts, covered {rec['window'][0]} to {rec['covered_until']} New York."]
    if rec.get("error"):
        lines.append("STOPPED: " + rec["error"])
    if rec.get("capped"):
        lines.append("Daily cap reached; later posts were not read.")
    if rec.get("not_found"):
        lines.append("Accounts not found on X: " + ", ".join(rec["not_found"]))
    lines.append("By account: " + (", ".join(f"{k} {v}" for k, v in rec["by_account"].items()) or "none"))
    lg = rec["ledger_today"]
    lines.append(f"Counted today: {lg['posts']} posts, {lg['users']} account lookups, ${lg['usd']:.3f}.")
    return "\n".join(lines)


# --------------------------------------------------------------------- commands

def cmd_test(api: XApi, cfg: dict, vault: Path) -> int:
    """Key check. Prints counts only, never the words of a post."""
    now = now_et()
    news_dir = vault / "news"
    ledger = Ledger(news_dir, cfg, now.strftime("%Y-%m-%d"))
    try:
        who = ensure_accounts(api, cfg, news_dir, ledger)
        print(f"TEST accounts: {len(who)} of {len(cfg['accounts'])} found.")
        if not_found(cfg, news_dir):
            print("TEST accounts not found on X: " + ", ".join(not_found(cfg, news_dir)))
        if ledger.posts_left() < MIN_PAGE:
            print("TEST stopped: daily cap reached.")
            return 0
        res = api.get("/tweets/search/recent",
                      {"query": build_query(cfg), "max_results": MIN_PAGE,
                       "start_time": iso_utc(now - timedelta(hours=24)),
                       "tweet.fields": "created_at,author_id"})
        data = res.get("data") or []
        ledger.charge(posts=len(data))
        by = {}
        for p in data:
            name = who.get(p.get("author_id"), "id:" + str(p.get("author_id")))
            by[name] = by.get(name, 0) + 1
        times = sorted(p["created_at"] for p in data)
        print(f"TEST search: {len(data)} posts returned"
              + (f", posted {times[0]} to {times[-1]} UTC" if times else "") + ".")
        print("TEST by account: " + (", ".join(f"{k} {v}" for k, v in sorted(by.items())) or "none"))
        print("TEST result: the key works.")
    except XError as e:
        print("TEST FAILED: " + str(e))
    lg = ledger.row
    print(f"TEST counted today: {lg['posts']} posts, {lg['users']} account lookups, ${lg['usd']:.3f}.")
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else "auto"
    cfg = load_config()
    api = XApi()
    if not api.token:
        print("No X key: the GitHub secret X_BEARER_TOKEN is not set (or is empty). Nothing was read.")
        return 0
    if cmd == "test":
        return cmd_test(api, cfg, VAULT)
    now = now_et()
    if cmd == "auto":
        ok, why = due(now, cfg, VAULT)
        if not ok:
            print("Nothing to do: " + why + ".")
            return 0
        day = now.strftime("%Y-%m-%d")
        # X only searches up to a few seconds ago: let the window's last seconds settle.
        wait = (at(day, cfg["day_end"]) + timedelta(seconds=20) - now).total_seconds()
        if 0 < wait <= 120:
            time.sleep(wait)
            now = now_et()
    elif cmd == "day":
        day = (argv[1] if len(argv) > 1 and argv[1] else now.strftime("%Y-%m-%d")).strip()
        if not DAY_RE.match(day):
            print("Give the day as YYYY-MM-DD.")
            return 0
        if at(day, cfg["day_start"]) < now - timedelta(days=7) + timedelta(minutes=5):
            print("X's search only reaches back 7 days.")
            return 0
        if at(day, cfg["day_start"]) > now:
            print("That day has not started.")
            return 0
    else:
        print(__doc__)
        return 0
    print(describe(log_day(api, cfg, day, VAULT, now)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
