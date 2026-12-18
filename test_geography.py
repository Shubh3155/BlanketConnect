import unittest
from unittest.mock import patch

from src.geography import POINTS, ROUTES, RoadRouter, km
from src.outlook import EXPOSURE


class Geography(unittest.TestCase):
    def test_coverage_and_units(self):
        self.assertEqual(set(POINTS), set(EXPOSURE))
        self.assertAlmostEqual(km((0, 0), (0, 1)), 111.195, places=2)
        self.assertEqual(len(ROUTES), 72)
        for (a, b), length in ROUTES.items():
            self.assertEqual(length, ROUTES[b, a])
            self.assertTrue(1 < length < 40)

    @patch("src.geography.requests.get")
    def test_public_points_only_and_cache(self, get):
        router = RoadRouter()
        for start in ("Unknown", "Malad"):
            with self.assertRaises(ValueError):
                router.route(start, "Malad")
        get.assert_not_called()
        get.return_value.json.return_value = {"routes": [dict(distance=3200, duration=720,
            geometry={"coordinates": [[72.8, 19.1], [72.9, 19.2]]})]}
        for _ in range(2):
            result = router.route("Goregaon", "Malad")
            self.assertEqual(result["path"][0], [19.1, 72.8])
            self.assertEqual((result["km"], result["minutes"]), (3.2, 12))
        get.assert_called_once()
        with self.assertRaises(ValueError):
            router.route("Powai", "Thane")
