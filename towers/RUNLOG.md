# Towers run log

Fixes and changes that are not rule changes go here, newest first. A change to any setting in the rule file is a new rule version instead.

## 2026-12-15 (before the first paper trade)

- WEATHER (Evan, 15 December): the city's weather follows New York's hourly forecast. X's API has no weather data, so the forecast comes from Open-Meteo, the service the page's design already names; the published page cannot reach it, so the `Towers news` workflow fetches it on every run (`towers/weather.py`, no key) and saves `towers/vault/weather.json`, and the page's data file carries about five days of hours. The pill reads "NYC forecast": it is the forecast for the current hour as of the last page refresh, not a live reading. First real fetch 1:11 AM: 132 hours saved. Checked with a made-up snowy forecast that is not published.
- SPEED BUTTON: shown only during a replay.
- PAGE CLOCK (Evan, 15 December, until the page is fed live): outside a replay the city's clock, sky and offices follow the real time in New York, with the latest recorded day on show. On a market day the city is paused from 9:00 AM (clock and sky hold, the scene is dimmed, the pill says PAUSED) until that day's record arrives, then it runs again; while waiting the open page looks for a rebuilt data file every two minutes and takes it in without a reload. If no record has arrived by 5:00 PM it runs on and says today's record is not in. Weekends and exchange holidays are not paused. Checked in a headless browser with the clock set to 12:53 AM, 7:10 AM, 10:30 AM, 3:45 PM with the record arriving, 5:30 PM with none, 9:40 PM, a Saturday and 25 December, at desktop and phone width: no page errors. Checks are in `towers/page/clocktest.py`. Traffic and other motion still animate while paused.
- NEWS FLAGS: added RATES (yields, Treasuries, basis points, rate decision, interest rates) and BREAK (breaking or headline-style posts) to the watched topics. Applies to days logged from now on. Not a rule change.
- MARKET NOTES: the Desk has a notes card fed by `notes.json` beside the page (what moved, likely drivers with sources, scheduled events ahead). It is written after the close by a scheduled cloud task from the price record, the post log (times, accounts, topic flags) and published reports found by web search. The words of X posts are not available to it. Shown only; it changes no trade.
- NEWS LOG ADDED (not a rule change; the trading job never reads it). Evan created his X API key and saved it as the secret `X_BEARER_TOKEN`. New: `towers/news.py`, `towers/config/news.json`, `tests/test_news.py` (13 tests, pretend X), workflow `Towers news`. Once a day, after the 3:25 PM wrap-up, it reads the day's posts (9:00 AM to 3:25 PM New York, reposts and replies left out) from the 13 approved accounts, oldest hour first, and stops at the daily cap ($2.00 in this job's own count; X's console is the bill).
- What is saved: post ID, time, account, and which watched topics it mentions (QQQ, SPY, IWM, FED, DATA, TRADE). The words of a post are NOT saved. This repository is public, and X's developer policy says post content from its API must not be made publicly available; post IDs may be shared. The page links each entry to the post on X.
- Checked live at 12:40 AM: `test` run on GitHub found 13 of 13 accounts and read 10 posts (counted $0.18: 13 lookups and 10 posts). A `status` run ending started the news job 17 seconds later, which correctly did nothing ("the trading day is not over"). Not yet seen: a news run started by a chain job's end, and a full day's read. First full read is due after the 15 December wrap-up, with $1.82 of the day's cap left.
- Page: the Desk has a news card (time, account linking to the post on X, topic flags, filter by topic). Checked in a headless browser at desktop and phone width with a made-up news file that is not published; the real page shows "No news logged for this day." until the first read.
- The news workflow starts whenever a `Towers session` job ends and does nothing unless the trading day is over, the towers saved a record for today, and today is not yet logged. A timer at 3:50 and 4:50 PM is the backup. It runs in its own queue, so it cannot delay a trading job.
- Evan asked for the towers to follow live prices as closely as possible. Open trades are now checked about once a second instead of every 5 seconds (`tick_seconds` 5 to 1 in the rule file). No trade had been placed under towers_v1 when this changed, so the trade count is unaffected. At about two data calls a second while a trade is open this stays under Alpaca's 200 calls a minute.
- What "live" means on the free Alpaca plan: stock prices are real time but from one exchange; option quotes are real time but slightly adjusted ("indicative"). Entries are still decided on 1-minute bars read about 8 seconds after each minute ends. Tick-by-tick streaming and full-market quotes would need a streaming rewrite and Alpaca's paid data plan; not done.

## 2026-12-14 (first live session, watch-only)

- The chain carried itself overnight (jobs at 6:00 PM, 11:20 PM, 4:41 AM, then 9:25:02 AM New York). GitHub's own timer fired twice all weekend, both too early to count, so the first job was started by hand on Sunday evening.
- Morning job, 9:25 AM to 12:30 PM: no tick errors. Day levels read for QQQ, SPY and IWM at 9:45:11. Same-day contracts found and quotes read for all three. 46 signal checks: 29 would have bought, 15 skipped by the chop filter, 2 by the trend filter. Handover at 12:30:00; the afternoon job started 3 seconds later.
- FIX (bug, not a rule change): after the 3:25 PM wrap-up the job went on to wait for the next session inside the same job, so the day's record was not saved to the Vault until that wait ended, about two and a half hours later. The job now ends right after the wrap-up (and after a handover), which saves the Vault at once; a fresh job does the waiting. A test was added that failed on the old code and passes on the new. Self-check: 25 tests.

- Afternoon job, 12:30 PM to the 3:25 PM wrap-up: no tick errors. Phone note sent. Full day: 107 signal checks; 48 would have bought (24 separate signals: 12 on QQQ counted once per bot, 7 on SPY, 5 on IWM), all puts after the market turned down; 59 skipped (43 trend filter, 15 chop filter, 1 quote missing or spread too wide). No score fell below 45. Spreads at the signals: median 1.2% of the option price on QQQ, 1.3% on SPY, 2.2% on IWM; worst about 5 to 6%.
- Data note: 12 of 354 one-minute bars on QQQ and 21 on IWM had no range (one print or none on the single exchange the free feed covers). SPY had none. This is the thin-sample limit already listed, seen in practice.
- The day's record reached the Vault at 5:50 PM because of the bug fixed above.
- Watch-only turned off at 6:01 PM after the clean day, as the approved plan says. Paper orders start Tuesday 15 December. The order path (buy, wait for fill, sell, tags) has only run against the pretend broker so far.

## 2026-12-12 (live checks on GitHub, after the code was pushed)

- GitHub linked to Claude by Evan; code pushed to `main` exactly as tested.
- `status` run: self-check passed on GitHub (24 tests); Alpaca paper keys work; equity $194,748.17; no open positions; options level 3; watch-only on; all 21 tower switches on.
- `session` run on a Saturday: read Alpaca's calendar and stopped ("next session Mon Dec 14 09:25, more than 18 hours away").
- `chain-test` run: a job started the next job 8 seconds later (started by github-actions[bot]). This is the piece that replaces GitHub's late timer.
- Switch form: IWM chop_filter turned off, read back as off, turned on again. The job can commit to the repository, which is also how the Vault is saved.
- Still unchecked until the market is open: the price bars, the opening read, the same-day contract lookup, option quotes, and a full day of the chain.

## 2026-12-12

- Plan approved by Evan with the default decisions. Rule file `towers_v1.json` written before any trade; no price data was looked at to choose its numbers.
- End-of-day times moved from the plan's 3:40 PM / 3:50 PM to 3:10 PM / 3:25 PM after reading Alpaca's rules for same-day-expiry options (new orders rejected from 3:15 PM, or 3:30 PM for broad ETFs; expiring positions may be closed from 3:30 PM).
- Engine, switches and workflows written. Self-check: 24 tests on made-up prices with a pretend broker.
- `watch_only` is on. The first live session logs signals and places no orders.
- Not yet run against Alpaca. The first watch-only session is the first real check of the data calls, the contract lookup and the on-time start.
