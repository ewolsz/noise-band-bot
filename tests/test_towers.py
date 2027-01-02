"""Self-check for the Scalp City towers.

These tests use made-up prices and a pretend broker. They prove the plumbing
(the rule is applied as written, limits hold, the books add up). They say
nothing about whether the rule makes money.
"""
import contextlib
import io
import json
import math
import random
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "towers"))
import tower_bot as TB      # noqa: E402
import tower_rules as R     # noqa: E402
import set_toggle as ST     # noqa: E402
import live_feed as LF      # noqa: E402
import live_relay as LR     # noqa: E402

ET = TB.ET
V1_FILE = ROOT / "towers" / "rules" / "towers_v1.json"
RULE = TB.load_rule(V1_FILE)          # the first rule version: its code paths stay tested
S = RULE["settings"]
V2_FILE = ROOT / "towers" / "rules" / "towers_v2.json"
RULE2 = TB.load_rule(V2_FILE)         # traded 21 to 28 December 2026: its code paths stay tested
S2 = RULE2["settings"]
V3_FILE = ROOT / "towers" / "rules" / "towers_v3.json"
RULE3 = TB.load_rule(V3_FILE)         # traded 29 to 31 December 2026: its code paths stay tested
S3 = RULE3["settings"]
RULE4 = TB.load_rule()                # the rule the bot trades (towers_v4, from 4 January 2027)
S4 = RULE4["settings"]


def flat_bars(n, price=100.0, vol=100.0):
    return [(price, price + 0.05, price - 0.05, price, vol) for _ in range(n)]


def bar(o, c, vol=100.0, pad=0.02):
    return (o, max(o, c) + pad, min(o, c) - pad, c, vol)


class RuleTests(unittest.TestCase):
    def test_opening_read_level_is_volume_weighted(self):
        bars = [(100, 100, 100, 100, 1.0)] * 14 + [(110, 110, 110, 110, 14.0)]
        r = R.opening_read(bars, 15)
        self.assertAlmostEqual(r["level"], 105.0)
        self.assertEqual((r["high"], r["low"], r["open"], r["close"]), (110, 100, 100, 110))

    def test_direction_needs_level_and_open_then_follows_5_minute_closes(self):
        up = [bar(100 + i * 0.1, 100 + (i + 1) * 0.1) for i in range(15)]
        r = R.opening_read(up, 15)
        self.assertEqual(R.direction(up, r, 14), 1)
        self.assertEqual(R.direction(up, r, 10), 0)
        mixed = up[:14] + [bar(101.4, 100.0)]            # back to the open: below level, not below open
        self.assertEqual(R.direction(mixed, R.opening_read(mixed, 15), 14), 0)
        down_later = up + [bar(101.5, 99.0)] * 5          # the 9:50 bar closes under the level
        self.assertEqual(R.direction(down_later, r, 18), 1)
        self.assertEqual(R.direction(down_later, r, 19), -1)

    def test_pullback_trigger_needs_two_bars_against_then_a_close_beyond(self):
        bars = [bar(100 + i * 0.1, 100 + (i + 1) * 0.1) for i in range(16)]      # up to 101.6
        r = R.opening_read(bars, 15)
        bars += [bar(101.6, 101.5), bar(101.5, 101.4)]                           # two against
        self.assertIsNone(R.triggers(bars, r, 17, 1, S))                         # no thrust yet
        bars.append(bar(101.4, 101.7))                                           # closes past prior high
        t = R.triggers(bars, r, 18, 1, S)
        self.assertEqual(t, {"pullback": True, "run": 2})
        one = bars[:17] + [bar(101.5, 101.9)]                                    # only one bar against
        self.assertEqual(R.triggers(one, r, 17, 1, S)["pullback"], False)
        self.assertIsNone(R.triggers(bars, r, 18, 0, S))                         # no direction, no trigger
        self.assertIsNone(R.triggers(bars, r, 18, -1, S))                        # wrong side of the level

    def test_no_trigger_before_9_45(self):
        bars = [bar(100 + i * 0.1, 100 + (i + 1) * 0.1) for i in range(15)]
        self.assertIsNone(R.triggers(bars, R.opening_read(bars, 15), 14, 1, S))

    def test_score_stays_in_range_and_bands(self):
        bars = [bar(100 + i * 0.1, 100 + (i + 1) * 0.1) for i in range(30)]
        r = R.opening_read(bars, 15)
        sc, parts = R.score(bars, r, 29, 1, 0, r["range"], 2, S)
        self.assertTrue(0 <= sc <= 100)
        self.assertEqual(sum(S["score_points"][k] for k in (
            "base", "opening_range_at_least_average", "opening_move_with_direction", "trend_1m_agrees",
            "trend_5m_agrees", "pullback_held_the_level", "pullback_on_lighter_volume",
            "both_other_towers_agree", "no_level_crosses_30m")), 100)
        self.assertIsNone(R.score_band(44, S))
        self.assertEqual(R.score_band(45, S)["size"], 0.5)
        self.assertEqual(R.score_band(74, S)["size"], 0.75)
        self.assertEqual(R.score_band(100, S)["gap"], 1.2)

    def test_size(self):
        # gap 0.40, spread 0.02 -> expected loss (0.5*0.40 + 0.02)*100 = $22 a contract
        self.assertEqual(R.size(100, 1.0, 0.40, 2.00, 2.02, 10000, S), 4)
        self.assertEqual(R.size(100, 0.5, 0.40, 2.00, 2.02, 10000, S), 2)
        self.assertEqual(R.size(30, 0.5, 0.40, 2.00, 2.02, 10000, S), 1)      # half budget too small, one fits
        self.assertEqual(R.size(20, 1.0, 0.40, 2.00, 2.02, 10000, S), 0)      # one contract is over budget
        self.assertEqual(R.size(5000, 1.0, 0.40, 2.00, 2.02, 10000, S), 12)   # premium cap: 25% of book
        self.assertEqual(R.size(5000, 1.0, 0.02, 0.50, 0.51, 10000, S), 20)   # contract cap

    def pos(self, **kw):
        p = {"d": 1, "entry_u": 500.0, "best_u": 500.0, "entry_px": 2.0, "qty": 4, "gap": 0.30,
             "max_loss": 100.0, "peak_bid": 2.0, "half_sold": False}
        p.update(kw)
        return p

    def test_exits(self):
        on = {k: True for k in R.TOGGLES}
        self.assertEqual(R.exit_check(self.pos(), 500.1, 2.01, 10, on, S), (None, ""))
        self.assertEqual(R.exit_check(self.pos(), 500.1, 2.01, 300, on, S)[1], "5-minute limit")
        self.assertEqual(R.exit_check(self.pos(), 499.70, 1.90, 10, on, S)[1], "stop")
        self.assertEqual(R.exit_check(self.pos(d=-1), 500.30, 1.90, 10, on, S)[1], "stop")
        p = self.pos()
        self.assertEqual(R.exit_check(p, 500.50, 2.20, 10, on, S), (None, ""))       # best price moves up
        self.assertEqual(R.exit_check(p, 500.20, 2.10, 20, on, S)[1], "trailing stop")
        self.assertEqual(R.exit_check(self.pos(), 500.0, 1.75, 10, on, S)[1], "max loss")
        p = self.pos()
        R.exit_check(p, 500.2, 2.45, 10, on, S)                                       # was up 22%
        self.assertEqual(R.exit_check(p, 500.2, 2.00, 20, on, S)[1], "break-even")
        p = self.pos()
        self.assertEqual(R.exit_check(p, 500.2, 2.90, 10, on, S), ("half", "lock half"))
        p["half_sold"] = True
        self.assertEqual(R.exit_check(p, 500.2, 2.90, 15, on, S), (None, ""))
        self.assertEqual(R.exit_check(p, 500.2, 2.45, 20, on, S)[1], "profit lock")   # gave back half of +0.90

    def test_exits_respect_the_switches(self):
        off = {k: True for k in R.TOGGLES}
        off["stop_loss"] = False
        self.assertEqual(R.exit_check(self.pos(), 499.0, 1.0, 10, off, S), (None, ""))
        off = {k: True for k in R.TOGGLES}
        off["trailing_stops"] = False
        p = self.pos()
        R.exit_check(p, 500.50, 2.20, 10, off, S)
        self.assertEqual(R.exit_check(p, 500.20, 2.10, 20, off, S), (None, ""))       # fixed stop is 499.70
        off = {k: True for k in R.TOGGLES}
        off["profit_lock"] = False
        p = self.pos()
        self.assertEqual(R.exit_check(p, 500.2, 2.90, 10, off, S), (None, ""))

    def test_missing_prices_still_time_out(self):
        on = {k: True for k in R.TOGGLES}
        self.assertEqual(R.exit_check(self.pos(), None, 0, 10, on, S), (None, ""))
        self.assertEqual(R.exit_check(self.pos(), None, 0, 301, on, S)[0], "all")

    def test_chop(self):
        bars = flat_bars(15)
        r = R.opening_read(bars, 15)
        zig = bars + [bar(100, 100.2), bar(100.2, 99.8), bar(99.8, 100.2), bar(100.2, 99.8)]
        self.assertTrue(R.is_chop(zig, r, 18, None, S))
        self.assertTrue(R.is_chop(bars + [bar(100, 100.3)], r, 15, r["range"] * 3, S))   # narrow open
        self.assertFalse(R.is_chop(bars + [bar(100, 100.3)], r, 15, r["range"], S))

    def test_tags_and_switch_script(self):
        t = TB.make_tag("2026-12-14", "qqq-trend", 7, "B")
        self.assertEqual(TB.parse_tag(t), {"day": "2026-12-14", "bot": "qqqtrend", "seq": 7, "side": "B"})
        self.assertIsNone(TB.parse_tag("nb-20261123-P-u63203-d412"))
        d = json.loads((ROOT / "towers" / "config" / "toggles.json").read_text())
        ST.set_toggle(d, "QQQ", "trend_filter", "off")
        self.assertFalse(d["towers"]["QQQ"]["trend_filter"])
        self.assertTrue(d["towers"]["SPY"]["trend_filter"])
        ST.set_toggle(d, "ALL", "chop_filter", "off")
        self.assertFalse(any(t["chop_filter"] for t in d["towers"].values()))
        ST.set_toggle(d, "ALL", "all_stop", "on")
        self.assertTrue(d["master"]["all_stop"])

    def test_rule_file_matches_evans_numbers(self):
        by = {b["id"]: b for b in RULE["bots"]}
        self.assertEqual([by[k]["risk_pct"] for k in ("qqq", "qqq-og", "qqq-trend", "spy", "iwm")],
                         [0.01, 0.02, 0.05, 0.02, 0.02])
        self.assertTrue(all(b["book"] == 10000 for b in RULE["bots"]))
        self.assertEqual((S["daily_loss_pct"], S["max_hold_seconds"], S["skip_below_score"]), (0.05, 300, 45))
        self.assertTrue(RULE["paper"])
        self.assertEqual(TB.TRADING_URL, "https://paper-api.alpaca.markets")


class RuleV2Tests(unittest.TestCase):
    """towers_v2 (Evan, 20 December 2026): a morning window that needs no
    pullback, a wave gate after it, and a small-profit lock."""

    def pos(self, **kw):
        p = {"d": 1, "entry_u": 500.0, "best_u": 500.0, "entry_px": 2.0, "qty": 4, "gap": 0.30,
             "max_loss": 100.0, "peak_bid": 2.0, "half_sold": False}
        p.update(kw)
        return p

    def test_towers_v2_keeps_evans_numbers(self):
        self.assertEqual(RULE2["rule"], "towers_v2")
        self.assertTrue(RULE2["paper"])
        self.assertEqual(S2["momentum_until"], "10:30")
        self.assertEqual((S2["lock_floor_gain"], S2["lock_trail_from_gain"], S2["lock_trail_points"],
                          S2["take_profit_gain"]), (0.05, 0.07, 0.02, 0.15))
        self.assertEqual(S2["max_hold_seconds"], 300)
        self.assertNotIn("wave_min_pct", S2, "the wave gate is held back (Evan, 20 December 2026)")
        self.assertEqual(RULE2["bots"], RULE["bots"])                      # same five bots and risk settings
        same = [k for k in S if k not in ("breakeven_at_gain", "lock_at_gain", "lock_giveback")]
        self.assertTrue(all(S2[k] == S[k] for k in same), "nothing else changed from towers_v1")

    def test_morning_entry_needs_no_pullback_until_10_30(self):
        thrust, pull = {"pullback": False, "run": 0}, {"pullback": True, "run": 2}
        first, last = S2["open_minutes"], R.minute_index("10:30")
        for i in (first, 40, last):
            self.assertEqual(R.entry_type(thrust, i, 0, 1, S2), "momentum", i)
            self.assertEqual(R.entry_type(thrust, i, 0, -1, S2), "momentum", i)       # puts as well as calls
            self.assertEqual(R.entry_type(pull, i, 0, 1, S2), "pullback", i)
        # after 10:30 the two-bar pullback is needed again, or a winning trade the same way
        self.assertIsNone(R.entry_type(thrust, last + 1, 0, 1, S2))
        self.assertIsNone(R.entry_type(thrust, last + 1, -1, 1, S2))
        self.assertEqual(R.entry_type(thrust, last + 1, 1, 1, S2), "continuation")
        self.assertEqual(R.entry_type(pull, 200, 0, 1, S2), "pullback")
        # towers_v1 never had the morning entry
        self.assertIsNone(R.entry_type(thrust, 20, 0, 1, S))
        self.assertEqual(R.entry_type(thrust, 20, 1, 1, S), "continuation")

    def test_wave_gate_is_parked_and_would_only_act_after_the_morning_window(self):
        flat = flat_bars(120, 500.0)
        self.assertFalse(R.wave_blocks(flat, 100, 1, RULE2["settings"]))   # not in towers_v2: never blocks
        S2 = dict(RULE2["settings"], wave_window=30, wave_min_pct=0.35)    # as a later version would set it
        last = R.minute_index("10:30")
        self.assertFalse(R.wave_blocks(flat, 30, 1, S2))                   # 10:01: morning, never blocked
        self.assertFalse(R.wave_blocks(flat, last, 1, S2))
        self.assertTrue(R.wave_blocks(flat, last + 1, 1, S2))              # flat market after 10:30: blocked
        up = [bar(500 + i * 0.07, 500 + (i + 1) * 0.07) for i in range(120)]   # +2.1 in 30 min = +0.41%
        self.assertGreater(R.wave_move(up, 100, 1, 30), 0.35)
        self.assertFalse(R.wave_blocks(up, 100, 1, S2))                    # a wave the trade's way: allowed
        self.assertTrue(R.wave_blocks(up, 100, -1, S2))                    # puts against a rising fund: blocked
        slow = [bar(500 + i * 0.04, 500 + (i + 1) * 0.04) for i in range(120)]  # +0.24% in 30 min
        self.assertTrue(R.wave_blocks(slow, 100, 1, S2))
        self.assertFalse(R.wave_blocks(flat, 100, 1, S))                   # towers_v1 has no wave gate

    def test_small_profit_lock(self):
        on = {k: True for k in R.TOGGLES}
        chk = lambda p, bid, secs=10: R.exit_check(p, 500.1, bid, secs, on, S2)
        hold, lock = (None, ""), ("all", "profit lock")
        # reached +5% or +6% but never +7%: sold as soon as it drops below +5%
        p = self.pos()                                                     # paid 2.00
        self.assertEqual(chk(p, 2.09), hold)                               # +4.5%: lock not reached yet
        self.assertEqual(chk(p, 2.08), hold)                               # dipping before ever reaching +5%: no lock
        self.assertEqual(chk(p, 2.10), hold)                               # +5%
        self.assertEqual(chk(p, 2.13), hold)                               # +6.5%
        self.assertEqual(chk(p, 2.10), hold)                               # back to exactly +5%: not below it
        self.assertEqual(chk(p, 2.09), lock)                               # below +5%: sell
        # reached +7% or more: sold 2 points below its best
        p = self.pos()
        self.assertEqual(chk(p, 2.14), hold)                               # +7%
        self.assertEqual(chk(p, 2.11), hold)                               # +5.5%: only 1.5 points off the best
        self.assertEqual(chk(p, 2.10), lock)                               # +5% = 2 points below +7%
        p = self.pos()
        self.assertEqual(chk(p, 2.20), hold)                               # best +10%
        self.assertEqual(chk(p, 2.17), hold)                               # +8.5%
        self.assertEqual(chk(p, 2.24), hold)                               # new best +12%
        self.assertEqual(chk(p, 2.21), hold)                               # +10.5%
        self.assertEqual(chk(p, 2.20), lock)                               # +10% = 2 points below +12%
        p = self.pos()
        chk(p, 2.20)
        self.assertEqual(chk(p, 1.98), lock)                               # gapped through: still sold
        # +15%: sold at once
        self.assertEqual(chk(self.pos(), 2.30), ("all", "profit target"))
        self.assertEqual(chk(self.pos(), 2.29), hold)
        # the 5-minute limit and the stops come first, and the switch turns the lock off
        self.assertEqual(chk(self.pos(), 2.30, 300)[1], "5-minute limit")
        self.assertEqual(R.exit_check(self.pos(), 499.60, 1.90, 10, on, S2)[1], "stop")
        off = dict(on, profit_lock=False)
        self.assertEqual(R.exit_check(self.pos(), 500.3, 2.40, 10, off, S2), hold)
        # towers_v1 keeps its own locks
        self.assertEqual(R.exit_check(self.pos(), 500.2, 2.30, 10, on, S), hold)


class V3Tests(unittest.TestCase):
    """towers_v3 (Evan, 28 December 2026): towers_v2 with two changes and nothing else.
    The contract expires on the next trading day, and there is no IWM bot. The
    towers_v3 written on 21 December (a loss cap and a 90-second rule) was wiped."""

    def pos(self, **kw):
        p = {"d": 1, "entry_u": 500.0, "best_u": 500.0, "entry_px": 2.0, "qty": 4, "gap": 0.6,
             "max_loss": 100.0, "peak_bid": 2.0, "half_sold": False}
        p.update(kw)
        return p

    def test_towers_v3_is_kept_for_the_record(self):
        self.assertEqual(RULE3["rule"], "towers_v3")
        self.assertFalse(hasattr(TB, "SHADOW_FILE"), "no held version is followed beside the live rule")

    def test_towers_v3_is_towers_v2_with_two_changes(self):
        self.assertEqual({k: v for k, v in S3.items() if k != "expiry"}, S2, "no other setting changed")
        self.assertEqual(S3["expiry"], "next_trading_day")
        self.assertNotIn("expiry", S2)
        self.assertEqual(RULE3["bots"], [b for b in RULE2["bots"] if b["id"] != "iwm"])
        self.assertEqual([b["id"] for b in RULE3["bots"]], ["qqq", "qqq-og", "qqq-trend", "spy"])
        self.assertEqual(RULE3["watch_towers"], ["IWM"])
        self.assertEqual(RULE3["pass_mark"]["checks"], RULE2["pass_mark"]["checks"])
        self.assertTrue(RULE3["pass_mark"]["written_before_first_trade"])
        self.assertTrue(RULE3["paper"])

    def test_nothing_is_left_of_the_withdrawn_version(self):
        self.assertNotIn("hover_seconds", S3)
        self.assertFalse(any("loss_cap_pct" in b for b in RULE3["bots"]))
        on = {k: True for k in R.TOGGLES}
        # a trade down 10% at 120 seconds is held: no percent loss cap and no 90-second rule
        self.assertEqual(R.exit_check(self.pos(), 500.1, 1.80, 120, on, S3), (None, ""))
        src = (ROOT / "towers" / "tower_bot.py").read_text() + (ROOT / "towers" / "tower_rules.py").read_text()
        for word in ("loss_cap", "hover_seconds", "shadow"):
            self.assertNotIn(word, src)

    def test_the_loss_limits_of_towers_v2_are_all_still_there(self):
        on = {k: True for k in R.TOGGLES}
        chk = lambda p, u, bid, secs: R.exit_check(p, u, bid, secs, on, S3)
        self.assertEqual(chk(self.pos(), 499.39, 1.90, 10), ("all", "stop"))            # QQQ past the stop distance
        self.assertEqual(chk(self.pos(), 500.1, 1.74, 10), ("all", "max loss"))         # 4 x $0.26 x 100 = $104 > $100
        self.assertEqual(chk(self.pos(), 500.1, 1.90, 300)[1], "5-minute limit")
        self.assertEqual(chk(self.pos(), 500.1, 2.30, 10), ("all", "profit target"))
        self.assertEqual((S3["daily_loss_pct"], S3["max_premium_pct_of_book"], S3["max_contracts"]), (0.05, 0.25, 20))

    def test_contract_day(self):
        self.assertEqual(TB.contract_day("QQQ261230C00676000"), "2026-12-30")
        self.assertEqual(TB.contract_day("SPY270104P00738000"), "2027-01-04")
        self.assertEqual(TB.contract_day("nonsense"), "")

    def test_each_trade_logs_its_path(self):
        on = {k: True for k in R.TOGGLES}
        p = self.pos()
        for bid, secs in ((1.98, 5), (2.06, 30), (2.02, 61), (2.03, 75)):
            self.assertEqual(R.exit_check(p, 500.1, bid, secs, on, S3), (None, ""))
        R.exit_check(p, 500.1, 2.04, 91, on, S3)
        self.assertEqual(R.path_note(p), "best +3.0% worst -1.0% at60 +1.0% at90 +2.0%")


class V4Tests(unittest.TestCase):
    """towers_v4 (Evan, 29 December 2026): towers_v3 with one change and nothing else.
    Each bot sells its whole trade the first time the bid is up by its own target
    (QQQ low, QQQ moderate and SPY 3%, QQQ high 5%). The 5%, 7% and 15% steps are gone.
    The stop distances stay as they were."""

    def pos(self, **kw):
        p = {"d": 1, "entry_u": 500.0, "best_u": 500.0, "entry_px": 2.0, "qty": 4, "gap": 0.6,
             "max_loss": 100.0, "peak_bid": 2.0, "half_sold": False}
        p.update(kw)
        return p

    def test_the_bot_trades_towers_v4(self):
        self.assertEqual(TB.RULE_FILE.name, "towers_v4.json")
        self.assertEqual(TB.load_rule()["rule"], "towers_v4")
        self.assertFalse(hasattr(TB, "SHADOW_FILE"), "no held version is followed beside the live rule")

    def test_towers_v4_is_towers_v3_with_one_change(self):
        steps = ("lock_floor_gain", "take_profit_gain", "lock_trail_from_gain", "lock_trail_points")
        self.assertEqual(S4, {k: v for k, v in S3.items() if k not in steps}, "no other setting changed")
        for k in steps:
            self.assertNotIn(k, S4)
        self.assertEqual([{k: v for k, v in b.items() if k != "profit_target"} for b in RULE4["bots"]], RULE3["bots"],
                         "the bots, their loss budgets and their stop distances are towers_v3's")
        self.assertEqual({b["id"]: b["profit_target"] for b in RULE4["bots"]},
                         {"qqq": 0.03, "qqq-og": 0.03, "qqq-trend": 0.05, "spy": 0.03})
        self.assertEqual({b["id"]: b["stop_atr"] for b in RULE4["bots"]},
                         {"qqq": 1.0, "qqq-og": 1.5, "qqq-trend": 2.5, "spy": 1.5})
        self.assertFalse(any("profit_target" in b for b in RULE3["bots"]))
        self.assertEqual(RULE4["watch_towers"], RULE3["watch_towers"])
        self.assertEqual(S4["expiry"], "next_trading_day")
        self.assertEqual(RULE4["pass_mark"]["checks"], RULE3["pass_mark"]["checks"])
        self.assertTrue(RULE4["pass_mark"]["written_before_first_trade"])
        self.assertTrue(RULE4["paper"])

    def test_each_bot_sells_the_whole_trade_at_its_own_target(self):
        on = {k: True for k in R.TOGGLES}
        hold, sell = (None, ""), ("all", "profit target")
        three, five = dict(S4, profit_target=0.03), dict(S4, profit_target=0.05)
        chk = lambda s, p, bid, secs=10: R.exit_check(p, 500.1, bid, secs, on, s)
        # a 3% bot (QQQ low, QQQ moderate, SPY), paid 2.00
        self.assertEqual(chk(three, self.pos(), 2.05), hold)               # +2.5%
        self.assertEqual(chk(three, self.pos(), 2.06), sell)               # +3%: everything is sold
        self.assertEqual(chk(three, self.pos(), 2.30), sell)               # a jump past the target is sold too
        self.assertEqual(chk(three, self.pos(entry_px=3.21), 3.30), hold)  # +2.8%
        self.assertEqual(chk(three, self.pos(entry_px=3.21), 3.31), sell)  # +3.1%
        # the 5% bot (QQQ high)
        self.assertEqual(chk(five, self.pos(), 2.06), hold)                # +3% is not its target
        self.assertEqual(chk(five, self.pos(), 2.09), hold)                # +4.5%
        self.assertEqual(chk(five, self.pos(), 2.10), sell)                # +5%
        # it is always the whole trade, never a half
        self.assertEqual(chk(three, self.pos(qty=8), 2.06)[0], "all")

    def test_the_old_profit_steps_are_gone(self):
        on = {k: True for k in R.TOGGLES}
        five = dict(S4, profit_target=0.05)
        p = self.pos()
        for bid in (2.09, 2.04, 2.08, 2.01):                               # up 4.5%, then back to +0.5%: no lock, no trail
            self.assertEqual(R.exit_check(p, 500.1, bid, 10, on, five), (None, ""))
        self.assertEqual(R.exit_check(p, 500.1, 2.10, 20, on, five), ("all", "profit target"))
        # the towers_v3 steps, on the same prices, would have held +3% and sold a fall below +5%
        self.assertEqual(R.exit_check(self.pos(), 500.1, 2.06, 10, on, S3), (None, ""))
        p3 = self.pos()
        R.exit_check(p3, 500.1, 2.12, 10, on, S3)
        self.assertEqual(R.exit_check(p3, 500.1, 2.09, 20, on, S3), ("all", "profit lock"))

    def test_the_loss_side_is_towers_v3s(self):
        on = {k: True for k in R.TOGGLES}
        three = dict(S4, profit_target=0.03)
        chk = lambda p, u, bid, secs: R.exit_check(p, u, bid, secs, on, three)
        self.assertEqual(chk(self.pos(), 499.39, 1.90, 10), ("all", "stop"))            # the fund past the stop distance
        self.assertEqual(chk(self.pos(), 500.1, 1.74, 10), ("all", "max loss"))         # 4 x $0.26 x 100 = $104 > $100
        self.assertEqual(chk(self.pos(), 500.1, 1.90, 300)[1], "5-minute limit")
        self.assertEqual(chk(self.pos(), 500.1, 2.30, 300)[1], "5-minute limit")        # the time limit comes before the target
        self.assertEqual(chk(self.pos(), 499.39, 2.06, 10), ("all", "stop"))            # and so does a stop
        p = self.pos()
        chk(p, 500.50, 2.03, 10)
        self.assertEqual(chk(p, 499.89, 2.02, 20), ("all", "trailing stop"))            # the trailing stop still follows the best price
        self.assertEqual((S4["daily_loss_pct"], S4["max_premium_pct_of_book"], S4["max_contracts"], S4["max_hold_seconds"]),
                         (0.05, 0.25, 20, 300))

    def test_the_profit_lock_switch_turns_the_target_off(self):
        on = {k: True for k in R.TOGGLES}
        off = dict(on, profit_lock=False)
        self.assertEqual(R.exit_check(self.pos(), 500.1, 2.40, 10, off, dict(S4, profit_target=0.03)), (None, ""))

    def test_a_rule_with_no_target_and_no_steps_takes_no_profit_and_does_not_break(self):
        on = {k: True for k in R.TOGGLES}
        self.assertEqual(R.exit_check(self.pos(), 500.1, 2.40, 10, on, S4), (None, ""))

    def test_the_engine_gives_each_bot_its_own_target(self):
        h = Harness(TB.at(MON, "09:20"), rule=RULE4)
        self.addCleanup(h.close)
        e = h.engine()
        got = {b.id: e.exit_settings(b).get("profit_target") for b in e.bots}
        self.assertEqual(got, {"qqq": 0.03, "qqq-og": 0.03, "qqq-trend": 0.05, "spy": 0.03})
        for b in e.bots:
            self.assertEqual({k: v for k, v in e.exit_settings(b).items() if k != "profit_target"}, S4)
        h3 = Harness(TB.at(MON, "09:20"), rule=RULE3)
        self.addCleanup(h3.close)
        e3 = h3.engine()
        for b in e3.bots:
            self.assertEqual(e3.exit_settings(b), S3, "towers_v3 keeps its steps and gets no target")


# ---------------------------------------------------------------------------
# a pretend clock and broker
# ---------------------------------------------------------------------------

class Clock:
    def __init__(self, t):
        self.t = t

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += timedelta(seconds=s)


class FakeBroker:
    STEP = 5                                              # seconds between price points

    def __init__(self, clock, seed=1, drift=None):
        self.clock, self.orders_, self.n = clock, [], 0
        self.paths: dict = {}
        self.seed, self.drift = seed, drift or {"QQQ": 0.006, "SPY": 0.0048, "IWM": -0.0036}
        self.start = {"QQQ": 520.0, "SPY": 600.0, "IWM": 230.0}
        self.fail_quotes = False
        self.contract_asks: list = []
        self.no_expiry: set = set()

    # prices -----------------------------------------------------------------
    def path(self, sym, day):
        key = (sym, day)
        if key not in self.paths:
            rng = random.Random(f"{self.seed}-{sym}-{day}")
            p, out = self.start[sym], []
            for k in range(390 * 60 // self.STEP + 1):
                wave = math.sin(k / 20.0) * 0.03                   # pullbacks
                p += self.drift[sym] + wave + rng.gauss(0, 0.05) * (p / 500)
                out.append(round(p, 2))
            self.paths[key] = out
        return self.paths[key]

    def price(self, sym, t=None):
        t = t or self.clock.now()
        day = t.strftime("%Y-%m-%d")
        secs = (t - TB.at(day, "09:30")).total_seconds()
        path = self.path(sym, day)
        return path[min(max(int(secs // self.STEP), 0), len(path) - 1)]

    # trading ----------------------------------------------------------------
    def calendar(self, start, end):
        d, out = datetime.fromisoformat(start), []
        while d <= datetime.fromisoformat(end):
            if d.weekday() < 5:
                out.append({"date": d.strftime("%Y-%m-%d"), "open": "09:30", "close": "16:00"})
            d += timedelta(days=1)
        return out

    def account(self):
        return {"equity": "196000", "options_trading_level": 3, "options_buying_power": "196000"}

    def orders(self, after_iso):
        return list(self.orders_)

    def order(self, oid):
        return next(o for o in self.orders_ if o["id"] == oid)

    def cancel(self, oid):
        pass

    def positions(self):
        net: dict = {}
        for o in self.orders_:
            q = int(o["filled_qty"]) * (1 if o["side"] == "buy" else -1)
            net[o["symbol"]] = net.get(o["symbol"], 0) + q
        return [{"symbol": s, "qty": str(q), "asset_class": "us_option"} for s, q in net.items() if q]

    def contracts(self, underlying, expiry, kind, lo, hi):
        self.contract_asks.append((underlying, expiry))
        if expiry in self.no_expiry or datetime.strptime(expiry, "%Y-%m-%d").weekday() >= 5:
            return []                                      # no options expire on a holiday or a weekend
        ymd = expiry.replace("-", "")[2:]
        return [{"symbol": f"{underlying}{ymd}{'C' if kind == 'call' else 'P'}{k * 1000:08d}",
                 "strike_price": str(k), "tradable": True}
                for k in range(int(math.ceil(lo)), int(hi) + 1)]

    def quote(self, sym):
        und, kind, strike = sym[:3], sym[9], int(sym[10:]) / 1000.0
        now = self.clock.now()
        u = self.price(und)
        left = max((TB.at(now.strftime("%Y-%m-%d"), "16:00") - now).total_seconds() / 60.0, 1.0)
        if TB.contract_day(sym) > now.strftime("%Y-%m-%d"):
            left += 390.0                                  # a later expiry has a session more to run
        tv = 0.003 * u * math.sqrt(left / 390.0) * math.exp(-abs(u - strike) / (0.004 * u))
        mid = max(0.0, (u - strike) * (1 if kind == "C" else -1)) + tv
        return round(max(0.01, mid - 0.01), 2), round(mid + 0.01, 2)

    def option_quotes(self, symbols):
        if self.fail_quotes:
            raise RuntimeError("quotes down")
        return {s: self.quote(s) for s in symbols}

    def latest_trades(self, symbols):
        return {s: self.price(s) for s in symbols}

    def submit(self, symbol, qty, side, cid=None):
        bid, ask = self.quote(symbol)
        self.n += 1
        now = self.clock.now().astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        o = {"id": f"o{self.n}", "client_order_id": cid or f"x{self.n}", "symbol": symbol,
             "side": side, "status": "filled", "filled_qty": str(qty), "asset_class": "us_option",
             "filled_avg_price": str(ask if side == "buy" else bid), "filled_at": now, "submitted_at": now}
        self.orders_.append(o)
        return o

    # data -------------------------------------------------------------------
    def bars_multi(self, symbols, start, end, feed, timeframe="1Min"):
        out = {}
        if timeframe == "15Min":
            for s in symbols:
                out[s] = []
                d = start
                while d < end:
                    if d.weekday() < 5:
                        t = TB.at(d.strftime("%Y-%m-%d"), "09:30").astimezone(timezone.utc)
                        px = self.start[s]
                        out[s].append({"t": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "o": px, "h": px * 1.002,
                                       "l": px * 0.999, "c": px, "v": 1000})
                    d += timedelta(days=1)
            return out
        now = self.clock.now()
        day = now.strftime("%Y-%m-%d")
        open_t = TB.at(day, "09:30")
        per = 60 // self.STEP
        for s in symbols:
            path, out[s] = self.path(s, day), []
            i = max(0, int((start - open_t).total_seconds() // 60))
            while open_t + timedelta(minutes=i + 1) <= min(now, end) and i < 390:
                seg = path[i * per: (i + 1) * per + 1]
                t = (open_t + timedelta(minutes=i)).astimezone(timezone.utc)
                out[s].append({"t": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "o": seg[0], "h": max(seg),
                               "l": min(seg), "c": seg[-1], "v": 100 + (i * 37) % 60})
                i += 1
        return out


class Harness:
    def __init__(self, start, watch_only=False, seed=1, drift=None, rule=None, feed=None, relay=None):
        self.rule = rule or RULE
        self.feed = feed if feed is not None else LF.LiveFeed(None)
        self.relay = relay if relay is not None else LR.RelaySink(None, None)
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.vault = self.dir / "vault"
        self.toggles = self.dir / "toggles.json"
        tg = json.loads((ROOT / "towers" / "config" / "toggles.json").read_text())
        tg["master"]["watch_only"] = watch_only
        tg["master"]["all_stop"] = False
        for t in tg["towers"].values():
            for k in R.TOGGLES:
                t[k] = True
        self.toggles.write_text(json.dumps(tg))
        self.clock = Clock(start)
        self.api = FakeBroker(self.clock, seed, drift)
        self.notes = []
        self.entry_checks = []                             # bar indexes at which entries were looked for

    def set(self, tower, switch, state):
        d = json.loads(self.toggles.read_text())
        ST.set_toggle(d, tower, switch, state)
        self.toggles.write_text(json.dumps(d))

    def engine(self):
        seen = self.entry_checks

        class Recording(TB.Engine):
            def entries(self, today, i):
                seen.append(i)
                return super().entries(today, i)
        return Recording(self.api, self.rule, feed=self.feed, relay=self.relay, vault=self.vault,
                         toggles_file=self.toggles,
                         now_fn=self.clock.now, sleep_fn=self.clock.sleep,
                         notify_fn=lambda t, b="": self.notes.append((t, b)))

    def job(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.engine().run()

    def wrapped(self, day):
        p = self.vault / "days.json"
        return p.exists() and any(d["key"] == day for d in json.loads(p.read_text()))

    def jobs(self, day=None, limit=8):
        """Run job after job, as the workflow does, until the day is wrapped up."""
        day = day or self.clock.now().strftime("%Y-%m-%d")
        out = []
        for _ in range(limit):
            out.append(self.job())
            if out[-1] == "none" or self.wrapped(day):
                break
            self.clock.sleep(40)                           # a new job takes a little while to start
        return out

    def trades(self):
        return TB.read_csv(self.vault / "trades.csv")

    def signals(self):
        return TB.read_csv(self.vault / "signals.csv")

    def close(self):
        self.tmp.cleanup()


MON = "2026-12-14"


class SessionTests(unittest.TestCase):
    def test_full_paper_day(self):
        h = Harness(TB.at(MON, "09:20"))
        self.addCleanup(h.close)
        results = h.jobs()
        rows = h.trades()
        self.assertGreater(len(rows), 40, "the pretend day should produce trades")
        # the pretend day reaches every kind of entry and exit
        self.assertEqual({r["entry_type"] for r in rows}, {"pullback", "continuation"})
        reasons = {r["exit_reason"] for r in rows}
        self.assertGreaterEqual(reasons, {"5-minute limit", "trailing stop", "profit lock", "break-even"})
        self.assertTrue(reasons & {"stop", "max loss"}, reasons)        # which loss exit fires first depends on how often prices are checked
        sells = sum(o["side"] == "sell" for o in h.api.orders_)
        self.assertGreater(sells, len(rows), "some trades sold half first (profit lock)")
        self.assertEqual(h.api.positions(), [], "nothing may be left open")
        # 9:20 start, mid-day handover, wrap-up; then the chain goes on waiting for Tuesday
        self.assertEqual(results, ["again", "again"])
        days = json.loads((h.vault / "days.json").read_text())
        self.assertEqual([d["key"] for d in days], [MON])
        self.assertEqual(days[0]["events"], len(rows))
        self.assertTrue(any(r["exit_time"] < "12:30:00" for r in rows) and
                        any(r["entry_time"] > "12:31:00" for r in rows), "trades on both sides of the handover")
        # every trade obeys the rule's limits
        last_entry = TB.at(MON, S["last_entry"]).strftime("%H:%M:%S")
        slack = S["tick_seconds"] + 2
        for r in rows:
            self.assertLessEqual(int(r["hold_sec"]), S["max_hold_seconds"] + slack, r)
            self.assertGreaterEqual(r["entry_time"], "09:46:00", r)
            self.assertLessEqual(r["entry_time"], f"{last_entry[:5]}:59", r)
            self.assertLessEqual(r["exit_time"], "15:26:00", r)
            self.assertGreaterEqual(int(r["score"]), S["skip_below_score"], r)
            self.assertIn(r["entry_type"], ("pullback", "continuation"))
            self.assertLessEqual(float(r["pnl_usd_spread_charged"]), float(r["pnl_usd"]) + 1e-9)
            # a loss may pass its budget only by what prices can move between two 5-second looks
            self.assertGreaterEqual(float(r["pnl_usd"]), -1.6 * float(r["max_loss"]) - 25, r)
        # entries are looked for from the 9:46 bar to the 3:10 PM bar, and never outside
        self.assertEqual((min(h.entry_checks), max(h.entry_checks)), (15, 339))   # 339 = the bar ending 3:10 PM
        # size: within the loss budget at the stop, the premium cap and the contract cap
        for r in rows:
            qty, ask, bid = int(r["qty"]), float(r["entry_ask"]), float(r["entry_bid"])
            each = (S["assumed_delta"] * float(r["stop_gap"]) + (ask - bid)) * 100
            self.assertLessEqual(qty, S["max_contracts"], r)
            self.assertLessEqual(qty * ask * 100, S["max_premium_pct_of_book"] * 10000 + 1e-6, r)
            self.assertTrue(qty == 1 or qty * each <= float(r["max_loss"]) + 0.5, r)
        # the books add up to the broker's cash, bot by bot
        cash = {}
        for o in h.api.orders_:
            tag = TB.parse_tag(o["client_order_id"])
            flow = float(o["filled_avg_price"]) * int(o["filled_qty"]) * 100
            cash[tag["bot"]] = cash.get(tag["bot"], 0.0) + (flow if o["side"] == "sell" else -flow)
        books = json.loads((h.vault / "books.json").read_text())
        for b in RULE["bots"]:
            logged = sum(float(r["pnl_usd"]) for r in rows if r["bot"] == b["id"])
            self.assertAlmostEqual(logged, cash.get(TB.tag_key(b["id"]), 0.0), places=2)
            self.assertAlmostEqual(books[b["id"]], 10000 + logged, places=2)
            # the daily loss limit: never past 5% by more than one trade's budget
            self.assertGreaterEqual(logged, -(0.05 + b["risk_pct"]) * 10000 - 50, b["id"])
        # one open trade per bot at a time
        for b in RULE["bots"]:
            mine = sorted((r["entry_time"], r["exit_time"]) for r in rows if r["bot"] == b["id"])
            for (_, out), (nxt, _) in zip(mine, mine[1:]):
                self.assertLessEqual(out, nxt)
        # one summary note, and the feed file for the page
        self.assertEqual(len([n for n in h.notes if n[0].startswith("Towers " + MON)]), 1)
        feed = json.loads((h.vault / "feed" / f"{MON}.json").read_text())
        # bars up to the last minute that had settled when everything was sold at 3:25 PM
        self.assertEqual(len(feed["towers"]["QQQ"]["series"]), R.minute_index(S["flat_at"]))
        self.assertEqual({u["id"] for u in feed["units"]}, {b["id"] for b in RULE["bots"]})

    def test_full_paper_day_on_towers_v2(self):
        h = Harness(TB.at(MON, "09:20"), rule=RULE2)
        self.addCleanup(h.close)
        h.jobs()
        rows, sigs = h.trades(), h.signals()
        self.assertTrue(all(r["rule"] == "towers_v2" for r in rows))
        kinds = {r["entry_type"] for r in rows}
        self.assertIn("momentum", kinds, "the morning window trades without a pullback")
        morning_end = "10:30:59"
        for r in rows:
            if r["entry_type"] == "momentum":
                self.assertGreaterEqual(r["entry_time"], "09:46:00", r)
                self.assertLessEqual(r["entry_time"], morning_end, r)
            self.assertLessEqual(int(r["hold_sec"]), S2["max_hold_seconds"] + S2["tick_seconds"] + 2, r)
        self.assertFalse([s for s in sigs if s["reason"] == "wave gate"], "the wave gate is not in towers_v2")
        self.assertTrue(any(r["entry_time"] > "12:31:00" for r in rows), "the afternoon still trades")
        for r in rows:                                     # after 10:30 the pullback rule applies again
            if r["entry_time"] > morning_end:
                self.assertIn(r["entry_type"], ("pullback", "continuation"), r)
        reasons = {r["exit_reason"] for r in rows}
        self.assertTrue(reasons & {"profit lock", "profit target"}, reasons)
        self.assertFalse(reasons & {"break-even", "lock half"}, "towers_v1 locks are not used")
        for r in rows:
            if r["exit_reason"] == "profit target":
                self.assertGreaterEqual(float(r["pnl_pct"]), 0, r)
        self.assertEqual(h.api.positions(), [], "nothing may be left open")
        days = json.loads((h.vault / "days.json").read_text())
        self.assertEqual((days[0]["rule"], days[0]["events"]), ("towers_v2", len(rows)))

    def test_full_paper_day_on_towers_v3(self):
        h = Harness(TB.at(MON, "09:20"), rule=RULE3)
        self.addCleanup(h.close)
        h.jobs()
        rows, sigs = h.trades(), h.signals()
        self.assertGreater(len(rows), 20, "the pretend day should produce trades")
        self.assertTrue(all(r["rule"] == "towers_v3" for r in rows))
        nxt = (datetime.strptime(MON, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
        for r in rows:
            self.assertEqual(TB.contract_day(r["contract"]), nxt, r)       # every contract expires the next trading day
            self.assertIn(r["bot"], ("qqq", "qqq-og", "qqq-trend", "spy"), r)
            self.assertNotEqual(r["tower"], "IWM", r)
            self.assertGreaterEqual(r["entry_time"], "09:46:00", r)        # the 9:45 start stays
            self.assertLessEqual(r["exit_time"], "15:26:00", r)            # and nothing is held overnight
            self.assertLessEqual(int(r["hold_sec"]), S3["max_hold_seconds"] + S3["tick_seconds"] + 2, r)
            self.assertLessEqual(float(r["entry_price"]) * 100 * int(r["qty"]),
                                 S3["max_premium_pct_of_book"] * 10000 * 1.05 + 1, r)
            self.assertTrue(r["note"].startswith("best "), r)              # every trade logs its path
            self.assertNotIn("towers_v3:", r["note"])                      # and nothing is followed beside it
        self.assertFalse(any(o["symbol"].startswith("IWM") for o in h.api.orders_), "no IWM order is ever placed")
        self.assertFalse(any(s["tower"] == "IWM" for s in sigs))
        self.assertTrue(any(r["tower"] == "SPY" for r in rows) and any(r["tower"] == "QQQ" for r in rows))
        self.assertIn("momentum", {r["entry_type"] for r in rows})
        self.assertTrue(any(r["entry_time"] > "13:31:00" for r in rows), "the afternoon still trades")
        self.assertEqual(h.api.positions(), [], "nothing may be left open")
        days = json.loads((h.vault / "days.json").read_text())
        self.assertEqual((days[0]["rule"], days[0]["events"]), ("towers_v3", len(rows)))
        feed = json.loads((h.vault / "feed" / f"{MON}.json").read_text())
        self.assertEqual({u["id"] for u in feed["units"]}, {"qqq", "qqq-og", "qqq-trend", "spy"})
        self.assertEqual(set(feed["towers"]), {"QQQ", "SPY", "IWM"}, "IWM's price is still read for the score")
        # the expiry is looked up once a day for each tower and side, not on every signal
        asked = [x for x in h.api.contract_asks if x[1] != nxt]
        self.assertEqual(asked, [], "tomorrow is a weekday with options, so no other date is tried")

    def test_full_paper_day_on_towers_v4(self):
        h = Harness(TB.at(MON, "09:20"), rule=RULE4)
        self.addCleanup(h.close)
        h.jobs()
        rows = h.trades()
        self.assertGreater(len(rows), 20, "the pretend day should produce trades")
        self.assertTrue(all(r["rule"] == "towers_v4" for r in rows))
        target = {b["id"]: b["profit_target"] for b in RULE4["bots"]}
        nxt = (datetime.strptime(MON, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
        reasons = {r["exit_reason"] for r in rows}
        self.assertIn("profit target", reasons)
        self.assertNotIn("profit lock", reasons, "the 5% and 7% steps are gone")
        self.assertLessEqual(reasons, {"profit target", "stop", "trailing stop", "max loss", "5-minute limit", "end of day"})
        for r in rows:
            self.assertIn(r["bot"], target, r)
            self.assertEqual(TB.contract_day(r["contract"]), nxt, r)       # the contract is towers_v3's
            self.assertGreaterEqual(r["entry_time"], "09:46:00", r)
            self.assertLessEqual(r["exit_time"], "15:26:00", r)
            self.assertLessEqual(int(r["hold_sec"]), S4["max_hold_seconds"] + S4["tick_seconds"] + 2, r)
            gain_at_decision = float(r["exit_bid"]) / float(r["entry_price"]) - 1.0
            if r["exit_reason"] == "profit target":                        # sold only once the bid was up by the bot's target
                self.assertGreaterEqual(gain_at_decision, target[r["bot"]] - 1e-9, r)
        for bot in ("qqq", "qqq-og", "spy"):                               # a 3% bot sells gains that QQQ high would hold
            mine = [r for r in rows if r["bot"] == bot and r["exit_reason"] == "profit target"]
            self.assertTrue(mine, bot)
        self.assertFalse(any(o["symbol"].startswith("IWM") for o in h.api.orders_), "no IWM order is ever placed")
        self.assertEqual(h.api.positions(), [], "nothing may be left open")
        days = json.loads((h.vault / "days.json").read_text())
        self.assertEqual((days[0]["rule"], days[0]["events"]), ("towers_v4", len(rows)))

    def test_the_phone_note_uses_evans_bot_names(self):
        """Evan, 2 January 2027: the 3:25 PM note says QQQ Low, QQQ Mod and QQQ High, as the page and Discord do."""
        h = Harness(TB.at(MON, "09:20"), rule=RULE4)
        self.addCleanup(h.close)
        h.jobs()
        title, body = next((t, b) for t, b in h.notes if t.startswith(f"Towers {MON}:"))
        for name in ("QQQ Low: ", "QQQ Mod: ", "QQQ High: ", "SPY: "):
            self.assertIn("\n" + name, "\n" + body, body)
        for old in ("QQQ OG", "QQQ Trend", "\nQQQ: "):
            self.assertNotIn(old, "\n" + body, body)
        self.assertEqual([b.name for b in h.engine().bots], ["QQQ Low", "QQQ Mod", "QQQ High", "SPY"])
        self.assertEqual([b["id"] for b in RULE4["bots"]], ["qqq", "qqq-og", "qqq-trend", "spy"], "ids are unchanged")

    def test_status_counts_todays_filled_orders_and_places_none(self):
        """The early-morning check: is it trading? Read-only."""
        h = Harness(TB.at(MON, "09:20"), rule=RULE4)
        self.addCleanup(h.close)
        say = lambda: self._status(h)
        self.assertIn(f"Tower orders filled today ({MON}): none.", say())
        h.jobs()
        rows, orders_before = h.trades(), len(h.api.orders_)
        out = say()
        self.assertEqual(len(h.api.orders_), orders_before, "status places no order")
        self.assertIn(f"Tower orders filled today ({MON}): {len(rows)} buys, {len(rows)} sells.", out)
        for bot, name in (("qqq", "QQQ Low"), ("qqq-og", "QQQ Mod"), ("qqq-trend", "QQQ High"), ("spy", "SPY")):
            n = sum(r["bot"] == bot for r in rows)
            self.assertIn(f"{name} {n} buys, {n} sells", out)
        self.assertIn("Last fill: ", out)
        self.assertIn("Positions: none", out)

    def _status(self, h):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            TB.cmd_status(h.api, now=h.clock.now())
        return buf.getvalue()

    def test_towers_v4_enters_exactly_as_towers_v3_does(self):
        """Only the way a profit is taken changed: the first trade of the day is bought the same way."""
        v3 = Harness(TB.at(MON, "09:20"), rule=RULE3)
        self.addCleanup(v3.close)
        v3.jobs()
        v4 = Harness(TB.at(MON, "09:20"), rule=RULE4)
        self.addCleanup(v4.close)
        v4.jobs()
        keys = ("entry_time", "bot", "contract", "qty", "entry_price", "score", "score_parts", "side", "entry_type",
                "stop_gap", "max_loss")
        for tower in ("QQQ", "SPY"):
            a = next(r for r in v3.trades() if r["tower"] == tower)
            b = next(r for r in v4.trades() if r["tower"] == tower)
            self.assertEqual([a[k] for k in keys], [b[k] for k in keys], tower)

    def test_towers_v3_scores_a_trade_exactly_as_towers_v2_does(self):
        """Removing the IWM bot must not move any other bot's score: IWM's direction still counts."""
        v2 = Harness(TB.at(MON, "09:20"), rule=RULE2)
        self.addCleanup(v2.close)
        v2.jobs()
        v3 = Harness(TB.at(MON, "09:20"), rule=RULE3)
        self.addCleanup(v3.close)
        v3.jobs()
        first = lambda h: next(r for r in h.trades() if r["tower"] == "QQQ")
        a, b = first(v2), first(v3)
        self.assertEqual((a["entry_time"], a["bot"], a["score"], a["score_parts"], a["side"]),
                         (b["entry_time"], b["bot"], b["score"], b["score_parts"], b["side"]))
        self.assertEqual(TB.contract_day(a["contract"]), MON)
        self.assertGreater(TB.contract_day(b["contract"]), MON)
        self.assertGreater(float(b["entry_price"]), float(a["entry_price"]), "a later expiry costs more")

    def test_towers_v3_skips_a_holiday_and_a_weekend_to_find_the_next_expiry(self):
        fri = (datetime.strptime(MON, "%Y-%m-%d") + timedelta(days=4)).strftime("%Y-%m-%d")
        for holiday, want in ((1, 2), (None, 1)):
            h = Harness(TB.at(MON, "09:20"), rule=RULE3)
            self.addCleanup(h.close)
            if holiday:
                h.api.no_expiry.add((datetime.strptime(MON, "%Y-%m-%d") + timedelta(days=holiday)).strftime("%Y-%m-%d"))
            h.jobs()
            rows = h.trades()
            self.assertTrue(rows)
            day = (datetime.strptime(MON, "%Y-%m-%d") + timedelta(days=want)).strftime("%Y-%m-%d")
            self.assertEqual({TB.contract_day(r["contract"]) for r in rows}, {day})
        eng = Harness(TB.at(fri, "09:20"), rule=RULE3)
        self.addCleanup(eng.close)
        e = eng.engine()
        t = e.towers["QQQ"]
        self.assertEqual(e.expiry_for(t, fri, "call", 520.0),
                         (datetime.strptime(fri, "%Y-%m-%d") + timedelta(days=3)).strftime("%Y-%m-%d"))

    def test_towers_v3_sits_out_when_no_later_expiry_is_listed(self):
        h = Harness(TB.at(MON, "09:20"), rule=RULE3)
        self.addCleanup(h.close)
        for k in range(1, 9):
            h.api.no_expiry.add((datetime.strptime(MON, "%Y-%m-%d") + timedelta(days=k)).strftime("%Y-%m-%d"))
        h.jobs()
        self.assertEqual(h.trades(), [], "it never falls back to a same-day contract")
        self.assertEqual(h.api.orders_, [])
        self.assertTrue(any(s["reason"] == "no next-day contract" for s in h.signals()))

    def test_watch_only_day_places_no_orders(self):
        h = Harness(TB.at(MON, "09:20"), watch_only=True)
        self.addCleanup(h.close)
        h.jobs()
        self.assertEqual(h.api.orders_, [])
        sig = h.signals()
        self.assertTrue(any(s["action"] == "watch" for s in sig))
        self.assertFalse(any(s["action"] == "buy" for s in sig))
        self.assertTrue(any("watch-only" in n[0] for n in h.notes))

    def test_switches(self):
        h = Harness(TB.at(MON, "09:20"))
        self.addCleanup(h.close)
        h.set("QQQ", "auto_trading", "off")
        h.jobs()
        rows = h.trades()
        self.assertFalse(any(r["tower"] == "QQQ" for r in rows))
        self.assertTrue(any(r["tower"] in ("SPY", "IWM") for r in rows))
        self.assertTrue(any(s["reason"] == "auto trading off" for s in h.signals()))

    def test_trend_and_chop_filters_block_entries(self):
        h = Harness(TB.at(MON, "09:20"), drift={"QQQ": 0.0, "SPY": 0.0, "IWM": 0.0})
        self.addCleanup(h.close)
        h.jobs()
        reasons = {s["reason"] for s in h.signals()}
        self.assertTrue(reasons & {"chop filter", "trend filter"}, reasons)

    def test_one_bot_keeps_its_own_chop_filter(self):
        """Chop filter off for the towers, kept on for QQQ Trend alone (Evan, 16 December).
        The chop test is forced to hit, so only bots with the filter off can buy."""
        h = Harness(TB.at(MON, "09:20"))
        self.addCleanup(h.close)
        for t in ("QQQ", "SPY", "IWM"):
            h.set(t, "chop_filter", "off")
            h.set(t, "trend_filter", "off")
        d = json.loads(h.toggles.read_text())
        d["bots"] = {"qqq-trend": {"chop_filter": True}}
        h.toggles.write_text(json.dumps(d))
        real = R.is_chop
        R.is_chop = lambda *a, **k: True
        self.addCleanup(setattr, R, "is_chop", real)
        h.jobs()
        rows = h.trades()
        bots = {r["bot"] for r in rows}
        self.assertNotIn("qqq-trend", bots)
        self.assertTrue({"qqq", "qqq-og"} <= bots, bots)
        self.assertTrue({"spy", "iwm"} & bots, bots)
        skips = [x for x in h.signals() if x["bot"] == "qqq-trend"]
        self.assertTrue(skips and all(x["action"] == "skip" and x["reason"] == "chop filter" for x in skips))
        self.assertFalse(any(x["reason"] == "chop filter" for x in h.signals() if x["bot"] != "qqq-trend"))
        self.assertTrue(all(json.loads(r["toggles"])["chop_filter"] is False for r in rows))

    def test_all_stop_sells_and_ends_the_day(self):
        h = Harness(TB.at(MON, "09:20"))
        self.addCleanup(h.close)
        eng = h.engine()
        real_refresh = eng.refresh_toggles

        def refresh(force=False):
            if h.clock.now() >= TB.at(MON, "10:30"):
                h.set("ALL", "all_stop", "on")
            real_refresh(force)
        eng.refresh_toggles = refresh
        with contextlib.redirect_stdout(io.StringIO()):
            eng.run()
        self.assertEqual(h.api.positions(), [])
        self.assertTrue(all(r["exit_time"] < "10:32:00" for r in h.trades()))
        self.assertTrue(json.loads((h.vault / "days.json").read_text())[0]["note"].startswith("Stopped"))

    def test_restart_picks_up_an_open_trade_and_sells_it(self):
        h = Harness(TB.at(MON, "10:00"))
        self.addCleanup(h.close)
        con = h.api.contracts("QQQ", MON, "call", 520, 521)[0]["symbol"]
        h.api.submit(con, 3, "buy", TB.make_tag(MON, "qqq-og", 4, "B"))
        h.clock.sleep(400)                                   # the old job died; six minutes pass
        eng = h.engine()
        with contextlib.redirect_stdout(io.StringIO()):
            eng.load_state(MON)
            bot = next(b for b in eng.bots if b.id == "qqq-og")
            self.assertEqual((bot.pos["qty"], bot.seq), (3, 5))
            self.assertAlmostEqual(bot.day_pnl, 0.0)
            eng.exits(MON)
        self.assertIsNone(bot.pos)
        self.assertEqual(h.api.positions(), [])
        self.assertEqual(h.trades()[0]["exit_reason"], "5-minute limit")

    def test_daily_loss_limit_stops_a_bot(self):
        h = Harness(TB.at(MON, "09:20"))
        self.addCleanup(h.close)
        con = h.api.contracts("QQQ", MON, "call", 520, 521)[0]["symbol"]
        h.api.submit(con, 300, "buy", TB.make_tag(MON, "qqq", 1, "B"))     # a made-up $600 loss
        h.api.submit(con, 300, "sell", TB.make_tag(MON, "qqq", 2, "S"))
        h.jobs()
        self.assertFalse(any(r["bot"] == "qqq" for r in h.trades()), "QQQ (low) is past its 5% limit")
        self.assertTrue(any(r["bot"] == "qqq-og" for r in h.trades()))
        self.assertTrue(any(s["bot"] == "qqq" and s["reason"] == "daily loss limit" for s in h.signals()))

    def test_quotes_failing_does_not_stop_the_time_exit(self):
        h = Harness(TB.at(MON, "10:00"))
        self.addCleanup(h.close)
        con = h.api.contracts("SPY", MON, "put", 600, 601)[0]["symbol"]
        h.api.submit(con, 2, "buy", TB.make_tag(MON, "spy", 1, "B"))
        h.clock.sleep(301)
        eng = h.engine()
        with contextlib.redirect_stdout(io.StringIO()):
            eng.load_state(MON)
            h.api.fail_quotes = True
            eng.exits(MON)
        self.assertEqual(h.api.positions(), [])

    def test_waiting(self):
        sat = Harness(TB.at("2026-12-12", "14:00"))                       # Saturday: Monday is too far off
        self.addCleanup(sat.close)
        self.assertEqual(sat.job(), "none")
        sun = Harness(TB.at("2026-12-13", "20:00"))                       # Sunday night: wait in 5h20m naps
        self.addCleanup(sun.close)
        self.assertEqual(sun.job(), "again")
        self.assertEqual(sun.clock.now(), TB.at("2026-12-14", "01:20"))
        self.assertEqual(sun.job(), "again")
        self.assertEqual(sun.job(), "again")                              # reaches 9:25 and hands to a fresh job
        self.assertEqual(sun.clock.now(), TB.at("2026-12-14", "09:25"))
        self.assertEqual(sun.api.orders_, [])

    def test_late_first_start_is_reported(self):
        h = Harness(TB.at(MON, "17:00"))
        self.addCleanup(h.close)
        h.job()
        self.assertTrue(any("NO SESSION RAN TODAY" in n[1] for n in h.notes))
        self.assertEqual(h.api.orders_, [])

    def test_a_crash_restarts_three_times_then_stops(self):
        h = Harness(TB.at(MON, "10:00"))
        self.addCleanup(h.close)
        self.assertEqual([TB.count_crash(h.vault, MON) for _ in range(4)], [1, 2, 3, 4])
        self.assertEqual(TB.count_crash(h.vault, "2026-12-15"), 1)        # a new day starts the count again

    def test_the_job_ends_right_after_the_wrap_up_so_the_vault_is_saved(self):
        h = Harness(TB.at(MON, "15:20"))
        self.addCleanup(h.close)
        self.assertEqual(h.job(), "again")                                 # ends at once; a fresh job waits
        self.assertLess(h.clock.now(), TB.at(MON, "15:27"))
        self.assertTrue(h.wrapped(MON))
        self.assertEqual(h.job(), "again")                                 # the fresh job naps toward Tuesday
        self.assertGreater(h.clock.now(), TB.at(MON, "20:00"))

    def test_friday_wrap_up_stops_the_chain(self):
        h = Harness(TB.at("2026-12-18", "15:20"))
        self.addCleanup(h.close)
        self.assertEqual(h.job(), "again")                                 # wrap up, save the Vault
        self.assertTrue(json.loads((h.vault / "days.json").read_text()))
        self.assertEqual(h.job(), "none")                                  # Monday is more than 18 hours away


if __name__ == "__main__":
    unittest.main()

class RangesCheckTest(unittest.TestCase):
    """The read-only ranges command: compares the two feeds and places no order."""
    def test_ranges_compare_feeds_without_orders(self):
        class FakeApi:
            def __init__(self): self.calls = []
            def bars_multi(self, symbols, start, end, feed, timeframe="1Min"):
                self.calls.append((feed, timeframe))
                width = 4.0 if feed == "sip" else 2.0
                out = {}
                for sym in symbols:
                    out[sym] = []
                    for day in range(1, 23):
                        ts = f"2026-11-{day:02d}T14:30:00Z"
                        out[sym].append({"t": ts, "h": 100 + width, "l": 100.0})
                        out[sym].append({"t": f"2026-11-{day:02d}T14:45:00Z", "h": 200.0, "l": 100.0})
                return out
            def __getattr__(self, name):
                raise AssertionError("ranges must not call " + name)
        api = FakeApi()
        lines = TB.cmd_ranges(api)
        self.assertEqual(sorted(set(api.calls)), [("iex", "15Min"), ("sip", "15Min")])
        joined = "\n".join(lines)
        for sym in ("QQQ", "SPY", "IWM"):
            self.assertIn(f"{sym}: 20 days. Average SIP 4.00, IEX 2.00. IEX as a share of SIP: median 0.50", joined)
        self.assertNotIn("200", joined.split("No orders sent.")[1].split("QQQ:")[0])



# ---------------------------------------------------------------------------
# the live trade feed
# ---------------------------------------------------------------------------

class FakeFeed:
    """Stands in for the Discord feed: keeps the lines the bot posts."""
    on = True

    def __init__(self, broken=False):
        self.lines, self.flushed, self.broken = [], 0, broken

    def post(self, line):
        if self.broken:
            raise RuntimeError("feed down")
        self.lines.append(line)

    def flush(self, seconds=0):
        if self.broken:
            raise RuntimeError("feed down")
        self.flushed += 1


class LiveFeedTests(unittest.TestCase):
    WHEN = datetime(2026, 12, 22, 9, 49, 10, tzinfo=TB.ET)

    def feed(self, answers=None):
        """A feed that sends in the calling thread, to a pretend Discord that gives the listed answers."""
        posts, waits, answers = [], [], list(answers or [])

        def send(url, text):
            self.assertEqual(url, "https://example.invalid/hook")
            a = answers.pop(0) if answers else 0.0
            if isinstance(a, Exception):
                raise a
            if not a:
                posts.append(text)
            return a
        f = LF.LiveFeed("https://example.invalid/hook", send=send, sleep=waits.append, background=False)
        return f, posts, waits

    def test_the_words_of_a_post(self):
        self.assertEqual(LF.contract_words("QQQ261222P00667000"), "QQQ 667 PUT")
        self.assertEqual(LF.contract_words("IWM261222C00266500"), "IWM 266.5 CALL")
        self.assertEqual(LF.contract_words("odd"), "odd")
        self.assertEqual(LF.bought_line("qqq-og", 5, "QQQ261222P00667000", 1.35, self.WHEN),
                         "🔵 **QQQ Mod** BOUGHT 5× QQQ 667 PUT @ 1.35 · Tue 12/22 · 9:49:10 AM ET")
        won = LF.sold_line("qqq-og", 5, "QQQ261222P00667000", 1.44, "profit lock", self.WHEN,
                           pnl=45.0, pct=6.7, held=32)
        self.assertEqual(won, "✅ **QQQ Mod** SOLD 5× QQQ 667 PUT @ 1.44 · **+$45** (+6.7%) · profit lock · "
                              "held 32s · Tue 12/22 · 9:49:10 AM ET")
        lost = LF.sold_line("iwm", 8, "IWM261222P00266000", 0.61, "max loss", self.WHEN,
                            pnl=-152.0, pct=-23.8, held=140)
        self.assertTrue(lost.startswith("🔻 **IWM** SOLD 8× IWM 266 PUT @ 0.61 · **-$152** (-23.8%) · max loss"))
        part = LF.sold_line("spy", 2, "SPY261222C00728000", 1.10, "profit lock", self.WHEN, still_held=2)
        self.assertIn("2 still held", part)
        text = LF.summary_lines("Tue 12/22", "towers_v2",
                                [{"id": "qqq", "events": 3, "good": 2, "value": 120.4},
                                 {"id": "iwm", "events": 2, "good": 0, "value": -80.0}], -15.0)
        self.assertIn("QQQ Low: 3 trades · 2W / 1L · +$120", text)
        self.assertIn("Total: 5 trades · 2W / 3L · +$40 as filled · -$15 with the spread charged", text)
        self.assertIn("paper", text)

    def test_with_no_link_the_feed_is_off(self):
        f = LF.LiveFeed(None)
        self.assertFalse(f.on)
        f.post("a line")
        f.flush()
        self.assertEqual((f.waiting(), f.sent), (0, 0))
        self.assertIsNone(f._thread)

    def test_lines_waiting_together_go_out_as_one_post(self):
        f, posts, _ = self.feed()
        for i in range(5):
            f.post(f"line {i}")
        f.flush()
        self.assertEqual(posts, ["line 0\nline 1\nline 2\nline 3\nline 4"])
        self.assertEqual((f.sent, f.dropped, f.waiting()), (1, 0, 0))

    def test_no_post_is_longer_than_discord_allows(self):
        f, posts, _ = self.feed()
        for i in range(60):
            f.post(f"{i:02d} " + "x" * 97)
        f.flush()
        self.assertGreater(len(posts), 1)
        self.assertTrue(all(len(p) <= 2000 for p in posts))
        self.assertEqual("\n".join(posts).count("\n") + 1, 60, "every line arrives, in order")
        self.assertEqual([ln[:2] for p in posts for ln in p.split("\n")], [f"{i:02d}" for i in range(60)])

    def test_when_discord_says_wait_the_post_is_sent_again_after_the_wait(self):
        f, posts, waits = self.feed(answers=[1.5, 0.0])
        f.post("a trade")
        self.assertTrue(f.send_one())
        self.assertEqual((posts, waits, f.dropped), (["a trade"], [1.5], 0))

    def test_a_post_that_cannot_be_delivered_is_dropped_and_counted_and_nothing_is_raised(self):
        f, posts, _ = self.feed(answers=[ValueError("unknown url type: 'https://example.invalid/hook'")])
        f.post("one")
        f.post("two")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            f.flush()
        self.assertEqual((posts, f.dropped), ([], 2))
        self.assertNotIn("example.invalid", out.getvalue(), "the link is never printed")
        f.post("three")
        f.flush()
        self.assertEqual(posts, ["(2 earlier lines were not delivered)\nthree"])

    def test_the_queue_does_not_grow_without_limit(self):
        f = LF.LiveFeed("https://example.invalid/hook", send=lambda u, t: 0.0, background=False)
        for i in range(LF.MAX_WAITING + 25):
            f.post(f"line {i}")
        self.assertEqual((f.waiting(), f.dropped), (LF.MAX_WAITING, 25))

    def test_posts_are_far_enough_apart_for_discords_limit(self):
        self.assertLessEqual(60 / LF.MIN_GAP, 30)
        self.assertLessEqual(2 / LF.MIN_GAP, 5)
        self.assertLess(LF.MAX_CHARS, 2000)

    def test_a_paper_day_posts_every_buy_and_every_sale_and_changes_no_trade(self):
        plain = Harness(TB.at(MON, "09:20"), rule=RULE2)
        self.addCleanup(plain.close)
        plain.jobs()
        feed = FakeFeed()
        h = Harness(TB.at(MON, "09:20"), rule=RULE2, feed=feed)
        self.addCleanup(h.close)
        h.jobs()
        rows = h.trades()
        self.assertTrue(rows)
        self.assertEqual(rows, plain.trades(), "the feed changes no trade")
        self.assertEqual(len(h.api.orders_), len(plain.api.orders_), "and places no order")
        bought = [x for x in feed.lines if " BOUGHT " in x]
        closed = [x for x in feed.lines if x.startswith(("✅", "🔻"))]
        self.assertEqual(len(bought), len(rows), "one post for each buy")
        self.assertEqual(len(closed), len(rows), "one post for each closed trade")
        by_key = {(LF.BOT_NAMES[r["bot"]], LF.contract_words(r["contract"]), r["exit_reason"],
                   f"held {r['hold_sec']}s", f"({float(r['pnl_pct']):+.1f}%)"): r for r in rows}
        matched = 0
        for line in closed:
            for key, r in by_key.items():
                if all(k in line for k in key):
                    shown = float(line.split("**")[3].replace("$", "").replace(",", ""))
                    self.assertAlmostEqual(shown, float(r["pnl_usd"]), delta=1.0)
                    matched += 1
                    break
        self.assertEqual(matched, len(closed), "each sale post carries its trade's own figures")
        total = [x for x in feed.lines if x.startswith("📊")]
        self.assertEqual(len(total), 1)
        self.assertIn(f"Total: {len(rows)} trades", total[0])
        self.assertIn("towers_v2", total[0])
        self.assertGreaterEqual(feed.flushed, 1, "waiting posts are sent before the job ends")

    def test_a_broken_feed_changes_no_trade_and_does_not_stop_the_day(self):
        plain = Harness(TB.at(MON, "09:20"), rule=RULE2)
        self.addCleanup(plain.close)
        plain.jobs()
        h = Harness(TB.at(MON, "09:20"), rule=RULE2, feed=FakeFeed(broken=True))
        self.addCleanup(h.close)
        h.jobs()
        self.assertTrue(h.trades())
        self.assertEqual(h.trades(), plain.trades())
        self.assertTrue(h.wrapped(MON))

    def test_the_real_bot_reads_the_link_from_the_environment_only(self):
        import os
        old = os.environ.pop("DISCORD_WEBHOOK_URL", None)
        try:
            self.assertFalse(LF.LiveFeed.from_env().on)
            os.environ["DISCORD_WEBHOOK_URL"] = " https://example.invalid/hook "
            self.assertEqual(LF.LiveFeed.from_env().url, "https://example.invalid/hook")
        finally:
            os.environ.pop("DISCORD_WEBHOOK_URL", None)
            if old is not None:
                os.environ["DISCORD_WEBHOOK_URL"] = old
        session = (ROOT / ".github" / "workflows" / "towers-session.yml").read_text()
        self.assertIn("DISCORD_WEBHOOK_URL: ${{ secrets.DISCORD_WEBHOOK_URL }}", session)
        for f in (ROOT / "towers").rglob("*"):
            if f.is_file() and f.suffix in (".py", ".json", ".md", ".yml"):
                self.assertNotIn("discord.com/api/webhooks/", f.read_text(errors="ignore"), f)

    def test_the_feed_test_posts_one_line_and_never_touches_the_broker(self):
        f, posts, _ = self.feed()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertTrue(TB.cmd_feed_test(feed=f, now_fn=lambda: self.WHEN))
        self.assertEqual(len(posts), 1)
        self.assertIn("live feed test", posts[0])
        self.assertIn("No trade was made", posts[0])
        self.assertIn("taken by Discord", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertFalse(TB.cmd_feed_test(feed=LF.LiveFeed(None)))
        self.assertIn("no link is saved", out.getvalue())
        bad, posts2, _ = self.feed(answers=[RuntimeError("Discord answered 404")])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertFalse(TB.cmd_feed_test(feed=bad, now_fn=lambda: self.WHEN))
        self.assertIn("NOT delivered", out.getvalue())
        session = (ROOT / ".github" / "workflows" / "towers-session.yml").read_text()
        self.assertIn("feed-test) python3 towers/tower_bot.py feed-test ;;", session)


# ---------------------------------------------------------------------------
# the live relay sink (the bot's side; the relay server has its own tests in test_relay.py)
# ---------------------------------------------------------------------------

class FakeRelay:
    """Stands in for the relay sink: keeps the pictures the bot hands over."""
    on = True

    def __init__(self, broken=False):
        self.snaps, self.flushed, self.broken = [], 0, broken

    def update(self, snap):
        if self.broken:
            raise RuntimeError("relay down")
        self.snaps.append(snap)

    def flush(self, seconds=0):
        if self.broken:
            raise RuntimeError("relay down")
        self.flushed += 1


class RelaySinkTests(unittest.TestCase):
    def snap(self, bars=3, trades=1, open_=0, closed=False, day="2026-12-22"):
        row = {"bot": "qqq", "side": "put", "contract": "QQQ261222P00667000", "qty": 5, "in": "09:49:10",
               "out": "09:49:42", "paid": 1.35, "sold": 1.44, "pnl": 45.0, "pct": 6.7, "why": "profit lock",
               "held": 32, "type": "momentum"}
        return {"day": day, "t": "09:50:00", "rule": "towers_v2", "watch_only": False, "closed": closed, "note": "",
                "towers": {"QQQ": {"bars": [(670.0 + i, 670.5 + i, 669.5 + i, 670.2 + i, 1000.0) for i in range(bars)],
                                   "level": 668.34, "range": [666.67, 670.22]}},
                "open": [{"bot": "spy", "contract": "SPY261222C00728000", "qty": 2, "in": "09:49:55",
                          "paid": 1.1, "bid": 1.12, "u": 728.4, "side": "call"}] * open_,
                "bots": [{"id": "qqq", "pnl": 45.0}], "trades": [dict(row) for _ in range(trades)]}

    def sink(self, answers=None):
        """A sink that sends in the calling thread to a pretend relay that remembers what it was sent."""
        sent, clock, answers = [], [0.0], list(answers or [])

        def send(url, token, payload):
            self.assertEqual((url, token), ("https://relay.invalid", "tok"))
            a = answers.pop(0) if answers else "take"
            if isinstance(a, Exception):
                raise a
            sent.append(payload)
            if a == "empty":                               # a relay that has just restarted
                return {"ok": True, "have": {"day": "", "bars": {}, "trades": 0}}
            return {"ok": True, "have": {"day": payload["day"],
                                         "bars": {s: p["n"] for s, p in payload["bars"].items()},
                                         "trades": payload["trades"]["n"]}}
        s = LR.RelaySink("https://relay.invalid", "tok", send=send, clock=lambda: clock[0], background=False)
        return s, sent, clock

    def test_with_no_address_or_no_token_the_sink_is_off(self):
        for url, tok in ((None, None), ("https://relay.invalid", ""), ("", "tok")):
            s = LR.RelaySink(url, tok)
            self.assertFalse(s.on)
            s.update(self.snap())
            s.flush()
            self.assertEqual(s.sent, 0)
            self.assertIsNone(s._thread)

    def test_only_what_the_relay_lacks_is_sent(self):
        s, sent, clock = self.sink()
        s.update(self.snap(bars=3, trades=1))
        self.assertEqual(len(sent), 1)
        first = sent[0]
        self.assertEqual((first["bars"]["QQQ"]["from"], len(first["bars"]["QQQ"]["add"]), first["bars"]["QQQ"]["n"]), (0, 3, 3))
        self.assertEqual(first["bars"]["QQQ"]["add"][0], [670.0, 670.5, 669.5, 670.2], "prices only, no volume")
        self.assertEqual((first["trades"]["from"], len(first["trades"]["add"])), (0, 1))
        self.assertEqual(first["bars"]["QQQ"]["meta"], {"level": 668.34, "range": [666.67, 670.22]})
        clock[0] += 1.0
        s.update(self.snap(bars=3, trades=1))
        self.assertEqual(len(sent), 1, "nothing new and under two seconds: no send")
        clock[0] += 1.5
        s.update(self.snap(bars=4, trades=1))
        self.assertEqual(len(sent), 2)
        self.assertEqual((sent[1]["bars"]["QQQ"]["from"], len(sent[1]["bars"]["QQQ"]["add"])), (3, 1))
        self.assertEqual(sent[1]["trades"]["add"], [])

    def test_a_new_trade_is_sent_without_waiting_two_seconds(self):
        s, sent, clock = self.sink()
        s.update(self.snap(trades=1))
        clock[0] += 0.5
        s.update(self.snap(trades=2))
        self.assertEqual(len(sent), 2)
        self.assertEqual((sent[1]["trades"]["from"], len(sent[1]["trades"]["add"])), (1, 1))
        clock[0] += 0.5
        s.update(self.snap(trades=2, open_=1))
        self.assertEqual(len(sent), 3, "a newly opened trade is sent at once too")

    def test_a_relay_that_restarted_gets_the_whole_day_again(self):
        s, sent, clock = self.sink(answers=["take", "empty", "take"])
        s.update(self.snap(bars=5, trades=2))
        clock[0] += 3
        s.update(self.snap(bars=6, trades=2))            # the relay answers that it holds nothing
        clock[0] += 0.5
        s.update(self.snap(bars=6, trades=2))
        self.assertEqual(len(sent), 3)
        self.assertEqual((sent[2]["bars"]["QQQ"]["from"], len(sent[2]["bars"]["QQQ"]["add"])), (0, 6))
        self.assertEqual((sent[2]["trades"]["from"], len(sent[2]["trades"]["add"])), (0, 2))

    def test_a_relay_that_cannot_be_reached_never_raises_and_is_tried_again_later(self):
        s, sent, clock = self.sink(answers=[OSError("down"), OSError("down"), "take"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            s.update(self.snap())
            clock[0] += 2.5
            s.update(self.snap())
            self.assertEqual(len(sent), 0, "after a failed send it waits before trying again")
            clock[0] += 3
            s.update(self.snap())
            clock[0] += 16
            s.update(self.snap())
        self.assertEqual(len(sent), 1)
        self.assertNotIn("relay.invalid", out.getvalue(), "the address is never printed")
        self.assertNotIn("tok", out.getvalue().replace("taken", ""), "nor the token")

    def test_the_fingerprint_matches_the_relays(self):
        sys.path.insert(0, str(ROOT / "relay"))
        import server as RS
        bars = [[670.0 + i, 670.5 + i, 669.5 + i, 670.2 + i] for i in range(40)]
        self.assertEqual(LR.bars_sum(bars), RS.bars_sum(bars))
        other = [list(b) for b in bars]
        other[7][3] += 0.01
        self.assertNotEqual(LR.bars_sum(bars), LR.bars_sum(other), "a corrected bar changes it")

    def test_a_paper_day_hands_over_every_trade_and_changes_none(self):
        plain = Harness(TB.at(MON, "09:20"), rule=RULE2)
        self.addCleanup(plain.close)
        plain.jobs()
        relay = FakeRelay()
        h = Harness(TB.at(MON, "09:20"), rule=RULE2, relay=relay)
        self.addCleanup(h.close)
        h.jobs()
        rows = h.trades()
        self.assertTrue(rows)
        self.assertEqual(rows, plain.trades(), "sending to the relay changes no trade")
        self.assertEqual(len(h.api.orders_), len(plain.api.orders_), "and places no order")
        last = relay.snaps[-1]
        self.assertTrue(last["closed"])
        self.assertEqual(last["open"], [])
        self.assertEqual(len(last["trades"]), len(rows))
        for shown, r in zip(last["trades"], rows):
            self.assertEqual((shown["bot"], shown["contract"], shown["in"], shown["out"], shown["why"]),
                             (r["bot"], r["contract"], r["entry_time"], r["exit_time"], r["exit_reason"]))
            self.assertAlmostEqual(shown["pnl"], float(r["pnl_usd"]), places=2)
        self.assertTrue(any(s["open"] for s in relay.snaps), "open trades are shown while they are open")
        seen_open = next(s["open"][0] for s in relay.snaps if s["open"])
        self.assertEqual(set(seen_open), {"bot", "side", "contract", "qty", "in", "paid", "bid", "u"})
        self.assertEqual(set(last["towers"]), {"QQQ", "SPY", "IWM"})
        self.assertGreaterEqual(min(len(t["bars"]) for t in last["towers"].values()), 300)
        self.assertGreaterEqual(relay.flushed, 1)

    def test_a_broken_relay_sink_changes_no_trade_and_does_not_stop_the_day(self):
        plain = Harness(TB.at(MON, "09:20"), rule=RULE2)
        self.addCleanup(plain.close)
        plain.jobs()
        h = Harness(TB.at(MON, "09:20"), rule=RULE2, relay=FakeRelay(broken=True))
        self.addCleanup(h.close)
        h.jobs()
        self.assertTrue(h.trades())
        self.assertEqual(h.trades(), plain.trades())
        self.assertTrue(h.wrapped(MON))

    def test_the_address_and_token_come_from_the_environment_only(self):
        import os
        keep = {k: os.environ.pop(k, None) for k in ("RELAY_URL", "RELAY_PUSH_TOKEN")}
        try:
            self.assertFalse(LR.RelaySink.from_env().on)
            os.environ.update({"RELAY_URL": " https://relay.invalid ", "RELAY_PUSH_TOKEN": " tok "})
            s = LR.RelaySink.from_env()
            self.assertEqual((s.url, s.token, s.on), ("https://relay.invalid", "tok", True))
        finally:
            for k, v in keep.items():
                os.environ.pop(k, None)
                if v is not None:
                    os.environ[k] = v
        session = (ROOT / ".github" / "workflows" / "towers-session.yml").read_text()
        self.assertIn("RELAY_URL: ${{ secrets.RELAY_URL }}", session)
        self.assertIn("RELAY_PUSH_TOKEN: ${{ secrets.RELAY_PUSH_TOKEN }}", session)
