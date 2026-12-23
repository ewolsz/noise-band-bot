"""Tests for the Scalp City live relay (relay/server.py) and for the bot sending to it.

Everything runs on this machine: the relay is started on a local port and nothing leaves it.

    python3 -m unittest discover -s tests -p "test_relay.py"
"""
import base64
import contextlib
import http.client
import io
import json
import re
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for folder in ("relay", "towers", "tests"):
    sys.path.insert(0, str(ROOT / folder))
import server as RS            # noqa: E402
import live_relay as LR        # noqa: E402
import tower_bot as TB         # noqa: E402
import test_towers as TT       # noqa: E402

PUSH = "push-token-used-only-in-tests"
VIEW = "view-password-used-only-in-tests"
DAY = "2026-12-22"


def bars(n, start=670.0):
    return [[round(start + i * 0.1, 2), round(start + i * 0.1 + 0.3, 2), round(start + i * 0.1 - 0.3, 2),
             round(start + i * 0.1 + 0.05, 2)] for i in range(n)]


def trade(i=0, pnl=45.0):
    return {"bot": "qqq-og", "side": "put", "contract": "QQQ261222P00667000", "qty": 5, "in": "09:49:10",
            "out": f"09:49:{42 + i % 10:02d}", "paid": 1.35, "sold": 1.44, "pnl": pnl, "pct": 6.7,
            "why": "profit lock", "held": 32, "type": "momentum"}


def body(all_bars=None, frm=0, trades=None, tfrm=0, day=DAY, **more):
    all_bars = bars(3) if all_bars is None else all_bars
    trades = [] if trades is None else trades
    out = {"day": day, "t": "09:50:00", "rule": "towers_v2", "open": [], "bots": [{"id": "qqq-og", "pnl": 45.0}],
           "bars": {"QQQ": {"from": frm, "add": all_bars[frm:], "n": len(all_bars), "sum": RS.bars_sum(all_bars),
                            "meta": {"level": 668.34, "range": [666.67, 670.22]}}},
           "trades": {"from": tfrm, "add": trades[tfrm:], "n": len(trades)}}
    out.update(more)
    return out


class Relay:
    """The relay on a local port, for one test."""

    def __init__(self, push=PUSH, view=VIEW):
        self.srv = RS.make_server("127.0.0.1", 0, push, view)
        self.port = self.srv.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def call(self, method, path, password=VIEW, token=None, obj=None, raw=None, headers=None):
        h = dict(headers or {})
        if password is not None and method == "GET":
            h["Authorization"] = "Basic " + base64.b64encode(f"evan:{password}".encode()).decode()
        if token is not None:
            h["Authorization"] = f"Bearer {token}"
        data = raw if raw is not None else (json.dumps(obj).encode() if obj is not None else None)
        if data is not None:
            h.setdefault("Content-Type", "application/json")
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            c.request(method, path, body=data, headers=h)
            r = c.getresponse()
            text = r.read()
            return r.status, dict(r.getheaders()), text
        finally:
            c.close()

    def push(self, obj, token=PUSH):
        status, _, text = self.call("POST", "/push", token=token, obj=obj)
        return status, (json.loads(text) if status == 200 else text)

    def state(self):
        status, _, text = self.call("GET", "/state")
        assert status == 200, status
        return json.loads(text)

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class RelayCase(unittest.TestCase):
    def relay(self, **kw):
        out = io.StringIO()
        ctx = contextlib.redirect_stdout(out)
        ctx.__enter__()
        self.addCleanup(ctx.__exit__, None, None, None)
        r = Relay(**kw)
        self.addCleanup(r.close)
        r.log = out
        return r


class WhoMaySeeWhat(RelayCase):
    def test_the_health_check_is_open_and_says_nothing(self):
        r = self.relay()
        status, _, text = r.call("GET", "/healthz", password=None)
        self.assertEqual((status, text), (200, b"ok"))

    def test_the_page_and_the_data_need_the_viewing_password(self):
        r = self.relay()
        r.push(body(trades=[trade()]))
        for path in ("/", "/app.js", "/app.css", "/state", "/events"):
            status, head, text = r.call("GET", path, password=None)
            self.assertEqual(status, 401, path)
            self.assertIn("Basic", head.get("WWW-Authenticate", ""), path)
            self.assertNotIn(b"QQQ261222", text, path)
            status, _, text = r.call("GET", path, password="not-it")
            self.assertEqual(status, 401, path)
        for path in ("/", "/app.js", "/app.css", "/state"):
            status, head, text = r.call("GET", path)
            self.assertEqual(status, 200, path)
            self.assertEqual(head.get("Cache-Control"), "no-store", path)
            self.assertIn("default-src 'self'", head.get("Content-Security-Policy", ""), path)
            self.assertEqual(head.get("X-Content-Type-Options"), "nosniff", path)

    def test_a_password_with_a_colon_in_it_works(self):
        r = self.relay(view="two:parts:here")
        self.assertEqual(r.call("GET", "/state", password="two:parts:here")[0], 200)
        self.assertEqual(r.call("GET", "/state", password="two")[0], 401)

    def test_too_many_wrong_passwords_lock_that_address_out_and_no_other(self):
        r = self.relay()
        there = {"X-Forwarded-For": "203.0.113.9"}
        for _ in range(RS.LOCK_AFTER):
            self.assertEqual(r.call("GET", "/state", password="guess", headers=there)[0], 401)
        self.assertEqual(r.call("GET", "/state", password="guess", headers=there)[0], 429)
        self.assertEqual(r.call("GET", "/state", headers=there)[0], 429, "locked out even with the right one")
        self.assertEqual(r.call("GET", "/state", headers={"X-Forwarded-For": "198.51.100.4"})[0], 200)

    def test_sending_needs_the_token(self):
        r = self.relay()
        self.assertEqual(r.push(body(), token=None)[0], 401)
        self.assertEqual(r.push(body(), token="wrong")[0], 401)
        self.assertEqual(r.push(body(), token=VIEW)[0], 401, "the viewing password cannot send")
        self.assertEqual(r.state()["bars"], {})
        self.assertEqual(r.push(body())[0], 200)
        status, _, _ = r.call("GET", "/state", password=PUSH)
        self.assertEqual(status, 401, "the sending token cannot view")

    def test_with_a_secret_missing_nothing_is_taken_or_shown(self):
        for push, view in (("", VIEW), (PUSH, ""), ("", "")):
            r = self.relay(push=push, view=view)
            self.assertEqual(r.call("GET", "/healthz", password=None)[0], 200)
            self.assertEqual(r.call("GET", "/state", password=view or "x")[0], 503)
            self.assertEqual(r.call("GET", "/", password=view or "x")[0], 503)
            self.assertEqual(r.push(body(), token=push or "x")[0], 503)

    def test_other_paths_and_methods_are_refused(self):
        r = self.relay()
        self.assertEqual(r.call("GET", "/push")[0], 404)
        self.assertEqual(r.call("GET", "/../server.py")[0], 404)
        self.assertEqual(r.call("GET", "/static/app.js")[0], 404)
        self.assertEqual(r.call("POST", "/state", token=PUSH, obj={})[0], 404)
        self.assertEqual(r.call("PUT", "/push", token=PUSH, obj={})[0], 405)
        self.assertEqual(r.call("DELETE", "/state", token=PUSH)[0], 405)

    def test_the_secrets_never_reach_the_log(self):
        r = self.relay()
        r.push(body())
        r.push(body(), token="wrong-token-value")
        r.call("GET", "/state")
        r.call("GET", "/state?key=" + VIEW)
        r.call("GET", "/state", password="a-wrong-guess")
        log = r.log.getvalue()
        self.assertIn("/push", log)
        for secret in (PUSH, VIEW, "wrong-token-value", "a-wrong-guess"):
            self.assertNotIn(secret, log)
        self.assertNotIn(base64.b64encode(f"evan:{VIEW}".encode()).decode(), log)

    def test_the_page_runs_no_outside_code_and_writes_values_as_text(self):
        html = (ROOT / "relay" / "static" / "index.html").read_text()
        js = (ROOT / "relay" / "static" / "app.js").read_text()
        css = (ROOT / "relay" / "static" / "app.css").read_text()
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertEqual(re.findall(r"<script(?![^>]*\bsrc=)", html), [], "no script written into the page")
        self.assertNotIn("style=", html)
        for text in (html, js, css):
            self.assertEqual(re.findall(r"https?://", text), [], "nothing is loaded from another site")
        for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(word, js)
        self.assertIn("noindex", html)


class WhatTheRelayKeeps(RelayCase):
    def test_bars_and_trades_arrive_in_parts_and_are_kept_in_order(self):
        r = self.relay()
        all_bars, trades = bars(6), [trade(0), trade(1, -30.0)]
        status, reply = r.push(body(all_bars[:3], trades=trades[:1]))
        self.assertEqual((status, reply["have"]), (200, {"day": DAY, "bars": {"QQQ": 3}, "trades": 1}))
        status, reply = r.push(body(all_bars, frm=3, trades=trades, tfrm=1, t="09:53:00"))
        self.assertEqual(reply["have"], {"day": DAY, "bars": {"QQQ": 6}, "trades": 2})
        s = r.state()
        self.assertEqual(s["bars"]["QQQ"], all_bars)
        self.assertEqual([t["pnl"] for t in s["trades"]], [45.0, -30.0])
        self.assertEqual((s["day"], s["t"], s["rule"], s["closed"]), (DAY, "09:53:00", "towers_v2", False))
        self.assertEqual(s["meta"]["QQQ"], {"level": 668.34, "range": [666.67, 670.22]})
        self.assertEqual(s["bots"], [{"id": "qqq-og", "pnl": 45.0}])
        self.assertLess(s["age"], 5)

    def test_a_part_that_does_not_start_where_the_relay_ends_is_left_out(self):
        r = self.relay()
        all_bars = bars(8)
        r.push(body(all_bars[:3]))
        status, reply = r.push(body(all_bars, frm=5))                 # bars 3 and 4 never arrived
        self.assertEqual(reply["have"]["bars"], {"QQQ": 3}, "the answer says what the relay really holds")
        status, reply = r.push(body(all_bars, frm=3))
        self.assertEqual(reply["have"]["bars"], {"QQQ": 8})
        self.assertEqual(r.state()["bars"]["QQQ"], all_bars)
        r.push(body(all_bars, frm=0))                                 # the same bars again: not added twice
        self.assertEqual(len(r.state()["bars"]["QQQ"]), 8)

    def test_a_corrected_earlier_bar_makes_the_relay_drop_that_towers_bars(self):
        r = self.relay()
        first = bars(5)
        r.push(body(first))
        fixed = [list(b) for b in first]
        fixed[1][3] += 0.02
        status, reply = r.push(body(fixed, frm=5))
        self.assertEqual(reply["have"]["bars"], {"QQQ": 0})
        status, reply = r.push(body(fixed, frm=0))
        self.assertEqual(r.state()["bars"]["QQQ"], fixed)

    def test_a_new_day_starts_clean(self):
        r = self.relay()
        r.push(body(bars(5), trades=[trade()]))
        status, reply = r.push(body(bars(2), day="2026-12-23"))
        self.assertEqual(reply["have"], {"day": "2026-12-23", "bars": {"QQQ": 2}, "trades": 0})
        s = r.state()
        self.assertEqual((s["day"], len(s["bars"]["QQQ"]), s["trades"]), ("2026-12-23", 2, []))

    def test_open_trades_and_the_end_of_the_day_are_shown(self):
        r = self.relay()
        held = [{"bot": "spy", "side": "call", "contract": "SPY261222C00728000", "qty": 2, "in": "09:49:55",
                 "paid": 1.1, "bid": 1.12, "u": 728.4}]
        r.push(body(open=held))
        self.assertEqual(r.state()["open"], held)
        r.push(body(frm=3, open=[], closed=True, note="Stopped by the all-stop switch."))
        s = r.state()
        self.assertEqual((s["open"], s["closed"], s["note"]), ([], True, "Stopped by the all-stop switch."))

    def test_only_known_fields_of_known_kinds_are_kept(self):
        r = self.relay()
        odd = trade()
        odd.update({"bot": "x" * 500, "why": "<script>alert(1)</script>" * 20, "pnl": "a lot", "qty": -4,
                    "extra": {"anything": 1}, "in": "not a time"})
        payload = body(trades=[odd], secret="value", open=[{"contract": 7, "qty": True, "bid": float("1e99")}])
        payload["bars"]["bad symbol!"] = {"from": 0, "add": bars(2), "n": 2}
        payload["bars"]["SPY"] = {"from": 0, "add": [[1, 2], "x", [1, 2, 3, "4"], [5.0, 6.0, 4.0, 5.5]], "n": 1}
        status, reply = r.push(payload)
        self.assertEqual(status, 200)
        s = r.state()
        self.assertEqual(set(s["bars"]), {"QQQ", "SPY"})
        self.assertEqual(s["bars"]["SPY"], [[5.0, 6.0, 4.0, 5.5]])
        t = s["trades"][0]
        self.assertEqual(set(t), {"bot", "side", "contract", "qty", "in", "out", "paid", "sold", "pnl", "pct",
                                  "why", "held", "type"})
        self.assertEqual((len(t["bot"]), len(t["why"]), t["pnl"], t["qty"], t["in"]), (12, 24, 0.0, 0, ""))
        self.assertNotIn("secret", s)
        self.assertEqual(s["open"], [{"bot": "", "side": "", "contract": "", "qty": 0, "in": "", "paid": 0.0,
                                      "bid": None, "u": None}])

    def test_a_push_that_is_not_understood_or_too_large_is_refused_and_changes_nothing(self):
        r = self.relay()
        r.push(body(bars(3)))
        for raw in (b"not json", b"[1,2]", b'{"day":"tomorrow"}', b'{"bars":{}}', b"{"):
            status, _, _ = r.call("POST", "/push", token=PUSH, raw=raw)
            self.assertEqual(status, 400, raw)
        status, _, _ = r.call("POST", "/push", token=PUSH, raw=b"{}", headers={"Content-Length": str(RS.MAX_BODY + 1)})
        self.assertEqual(status, 413)
        self.assertEqual(len(r.state()["bars"]["QQQ"]), 3)

    def test_sizes_are_capped(self):
        r = self.relay()
        many = bars(RS.MAX_BARS + 50)
        status, reply = r.push(body(many))
        self.assertEqual(reply["have"]["bars"]["QQQ"], RS.MAX_BARS)
        syms = {f"S{chr(65 + i)}": {"from": 0, "add": bars(1), "n": 1} for i in range(12)}
        payload = body()
        payload["bars"] = syms
        r.push(payload)
        self.assertLessEqual(len(r.state()["bars"]), RS.MAX_SYMBOLS)


class TheLiveStream(RelayCase):
    def open_stream(self, r, last=None):
        c = http.client.HTTPConnection("127.0.0.1", r.port, timeout=5)
        h = {"Authorization": "Basic " + base64.b64encode(f"evan:{VIEW}".encode()).decode()}
        if last is not None:
            h["Last-Event-ID"] = str(last)
        c.request("GET", "/events", headers=h)
        resp = c.getresponse()
        self.addCleanup(c.close)
        self.assertEqual(resp.status, 200)
        self.assertIn("text/event-stream", resp.getheader("Content-Type"))
        return resp

    def next_event(self, resp):
        kind, data = "message", None
        while True:
            line = resp.fp.readline().decode().rstrip("\n")
            if line.startswith("event: "):
                kind = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
            elif line == "" and data is not None:
                return kind, data

    def test_each_push_reaches_a_watcher_at_once_with_only_what_is_new(self):
        r = self.relay()
        all_bars = bars(5)
        r.push(body(all_bars[:3]))
        resp = self.open_stream(r)
        r.push(body(all_bars, frm=3, trades=[trade()], t="09:53:00"))
        kind, ev = self.next_event(resp)
        self.assertEqual(kind, "message")
        self.assertEqual((ev["seq"], ev["t"], ev["full"]), (2, "09:53:00", False))
        self.assertEqual(ev["bars"], {"QQQ": {"from": 3, "add": all_bars[3:]}})
        self.assertEqual((ev["trades"]["from"], len(ev["trades"]["add"])), (0, 1))
        r.push(body(all_bars, frm=5, trades=[trade()], tfrm=1, t="09:53:02"))
        kind, ev = self.next_event(resp)
        self.assertEqual((ev["seq"], ev["bars"], ev["trades"]), (3, {}, None), "nothing new but the clock")

    def test_a_watcher_who_missed_pushes_is_told_to_reload(self):
        r = self.relay()
        for i in range(3):
            r.push(body(bars(3 + i), frm=3 + i - 1 if i else 0))
        r.srv.hub.events.clear()                                       # as after a restart of the relay
        r.push(body(bars(6), frm=5))
        resp = self.open_stream(r, last=1)
        kind, _ = self.next_event(resp)
        self.assertEqual(kind, "reload")

    def test_no_more_than_the_allowed_number_may_watch_at_once(self):
        r = self.relay()
        for _ in range(RS.MAX_STREAMS):
            self.open_stream(r)
        self.assertEqual(r.call("GET", "/events")[0], 503)


class TheBotSendingToTheRelay(RelayCase):
    def snap(self, n_bars, n_trades, **more):
        out = {"day": DAY, "t": "10:00:00", "rule": "towers_v2", "watch_only": False, "closed": False, "note": "",
               "towers": {"QQQ": {"bars": [tuple(b) + (1000.0,) for b in bars(n_bars)], "level": 668.34,
                                  "range": [666.67, 670.22]}},
               "open": [], "bots": [{"id": "qqq-og", "pnl": 45.0 * n_trades}],
               "trades": [trade(i) for i in range(n_trades)]}
        out.update(more)
        return out

    def test_the_bots_sender_and_the_relay_agree_and_recover_from_a_restart(self):
        r = self.relay()
        clock = [0.0]
        sink = LR.RelaySink(r.url, PUSH, clock=lambda: clock[0], background=False)
        sink.update(self.snap(4, 1))
        s = r.state()
        self.assertEqual((len(s["bars"]["QQQ"]), len(s["trades"])), (4, 1))
        clock[0] += 3
        sink.update(self.snap(6, 2))
        s = r.state()
        self.assertEqual((s["bars"]["QQQ"], len(s["trades"])), (bars(6), 2))
        with r.srv.hub.cond:
            r.srv.hub._reset("")                                       # the relay restarts and forgets the day
        clock[0] += 3
        sink.update(self.snap(7, 2))                                   # its answer says it holds nothing
        clock[0] += 0.5
        sink.update(self.snap(7, 2))
        s = r.state()
        self.assertEqual((s["day"], s["bars"]["QQQ"], len(s["trades"])), (DAY, bars(7), 2))
        clock[0] += 3
        sink.update(self.snap(7, 2, closed=True))
        self.assertTrue(r.state()["closed"])

    def test_a_wrong_token_or_a_dead_relay_never_raises(self):
        r = self.relay()
        clock = [0.0]
        for sink in (LR.RelaySink(r.url, "wrong", clock=lambda: clock[0], background=False),
                     LR.RelaySink("http://127.0.0.1:9", PUSH, clock=lambda: clock[0], background=False)):
            sink.update(self.snap(3, 1))
            sink.flush()
            self.assertEqual(sink.sent, 0)
        self.assertEqual(r.state()["trades"], [])
        log = r.log.getvalue()
        self.assertNotIn(PUSH, log)
        self.assertNotIn("127.0.0.1:9", log)

    def test_the_connection_test_says_what_is_wrong_without_showing_a_secret(self):
        r = self.relay()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            good = TB.cmd_relay_test(sink=LR.RelaySink(r.url, PUSH, background=False))
            bad_token = TB.cmd_relay_test(sink=LR.RelaySink(r.url, "not-the-token", background=False))
            nowhere = TB.cmd_relay_test(sink=LR.RelaySink("http://127.0.0.1:9", PUSH, background=False))
            unset = TB.cmd_relay_test(sink=LR.RelaySink("", "", background=False))
        self.assertEqual((good, bad_token, nowhere, unset), (True, False, False, False))
        text = out.getvalue()
        self.assertIn("the relay took the update", text)
        self.assertIn("HTTPError 401", text)
        self.assertIn("are not the same", text)
        self.assertIn("could not be reached", text)
        self.assertIn("empty or missing", text)
        for secret in (PUSH, "not-the-token", r.url, "127.0.0.1:9"):
            self.assertNotIn(secret, text)
        s = r.state()
        self.assertEqual((s["trades"], s["open"], s["bars"]), ([], [], {}))
        self.assertIn("No trade was made", s["note"])
        session = (ROOT / ".github" / "workflows" / "towers-session.yml").read_text()
        self.assertIn("relay-test) python3 towers/tower_bot.py relay-test ;;", session)

    def test_a_whole_paper_day_arrives_at_the_relay_as_the_bot_recorded_it(self):
        r = self.relay()
        plain = TT.Harness(TB.at(TT.MON, "09:20"), rule=TT.RULE2)
        self.addCleanup(plain.close)
        plain.jobs()
        box = {}
        old_gap = LR.MIN_GAP
        LR.MIN_GAP = 20.0                                              # fewer sends, so the test stays quick
        self.addCleanup(setattr, LR, "MIN_GAP", old_gap)
        sink = LR.RelaySink(r.url, PUSH, clock=lambda: box["h"].clock.now().timestamp(), background=False)
        h = TT.Harness(TB.at(TT.MON, "09:20"), rule=TT.RULE2, relay=sink)
        box["h"] = h
        self.addCleanup(h.close)
        h.jobs()
        rows = h.trades()
        self.assertTrue(rows)
        self.assertEqual(rows, plain.trades(), "sending to the relay changes no trade")
        s = r.state()
        self.assertEqual((s["day"], s["rule"], s["closed"], s["open"]), (TT.MON, "towers_v2", True, []))
        self.assertEqual(len(s["trades"]), len(rows))
        for shown, row in zip(s["trades"], rows):
            self.assertEqual((shown["bot"], shown["contract"], shown["in"], shown["out"], shown["why"], shown["qty"]),
                             (row["bot"], row["contract"], row["entry_time"], row["exit_time"], row["exit_reason"],
                              int(row["qty"])))
            self.assertAlmostEqual(shown["pnl"], float(row["pnl_usd"]), places=2)
        feed = json.loads((h.vault / "feed" / f"{TT.MON}.json").read_text())
        for sym in ("QQQ", "SPY", "IWM"):
            saved = [[round(b[k], 4) for k in "ohlc"] for b in feed["towers"][sym]["series"]]
            self.assertEqual(s["bars"][sym], saved, f"{sym}: the relay's bars are the bars the bot saved")
            self.assertAlmostEqual(s["meta"][sym]["level"], feed["towers"][sym]["level"], places=3)
        by_bot = {}
        for row in rows:
            by_bot[row["bot"]] = by_bot.get(row["bot"], 0.0) + float(row["pnl_usd"])
        for b in s["bots"]:
            self.assertAlmostEqual(b["pnl"], by_bot.get(b["id"], 0.0), delta=0.05)
        self.assertGreater(sink.sent, 100)


if __name__ == "__main__":
    unittest.main()
