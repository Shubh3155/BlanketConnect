from unittest.mock import patch

import test_store
from src.matching import reserve
from src.store import Store


class Matching(test_store.TableFixture):
    def setUp(self):
        super().setUp()
        self.store = Store(self.db, "relief")

    def test_priority_partial_and_replay(self):
        self.send("d", "donate", "d", quantity=6, area="Dadar")
        self.send("a", "request", "s", quantity=8, area="Dadar")
        self.send("b", "request", "s", quantity=4, area="Bandra", urgency="urgent")
        routes = {("Dadar", "Bandra"): 5}
        for _ in range(2):
            self.assertEqual(reserve(self.store, "j", routes), "j")
        self.assertEqual(self.read("jobs#j")["request"], "event#b")
        self.assertEqual(self.read("jobs#j")["count"], 4)
        reserve(self.store, "k", routes)
        self.assertEqual(self.read("jobs#k")["count"], 2)
        self.assertEqual(self.read("needs#s"), 6)
        self.assertIsNone(reserve(self.store, "l", routes))

    def test_nearest_and_unroutable(self):
        self.send("a", "donate", "d", quantity=9, area="Kurla")
        self.send("b", "donate", "d", quantity=2, area="Dadar")
        self.send("c", "request", "s", quantity=6, area="Dadar")
        self.send("x", "request", "other", quantity=6, urgency="urgent")
        reserve(self.store, "first", {("Kurla", "Dadar"): 4})
        self.assertEqual(self.read("jobs#first")["offer"], "event#b")
        self.assertIsNone(reserve(self.store, "second"))
        self.assertEqual(self.read("stock#d"), 9)

    def test_competing_reservations(self):
        self.send("d", "donate", "d", quantity=4, area="Dadar")
        self.send("s", "request", "s", quantity=7, area="Dadar")
        original = self.db.transact_write_items

        def race(**kwargs):
            with patch.object(self.db, "transact_write_items", original):
                reserve(self.store, "winner")
            return original(**kwargs)

        with patch.object(self.db, "transact_write_items", race):
            self.assertIsNone(reserve(self.store, "loser"))
        self.assertEqual(self.read("needs#s"), 3)
        self.assertIsNone(self.read("jobs#loser"))

    def test_manual_allocation_requires_reconciliation(self):
        self.send("d", "donate", "d", quantity=8, area="Dadar")
        self.send("s", "request", "s", quantity=4, area="Dadar")
        self.send("m", "match", "system", donor="d", shelter="s")
        self.send("t", "request", "t", quantity=2, area="Dadar")
        self.assertIsNone(reserve(self.store, "j"))
