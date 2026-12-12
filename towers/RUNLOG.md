# Towers run log

Fixes and changes that are not rule changes go here, newest first. A change to any setting in the rule file is a new rule version instead.

## 2026-12-12

- Plan approved by Evan with the default decisions. Rule file `towers_v1.json` written before any trade; no price data was looked at to choose its numbers.
- End-of-day times moved from the plan's 3:40 PM / 3:50 PM to 3:10 PM / 3:25 PM after reading Alpaca's rules for same-day-expiry options (new orders rejected from 3:15 PM, or 3:30 PM for broad ETFs; expiring positions may be closed from 3:30 PM).
- Engine, switches and workflows written. Self-check: 24 tests on made-up prices with a pretend broker.
- `watch_only` is on. The first live session logs signals and places no orders.
- Not yet run against Alpaca. The first watch-only session is the first real check of the data calls, the contract lookup and the on-time start.
