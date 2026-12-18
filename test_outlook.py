import unittest
from copy import deepcopy
from unittest.mock import patch

from src.outlook import plan, DEMO
from src.weather import Weather


class Outlook(unittest.TestCase):
    def setUp(self):
        self.entries = [dict(kind="donate", area="Dadar", left=12, count=40),
                        dict(kind="request", area="Dadar", left=10, urgency="normal"),
                        dict(kind="request", area="Kurla", left=15, urgency="urgent")]
        self.people = [dict(id="a", area="Dadar", job=None, offline=False),
                       dict(id="b", area="Dadar", job="active", offline=False)]
        self.routes = {("Dadar", "Kurla"): 4}

    def run_plan(self, drop):
        return plan(self.entries, self.people, self.routes, DEMO, drop)

    def test_demand_and_conservation(self):
        before = deepcopy((self.entries, self.people))
        baseline = self.run_plan(0)
        self.assertEqual((baseline["stock"], baseline["confirmed"], baseline["extra"]), (12, 25, 0))
        for drop in range(16):
            result = self.run_plan(drop)
            self.assertGreaterEqual(result["extra"], baseline["extra"])
            self.assertEqual(result["moves"][0]["dropoff"], "Kurla")
            self.assertEqual(result["moves"][0]["count"], 12)
            self.assertEqual(result["unassigned"], sum(z["gap"] for z in result["zones"]))
            self.assertEqual(result["unassigned"] + 12, result["demand"])
            baseline = result
        self.assertEqual(before, (self.entries, self.people))

    def test_no_double_booking_or_phantom_routes(self):
        self.entries[0]["left"] = 200
        self.assertEqual(len(self.run_plan(8)["moves"]), 1)
        self.routes.clear()
        self.assertEqual(self.run_plan(8)["moves"][0]["dropoff"], "Dadar")
        self.people[0]["offline"] = True
        self.assertEqual(self.run_plan(8)["moves"], [])

    def test_bad_inputs(self):
        for drop in [-1, True, 16]:
            with self.assertRaises(ValueError):
                self.run_plan(drop)
        for values in [[], [None]*24, [float("nan")]*24]:
            with self.assertRaises(ValueError):
                plan([], [], {}, values)

    @patch("src.weather.time", return_value=3601)
    @patch("src.weather.requests.get")
    def test_freshness_and_cache(self, get, clock):
        payload = dict(hourly=dict(time=list(range(3600, 25*3600, 3600)), temperature_2m=DEMO),
                       hourly_units={"temperature_2m": "°C"})
        get.return_value.json.return_value = payload
        weather = Weather()
        self.assertEqual(weather.get("forecast")["start"], 3600)
        weather.get("forecast")
        get.assert_called_once()
        clock.return_value = 7300
        with self.assertRaises(ValueError):
            weather.get("forecast")
