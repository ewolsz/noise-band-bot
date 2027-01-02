# Scalp City towers

Momentum trading of options on QQQ and SPY, on an Alpaca **paper** account, run from GitHub Actions. Approved by Evan on 12 December 2026. From 29 December 2026 (towers_v3) the contracts expire on the next trading day and are sold the same day; until then they expired the same day. From 4 January 2027 (towers_v4) each bot sells its whole trade at one profit target of its own.

| Tower | Bot | Name on the page | Risk | Max loss per trade | Stop distance (x the average 1-minute range) | Profit target | Book |
|---|---|---|---|---|---|---|---|
| QQQ | QQQ | QQQ Low | Low | 1% | 1.0 | 3% | $10,000 |
| QQQ | QQQ OG | QQQ Mod | Moderate | 2% | 1.5 | 3% | $10,000 |
| QQQ | QQQ Trend | QQQ High | High | 5% | 2.5 | 5% | $10,000 |
| SPY | SPY | SPY | Moderate | 2% | 1.5 | 3% | $10,000 |

IWM had a bot until 28 December 2026 (removed by Evan in towers_v3). IWM's price is still read, only for the score's "other towers agree" points; no IWM order is placed.

## The rule (towers_v4, from 4 January 2027)

The full rule, its settings and its pass mark are in `towers/rules/towers_v4.json`, written on 2 January 2027, before its first trade. It is towers_v3 with one change decided by Evan on 29 December 2026 and nothing else: the small-profit lock is replaced by one profit target per bot (QQQ Low, QQQ Mod and SPY 3%, QQQ High 5%). The stop distances, loss budgets, entries, contract and times are towers_v3's. towers_v3 was towers_v2 with two changes decided by Evan on 28 December 2026: the contract expires on the next trading day instead of today, and there is no IWM bot. towers_v1 (15 to 18 December 2026, 195 paper trades), towers_v2 (21 to 28 December 2026, 473 paper trades) and towers_v3 (29 to 31 December 2026, 212 paper trades) are kept in `towers/rules/` for the record; their trades do not count towards this version's pass mark. An earlier file named towers_v3 (21 December 2026: a loss cap and a 90-second rule) was withdrawn before any trade and wiped on 28 December; nothing of it is in the code. In short:

1. 9:30 to 9:45 New York time: the opening range and the day's level (the volume-weighted average price of those 15 minutes).
2. Direction: above the level buys calls, below buys puts. It is re-read on every 5-minute close.
3. Entry, 9:45 to 10:30: no pullback needed; a 1-minute close beyond the prior bar in the day's direction (logged as `momentum`). After 10:30: a pullback of at least two 1-minute bars, then a 1-minute close back beyond the prior bar; after a winning trade a bot may re-enter without a new pullback. (A wave gate for entries after 10:30 is written and tested but held back; it is not in this version.)
4. A 0 to 100 score sets size and stop distance; below 45 is skipped.
5. Exits: stop, trailing stop, a dollar loss budget for each trade, the bot's profit target (the whole trade is sold the first time the quoted bid is up 3% on the price paid; 5% for QQQ High; no trail and no second step), and never longer than 5 minutes. (Until 31 December 2026 the profit exit was the small-profit lock: sell at +15%; once up 7% or more, sell 2 points below the best gain; once up 5% but never 7%, sell as soon as it drops below 5%.) Each trade's note in the Vault holds its path on the bid against the price paid (best gain, worst dip, gain at 60 and 90 seconds).
6. Each bot stops for the day at a 5% loss. No new entries after 3:10 PM; everything sold by 3:25 PM, so no contract is held overnight.
7. Contract: the strike nearest the price, expiring on the next trading day (the first day after today on which the exchange lists that fund's options). If none is found the tower sits out; it never falls back to a same-day contract.

## Files

| File | What it is |
|---|---|
| `towers/rules/towers_v4.json` | The rule the bot trades, with its settings and pass mark. Changing a setting means a new version file and a new trade count. `towers_v1.json`, `towers_v2.json` and `towers_v3.json` are the earlier versions, kept for the record. |
| `towers/config/toggles.json` | The switches: seven per tower, plus `watch_only` and `all_stop`. |
| `towers/tower_rules.py` | The rule as code (no broker needed). |
| `towers/tower_bot.py` | The engine: Alpaca paper orders, the session loop, the Vault. |
| `towers/set_toggle.py` | Flips one switch. |
| `towers/news.py` | News log from X, once a day after the wrap-up. Shown and logged only; the engine never reads it. Settings in `towers/config/news.json`; saved to `towers/vault/news/` (post IDs, times, accounts, topic flags; never the words of a post). Workflow: `Towers news`. |
| `towers/weather.py` | New York's hourly forecast for the page's sky (Open-Meteo, no key), saved to `towers/vault/weather.json` by the `Towers news` workflow. Shown only. |
| `towers/vault/` | The Vault: `trades.csv` (every closed trade), `signals.csv` (every signal, taken or skipped, with the reason), `days.json` (one record per day), `books.json` (each bot's balance), `feed/` (each day's bars, level and markers for the Scalp City page). |
| `tests/test_towers.py` | Self-check, run before every session. Made-up prices and a pretend broker: it proves the plumbing, not the rule. |
| `.github/workflows/towers-session.yml` | The chain of jobs that waits for, trades and wraps up each session. |
| `.github/workflows/towers-switches.yml` | A form to flip a switch from the GitHub app. |

## Live trade feed

`live_feed.py` posts each buy, each sale and the day's totals to a private Discord channel as they happen. It is on only when the GitHub secret `DISCORD_WEBHOOK_URL` is saved; the link is never written anywhere in this repository. It runs beside the trading on its own thread and cannot change or delay a trade.

## Live relay

`live_relay.py` sends the day so far (bars, closed trades, open trades, each bot's result) to the Scalp City live relay in `relay/` while the bot trades. It is on only when the GitHub secrets `RELAY_URL` and `RELAY_PUSH_TOKEN` are saved. Like the trade feed, it runs on its own thread and cannot change or delay a trade. See `relay/README.md`.

## Switches

Per tower: `auto_trading`, `stop_loss`, `daily_loss_limit`, `trend_filter`, `trailing_stops`, `chop_filter`, `profit_lock`.

Master: `watch_only` (signals are logged, no orders) and `all_stop` (sell everything and end the day).

To flip one: Actions > Towers switches > Run workflow. A running session reads the change within about a minute.

## Starting and stopping

- Start by hand: Actions > Towers session > Run workflow (leave "session" selected).
- It keeps itself going on weekdays. From Friday's close until Sunday afternoon nothing runs; GitHub's timer restarts it.
- Emergency stop: flip `all_stop` on. Flip it off again before the next session.
- Secrets used: `ALPACA_KEY`, `ALPACA_SECRET` (the paper account this repository already uses), `NTFY_TOPIC` (one summary after the close, plus error notes).

## Limits

- The rule has never been backtested. This is a forward paper test, judged at 300 trades per bot; below 100 trades the numbers are mostly noise.
- Paper fills are better than real fills, most of all on same-day options sold within minutes. Every result is also reported with half the quoted spread charged on each side.
- Free Alpaca data: real-time stock bars from one exchange only; option quotes are indicative.
- Open trades are checked about once a second. A fast move can still pass a stop before it is seen. Entries are decided on 1-minute bars.
- Alpaca rejects new same-day-expiry orders from 3:15 PM (3:30 PM for broad ETFs) and may start closing expiring positions at 3:30 PM, which is why the towers finish at 3:25 PM.
- Early-close days are skipped.

Paper only. Not financial advice.
