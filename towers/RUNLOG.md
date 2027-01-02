# Towers run log

Fixes and changes that are not rule changes go here, newest first. A change to any setting in the rule file is a new rule version instead.

## 2027-01-02 (Sat, about 10:15 AM) — Bot names in the phone note; a fills line in `status`; Evan's pass-mark answer (not rule changes)

Evan, 2 January 2027, after the towers_v4 report. On the pass mark: "let's keep this. It's better to test it with rougher parameters than the market, but I do want a note each day with what it would've been with regular testing and harsh testing." On the names in the 3:25 PM phone note: "change it I guess." On the first-day check: "I want the check to run early in the morning ... If it hasn't been working I'd like to know soon."

- **Names.** `tower_bot.Bot.name` now comes from `live_feed.BOT_NAMES` (QQQ Low, QQQ Mod, QQQ High, SPY), the names the page and Discord already use. The 3:25 PM phone note, the "sell keeps failing" note and the job summaries use them. The rule file's ids (`qqq`, `qqq-og`, `qqq-trend`, `spy`), the order tags and the Vault's columns are unchanged.
- **Status.** `tower_bot.py status` (read-only) also prints the rule file in use and the tower orders Alpaca has filled today, per bot, with the time of the last fill. This is what the early-morning check reads, because a running session's own log cannot be read until the job ends. It lists orders and places none (tested).
- **Pass mark.** Unchanged: the spread-charged measure. `towers_v4.json`'s `pass_mark.also_reported` now records Evan's answer in place of "not answered". No check and no setting changed; towers_v4 had not traded. The daily message (a scheduled task, not this repository) now adds the regular test (bought at the ask, sold at the bid) and the harsh test (spread charged) under the as-filled result.
- **Checked.** Two tests written first and seen to fail, then pass; 132 tests in all. No entry, exit, size or setting is touched.

## 2027-01-02 (Sat morning) — towers_v4 written and switched on for Monday 4 January (Evan)

Evan, 29 December 2026: "I want to do 3% for QQQ low, SPY, and QQQ mod. QQQ High will be moved down to 5%. the only difference between low and mod will be loss limit. Lets put this in effect on Saturday." The same evening he confirmed that QQQ High's 5% is its profit target, and agreed to keep the stop distances as they are (QQQ Low 1.0, QQQ Mod 1.5, QQQ High 2.5 times the average 1-minute range).

- **Rule version.** `towers/rules/towers_v4.json`, written before any trade: towers_v3 with one change and nothing else. Each bot sells its whole trade the first time the quoted bid is up by the bot's own target against the price paid: QQQ (low) 3%, QQQ OG (moderate) 3%, SPY 3%, QQQ Trend (high) 5%. This replaces the small-profit lock (sell at 15%; 2 points below the best once up 7%; below 5% once up 5%). There is no trail and no second step. In the file: a `profit_target` on each bot, and the four lock settings removed; every other setting, the bots' loss budgets and stop distances, the watch list and the pass mark's checks are towers_v3's (compared by machine and in the self-check).
- **towers_v3 ends** on 31 December 2026 with 212 trades over three days (QQQ 63, QQQ OG 65, QQQ Trend 30, SPY 54): 116 winners as filled, -$1,389 as filled, -$4,878.50 with the spread charged. No bot reached 100 trades, so it ends without a verdict. Its file and its code paths are kept and still tested. Only trades from 4 January 2027 count towards towers_v4's pass mark.
- **Code.** `tower_rules.exit_check` sells at `profit_target` when the settings it is given carry one; the towers_v2/v3 lock and the towers_v1 lock are untouched and are reached only by rules that have their settings. `tower_bot.Bot` reads the bot's `profit_target`; `Engine.exit_settings(bot)` hands `exit_check` the rule's settings with that bot's target beside them (the settings as written when the bot has none). The stops, the dollar loss budget and the 5-minute limit are checked before the target, as they were before the lock. The "profit lock" switch turns the target off, as it turned the lock off.
- **Unchanged.** Entries, the score, the contract (next trading day), sizes and caps, stop distances, the trailing stop, the 5% daily loss limit, the 9:45 start, the 3:10 PM last entry and 3:25 PM flat, the bots' names in the files and in the 3:25 PM phone note, and the pass mark (spread charged). Two questions put to Evan on 30 and 31 December were not answered before this was written and are left as they were: whether the pass mark should use the ask-and-bid measure, and whether the phone note should use the names QQQ Low, Mod and High.
- **Checked.** Tests written first and seen to fail (6 failures and 1 error of 73), then pass: 73 in the self-check, 130 in all. A 3% bot holds at +2.5% and sells everything at +3%; the 5% bot holds at +3% and +4.5% and sells at +5%; a gain that comes and goes below the target is not trailed; the stop, the trailing stop, the dollar loss budget and the 5-minute limit act as in towers_v3; the switch turns the target off. On a pretend day towers_v4 buys its first QQQ and SPY trades exactly as towers_v3 does (same time, bot, contract, size, price, score, stop), every "profit target" sale was decided with the bid up by at least that bot's target (lowest seen: 3.0% to 3.1% for the 3% bots, 5.2% for QQQ Trend), no sale is a "profit lock", and nothing is left open. towers_v1, v2 and v3 days still run as before.
- **Page data.** `towers/page/build_data.py` reads `towers_v4.json`. The data builds in the same four-tower shape; each bot's count towards the pass mark starts again at 0; nothing else in the build differs from the 31 December build. The page file was not changed; loaded with the new data in a headless browser on desktop and phone with no page error, no bad text and all four offices opening. The page's own data is replaced by the after-close refresh on 4 January.
- **Not checked, because it needs an open market:** how often the quoted bid reaches 3% and 5% inside five minutes on real quotes, and what the sales fill at. On towers_v3 a sale filled a median 5.5 cents away from the bid it was decided on, and a 3% target on a $3.22 option is about 10 cents, so sales at the target can fill below it. First real check: Monday 4 January, after the 12:30 PM handover.

## 2026-12-28 (Mon, about 10:45 PM) — Page: four towers, one for each bot (Evan)

Evan, 28 December: "I still want the sears tower there. I want four towers, one for each strategy (SPY, QQQ low, QQQ med, QQQ high)", the new one being "that tall building in LA" (U.S. Bank Tower). He saw the preview pictures and said yes. Page design only; the bot's code, rule and switches are untouched.

- `towers/page/build_page.py`, `la_tower`: a U.S. Bank Tower model (two new kit parts, a round windowed drum and a round lit ring), its outline for the rug, the greenhouse room the design already had as its office, and a `spot` for each tower so the lists run Low, Mod, High, SPY while each building stays on its side of the Vault.
- `towers/page/build_data.py`, `SLOTS`: QQQ Low in One World Trade Center, QQQ Mod in the Sears Tower, QQQ High in the U.S. Bank Tower, SPY in the Empire State Building. The three QQQ towers each show QQQ's price. The bots are named QQQ Low, QQQ Mod and QQQ High on the page; the rule file's ids are unchanged. IWM's 88 earlier trades are not drawn (summed under `retired`); each day's recorded total in History still includes them. The IWM switch column is left off the Desk.
- Built from the page as published (the Mac was off), as on 21 December: the page file changed only by `la_tower` and by the data placed inside it. Checked in a headless browser on desktop and phone: no page errors, all four offices open.
- The page file and its data file were replaced together (version 1798516030-d91c); the notes file was kept. When the Mac is on, rebuild from `design.html` to confirm the two agree.

## 2026-12-28 (Mon evening) — towers_v3 written and switched on for Tuesday 29 December (Evan)

Evan, 28 December: "I want v2 overwritten. The next one will be v3, not v4. I understand a v3 has already been created but v3 as it is should be wiped. I want to refine the v3 model to keep the 9:45 time, remove IWM so we can switch to four towers (3 QQQ and 1 SPY)." Then: "V3 should start tomorrow. Option A should be the choice and we will adjust as is." (Option A: contracts that expire the next trading day, entries until 3:10 PM, no 1:30 PM stop.)

- **Rule version.** `towers/rules/towers_v3.json` rewritten before any trade: towers_v2 with two changes and nothing else. (1) `"expiry": "next_trading_day"`: the contract is the nearest strike expiring on the first day after today on which the exchange lists that fund's options; (2) no IWM bot. Pass mark unchanged (100 trades per bot before any reading, 300 for a verdict; average result per trade after the spread above zero with the low end of its 95% range above zero; worst drop no worse than 20%). Only trades from 29 December count towards it. towers_v2 stopped after 28 December with 473 trades; `towers_v2.json` and its trades stay on record.
- **The earlier towers_v3 is wiped.** The file of 21 December (a loss cap per bot and a 90-second rule; held, then withdrawn on 22 December before any trade) is replaced by the file above. Its code is removed: the loss cap and the 90-second rule in `tower_rules.py`, and the follow beside each trade in `tower_bot.py`. Each trade's path note (best, worst, at 60 and 90 seconds) stays; the `towers_v3: ...` part of the note is gone from 29 December.
- **How the expiry is found.** `Engine.expiry_for` asks Alpaca's contract list for tomorrow, then the next weekday, and so on (up to a week), using the same call the bot has used since 15 December, and takes the first date that has contracts. Looked up once a day per tower. If none is found the tower sits out and logs it; it never falls back to a same-day contract, and a contract that expires today is refused on this rule.
- **IWM.** Not traded. `"watch_towers": ["IWM"]` keeps its price in the read so the score's "other towers agree" points are worked out exactly as in towers_v2 (tested: the first QQQ trade of a pretend day has the same time, bot, score and score parts on v2 and v3). The IWM switches in `toggles.json` are untouched and now do nothing.
- **Unchanged.** The 9:45 start, the entries, the score, the stops, the dollar loss budget, the daily loss limit, the caps (20 contracts, premium at most 25% of the book), the profit steps, the 5-minute limit, 3:10 PM last entry and 3:25 PM flat, the early-close sit-out, the switches, the workflows, the live feed and the live relay.
- **Page data.** `towers/page/build_data.py` reads `towers_v3.json`. IWM's bot keeps its place and its record on the page (marked `retired`) until the page is redesigned, so the page file has the same shape as before.
- **Checked.** Self-check on made-up prices with a pretend broker; a pretend day on towers_v3 trades only QQQ and SPY contracts that expire the next trading day, leaves nothing open, and skips a holiday and a weekend when finding the expiry.
- **Not checked, because it needs Alpaca and an open market:** that Alpaca's list returns next-day contracts for QQQ and SPY the way it returns same-day ones, and their quotes and fills. First real check: the open on Tuesday 29 December. If the lookup fails the bots sit out; they do not trade something else.

## 2026-12-22 (Tue, about midnight) — live feed and live relay switched on for Wednesday 23 December (Evan)

Evan: "ok secrets are in there. if its all set up, lets do it for tomorrow."

- `live-feed` merged into `main`. The rule traded is unchanged (`towers_v2`); no rule, switch or setting file is in the merge.
- Checked before the merge, from GitHub, with no orders: the Discord test post was taken by Discord, and the relay took a test update sent with the saved `RELAY_URL` and `RELAY_PUSH_TOKEN` (new command `relay-test`, which also says what is wrong if an update is not taken).
- All 117 tests pass on `main` (bot self-check 60 of 60).
- The session job that was waiting on the old code was cancelled and a fresh one started; its self-check is recorded below this entry's commit in the Actions log.
- First real session with both on: Wednesday 23 December. Thursday is an early close (the towers sit out) and Friday a holiday.
- If either one misbehaves: delete the GitHub secret (`DISCORD_WEBHOOK_URL`, or `RELAY_URL`) and it is off from the next job; trading is not affected either way.

## 2026-12-22 (Tue, late evening) — live relay built on the branch `live-feed`; not yet on `main` (Evan)

Evan, on what he wants from the live view: "I really want to make the Scalp city page able to do the live trading", and then "You can do it now".

- **What was found first.** A page inside Claude cannot fetch from another site, and its only way to read a server is through a connector, which refreshes no faster than about every 30 seconds. So a second-by-second view cannot live inside the Scalp City PD page. It needs a page served by a small server of its own, fed by the bot.
- **The relay** (`relay/server.py`, standard library only): takes updates from the bot (`/push`, with a token), keeps today's picture in memory, and gives it to a watcher (`/state`, and `/events` as a live stream) behind a viewing password. It never talks to Alpaca and stores nothing. If it restarts, the bot sends the day again.
- **The live page** (`relay/static/`): each bot's day so far, the three towers with the day level and a dot at each buy, the trades open right now, and each closed trade as it closes. It is a plain tape, not yet the 3D city.
- **The bot's side** (`towers/live_relay.py`, `Engine.live_tick`): once a second the bot hands over a picture of the day; a background thread sends what the relay lacks, at most every 2 seconds, or within about half a second of a buy or a sale. It cannot change or delay a trade: the same pretend day is run with it, without it, and with a sender that fails on every call, and the trades must be identical.
- **Secrets:** `RELAY_URL` and `RELAY_PUSH_TOKEN` (GitHub secrets, passed to the session step) and `VIEW_PASSWORD` (on the host). None is printed, logged or written to a file. With the GitHub secrets missing the sender is off.
- **Not a rule change.** No entry, exit, size or setting is touched.
- Bot self-check 60 of 60. Relay tests 23 of 23, including a whole pretend day sent through a real local relay and compared with the bot's own record (every trade, every bar). The page was opened in a headless browser at desktop and phone width, light and dark, with Tuesday's record replayed into it: no page errors, no sideways scroll, updates arrived over the live stream. It has not run on a real host or in a real session yet.
- **To switch on:** Evan creates the free web service from the branch `relay` and saves the two GitHub secrets; `live-feed` is merged into `main`; the waiting session job is cancelled and a fresh one started.

## 2026-12-22 (Tue evening) — live trade feed built on the branch `live-feed`; not yet on `main` (Evan)

Evan: "make it a live bot where I can see the exact trades the bot makes in real time" and, of the two routes put to him, "Lets do 1 first" (a feed of every buy and sell to a private Discord channel of his own).

- **What it does** (`towers/live_feed.py`): the bot posts one line for each buy, each sale and the end-of-day totals. A line is put in a queue and the bot moves on at once; a background thread sends what is waiting to the channel's webhook. Lines waiting at the same moment go out as one post, and posts are at least 2.2 seconds apart (Discord allows a webhook about 30 posts a minute).
- **It cannot change or delay a trade.** A test runs the same pretend day with and without the feed, and with a feed that fails on every call, and requires identical trades and the same number of orders each time. A post that cannot be delivered is dropped and counted.
- **The link is a secret.** It is read from the environment (`DISCORD_WEBHOOK_URL`, a GitHub secret Evan creates) and passed to the session step in `towers-session.yml`. It is never printed, logged or written to a file; errors print only their type. With no secret saved the feed is off and the bot runs exactly as before.
- **Not a rule change:** no entry, exit, size or setting is touched.
- Self-check 50 of 50 (11 new tests); all 83 tests in the repository pass. The sender was also run against a local stand-in for Discord: a post left the bot's call in under a millisecond, a "wait" answer was obeyed, and 40 lines in 2 seconds arrived as 2 posts with none dropped. It has not posted to Discord itself yet.
- **To switch on:** Evan saves the secret; the branch is merged into `main`; the waiting session job is cancelled and a fresh one started so it runs the new code.

## 2026-12-21 (Mon, about 6:00 PM) — towers_v3 held before any trade; towers_v2 keeps trading (Evan)

Evan, the same evening: "Lets hold towers v3 and refine it throughout the week, test it compared to v2's results but let v2 do the actual run ... i want v2 running for the rest of the week, and as we refine v3 and get ready to implement it next week."

- **The bot trades towers_v2 again** (`RULE_FILE`), and the page's data build reads `towers_v2.json`. towers_v3 never placed a trade. The entry below describes it as in place for Tuesday; this entry replaces that.
- **towers_v3 is followed beside each trade, on paper only** (`SHADOW_FILE`, `Engine.shadow_look`). While towers_v2 holds a trade, the towers_v3 exits are checked on the same prices; the first moment towers_v3 would have sold is written in the trade's note (`towers_v3: loss cap at 23s -5.4%`), or `towers_v3: same` when it would have ended as towers_v2 did. It places no order and cannot change a towers_v2 trade: a test runs the same pretend day with and without it and requires identical trades and the same number of orders; an error while following is caught and noted.
- **The path note stays** (best gain, worst dip, gain at 60 and 90 seconds). Not a rule change.
- **What the comparison does not show:** the gain is at the quoted bid, not a fill (sales into a falling price filled a median 2.6% lower on 21 December); and after an earlier exit towers_v3 could have re-entered sooner, which is not followed.
- Self-check 39 of 39 (two new tests failed on the old code). The job waiting on towers_v3 was cancelled and a fresh one started.

## 2026-12-21 (Mon evening) — towers_v3 in place for Tuesday 22 December (a rule change, at Evan's instruction)

Recorded here because it changes which rule file the bot reads; the rule itself, its pass mark and its limits are in `towers/rules/towers_v3.json`.

- **What changed (Evan, 21 December, after the first towers_v2 day):** a loss cap on each trade as a percent of the option's price (QQQ 3%, QQQ OG 5%, QQQ Trend 7%, SPY 5%, IWM 5%; exit reason `loss cap`; follows the Stop loss switch), and a 90-second rule (a trade still open after 90 seconds that has never been up 5% is sold; exit reason `90-second rule`). Nothing else in the rule changed: entries, sizing, the stops on the underlying, the profit lock, the 5-minute limit and the switches are as in towers_v2.
- **Not a rule change, added with it:** each trade's `note` in `trades.csv` now starts with its path on the bid against the price paid, for example `best +3.0% worst -1.0% at60 +1.0% at90 +2.0%`.
- **towers_v2 ended after one day:** 106 trades, 50 winners, -$967 as filled, -$1,863 with the spread charged; no bot near 100 trades. Its morning-entry change was not judged alone.
- **Code:** `tower_rules.exit_check` (cap, 90-second rule, path), `tower_rules.path_note`, `tower_bot.py` (rule file, each bot's cap, the note), `page/build_data.py` (reads towers_v3.json). Five new tests failed on the old code and pass on the new; the self-check is 37 of 37, on made-up prices with a pretend broker (plumbing only, not evidence about the rule).
- **Expected, stated before the first trade:** the caps sit close to the spread and to one-cent ticks, so more trades will be sold at the cap and the share of trades won is expected to fall; the figures are in the rule file's known limits.

## 2026-12-21 (Mon, about 12:30 PM) — page: pool table to the back, tommy gun on the wall (no effect on trading)

Evan's next request on the Sears Tower office. Page tooling only.

- **Pool table** moved to the back of the room, square to the window, in the clear space between the desk and the server racks on the right (group at x 5.7, z -5.7, no turn; it was at x -2.6, z 0.7). Everything on and round it moves with it. A first try in the back-right corner overlapped the racks (x 7.7 to 8.9, z -5.5 to 0.5) and was corrected before publishing.
- **Tommy gun** on a wooden board on the left wall over the piano, between the city flag and the Sears Tower poster (x -8.86, y 3.75, z 3.65), with a picture light, a small warm light and a brass plate reading "Chicago typewriter". Two earlier spots on the right wall were rejected: from the camera's orbit the gun sat behind the scale model, then behind the server racks.
- **Checked** in a headless browser, from the camera's real orbit (it turns round a point in the front half of the room, at most 4.6 away): the table shows in the opening view, the gun shows when turning left. No page errors at desktop width (each office entered) or at phone width in light and dark. Not checked in Evan's own browser.
- Built from the published page with `patch_live.py` (the Mac was off), as in the entry below.

## 2026-12-21 (Mon, during the session) — page: roofs, door, pool table, tower lights (no effect on trading)

Evan's fifth round on the page, from screenshots he sent. Page tooling only; no bot code, rule, switch or workflow was touched.

- **Seton Hall roof (crooked).** Cause: the roof was a four-sided cone turned 45 degrees and then stretched, which sheared it into a diamond that sat askew on the hall. It is now a roof with a ridge built to the hall's own width and depth (`hipRoof` in `extras.js`). The house in the New Jersey yard had the same fault and has the same fix.
- **One World Trade Center office.** The two cube chairs and glass table added on 21 December stood in front of the door (door: x 4.1 to 6.9 on the front wall). They moved along the wall to x -0.7 and 2.0, and the floor lamp moved into the corner (x 8.45).
- **Sears Tower office.** The pool table sits 0.5 further back (z 1.2 to 0.7). It cannot go further: the bed's foot, the bedside spot and the floor cushion are behind it. Added round it, for a more lived-in room: a warm light over the felt, a second cue against the rail, chalk, two glasses, a stool with a jacket, and "House rules" chalked on the left wall.
- **Tower lights.** Every tower's windows are lit. Before, the window light fell to 0.25 for a tower behind on the day and a losing run cut it by up to 65%, so on the 18 December record the windows read 0.70 (QQQ), 0.47 (SPY) and 0.09 (IWM). Now the floor is 0.85, a winning day is still brighter (up to 2.1), and a losing run dims by 15%: 1.67, 1.18 and 0.68 on the same record. (`redesign` in `build_page.py`.)
- **Asked for and not done:** a Death Star in the sky (a film studio's design is not drawn).
- **How it was built.** Evan's design file is on his Mac, which was off, so the page was made from the published page with `patch_live.py`: the published page holds `extras.js` and the `rooms.js` snippets word for word, so the old text was swapped for the new and `redesign` applied. A diff of the result against the published page shows only these changes. To confirm when the Mac is on: rebuild with `build_page.py` from `design.html` and compare with the published `index.html`.
- **Checked** in a headless browser: no page errors at desktop width (each of the three offices entered and left, Desk opened) or at phone width in light and dark, no sideways scroll, no bad text; pictures taken of the hall from three sides, the yard, the door from two angles, and the Sears Tower room from four. Not checked in Evan's own browser.

## 2026-12-21 (Mon, before the open) — offices turn a full circle (no effect on trading)

Evan's fourth round on the page:

- The office view now turns all the way round (it was limited to a half circle). The camera orbits a point in the front half of the room on a circle that stays inside the walls and in front of the desk; the opening view is unchanged. The Vault room keeps its own half circle.
- The half of each office that was never seen is furnished. One World Trade Center (QQQ): a stone console, a skyline of steel bars, three clocks (New York, London, Tokyo), two chairs, a floor lamp. Empire State (SPY): a sideboard with a radio and decanter, three framed drawings of the steel frame, a chess table with two chairs, a coat stand with a flat cap and a lunch pail. Sears Tower (IWM): a jukebox, a dartboard, a neon sign, an upright piano, a high table, kegs. Every office: a frame, handle and light for the door.
- Removed at Evan's request: the plate under the ironworkers' beam, and the "Bear down" banner (pennants and football stay). The beam moved back to the window side so the camera never passes through it.
- Asked for and not done: a character of a named football coach in place of the banner.
- Checked in a headless browser at desktop width: no page errors; a mouse drag turns the view through a full circle and zooming out stays inside the walls. The two unused rooms (Chrysler, Transamerica) were not furnished.

## 2026-12-21 (Mon, before the open) — Sears Tower and two room tributes (no effect on trading)

Evan's third round on the page:

- The IWM tower is now the Sears Tower in place of the Transamerica Pyramid (`towers/page/build_data.py`, landmark `willis`; the design already had the building and a Chicago loft room for it, and the page now names it Sears Tower).
- Empire State room (SPY): a hung steel beam with a riveting gang, a hot rivet tossed from heater to catcher, and a plate "For the ironworkers who raised it, 1930–31".
- Sears Tower room (IWM): a "Bear down, Chicago" banner with navy and orange pennants and a football; over the pool table a billiard lamp with a sign reserving it for A. Capone, his hat, a lit cigar and a violin case. No team logo and no likeness of a person is drawn.
- Added through `towers/page/rooms.js` and `build_page.py`; the design file is unchanged. Checked in a headless browser: no page errors, both rooms open, city finds still answer taps (`roomtest.py`, `extratest.py`). Rooms were checked at desktop width only.

## 2026-12-21 (Mon, before the open) — more city additions on the page (no effect on trading)

Evan's second round on the city, through `towers/page/extras.js` as before:

- The rooftop duel, the New Jersey yard and the Seton Hall building are larger (2.4, 1.5 and 1.6 times) and moved in to about 210 from the centre, where the blocks are low. The stadium is unchanged.
- The shop in the yard now carries the name Evan sent, in the city's own lettering.
- New: two beams of light across the river for September 11, rising from two square footprints. It does nothing when tapped.
- New: a Second World War memorial where the park was: oval pool with fountains, an arch at each end, 56 pillars with wreaths, a wall of gold stars, two flags. Tap: the fountains rise.
- Asked for and not done: the two film characters for the duel (as toy figures this time). The bull and the bear stay unless Evan wants the duel removed.
- Checked in a headless browser at desktop and phone width: no page errors; each find answers a tap.

## 2026-12-20 (Sun, late) — city additions on the page (no effect on trading)

Evan asked for four personal touches in the city. Added through `towers/page/build_page.py` and the new `towers/page/extras.js`; his design file is unchanged.

- The stadium is now a football ground in Buffalo's colours: gridiron, goalposts, canopy, outer wall, "BUFFALO" in the end zones and on the wall. Tap: the big screen cheers for five seconds. No team name or logo is used.
- A rooftop duel: the bull and the bear, a green candlestick against a red one. Tap: they speed up. (Asked for as two film characters; those were not drawn.)
- A New Jersey back yard: a pool with ducks, and a pork store next door. Tap: the ducks fly off and come back.
- A Seton Hall building with the motto. Tap: the bell rings and the windows turn blue. No university logo or mascot is used.
- Checked in a headless browser at desktop and phone width: no page errors, each find answers a tap, the Desk and the main view unchanged (`towers/page/extratest.py`).

## 2026-12-20 (Sun) — towers_v2 written; starts Monday 21 December

Evan's decisions after the first paper week (towers_v1: 195 trades, +$1,780 as filled, -$129 with the spread charged; review in the Trading project doc towers-week-1-review):

- **Morning window, 9:45 to 10:30:** no pullback needed. Enter on a 1-minute close beyond the prior bar in the day's direction. Logged as `momentum`. After 10:30 the two-bar pullback rule applies as before.
- **Small-profit lock (as Evan re-stated it the same evening):** sell at +15%. Once a trade has been up 7% or more, sell when it is 2 points below its best gain. Once it has been up 5% but never 7%, sell as soon as it drops below 5%. Replaces the 20% and 40% locks. The 5-minute limit stays.
- **Wave gate: held back by Evan.** Written and tested (no entry after 10:30 unless the fund has moved 0.35% the trade's way in 30 minutes), but not part of towers_v2, so the morning change can be judged first. On last week's prices it would have blocked 136 of the 173 trades made after 10:30.
- **Page counts:** the page shows every trade since 15 December across versions, so the bots' progression is visible (Evan). Only towers_v2 trades count towards its pass mark; the page data carries that count as `on_rule`.
- New rule file `towers/rules/towers_v2.json`; the bot and the page now read it. v1 trades do not count towards v2's pass mark. Books carry over. Switches unchanged (chop filter off except QQQ Trend).
- Tests: 5 new (fail on the old code, pass on the new), 50 in all pass. A rounding edge in the lock (2.10 / 2.00 reads as just over 5%) was caught by the test and fixed.
- The waiting job was replaced with a fresh one (twice: once per revision) so Monday trades the new code. No trade was made on towers_v2 before these revisions.

## 2026-12-17 (Thu) — page did not update by itself

- Cloud tasks now run on Opus 5.5 (Evan's word). Start check, page refresh, daily update and market notes all report "succeeded".
- But the page refresh and market notes tasks cannot upload a file to the Scalp City PD page from the cloud. The refresh ended without changing data.json; market notes saved its doc (claude/market-notes.md) but not notes.json.
- Fixed by hand from the chat session: data.json rebuilt (latest 2026-12-17, 75 trades, 354 bars per tower, all checks passed) and notes.json built from the market-notes doc. A follow-up does the same after Friday's close.
- For the refinement session: the page refresh needs a path that works from the cloud (or the live page), and the task should say "not refreshed" instead of ending quietly.

## 2026-12-16

- SWITCH CHANGE (Evan's instruction, 16 December evening, by message: "Turn off chop filter for all except the QQQ High risk bot. That should stay on to minimize overall loss but still make trades"). Chop filter OFF for the QQQ, SPY and IWM towers; QQQ Trend (high risk) keeps it ON through a new per-bot setting in `toggles.json` (`"bots": {"qqq-trend": {"chop_filter": true}}`). Takes effect from Thursday 17 December's open. Under the method rules this splits the week: trades from 17 December are logged with their own switch state (the `toggles` column now records each bot's effective switches), so the review can compare before and after. Not a rule-file change; `towers_v1` settings are unchanged.
- CODE (needed for the above): switches can now be set for one bot on top of its tower (`Engine.tg(symbol, bot)`); the chop and trend filters are checked per bot; exits and the trade log use the bot's own switches; `status` lists any bot's own settings. New test `test_one_bot_keeps_its_own_chop_filter` fails without the change and passes with it; all 28 towers tests and the news and weather tests pass. The switch form keeps the per-bot setting when a tower switch is flipped. The page's Desk notes "QQQ Trend keeps its own chop filter ON".
- The job already waiting for Thursday was started at 3:25 PM with the old code, which ignores per-bot settings, so it was cancelled and a fresh job started on the new code (no positions open; market closed).

- RAN CLEAN, NO TRADES. Started 9:25:17, levels read 9:45:08, handover 12:30:00, wrap-up 3:25, Vault saved 3:25:01, next job waiting. No errors in either log; account flat ($193,179.24, no positions). 95 signals, all skipped by the chop filter, because each fund's 9:30 to 9:45 range was under half its 20-day average (QQQ 2.69 against about 6.1, SPY 1.39 against about 4.3, IWM 0.85 against about 1.7). That is the rule as written, not a bug.
- CHECKED A SUSPECTED BUG, NOT A BUG: today's range comes from the one-exchange (IEX) feed and the 20-day average from full-market (SIP) data. New read-only command `ranges` compared the two over 20 sessions: IEX reads 96 to 97 percent of SIP (median QQQ 0.96, SPY 0.97, IWM 0.97; lowest 0.85). Too small to change today's outcome for QQQ or SPY; IWM (0.49 of average) sat at the 0.50 line and could fall either side. Noted for the refinement session.
- NEWS: the session's own request started the news job at 3:25:06 (the 15 December fix works). 203 posts, complete; counted cost $1.015.
- CLOUD TASKS FAILING: every cloud scheduled task set to the Fable model has failed with "usage limit reached" since Tuesday afternoon: daily update (Tue and Wed 3:46 PM), market notes (Tue and Wed), start check (Tue and Wed 9:33 AM), page refresh (Wed 3:41 PM). Claude's checks in the main chat (Opus model) run. The page's data file was rebuilt and updated by hand from the Wednesday check. Changing the tasks' model needs Evan's word.

## 2026-12-15 (first paper-order day)

- RAN CLEAN. Morning job started 9:25:16, levels read at 9:45:08, handover 12:34:13 (waited for an open QQQ Trend trade to close), afternoon job started 12:34:31, wrap-up 3:25, Vault saved 3:25:01 (confirms the 14 December fix), next job waiting at 3:25:05. No tick errors, failed orders, unfilled orders or crashes in either log. Account flat after the close: equity $193,186.38, no positions.
- FIRST LIVE ORDER PATH: 31 paper trades bought, filled and sold against Alpaca with no failure. Holds: median 208 s, maximum 301 s. No loss past its max_loss. Exits: 11 five-minute limit, 6 max loss, 5 trailing stop, 5 stop, 4 break-even. Entries: 25 pullback, 6 continuation. All puts (all three funds below their day level from about 9:45).
- RESULT (paper, one day, far too small to judge): -$1,552 as filled, -$1,794.05 with half the spread charged each side. QQQ 8 trades -$493; QQQ OG 7, -$470; QQQ Trend 8, -$473; IWM 8, -$116; SPY 0. Signals: 105 checks, 31 bought, 74 skipped (QQQ trend filter 39, SPY chop filter 16, IWM trend filter 13, QQQ "one contract is over the loss budget" 6 as the QQQ bot neared its daily limit).
- Account vs the bot's own log: equity fell $1,561.79 from $194,748.17; the bot's log says -$1,552.00. The $9.79 gap is not explained by the log (likely Alpaca's regulatory fees on option sales; not checked).
- NEWS: first full day logged, 198 posts 9:00 to 3:25, complete, not capped; counted cost today $1.17 (208 posts and 13 account lookups, including the overnight key test).
- FIX (plumbing, not the rule): the news job only ran today because a status run started by Claude ended at 3:36. GitHub does not start a `workflow_run` job when a run that the chain started with its own token ends, so a chain session ending never triggered `Towers news`. The session workflow now asks for the news job directly at the end of every session job (allowed with the workflow token, as the chain itself does). The news job still does nothing until the day is over and recorded. Checked: the workflow file parses and lists the new step; the behaviour on GitHub is first seen at Wednesday's 12:30 handover.
- CLOUD TASK: "Towers start check" did not run at 9:33: the run failed with the reason "usage limit reached" (an account usage limit, not GitHub access). The towers were already running, started by the chain at 9:25. If the chain breaks on a day the limit is hit, nothing restarts it.

## 2026-12-15 (before the first paper trade)

- SWITCH RULES (Evan, 15 December): only Evan changes switches; Claude never turns a switch on or off, including all_stop and watch_only (the midday check's instruction to use all_stop was removed; it now reports to Evan instead). Switch changes need no approval and send no message. The page now starts a new silent task, "Towers switch (silent)", which runs the switch form, rebuilds and publishes the page's data.json, and messages no one; the page shows SENT, re-reads data.json every 25 seconds, and shows the real state once it arrives (or "not confirmed" after 6 minutes). The first, message-sending "Towers switch" task is turned off. data.json now carries `built_at`. Checked in a headless browser with a stand-in connector and a simulated rebuilt file: off confirmed, back on confirmed, a change that never lands reported after 6 minutes. The silent task's publish step has not run for real yet; Evan's next tap is its first run.
- FIX (page, not the bot): after Evan turned IWM chop_filter OFF from the page at 1:45 AM, the chip kept offering OFF, so he could not turn it back on; a second tap sent another OFF request (no effect: the value was already off). Claude ran the switch form at 1:45:45 AM to turn it back ON (Evan's wish); a stray OFF from his earlier tap ran at 1:45:50 on the pre-change copy and committed nothing; final state ON, confirmed in `toggles.json`. All of this was before the market opened, so no trade ran with the filter off. The chip now offers the opposite of what it shows (the sent value when one is pending), clears the sent mark when a switch is changed back, and waits 4 minutes before sending another request for the same switch. Checked in a headless browser with a stand-in connector (off, tap again within 4 minutes, back on). Page data rebuilt at 1:47 AM so the shown states match GitHub.
- SWITCHES FROM THE PAGE (Evan, 15 December): the switch chips on the Desk can be tapped. A tap asks to confirm, then the page starts Evan's scheduled task "Towers switch" through his Claude Code Remote connector (the page declares only that connector's `fire_trigger` tool; the first tap asks Evan's consent). The task accepts only `SWITCH <tower> <switch> <on|off>`, runs the `Towers switches` workflow, confirms the value in `toggles.json`, and messages Evan. The page shows a sent change as SENT until the next build. Tested at 1:37 AM with a no-op request (ALL auto_trading on): a fresh cloud session got GitHub access, the workflow ran and succeeded 5 seconds after the task started, and no switch changed. This also shows the route the 9:33 AM start check uses works. The page's tap flow was checked in a headless browser with a stand-in for the connector (success, approval needed, unclear answer, no connector, phone width); the real connector call from the page has not been seen yet. Fallback link on the page: the GitHub form.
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
