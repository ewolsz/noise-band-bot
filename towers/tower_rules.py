"""Scalp City towers: the trading rule in one place (towers_v1, towers_v2 and towers_v3).

Which version applies is decided by the settings in the rule file: towers_v2
adds a morning momentum window, a wave gate and a small-profit lock; towers_v3
adds a percent loss cap for each bot and a 90-second rule.

Pure functions on plain lists, so the rule can be tested without a broker.
A session is up to 390 one-minute bars, index 0 = the 9:30 bar.
Each bar is (open, high, low, close, volume).
Direction d is +1 (up, calls) or -1 (down, puts). 0 = none.
"""
from __future__ import annotations

N = 390

TOGGLES = ("auto_trading", "stop_loss", "daily_loss_limit", "trend_filter",
           "trailing_stops", "chop_filter", "profit_lock")


def minute_index(hhmm: str) -> int:
    """Index of the bar that ENDS at hh:mm (9:45 -> 14)."""
    h, m = map(int, hhmm.split(":"))
    return (h - 9) * 60 + m - 30 - 1


def fill_session(bars_by_index: dict, upto: int):
    """{index: bar} -> list of bars 0..upto with gaps carried forward.
    None if the session has no bar in its first 5 minutes."""
    first = min((i for i in bars_by_index if i >= 0), default=None)
    if first is None or first > 4:
        return None
    out, last = [], bars_by_index[first][0]
    for i in range(upto + 1):
        b = bars_by_index.get(i)
        if b is None:
            b = (last, last, last, last, 0.0)
        out.append(b)
        last = b[3]
    return out


def sign(x: float) -> int:
    return 1 if x > 0 else -1 if x < 0 else 0


# ---------------------------------------------------------------------------
# the opening read and direction
# ---------------------------------------------------------------------------

def opening_read(bars: list, n: int = 15) -> dict:
    """High, low and volume-weighted average price of the first n minutes.
    The average price is the day's level."""
    seg = bars[:n]
    pv = vv = 0.0
    for b in seg:
        pv += (b[1] + b[2] + b[3]) / 3.0 * b[4]
        vv += b[4]
    level = pv / vv if vv else sum(b[3] for b in seg) / len(seg)
    hi, lo = max(b[1] for b in seg), min(b[2] for b in seg)
    return {"open": seg[0][0], "high": hi, "low": lo, "range": hi - lo,
            "close": seg[-1][3], "level": level}


def direction(bars: list, read: dict, i: int, n: int = 15) -> int:
    """Direction as known at the close of bar i."""
    if i < n - 1:
        return 0
    c, lvl = bars[n - 1][3], read["level"]
    d = 1 if (c > lvl and c > read["open"]) else -1 if (c < lvl and c < read["open"]) else 0
    j = n - 1 + 5
    while j <= i:                      # each 5-minute close after 9:45
        d = sign(bars[j][3] - lvl) or d
        j += 5
    return d


def trend_5m(bars: list, i: int) -> int:
    """Last finished 5-minute close against the price 15 minutes before it."""
    j = i - ((i + 1) % 5)              # last index <= i that ends a 5-minute bar
    if j < 4:
        return 0
    ref = bars[j - 14][0] if j >= 14 else bars[0][0]
    return sign(bars[j][3] - ref)


def ema(values: list, n: int) -> float:
    k = 2.0 / (n + 1)
    e = values[0]
    for v in values[1:]:
        e = v * k + e * (1 - k)
    return e


def trend_1m(bars: list, i: int) -> int:
    closes = [b[3] for b in bars[: i + 1]]
    if len(closes) < 10:
        return 0
    return sign(ema(closes, 9) - ema(closes, 21))


def atr(bars: list, i: int, n: int = 14) -> float:
    """Average true range of the last n one-minute bars ending at i."""
    lo = max(1, i - n + 1)
    trs = []
    for j in range(lo, i + 1):
        h, l, pc = bars[j][1], bars[j][2], bars[j - 1][3]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(trs) / len(trs) if trs else 0.0


def level_crosses(bars: list, level: float, i: int, window: int = 30) -> int:
    """How many times the 1-minute close changed sides of the level."""
    n, prev = 0, 0
    for j in range(max(0, i - window + 1), i + 1):
        s = sign(bars[j][3] - level)
        if s and prev and s != prev:
            n += 1
        prev = s or prev
    return n


def is_chop(bars: list, read: dict, i: int, avg_open_range, s: dict) -> bool:
    if level_crosses(bars, read["level"], i, s["chop_window"]) >= s["chop_crosses"]:
        return True
    return bool(avg_open_range) and read["range"] < s["chop_range_ratio"] * avg_open_range


# ---------------------------------------------------------------------------
# entries
# ---------------------------------------------------------------------------

def against_run(bars: list, i: int, d: int) -> int:
    """How many bars in a row, ending at i-1, closed against the direction."""
    k, j = 0, i - 1
    while j >= 1 and d * (bars[j][3] - bars[j - 1][3]) < 0:
        k += 1
        j -= 1
    return k


def triggers(bars: list, read: dict, i: int, d: int, s: dict):
    """Entry triggers at the close of bar i. None if there is no trigger.
    {'pullback': bool, 'run': bars in the pullback}. A trigger without a
    pullback is only usable as a continuation entry."""
    if d == 0 or i < s["open_minutes"]:
        return None
    b, p = bars[i], bars[i - 1]
    thrust = b[3] > p[1] if d > 0 else b[3] < p[2]
    if not thrust or d * (b[3] - read["level"]) <= 0:
        return None
    run = against_run(bars, i, d)
    return {"pullback": run >= s["min_pullback_bars"], "run": run}


def entry_type(trig: dict, i: int, last_win_dir: int, d: int, s: dict):
    """Which kind of entry a trigger is for one bot. None = no entry.
    towers_v2: until the bar ending at s['momentum_until'] a trigger needs no
    pullback ('momentum'). After that, and always in towers_v1, an entry needs
    a pullback, or follows a winning trade in the same direction."""
    if trig["pullback"]:
        return "pullback"
    until = s.get("momentum_until")
    if until and i <= minute_index(until):
        return "momentum"
    if s.get("continuation_after_win") and last_win_dir == d:
        return "continuation"
    return None


def wave_move(bars: list, i: int, d: int, window: int = 30) -> float:
    """The move over the last `window` minutes in the direction, in percent."""
    j = max(0, i - window)
    return d * (bars[i][3] - bars[j][3]) / bars[i][3] * 100.0 if bars[i][3] else 0.0


def wave_blocks(bars: list, i: int, d: int, s: dict) -> bool:
    """towers_v2 wave gate: after the morning window, no entry unless the fund
    has moved at least s['wave_min_pct'] the trade's way over s['wave_window']
    minutes. Never applies inside the morning window, or in towers_v1."""
    if "wave_min_pct" not in s:
        return False
    until = s.get("momentum_until")
    if until and i <= minute_index(until):
        return False
    return wave_move(bars, i, d, s.get("wave_window", 30)) < s["wave_min_pct"]


def score(bars: list, read: dict, i: int, d: int, run: int, avg_open_range,
          others_agree: int, s: dict):
    """Likelihood score 0..100 and its parts. A points score, not a probability."""
    pts = s["score_points"]
    parts = {"base": pts["base"]}
    ratio = read["range"] / avg_open_range if avg_open_range else 0.0
    parts["opening_range"] = (pts["opening_range_at_least_average"] if ratio >= 1.0 else
                              pts["opening_range_at_least_three_quarters"] if ratio >= 0.75 else 0)
    move = d * (read["close"] - read["open"])
    parts["opening_move"] = (pts["opening_move_with_direction"]
                             if read["range"] > 0 and move / read["range"] >= 0.5 else 0)
    parts["trend_1m"] = pts["trend_1m_agrees"] if trend_1m(bars, i) == d else 0
    parts["trend_5m"] = pts["trend_5m_agrees"] if trend_5m(bars, i) == d else 0
    k = max(run, 3)
    pull = bars[max(0, i - k): i]
    held = all(d * ((b[2] if d > 0 else b[1]) - read["level"]) > 0 for b in pull)
    parts["held_level"] = pts["pullback_held_the_level"] if pull and held else 0
    lighter = 0
    if run >= 1:
        pb = bars[i - run: i]
        push = bars[max(0, i - run - 3): i - run]
        if push:
            pv, bv = sum(b[4] for b in push) / len(push), sum(b[4] for b in pb) / len(pb)
            if pv > 0 and bv < pv:
                lighter = pts["pullback_on_lighter_volume"]
    parts["lighter_volume"] = lighter
    parts["others_agree"] = (pts["both_other_towers_agree"] if others_agree >= 2 else
                             pts["one_other_tower_agrees"] if others_agree == 1 else 0)
    x = level_crosses(bars, read["level"], i, s["chop_window"])
    parts["clean"] = (pts["no_level_crosses_30m"] if x == 0 else
                      pts["one_level_cross_30m"] if x == 1 else 0)
    return min(100, sum(parts.values())), parts


def score_band(sc: float, s: dict):
    """The size and stop-gap factors for a score. None below the skip line."""
    best = None
    for b in sorted(s["score_bands"], key=lambda x: x["min"]):
        if sc >= b["min"]:
            best = b
    return best


def pick_contract(contracts: list, price: float):
    """Nearest strike to the price."""
    best = None
    for c in contracts:
        if c.get("tradable") is False:
            continue
        k = abs(float(c["strike_price"]) - price)
        if best is None or k < best[0]:
            best = (k, c)
    return best[1] if best else None


def size(budget_full: float, size_factor: float, gap: float, bid: float, ask: float,
         book: float, s: dict) -> int:
    """Contracts to buy. budget_full is the most this trade may lose."""
    if ask <= 0 or gap <= 0 or budget_full <= 0:
        return 0
    loss_each = (s["assumed_delta"] * gap + max(0.0, ask - bid)) * 100.0
    n = int((budget_full * size_factor) // loss_each)
    if n < 1:
        n = 1 if loss_each <= budget_full else 0
    cap_premium = int((s["max_premium_pct_of_book"] * book) // (ask * 100.0))
    return max(0, min(n, cap_premium, s["max_contracts"]))


# ---------------------------------------------------------------------------
# exits
# ---------------------------------------------------------------------------

def exit_check(pos: dict, u, bid, held_seconds: float, tg: dict, s: dict):
    """What to do with an open trade right now.
    pos: d, entry_u, entry_px, qty, gap, max_loss, best_u, peak_bid, half_sold.
    u = underlying price (None if unknown), bid = option bid (None/0 if unknown).
    Returns (action, reason): action is None, 'all' or 'half'.
    Updates pos['best_u'] and pos['peak_bid']."""
    d = pos["d"]
    if u and pos.get("entry_u"):
        if d * (u - pos["best_u"]) > 0:
            pos["best_u"] = u
    if bid and bid > pos["peak_bid"]:
        pos["peak_bid"] = bid
    if bid and pos.get("entry_px"):                        # the trade's path, for its note in the Vault
        if bid < pos.get("low_bid", pos["entry_px"]):
            pos["low_bid"] = bid
        for mark in (60, 90):
            if held_seconds >= mark and f"g{mark}" not in pos:
                pos[f"g{mark}"] = bid / pos["entry_px"] - 1.0

    if held_seconds >= s["max_hold_seconds"]:
        return "all", "5-minute limit"

    if tg.get("stop_loss", True):
        # towers_v3: a loss cap on the option's own price, measured the way the lock is
        # (Evan, 21 December 2026: 3% low, 5% moderate, 7% high on QQQ; 5% SPY and IWM).
        cap = pos.get("loss_cap")
        if cap and bid and pos.get("entry_px") and bid / pos["entry_px"] - 1.0 <= -cap + 1e-9:
            return "all", "loss cap"
        if u and pos.get("entry_u"):
            anchor = pos["best_u"] if tg.get("trailing_stops", True) else pos["entry_u"]
            stop = anchor - d * pos["gap"]
            if d * (u - stop) <= 0:
                moved = d * (anchor - pos["entry_u"]) > 0
                return "all", "trailing stop" if moved else "stop"
        if bid and (pos["entry_px"] - bid) * 100.0 * pos["qty"] >= pos["max_loss"]:
            return "all", "max loss"

    if tg.get("profit_lock", True) and bid and "lock_floor_gain" in s:
        # towers_v2: small profits (Evan, 20 December 2026).
        #   up 15%: sell.
        #   has been up 7% or more: sell once it is 2 points below its best.
        #   has been up 5% but never 7%: sell as soon as it drops below 5%.
        e = pos["entry_px"]
        gain, peak_gain = bid / e - 1.0, pos["peak_bid"] / e - 1.0
        tiny = 1e-9                                        # 2.10 / 2.00 - 1 is 0.05000000000000004
        if gain >= s["take_profit_gain"] - tiny:
            return "all", "profit target"
        if peak_gain >= s["lock_trail_from_gain"] - tiny:
            if gain <= peak_gain - s["lock_trail_points"] + tiny:
                return "all", "profit lock"
        elif peak_gain >= s["lock_floor_gain"] - tiny and gain < s["lock_floor_gain"] - tiny:
            return "all", "profit lock"
    elif tg.get("profit_lock", True) and bid:
        e = pos["entry_px"]
        peak_gain = pos["peak_bid"] / e - 1.0
        if peak_gain >= s["lock_at_gain"]:
            floor = e + s["lock_giveback"] * (pos["peak_bid"] - e)
            if bid <= floor:
                return "all", "profit lock"
            if not pos.get("half_sold") and pos["qty"] >= 2 and bid / e - 1.0 >= s["lock_at_gain"]:
                return "half", "lock half"
        elif peak_gain >= s["breakeven_at_gain"] and bid <= e:
            return "all", "break-even"

    # towers_v3: the 90-second rule (Evan, 21 December 2026). A trade still open after
    # that long that has never been up to the lock's first line is hovering: sell it.
    hover = s.get("hover_seconds")
    if hover and held_seconds >= hover and "lock_floor_gain" in s and pos.get("entry_px"):
        if pos["peak_bid"] / pos["entry_px"] - 1.0 < s["lock_floor_gain"] - 1e-9:
            return "all", f"{int(hover)}-second rule"
    return None, ""


def path_note(pos: dict) -> str:
    """The trade's path on the bid against the price paid: its best gain, its worst
    dip, and where it stood at 60 and 90 seconds if it was still open then."""
    e = pos.get("entry_px")
    if not e:
        return ""
    out = f"best {(pos['peak_bid'] / e - 1.0) * 100:+.1f}% worst {(pos.get('low_bid', e) / e - 1.0) * 100:+.1f}%"
    for mark in (60, 90):
        if f"g{mark}" in pos:
            out += f" at{mark} {pos[f'g{mark}'] * 100:+.1f}%"
    return out
