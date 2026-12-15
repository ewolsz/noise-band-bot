"""Self-check for the weather fetch. Uses a made-up answer, so it proves the plumbing only."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "towers"))
import weather  # noqa: E402


def answer(n=48):
    t = [f"2026-12-{15 + i // 24:02d}T{i % 24:02d}:00" for i in range(n)]
    return {"hourly": {"time": t, "temperature_2m": [38.4] * n, "is_day": [1 if 8 <= i % 24 < 16 else 0 for i in range(n)],
                       "weather_code": [3] * n, "cloud_cover": [88] * n, "wind_speed_10m": [9.3] * n}}


class WeatherTest(unittest.TestCase):
    def test_parse(self):
        rows = weather.parse(answer())
        self.assertEqual(len(rows), 48)
        self.assertEqual(rows[9], {"t": "2026-12-15T09:00", "temp": 38.4, "day": 1, "code": 3, "cloud": 88, "wind": 9.3})

    def test_gap_hour_is_left_out(self):
        a = answer(); a["hourly"]["weather_code"][5] = None
        self.assertEqual(len(weather.parse(a)), 47)

    def test_bad_answers_are_refused(self):
        for bad in ({}, {"hourly": {}}, {"hourly": {"time": ["x"] * 3}}, answer(10)):
            with self.assertRaises(ValueError):
                weather.parse(bad)
        a = answer(); a["hourly"]["cloud_cover"] = a["hourly"]["cloud_cover"][:-1]
        with self.assertRaises(ValueError):
            weather.parse(a)

    def test_failed_fetch_keeps_the_last_forecast(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "weather.json"
            self.assertEqual(weather.main(out, lambda: answer()), 0)
            first = out.read_text()
            self.assertEqual(len(json.loads(first)["hours"]), 48)
            def down(): raise RuntimeError("weather service not reached")
            self.assertEqual(weather.main(out, down), 0)
            self.assertEqual(out.read_text(), first)

    def test_asks_for_enough_hours_to_cover_a_long_weekend(self):
        self.assertIn("forecast_hours=126", weather.URL)      # Thursday 3:41 PM to Monday 3:41 PM is 96 hours


if __name__ == "__main__":
    unittest.main()
