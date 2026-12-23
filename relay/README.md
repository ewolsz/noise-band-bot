# Scalp City live relay

A small web server that shows what the towers bot is doing while it trades. Paper trading only.

    towers bot  --every 2 seconds-->  relay  --live-->  the page you open

The bot sends what is new: one-minute bars, each closed trade, the trades open right now and each bot's
result for the day. The relay keeps today's picture in memory and passes each update to anyone watching.
It places no orders, holds no Alpaca keys and never talks to the broker.

## What is here

| File | What it is |
|---|---|
| `server.py` | The relay. Python standard library only. |
| `static/` | The live page: bots today, the three towers, open trades, the day's trades as they close. |
| `requirements.txt` | Empty on purpose; a host that expects the file finds it. |

Tests: `python3 -m unittest discover -s tests -p "test_relay.py"` from the repository's top folder.

## Two secrets

Both are set on the host as environment variables. Neither is written anywhere in this repository, and the
relay never prints them.

| Name | Who uses it | What it does |
|---|---|---|
| `RELAY_PUSH_TOKEN` | The bot | Lets the bot send. Also saved as a GitHub secret of the same name. |
| `VIEW_PASSWORD` | You | The browser asks for it once when you open the page. Any user name works. |

With either one missing the relay takes nothing and shows nothing. Eight wrong passwords from one address
lock that address out for five minutes.

The bot also needs the relay's address, saved as the GitHub secret `RELAY_URL`.

## Addresses

| Address | Who | What |
|---|---|---|
| `/` | You, with the password | The live page |
| `/state` | The page | The whole day so far |
| `/events` | The page | A stream: one message for each update from the bot |
| `/push` | The bot, with the token | Takes an update |
| `/healthz` | The host | Says `ok`; shows nothing |

## What it does not do

- It does not store anything. If it restarts, its answer to the bot's next update says it holds nothing and
  the bot sends the day so far again.
- It does not make the Scalp City PD page in Claude live. That page cannot reach this server.
- Open trades show the last quoted bid the bot read, about once a second while a trade is open. Prices
  between trades are the one-minute bars.
- Results are as filled. The spread charge used for the pass mark is not applied on this page.

## Setting it up on Render (free web service)

1. New > Web Service, and connect the GitHub repository `ewolsz/noise-band-bot`.
2. Branch: `relay`. Root Directory: `relay`.
3. Language: Python 3. Build Command: `pip install -r requirements.txt`. Start Command: `python server.py`.
4. Instance Type: Free.
5. Environment Variables: add `RELAY_PUSH_TOKEN` (use Render's Generate button) and `VIEW_PASSWORD` (a
   password of your own).
6. Health Check Path, under Advanced: `/healthz`.
7. Create the service. When it is live, copy its address (`https://<name>.onrender.com`).
8. In GitHub > Settings > Secrets and variables > Actions, add two repository secrets: `RELAY_URL` (the
   address) and `RELAY_PUSH_TOKEN` (the same value as on Render).

A free service sleeps after 15 minutes with no traffic and can be restarted by Render at any time. During
market hours the bot's updates keep it awake.
