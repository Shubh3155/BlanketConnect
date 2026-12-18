from unittest.mock import patch

import test_store
from src.delivery import delivery
from src.matching import reserve
from src.store import Store


class Delivery(test_store.TableFixture):
    def setUp(self):
        super().setUp()
        self.store = Store(self.db, "relief")
        self.send("d", "donate", "d", quantity=6, area="Dadar")
        self.send("s", "request", "s", quantity=5, area="Dadar")
        reserve(self.store, "trip")
        self.clock = patch("src.delivery.time.time", return_value=1700000000)
        self.now = self.clock.start()
        self.addCleanup(self.clock.stop)

    def step(self, *args, **kwargs):
        return delivery(self.store, "trip", *args, **kwargs)

    def test_timeouts_and_stale_replies(self):
        first = self.step(candidates=["d", "s", "a", "a", "b"])
        self.assertEqual(first["volunteer"], "a")
        self.assertEqual(self.step(candidates=["x"]), first)
        self.now.return_value = first["deadline"]
        with self.assertRaises(ValueError):
            self.step("accept", "a")
        self.assertEqual(self.step()["volunteer"], "b")
        with self.assertRaises(ValueError):
            self.step("accept", "a")
        with self.assertRaises(ValueError):
            self.send("bypass", "accept", "a", "trip")
        assigned = self.step("accept", "b")
        self.now.return_value = assigned["deadline"]
        with self.assertRaises(ValueError):
            self.step("pickup", "b")
        self.assertEqual(self.step()["status"], "escalated")
        self.assertIsNone(self.read("active#b"))

    def test_pickup_wins_race_with_cancellation(self):
        self.step(candidates=["a"])
        self.step("accept", "a")
        original = self.db.transact_write_items

        def race(**kwargs):
            with patch.object(self.db, "transact_write_items", original):
                self.step("pickup", "a")
            return original(**kwargs)

        with patch.object(self.db, "transact_write_items", race):
            with self.assertRaisesRegex(ValueError, "after pickup"):
                self.step("cancel", "coordinator")
        self.assertEqual(self.read("stock#d"), 1)
        self.assertEqual(self.read("active#a"), "trip")

    def test_empty_roster(self):
        self.assertEqual(self.step(candidates=[])["status"], "escalated")
        self.assertEqual(self.step()["status"], "escalated")
        self.assertEqual(self.step("cancel", "coordinator")["status"], "cancelled")

    def test_decline_and_cancel_once(self):
        self.step(candidates=["a", "b"])
        self.assertEqual(self.step("decline", "a")["volunteer"], "b")
        self.step("accept", "b")
        with self.assertRaises(ValueError):
            self.step("cancel", "b")
        for _ in range(2):
            self.assertEqual(self.step("cancel", "coordinator")["status"], "cancelled")
        self.assertEqual(self.read("needs#s"), 5)
        self.assertEqual(self.read("stock#d"), 6)
        self.assertIsNone(self.read("active#b"))
        self.assertEqual(reserve(self.store, "next"), "next")

    def test_custody_and_receipt(self):
        self.step(candidates=["a", "b"])
        self.step("accept", "a")
        self.now.return_value = self.step("pickup", "a")["deadline"]
        self.assertEqual(self.step()["review"], "in_transit_overdue")
        self.assertEqual(self.read("active#a"), "trip")
        with self.assertRaises(ValueError):
            self.step("cancel", "coordinator")
        self.now.return_value = self.step("deliver", "a")["deadline"]
        self.assertEqual(self.step()["review"], "awaiting_receipt_overdue")
        with self.assertRaises(ValueError):
            self.step("verify", "a")
        self.assertEqual(self.step("verify", "s")["status"], "verified")
        self.assertIsNone(self.read("active#a"))
