"""Regression checks for the wind-layer drift model.

All tests run offline. The live provider call is the only network code and is
not exercised here; the recorded fixture under ``data/`` stands in for it.
"""
import json
import unittest
from pathlib import Path

import wind

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT.parent / "data" / "wind-forecast-sample.json"


def synthetic(hours, *, level=850, height_m=1500.0, elevation=50.0,
              lat=52.0, lon=13.0):
    """Build a profile whose levels may differ per hour.

    ``hours`` is a list of (from_deg, speed_ms) tuples.
    """
    entries = []
    for index, (from_deg, speed_ms) in enumerate(hours):
        entries.append({
            "time": f"2026-01-01T{index:02d}:00Z", "epoch": 1767225600.0 + index * 3600,
            "levels": {level: {"height_m": height_m, "speed_ms": speed_ms, "from_deg": from_deg}},
        })
    return {"provenance": {"source": "test"}, "latitude": lat, "longitude": lon,
            "elevation": elevation, "levels": [level], "hours": entries}


class VectorTests(unittest.TestCase):
    def test_direction_convention(self):
        # Wind from the east (90 deg) blows toward the west: negative u, no v.
        east = wind.wind_components(90.0, 10.0)
        self.assertAlmostEqual(east[0], -10.0, places=6)
        self.assertAlmostEqual(east[1], 0.0, places=6)
        # Wind from the south (180 deg) blows northward: positive v.
        south = wind.wind_components(180.0, 10.0)
        self.assertAlmostEqual(south[0], 0.0, places=6)
        self.assertAlmostEqual(south[1], 10.0, places=6)
        # Wind from the west (270 deg) blows eastward.
        west = wind.wind_components(270.0, 10.0)
        self.assertAlmostEqual(west[0], 10.0, places=6)
        self.assertAlmostEqual(west[1], 0.0, places=6)

    def test_haversine_known_distance(self):
        # One degree of latitude is about 111.2 km.
        distance = wind.haversine_m((52.0, 13.0), (53.0, 13.0))
        self.assertAlmostEqual(distance, 111195.0, delta=500.0)


class ParseTests(unittest.TestCase):
    def test_recorded_fixture_is_normalised(self):
        raw = json.loads(FIXTURE.read_text())
        profile = wind.parse_forecast(raw, raw["provenance"])
        self.assertEqual(profile["levels"], [1000, 925, 850, 700, 500])
        self.assertEqual(len(profile["hours"]), 6)
        self.assertEqual(profile["provenance"]["model"], "icon_eu")
        # km/h must have become m/s; 31.5 km/h is about 8.75 m/s.
        first = profile["hours"][0]["levels"][850]
        self.assertAlmostEqual(first["speed_ms"], 31.5 / 3.6, places=3)
        self.assertEqual(first["from_deg"], 104.0)
        self.assertGreater(first["height_m"], 1000.0)

    def test_wrong_unit_is_rejected(self):
        raw = {"latitude": 1, "longitude": 1, "hourly_units": {"wind_speed_850hPa": "m/s"},
               "hourly": {"time": [], "wind_speed_850hPa": []}}
        with self.assertRaises(ValueError):
            wind.parse_forecast(raw)

    def test_no_levels_is_rejected(self):
        with self.assertRaises(ValueError):
            wind.parse_forecast({"latitude": 1, "longitude": 1, "hourly": {"time": []}})


class ColumnTests(unittest.TestCase):
    def setUp(self):
        self.hour = {"levels": {1000: {"height_m": 100.0, "speed_ms": 4.0, "from_deg": 270.0},
                                500: {"height_m": 5500.0, "speed_ms": 40.0, "from_deg": 270.0}}}

    def test_interpolates_between_levels(self):
        u, v = wind.wind_at_height(self.hour, 2800.0)
        self.assertAlmostEqual(u, 22.0, delta=0.2)
        self.assertAlmostEqual(v, 0.0, delta=0.2)

    def test_clamps_outside_the_column(self):
        self.assertAlmostEqual(wind.wind_at_height(self.hour, 0.0)[0], 4.0, places=6)
        self.assertAlmostEqual(wind.wind_at_height(self.hour, 9000.0)[0], 40.0, places=6)

    def test_perturbation_scales_and_rotates(self):
        base = wind.wind_at_height(self.hour, 2800.0)
        scaled = wind.wind_at_height(self.hour, 2800.0, speed_scale=1.2)
        self.assertAlmostEqual(scaled[0], base[0] * 1.2, places=4)
        rotated = wind.wind_at_height(self.hour, 2800.0, direction_offset_deg=90.0)
        # A from-direction of 270+90 = 360 (north) blows south.
        self.assertAlmostEqual(rotated[1], -base[0], places=4)


class SimulateTests(unittest.TestCase):
    def test_uniform_wind_moves_the_analytic_distance(self):
        profile = synthetic([(270.0, 10.0)] * 3)
        result = wind.simulate(profile, mode="float", float_level=850, duration_s=3600.0,
                               dt_s=30.0)
        end = result["end"]
        distance = wind.haversine_m((52.0, 13.0), (end["lat"], end["lon"]))
        self.assertAlmostEqual(distance, 36000.0, delta=250.0)
        self.assertLess(end["lat"], 52.0001)  # pure eastward drift
        self.assertGreater(end["lon"], 13.0)

    def test_float_honours_the_level_height(self):
        profile = synthetic([(270.0, 10.0)] * 3, height_m=2500.0)
        result = wind.simulate(profile, mode="float", float_level=850, duration_s=60.0)
        self.assertEqual(result["float_height_m"], 2500.0)
        self.assertEqual(result["end"]["height_m"], 2500.0)

    def test_lift_rises_then_floats(self):
        profile = synthetic([(270.0, 10.0)] * 3, height_m=3000.0, elevation=100.0)
        result = wind.simulate(profile, mode="lift", float_level=850, duration_s=3600.0,
                               rise_m_per_min=300.0)
        heights = [point["height_m"] for point in result["track"]]
        self.assertEqual(heights[0], 100.0)
        self.assertEqual(heights[-1], 3000.0)
        self.assertEqual(heights, sorted(heights))

    def test_missing_level_raises(self):
        profile = synthetic([(270.0, 10.0)] * 2, level=700)
        with self.assertRaises(ValueError):
            wind.simulate(profile, float_level=850)


class PlanTests(unittest.TestCase):
    def setUp(self):
        # Hour 0 blows east, hour 1 blows south. Target is the hour-1 landing.
        self.profile = synthetic([(270.0, 10.0), (0.0, 10.0)])

    def test_best_hour_reaches_the_target(self):
        target_end = wind.simulate(self.profile, start_hour=1, duration_s=3600.0)["end"]
        plan = wind.plan_release(self.profile, (target_end["lat"], target_end["lon"]),
                                 arrival_s=3600.0, wind_error=0.1,
                                 direction_error_deg=10.0)
        best = plan["candidates"][0]
        self.assertEqual(best["start_hour"], 1)
        self.assertLess(best["miss_m"], 1.0)
        self.assertIn("miss_band_m", best)
        self.assertLessEqual(best["miss_band_m"][0], best["miss_band_m"][1])
        self.assertGreater(best["miss_band_m"][1], 0.0)

    def test_candidates_are_sorted(self):
        plan = wind.plan_release(self.profile, (52.5, 13.5), arrival_s=3600.0)
        misses = [candidate["miss_m"] for candidate in plan["candidates"]]
        self.assertEqual(misses, sorted(misses))
        self.assertNotIn("miss_band_m", plan["candidates"][0])

    def test_assumption_is_labelled(self):
        plan = wind.plan_release(self.profile, (52.5, 13.5), wind_error=0.2,
                                 direction_error_deg=15.0)
        self.assertIn("assumed", plan["assumption"])
        self.assertIn("not a calibrated", plan["assumption"])


if __name__ == "__main__":
    unittest.main()
