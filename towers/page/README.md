# Scalp City page tooling

Builds the Scalp City PD page from the towers Vault. Paper record only; nothing is made up.

- `build_data.py <repo> <out/data.json>`: the page's data file, from `towers/vault`, the rule file and the switches file. This is the only step needed for the after-close refresh.
- `build_page.py <design.html> <out/index.html> [data.json]`: turns Evan's Scalp City PD design into the towers page. It replaces the design's FEED block with `feed.js`, adds the Desk panel (`desk.*`) and changes a few labels. With a data file as the third argument the data is placed inside the page (one file, for previews); without it the page loads `data.json` from beside itself.
- `patch_live.py <published index.html> <this folder> <folder with extras.old.js and rooms.old.js> <out/index.html>`: for when the design file cannot be reached. Applies a change in `extras.js`, `rooms.js` and `build_page.redesign` to the page as published, by swapping the old snippet text for the new. Rebuild from the design file afterwards to confirm the two agree.
- `shoot.py`: opens a built page in a headless browser and checks it (page errors, bad text, phone width, replay, the Vault room, History, an office).

The design file itself is Evan's and is not kept in this repository.

What the page shows: three towers (QQQ with its low and moderate bots in One World Trade Center, SPY in the Empire State Building, and QQQ High in the U.S. Bank Tower, which took the Sears Tower's place when IWM stopped trading with towers_v3; `build_page.la_tower` and `SLOTS` in `build_data.py`), the latest recorded day at its end, "Replay day" from the opening bell, each tower's chart with the day level and trade markers, the Vault's day result, History from every recorded day, and the Desk (QQQ risk levels, every bot's record, switches, the day's signals).

Limits: a published page cannot fetch from outside, so it is rebuilt after the close. Switches on the page are display only.
