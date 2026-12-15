#!/usr/bin/env python3
"""Scalp City towers: New York City's hourly weather forecast, for the page's sky.

The published page cannot reach a weather service itself, so this job fetches the
forecast and saves it to the Vault; the page's data file then carries it and the
city shows the forecast for the current hour in New York. Shown only: nothing in
the trading job reads it. No key is needed.

Source: Open-Meteo (open-meteo.com), the same service the page's design names.
It is a forecast made at the time of the fetch, not a live reading.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "vault" / "weather.json"
ET = ZoneInfo("America/New_York")
FIELDS = ["temperature_2m", "is_day", "weather_code", "cloud_cover", "wind_speed_10m"]
URL = ("https://api.open-meteo.com/v1/forecast?latitude=40.7128&longitude=-74.006"
       "&hourly=" + ",".join(FIELDS) +
       "&temperature_unit=fahrenheit&wind_speed_unit=mph&timezone=America%2FNew_York"
       "&past_hours=6&forecast_hours=126")


def parse(j: dict) -> list:
    """Open-Meteo's answer as one row per hour. Raises ValueError if it is not what was asked for."""
    h = j.get("hourly") if isinstance(j, dict) else None
    if not isinstance(h, dict) or not isinstance(h.get("time"), list) or len(h["time"]) < 24:
        raise ValueError("no hourly forecast in the answer")
    n = len(h["time"])
    for f in FIELDS:
        if not isinstance(h.get(f), list) or len(h[f]) != n:
            raise ValueError(f"field missing or wrong length: {f}")
    rows = []
    for i, t in enumerate(h["time"]):
        vals = [h[f][i] for f in FIELDS]
        if not isinstance(t, str) or len(t) != 16 or any(not isinstance(v, (int, float)) or isinstance(v, bool) for v in vals):
            continue                                   # an hour with a gap is left out
        rows.append({"t": t, "temp": round(vals[0], 1), "day": int(vals[1]), "code": int(vals[2]),
                     "cloud": int(round(vals[3])), "wind": round(vals[4], 1)})
    if len(rows) < 24:
        raise ValueError("fewer than 24 usable hours")
    return rows


def fetch(tries: int = 3) -> dict:
    last = None
    for n in range(tries):
        try:
            with urlopen(Request(URL, headers={"User-Agent": "scalp-city-towers/1"}), timeout=30) as r:
                return json.load(r)
        except Exception as e:                         # network trouble: try again, then give up quietly
            last = e
            time.sleep(4 * (n + 1))
    raise RuntimeError(f"weather service not reached: {type(last).__name__}")


def main(out: Path = OUT, get=fetch) -> int:
    try:
        rows = parse(get())
    except Exception as e:
        print(f"Weather not updated: {e}. The last saved forecast is kept.")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "fetched": datetime.now(ET).isoformat(timespec="seconds"),
        "source": "Open-Meteo hourly forecast, New York City",
        "units": {"temp": "F", "wind": "mph", "cloud": "%", "code": "WMO weather code"},
        "hours": rows}, separators=(",", ":")) + "\n")
    print(f"Weather saved: {len(rows)} hours, {rows[0]['t']} to {rows[-1]['t']} New York.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
