from unittest.mock import patch

import test_store
from src.matching import reserve, dispatch
from src.store import Store


class Matching(test_store.TableFixture):
    def test_dispatch_and_release(self):
        self.send("d", "donate", "d", quantity=9, area="Dadar")
        for name, level in [("a", "normal"), ("b", "urgent")]:
            self.send(name, "request", name, quantity=4, area="Dadar", urgency=level)
            reserve(self.store, "job" + name)
        self.send("skip", "decline", "skip", "jobb")
        roster = {"skip": "Dadar", "v": "Dadar", "far": "Kurla"}
        self.assertEqual(dispatch(self.store, roster), {"jobb": "v", "joba": "skip"})
        self.assertEqual(dispatch(self.store, roster), {})
        self.send("x", "request", "x", quantity=2, area="Dadar")
        reserve(self.store, "jobx")
        with self.assertRaisesRegex(ValueError, "already assigned"):
            self.send("busy", "accept", "v", "jobx")
        for action in ["pickup", "deliver"]:
            self.send(action, action, "v", "jobb")
        self.assertEqual(dispatch(self.store, roster), {})
        self.send("verified", "verify", "b", "jobb")
        self.assertEqual(dispatch(self.store, roster), {"jobx": "v"})

    def test_nearest_volunteer(self):
        self.send("d", "donate", "d", quantity=2, area="Dadar")
        self.send("s", "request", "s", quantity=2, area="Dadar")
        reserve(self.store, "j")
        self.assertEqual(dispatch(self.store, {"v": "Kurla", "w": "Dadar"},
                                  {("Kurla", "Dadar"): 4}), {"j": "w"})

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
