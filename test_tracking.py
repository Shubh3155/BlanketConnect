from unittest.mock import patch

import test_store
from src.store import Store
from src.matching import reserve
from src.delivery import delivery
from src.tracking import Tracking
from threading import RLock


class TrackingTests(test_store.TableFixture):
    def setUp(self):
        super().setUp()
        self.lock = RLock()
        self.store = Store(self.db, "relief")
        self.send("d", "donate", "d", quantity=5, area="Powai")
        self.send("s", "request", "s", quantity=5, area="Dadar")
        reserve(self.store, "trip", {("Powai", "Dadar"): 10})
        self.gps = Tracking(self)
        delivery(self.store, "trip", candidates=["v", "other"])
        with self.assertRaises(ValueError):
            self.gps.invite("browser", "trip")
        delivery(self.store, "trip", "accept", "v")
        self.token = self.gps.invite("browser", "trip")["token"]
        self.data = dict(token=self.token, action="position", seq=1, consent=True,
                         lat=19.12242, lon=72.86571, accuracy=10)

    def test_opt_in_visibility_and_stop(self):
        self.assertEqual(self.gps.visible("browser"), [])
        for change in (dict(consent=False), dict(lat=91), dict(lon=float("nan")), dict(token="wrong")):
            with self.assertRaises(ValueError):
                self.gps.receive(dict(self.data, **change))
        self.gps.receive(self.data)
        self.assertEqual(self.gps.visible("browser")[0]["lat"], 19.122)
        self.assertEqual(self.gps.visible("another"), [])
        with self.assertRaises(ValueError):
            self.gps.receive(self.data)
        self.gps.receive(dict(token=self.token, action="stop"))
        self.assertEqual(self.gps.visible("browser"), [])
        with self.assertRaises(ValueError):
            self.gps.receive(dict(self.data, seq=2))

    def test_expiry(self):
        import time
        now = time.time()
        self.gps.receive(self.data)
        with patch("src.tracking.time", return_value=now+35):
            self.assertGreaterEqual(self.gps.visible("browser")[0]["age"], 30)
        with patch("src.tracking.time", return_value=now+91):
            self.assertEqual(self.gps.visible("browser"), [])

    def test_delivery_and_rotation(self):
        token = self.gps.invite("browser", "trip")["token"]
        with self.assertRaises(ValueError):
            self.gps.receive(self.data)
        self.gps.receive(dict(self.data, token=token))
        delivery(self.store, "trip", "pickup", "v")
        self.assertEqual(len(self.gps.visible("browser")), 1)
        delivery(self.store, "trip", "deliver", "v")
        self.assertEqual(self.gps.visible("browser"), [])

    def test_reassigned(self):
        self.gps.receive(self.data)
        delivery(self.store, "trip", "decline", "v")
        self.assertEqual(self.gps.visible("browser"), [])
