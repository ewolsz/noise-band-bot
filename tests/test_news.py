"""Self-check for the news log. Uses a pretend X, so it proves the plumbing only."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "towers"))
import news  # noqa: E402

TOKEN = "SECRET-TOKEN-DO-NOT-LEAK"
DAY = "2026-12-15"   # a Tuesday


def cfg(**over):
    c = news.load_config()
    c.update(over)
    return c


class FakeX:
    """Pretend X. Posts are (id, New York time, handle, words)."""

    def __init__(self, posts, missing=(), fail_on_call=None):
        self.token = TOKEN
        self.posts = posts
        self.missing = {m.lower() for m in missing}
        self.calls = []
        self.fail_on_call = fail_on_call
        self.ids = {}

    def uid(self, handle):
        return self.ids.setdefault(handle.lower(), str(1000 + len(self.ids)))

    def get(self, path, params, tries=3):
        self.calls.append((path, dict(params)))
        if self.fail_on_call and len(self.calls) == self.fail_on_call:
            raise news.XError(402, "credits depleted")
        if path == "/users/by":
            names = params["usernames"].split(",")
            return {"data": [{"id": self.uid(n), "username": n} for n in names if n.lower() not in self.missing]}
        assert path == "/tweets/search/recent"
        assert news.MIN_PAGE <= params["max_results"] <= news.MAX_PAGE
        a = datetime.fromisoformat(params["start_time"].replace("Z", "+00:00"))
        b = datetime.fromisoformat(params["end_time"].replace("Z", "+00:00")) if "end_time" in params \
            else datetime.max.replace(tzinfo=timezone.utc)
        hit = sorted([p for p in self.posts if a <= p[1] < b], key=lambda p: p[1], reverse=True)
        start = int(params.get("next_token", 0))
        page = hit[start:start + params["max_results"]]
        meta = {"result_count": len(page)}
        if start + len(page) < len(hit):
            meta["next_token"] = str(start + len(page))
        return {"data": [{"id": p[0], "author_id": self.uid(p[2]), "text": p[3],
                          "created_at": p[1].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")}
                         for p in page], "meta": meta}


def make_posts(n, start="09:05", every_seconds=60):
    t0 = news.at(DAY, start)
    handles = news.load_config()["accounts"]
    return [(str(5000 + i), t0 + timedelta(seconds=i * every_seconds), handles[i % len(handles)],
             f"UNIQUEWORDS{i} Powell speaks, $QQQ slips") for i in range(n)]


class NewsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self.tmp.name)
        (self.vault / "days.json").write_text(json.dumps([{"key": DAY}]))
        self.now = news.at(DAY, "15:26")

    def tearDown(self):
        self.tmp.cleanup()

    def all_text(self):
        return "\n".join(p.read_text() for p in self.vault.rglob("*.json"))

    def test_query_fits_and_names_every_account(self):
        c = cfg()
        q = news.build_query(c)
        self.assertLessEqual(len(q), news.MAX_QUERY)
        self.assertEqual(len(c["accounts"]), 13)
        for a in c["accounts"]:
            self.assertIn("from:" + a, q)
        self.assertIn("-is:retweet", q)
        self.assertIn("-is:reply", q)

    def test_bad_handle_is_refused(self):
        bad = dict(news.load_config(), accounts=["ok_name", "bad name) OR from:someone"])
        p = self.vault / "c.json"
        p.write_text(json.dumps(bad))
        with self.assertRaises(ValueError):
            news.load_config(p)

    def test_mentions(self):
        w = cfg()["watch"]
        self.assertEqual(news.mentions("Powell: S&amp;P 500 and $QQQ fine, tariffs on", w), ["QQQ", "SPY", "FED", "TRADE"])
        self.assertEqual(news.mentions("spying on fedex", w), [])
        self.assertEqual(news.mentions("CPI due 8:30; Russell 2000 leads", w), ["IWM", "DATA"])
        self.assertEqual(news.mentions("*FED'S POWELL: RATES ARE WELL POSITIONED", w), ["FED", "BREAK"])
        self.assertEqual(news.mentions("BREAKING: 10-year Treasury yield jumps 12 bps", w), ["RATES", "BREAK"])
        self.assertEqual(news.mentions("Interest rates held; tariff pause extended", w), ["RATES", "TRADE"])
        self.assertEqual(news.mentions("Company yielded to pressure this year", w), [])

    def test_full_day_is_logged_without_the_words(self):
        x = FakeX(make_posts(150, every_seconds=120))
        rec = news.log_day(x, cfg(), DAY, self.vault, self.now)
        self.assertTrue(rec["complete"])
        self.assertFalse(rec["capped"])
        self.assertEqual(rec["count"], 150)
        self.assertEqual(rec["covered_until"], "15:25")
        self.assertEqual([p["t"] for p in rec["posts"]], sorted(p["t"] for p in rec["posts"]))
        self.assertEqual(sum(rec["by_account"].values()), 150)
        self.assertTrue(all(p["account"] in cfg()["accounts"] for p in rec["posts"]))
        self.assertEqual(rec["posts"][0]["mentions"], ["QQQ", "FED"])
        self.assertEqual(set(rec["posts"][0]), {"id", "t", "account", "mentions"})
        saved = self.all_text()
        self.assertNotIn("UNIQUEWORDS", saved)      # post words never reach a file
        self.assertNotIn("Powell speaks", saved)
        self.assertNotIn(TOKEN, saved)              # nor does the key
        self.assertNotIn(TOKEN, news.describe(rec))
        led = json.loads((self.vault / "news" / "ledger.json").read_text())[DAY]
        self.assertEqual(led, {"posts": 150, "users": 13, "usd": round(150 * 0.005 + 13 * 0.01, 4)})

    def test_posts_outside_the_window_are_not_read(self):
        posts = make_posts(20) + [("1", news.at(DAY, "08:59"), "CNBC", "early"),
                                  ("2", news.at(DAY, "15:25"), "CNBC", "late")]
        rec = news.log_day(FakeX(posts), cfg(), DAY, self.vault, self.now)
        self.assertEqual(rec["count"], 20)

    def test_cap_stops_reading_and_keeps_the_morning(self):
        x = FakeX(make_posts(390, every_seconds=58))          # 390 posts, about 6.3 hours
        c = cfg(daily_cap_usd=1.0)                            # room for 174 posts after 13 lookups
        rec = news.log_day(x, c, DAY, self.vault, self.now)
        led = json.loads((self.vault / "news" / "ledger.json").read_text())[DAY]
        self.assertTrue(rec["capped"])
        self.assertFalse(rec["complete"])
        self.assertLessEqual(led["usd"], 1.0)
        self.assertGreater(led["usd"], 0.9)
        self.assertEqual(rec["count"], led["posts"])
        self.assertEqual(rec["posts"][0]["t"][11:16], "09:05")   # the open is covered first
        self.assertLess(rec["covered_until"], "13:00")
        before = len(x.calls)
        ok, why = news.due(self.now, c, self.vault)
        self.assertFalse(ok)                                     # a capped day is not read again
        self.assertEqual(len(x.calls), before)

    def test_cap_already_spent_reads_nothing(self):
        x = FakeX(make_posts(50))
        c = cfg(daily_cap_usd=0.15)                              # 13 lookups leave room for 4 posts
        rec = news.log_day(x, c, DAY, self.vault, self.now)
        self.assertTrue(rec["capped"])
        self.assertEqual(rec["count"], 0)
        self.assertEqual([p for p, _ in x.calls], ["/users/by"])

    def test_accounts_are_looked_up_once(self):
        x = FakeX(make_posts(5))
        news.log_day(x, cfg(), DAY, self.vault, self.now)
        news.log_day(x, cfg(), DAY, self.vault, self.now)
        self.assertEqual([p for p, _ in x.calls].count("/users/by"), 1)

    def test_missing_account_is_reported_not_retried(self):
        x = FakeX(make_posts(5), missing=["BreakoutStocks"])
        rec = news.log_day(x, cfg(), DAY, self.vault, self.now)
        self.assertEqual(rec["not_found"], ["BreakoutStocks"])
        self.assertIn("BreakoutStocks", news.describe(rec))
        news.log_day(x, cfg(), DAY, self.vault, self.now)
        self.assertEqual([p for p, _ in x.calls].count("/users/by"), 1)
        led = json.loads((self.vault / "news" / "ledger.json").read_text())[DAY]
        self.assertEqual(led["users"], 12)

    def test_refusal_from_x_is_recorded_and_retried_later(self):
        x = FakeX(make_posts(300, every_seconds=70), fail_on_call=3)
        rec = news.log_day(x, cfg(), DAY, self.vault, self.now)
        self.assertIn("402", rec["error"])
        self.assertIn("credits depleted", rec["error"])
        self.assertFalse(rec["complete"])
        self.assertGreater(rec["count"], 0)                      # what was read is kept
        self.assertTrue(news.due(self.now, cfg(), self.vault)[0])
        self.assertIn("STOPPED", news.describe(rec))

    def test_due(self):
        c = cfg()
        self.assertEqual(news.due(news.at("2026-12-19", "16:00"), c, self.vault), (False, "weekend"))
        self.assertEqual(news.due(news.at(DAY, "12:31"), c, self.vault)[1], "the trading day is not over")
        self.assertEqual(news.due(news.at("2026-12-16", "15:30"), c, self.vault)[1],
                         "the towers have no record for today")
        self.assertEqual(news.due(self.now, c, self.vault), (True, "due"))
        news.log_day(FakeX(make_posts(3)), c, DAY, self.vault, self.now)
        self.assertEqual(news.due(self.now, c, self.vault)[1], "today is already logged")

    def test_run_before_the_window_ends_reads_only_what_exists(self):
        x = FakeX(make_posts(300, every_seconds=70))
        rec = news.log_day(x, cfg(), DAY, self.vault, news.at(DAY, "11:00"))
        self.assertFalse(any(p["t"][11:16] >= "11:00" for p in rec["posts"]))
        ends = [q["end_time"] for p, q in x.calls if p == "/tweets/search/recent"]
        self.assertLessEqual(max(ends), news.iso_utc(news.at(DAY, "11:00") - timedelta(seconds=15)))

    def test_no_key_reads_nothing(self):
        import io, os
        from contextlib import redirect_stdout
        old = os.environ.pop("X_BEARER_TOKEN", None)
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(news.main(["test"]), 0)
            self.assertIn("X_BEARER_TOKEN is not set", buf.getvalue())
        finally:
            if old is not None:
                os.environ["X_BEARER_TOKEN"] = old


if __name__ == "__main__":
    unittest.main()
