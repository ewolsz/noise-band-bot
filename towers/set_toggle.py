#!/usr/bin/env python3
"""Flip one switch in towers/config/toggles.json.

    python3 towers/set_toggle.py QQQ trend_filter off
    python3 towers/set_toggle.py ALL chop_filter on
    python3 towers/set_toggle.py ALL watch_only off     # master switches ignore the tower
    python3 towers/set_toggle.py ALL all_stop on
"""
import json
import sys
from pathlib import Path

FILE = Path(__file__).resolve().parent / "config" / "toggles.json"
TOWER_SWITCHES = ("auto_trading", "stop_loss", "daily_loss_limit", "trend_filter",
                  "trailing_stops", "chop_filter", "profit_lock")
MASTER_SWITCHES = ("watch_only", "all_stop")


def set_toggle(data: dict, tower: str, switch: str, state: str) -> list:
    if state not in ("on", "off"):
        raise SystemExit("state must be on or off")
    value = state == "on"
    if switch in MASTER_SWITCHES:
        data["master"][switch] = value
        return [f"master.{switch} = {state}"]
    if switch not in TOWER_SWITCHES:
        raise SystemExit(f"unknown switch: {switch}")
    towers = list(data["towers"]) if tower == "ALL" else [tower]
    done = []
    for t in towers:
        if t not in data["towers"]:
            raise SystemExit(f"unknown tower: {t}")
        data["towers"][t][switch] = value
        done.append(f"{t}.{switch} = {state}")
    return done


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    d = json.loads(FILE.read_text())
    changed = set_toggle(d, sys.argv[1], sys.argv[2], sys.argv[3])
    FILE.write_text(json.dumps(d, indent=2) + "\n")
    print("\n".join(changed))
