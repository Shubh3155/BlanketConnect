import unittest

import boto3
from moto import mock_aws

from src.console import Console


@mock_aws
class Coordinator(unittest.TestCase):
    def test_scenario_is_read_only(self):
        from src.outlook import DEMO, plan
        from src.console import ROUTES
        self.app.seed()
        before = self.app.records()
        view = self.app.view(refresh=False)
        result = plan(view["entries"], view["volunteers"], ROUTES, DEMO, 8)
        self.assertEqual((result["demand"], result["stock"], result["supplyGap"]), (266, 167, 99))
        self.assertEqual((result["unassigned"], len(result["moves"])), (118, 5))
        self.assertEqual(self.app.records(), before)

    def setUp(self):
        self.app = Console(boto3.client("dynamodb", region_name="ap-south-1"))

    def send(self, action, **kwargs):
        rev = self.app.revision
        command = dict(action=action, id=str(rev), revision=rev, **kwargs)
        self.app.update(command)
        self.app.update(command)

    def test_roundtrip(self):
        self.send("donate", area="Dadar", quantity=5)
        self.send("request", area="Kurla", quantity=9, urgency="urgent")
        self.send("match")
        job = self.app.view()["jobs"][0]
        self.assertEqual(job["urgency"], "urgent")
        for action in ["accept", "pickup", "deliver"]:
            self.send(action, job=job["id"])
        with self.assertRaisesRegex(ValueError, "Cedar denied"):
            self.send("verify_volunteer", job=job["id"])
        self.assertEqual(self.app.view()["jobs"][0]["status"], "awaiting_receipt")
        self.send("verify", job=job["id"])
        view = self.app.view()
        self.assertEqual(view["jobs"][0]["status"], "verified")
        self.assertEqual(sum(e["left"] for e in view["entries"]), 4)
        self.assertNotIn("remaining", str(view))

    def test_priority_preview_and_approval(self):
        self.send("donate", area="Dadar", quantity=12)
        self.send("request", area="Dadar", quantity=10, urgency="normal")
        self.send("request", area="Kurla", quantity=19, urgency="urgent")
        before = self.app.view()
        plan = before["proposal"]
        self.assertEqual((plan["dropoff"], plan["nearest"]["area"]), ("Kurla", "Dadar"))
        self.assertEqual(plan["need"] - plan["count"], 7)
        self.assertEqual(before["jobs"], [])
        self.assertTrue(plan["allowed"])
        self.send("match")
        job = self.app.view()["jobs"][0]
        self.assertEqual((job["count"], job["dropoff"]), (plan["count"], plan["dropoff"]))

    def test_no_volunteers_no_reservation(self):
        self.send("donate", area="Powai", quantity=10)
        self.send("request", area="Powai", quantity=8)
        self.app.offline.update(self.app.roster)
        self.assertFalse(self.app.view()["proposal"]["allowed"])
        with self.assertRaisesRegex(ValueError, "Cedar denied"):
            self.send("match")
        self.assertEqual(self.app.view()["jobs"], [])
        self.assertEqual(sum(r["left"] for r in self.app.view()["entries"]), 18)

    def test_availability_and_stale_actions(self):
        self.send("availability", actor="V-101")
        self.assertTrue(self.app.view()["volunteers"][0]["offline"])
        with self.assertRaises(ValueError):
            self.app.update(dict(action="match", revision=0, id="other"))
        with self.assertRaises(ValueError):
            self.send("request", area="unknown", quantity=2)

    def test_offline_after_initial_offer(self):
        self.send("donate", area="Dadar", quantity=2)
        self.send("request", area="Kurla", quantity=2)
        self.send("match")
        job = self.app.view()["jobs"][0]
        next_actor = self.app.records()["jobs#" + job["id"]]["workflow"]["remaining"][0]
        self.send("availability", actor=next_actor)
        self.send("decline", job=job["id"])
        self.assertNotIn(self.app.view()["jobs"][0]["volunteer"], (next_actor, job["volunteer"]))
