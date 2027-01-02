#!/usr/bin/env python3
"""Build the Scalp City page's data file from the towers Vault.

    python3 build_data.py /path/to/noise-band-bot  out/data.json

Reads only what the towers bot wrote: towers/vault (feed/<day>.json, days.json,
trades.csv, signals.csv, books.json, news/<day>.json), the rule file and the
switches file. The news log holds post IDs, times, accounts and topic flags; it
never holds the words of a post.
Every number on the page comes from this file. Nothing is made up here.
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

KEEP_DAYS = 20                      # days that can be replayed on the page
# Full-day closures of the US stock market by the exchange's standing holiday rules. Used only by the
# page to decide when to pause; the bot itself asks Alpaca's calendar. Extend before the end of 2027.
CLOSED = ["2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
          "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"]
# Where each bot stands on the page (Evan, 28 December 2026: "four towers, one for each
# strategy"; the Sears Tower stays; the new one is the U.S. Bank Tower). "feed" is the
# fund whose price the tower shows. "spot" is the place in the ring round the Vault,
# clockwise from the top: the lists run Low, Mod, High, SPY, and each building Evan
# already had stays on its side.
# The names Evan uses for the three QQQ bots; the rule file's ids are unchanged.
PAGE_NAMES = {"qqq": "QQQ Low", "qqq-og": "QQQ Mod", "qqq-trend": "QQQ High"}
SLOTS = [{"id": "QQQL", "name": "QQQ Low", "landmark": "one-wtc", "feed": "QQQ", "spot": 0, "bots": ["qqq"]},
         {"id": "QQQM", "name": "QQQ Mod", "landmark": "willis", "feed": "QQQ", "spot": 3, "bots": ["qqq-og"]},
         {"id": "QQQH", "name": "QQQ High", "landmark": "us-bank", "feed": "QQQ", "spot": 2, "bots": ["qqq-trend"]},
         {"id": "SPY", "name": "SPY", "landmark": "empire-state", "feed": "SPY", "spot": 1, "bots": ["spy"]}]


def secs(hms: str) -> int:
    h, m, s = (int(x) for x in hms.split(":"))
    return (h - 9) * 3600 + (m - 30) * 60 + s


def read_csv(p: Path) -> list:
    if not p.exists():
        return []
    with p.open(newline="") as f:
        return list(csv.DictReader(f))


def news_for(vault: Path, key: str):
    """The day's news log, trimmed for the page. None when the day was not logged."""
    p = vault / "news" / f"{key}.json"
    if not p.exists():
        return None
    n = json.loads(p.read_text())
    posts = [{"t": x["t"][11:19], "a": x["account"], "id": x["id"], "m": list(x.get("mentions", []))}
             for x in n.get("posts", [])
             if str(x.get("id", "")).isdigit() and re.fullmatch(r"[A-Za-z0-9_]{1,15}", str(x.get("account", "")))]
    return {"from": n["window"][0], "to": n["window"][1], "until": n.get("covered_until") or n["window"][0],
            "complete": bool(n.get("complete")), "capped": bool(n.get("capped")),
            "error": str(n.get("error") or "")[:160], "posts": posts}


def weather_for(vault: Path, now: datetime):
    """The saved hourly forecast from two hours ago onward, as short rows for the page. None when there is none."""
    p = vault / "weather.json"
    if not p.exists():
        return None
    w = json.loads(p.read_text())
    start = now.strftime("%Y-%m-%dT%H:00")
    rows = [[h["t"], h["temp"], h["day"], h["code"], h["cloud"], h["wind"]] for h in w.get("hours", [])]
    i = next((k for k, r in enumerate(rows) if r[0] >= start), len(rows))
    rows = rows[max(0, i - 2):][:130]
    return {"fetched": w.get("fetched", ""), "source": w.get("source", ""), "hours": rows} if rows else None


def build(repo: Path) -> dict:
    tw = repo / "towers"
    vault = tw / "vault"
    rule = json.loads((tw / "rules" / "towers_v4.json").read_text())      # the rule the bot trades
    toggles = json.loads((tw / "config" / "toggles.json").read_text())
    days = json.loads((vault / "days.json").read_text()) if (vault / "days.json").exists() else []
    books = json.loads((vault / "books.json").read_text()) if (vault / "books.json").exists() else {}
    trades = [r for r in read_csv(vault / "trades.csv")]
    signals = read_csv(vault / "signals.csv")
    bots = list(rule["bots"])
    name_of = {b["id"]: PAGE_NAMES.get(b["id"], b["name"]) for b in bots}
    towers = [{"id": t["id"], "name": t["name"], "landmark": t["landmark"], "spot": t["spot"],
               "bots": [b for b in t["bots"] if b in name_of]} for t in SLOTS]
    feed_of = {t["id"]: t["feed"] for t in SLOTS}
    slot_of = {b: t["id"] for t in towers for b in t["bots"]}
    assert set(slot_of) == set(name_of), "every bot in the rule needs a tower on the page"
    tower_ids = [t["id"] for t in towers]
    # A bot that traded on an earlier version and is not in this one (IWM, removed in
    # towers_v3) has no tower. Its trades stay in the Vault and in each day's recorded
    # total; they are summed here for the record and are not drawn.
    gone = sorted({r["bot"] for r in trades} - set(name_of))
    retired = [{"id": g, "trades": sum(1 for r in trades if r["bot"] == g),
                "total": round(sum(float(r["pnl_usd"]) for r in trades if r["bot"] == g), 2),
                "charged": round(sum(float(r["pnl_usd_spread_charged"]) for r in trades if r["bot"] == g), 2)}
               for g in gone]
    toggles["towers"] = {k: v for k, v in toggles["towers"].items() if k in set(feed_of.values())}

    # ---- history: one record per recorded day, units = the towers ----
    history = []
    for d in sorted(days, key=lambda x: x["key"]):
        by = {u["id"]: u for u in d["units"]}
        units = []
        for t in towers:
            us = [by[b] for b in t["bots"] if b in by]
            units.append({"value": round(sum(u["value"] for u in us), 2),
                          "events": sum(u["events"] for u in us), "good": sum(u["good"] for u in us)})
        history.append({"key": d["key"], "total": d["total"], "events": d["events"], "good": d["good"],
                        "units": units, "hours": d["hours"], "watch": bool(d.get("watch_only")),
                        "note": d.get("note", "")})

    # ---- replayable days ----
    out_days = {}
    for d in sorted(days, key=lambda x: x["key"])[-KEEP_DAYS:]:
        key = d["key"]
        fp = vault / "feed" / f"{key}.json"
        if not fp.exists():
            continue
        feed = json.loads(fp.read_text())
        tdata = {}
        for t in tower_ids:
            f = feed["towers"].get(feed_of[t]) or {}
            tdata[t] = {"bars": [[round(b["o"], 2), round(b["h"], 2), round(b["l"], 2), round(b["c"], 2)]
                                 for b in f.get("series", [])],
                        "level": round(f["level"], 2) if f.get("level") is not None else None,
                        "range": [round(x, 2) for x in f["open_range"]] if f.get("open_range") else None}
        tr = []
        for r in trades:
            if r["day"] != key or r["bot"] not in slot_of:
                continue
            tr.append({"bot": r["bot"], "name": name_of.get(r["bot"], r["bot"]), "tower": slot_of[r["bot"]],
                       "side": "UP" if r["side"] == "call" else "DOWN",
                       "tin": secs(r["entry_time"]), "tout": secs(r["exit_time"]),
                       "uin": float(r["underlying_entry"] or 0), "uout": float(r["underlying_exit"] or 0),
                       "pnl": float(r["pnl_usd"]), "charged": float(r["pnl_usd_spread_charged"]),
                       "qty": int(r["qty"]), "reason": r["exit_reason"], "etype": r["entry_type"],
                       "score": int(r["score"]) if r["score"] not in ("", None) else None})
        tr.sort(key=lambda x: (x["tin"], x["bot"]))
        sg, seen = [], set()
        day_sig = [dict(r, tower=slot_of[r["bot"]]) for r in signals if r["day"] == key and r.get("bot") in slot_of]
        for r in day_sig:
            k = (r["tower"], r["time"], r["action"], r["reason"])
            if r["action"] == "buy" or k in seen:      # buys are shown as trades
                continue
            seen.add(k)
            n = sum(1 for x in day_sig if (x["tower"], x["time"], x["action"], x["reason"]) == k)
            sg.append({"t": secs(r["time"]), "tower": r["tower"], "action": r["action"], "reason": r["reason"],
                       "side": "UP" if r["direction"] == "up" else "DOWN", "etype": r["entry_type"],
                       "score": int(r["score"]) if r["score"] else None, "bots": n})
        counts = Counter(r["action"] for r in day_sig)
        reasons = Counter(r["reason"] for r in day_sig if r["action"] == "skip")
        out_days[key] = {"watch": bool(d.get("watch_only")), "note": d.get("note", ""), "towers": tdata,
                         "trades": tr, "signals": sg, "news": news_for(vault, key),
                         "sig": {"checks": len(day_sig), "buy": counts.get("buy", 0),
                                 "watch": counts.get("watch", 0), "skip": counts.get("skip", 0),
                                 "reasons": dict(reasons.most_common())}}

    # ---- per-bot results across every recorded trade, all rule versions, so the
    # bots' progression shows (Evan, 20 December 2026). "on_rule" counts the
    # trades made on the current version: only those count towards its pass mark.
    by_bot = defaultdict(list)
    for r in sorted(trades, key=lambda x: (x["day"], x["exit_time"])):
        by_bot[r["bot"]].append(r)
    versions = sorted({r["rule"] for r in trades} | {rule["rule"]})
    stats = []
    for b in bots:
        rows = by_bot.get(b["id"], [])
        pn = [float(r["pnl_usd"]) for r in rows]
        ch = [float(r["pnl_usd_spread_charged"]) for r in rows]
        wins, losses = [x for x in pn if x > 0], [x for x in pn if x <= 0]
        curve, c = [], 0.0
        for x in pn:
            c += x
            curve.append(round(c, 2))
        stats.append({"id": b["id"], "name": name_of[b["id"]], "tower": b["tower"], "risk": b["risk"],
                      "risk_pct": b["risk_pct"], "stop_atr": b["stop_atr"],
                      "book_start": b["book"], "book": books.get(b["id"], b["book"]),
                      "trades": len(pn), "on_rule": sum(1 for r in rows if r["rule"] == rule["rule"]),
                      "wins": len(wins), "total": round(sum(pn), 2),
                      "charged": round(sum(ch), 2),
                      "avg_win": round(sum(wins) / len(wins), 2) if wins else None,
                      "avg_loss": round(sum(losses) / len(losses), 2) if losses else None,
                      "worst": round(min(pn), 2) if pn else None, "curve": curve})

    news_cfg = tw / "config" / "news.json"
    news_flags = list(json.loads(news_cfg.read_text()).get("watch", {})) if news_cfg.exists() else []
    latest = max(out_days) if out_days else None
    now = datetime.now(ZoneInfo("America/New_York"))
    return {"built": now.strftime("%b %-d, %Y %-I:%M %p") + " ET", "built_at": int(now.timestamp() * 1000),
            "rule": rule["rule"] + (" (totals include " + ", ".join(v for v in versions if v != rule["rule"]) + ")"
                                    if len(versions) > 1 else ""),
            "rule_id": rule["rule"], "latest": latest,
            "first": history[0]["key"] if history else None,
            "verdict_at": rule["pass_mark"]["first_verdict_at_trades_per_bot"],
            "daily_loss_pct": rule["settings"]["daily_loss_pct"],
            "max_hold": rule["settings"]["max_hold_seconds"],
            "towers": towers, "bots": stats, "retired": retired, "toggles": toggles, "news_flags": news_flags, "closed": CLOSED, "weather": weather_for(vault, now),
            "days": out_days, "history": history}


if __name__ == "__main__":
    repo, out = Path(sys.argv[1]), Path(sys.argv[2])
    data = build(repo)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, separators=(",", ":")))
    print(f"{out}: {out.stat().st_size:,} bytes; days {list(data['days'])}; latest {data['latest']}; "
          f"trades {sum(b['trades'] for b in data['bots'])}")
