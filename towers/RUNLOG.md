# Towers run log

Fixes and changes that are not rule changes go here, newest first. A change to any setting in the rule file is a new rule version instead.

## 2026-12-14 (first live session, watch-only)

- The chain carried itself overnight (jobs at 6:00 PM, 11:20 PM, 4:41 AM, then 9:25:02 AM New York). GitHub's own timer fired twice all weekend, both too early to count, so the first job was started by hand on Sunday evening.
- Morning job, 9:25 AM to 12:30 PM: no tick errors. Day levels read for QQQ, SPY and IWM at 9:45:11. Same-day contracts found and quotes read for all three. 46 signal checks: 29 would have bought, 15 skipped by the chop filter, 2 by the trend filter. Handover at 12:30:00; the afternoon job started 3 seconds later.
- FIX (bug, not a rule change): after the 3:25 PM wrap-up the job went on to wait for the next session inside the same job, so the day's record was not saved to the Vault until that wait ended, about two and a half hours later. The job now ends right after the wrap-up (and after a handover), which saves the Vault at once; a fresh job does the waiting. A test was added that failed on the old code and passes on the new. Self-check: 25 tests.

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
