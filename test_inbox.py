import unittest

import boto3
from moto import mock_aws

from src.console import Console
from src.delivery import delivery
from src.matching import reserve


@mock_aws
class InboxTests(unittest.TestCase):
    def setUp(self):
        self.app = Console(boto3.client("dynamodb", region_name="ap-south-1"))

    def post(self, contact, body, action="inbound"):
        rev = self.app.revision
        command = dict(id=str(rev), revision=rev, contact=contact, action=action, body=body)
        self.app.update(command)
        self.app.update(command)

    def test_ledger_and_match(self):
        self.post("andheri", "Main 20 kambal donate karna chahta hoon Andheri mein")
        self.post("andheri", "DONATE 4 in Powai")
        self.post("kurla", "हमें कुर्ला में तुरंत १० कंबल चाहिए")
        before = self.app.view()
        self.assertEqual(sum(e["left"] for e in before["entries"]), 34)
        self.assertEqual(len(before["entries"]), 3)
        self.assertEqual(before["proposal"]["urgency"], "urgent")
        self.app.match()
        after = self.app.view()
        self.assertEqual(sum(e["left"] for e in after["entries"]), 34-2*after["jobs"][0]["count"])
        self.assertEqual(after["jobs"][0]["shelter"], after["inbox"][0]["messages"][-1]["record"])

    def test_ambiguous_unauthorized_and_outbound(self):
        for msg in ("REQUEST 3 in Dadar", "DONATE 10", "DONATE 12 in Delhi", "5 or 6"):
            self.post("powai", msg)
        self.post("powai", "DONATE 40 in Dadar", "reply")
        result = self.app.view()
        self.assertFalse(result["entries"])
        self.assertEqual(len(result["inbox"][-1]["messages"]), 9)
        self.assertEqual(result["inbox"][-1]["messages"][-1]["kind"], "coordinator")
        with self.assertRaises(ValueError):
            self.post("other", "DONATE 3 in Dadar")

    def test_volunteer_reply_scope(self):
        self.app.add("donate", "Powai", 4)
        self.app.add("request", "Powai", 4)
        reserve(self.app.store, "BC-1")
        delivery(self.app.store, "BC-1", candidates=["V-105"])
        self.post("volunteer", "ACCEPT BC-2")
        self.assertEqual(self.app.view()["jobs"][0]["status"], "offered")
        for action in ("ACCEPT", "PICKUP", "DELIVER", "VERIFY"):
            self.post("volunteer", action + " BC-1")
        self.assertEqual(self.app.view()["jobs"][0]["status"], "awaiting_receipt")
