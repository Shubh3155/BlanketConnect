import json
import unittest
from unittest.mock import patch

import boto3
from moto import mock_aws

from src.store import Store


class TableFixture(unittest.TestCase):
    def setUp(self):
        mock = mock_aws()
        mock.start()
        self.addCleanup(mock.stop)
        self.db = boto3.client("dynamodb", region_name="ap-south-1")
        self.db.create_table(TableName="relief", BillingMode="PAY_PER_REQUEST",
                             KeySchema=[dict(AttributeName="pk", KeyType="HASH")],
                             AttributeDefinitions=[dict(AttributeName="pk", AttributeType="S")])

    def send(self, *args, **kwargs):
        return Store(self.db, "relief").apply(*args, **kwargs)

    def read(self, key):
        item = self.db.get_item(TableName="relief", Key={"pk": {"S": key}}).get("Item")
        return json.loads(item["body"]["S"]) if item else None

    def match(self):
        self.send("a", "donate", "d", quantity=5)
        self.send("b", "request", "s", quantity=7)
        self.send("c", "match", "system", donor="d", shelter="s")


class Persistence(TableFixture):
    def test_restart(self):
        self.match()
        self.assertEqual(self.send("a", "donate", "d", quantity=5), 5)
        self.assertEqual(self.read("stock#d"), 0)
        self.assertEqual(self.read("needs#s"), 2)
        with self.assertRaises(ValueError):
            self.send("a", "donate", "d", quantity=6)
        self.send("f", "decline", "v1", "c")
        with self.assertRaises(ValueError):
            self.send("g", "accept", "v1", "c")
        for action in ("accept", "pickup", "deliver"):
            self.send(action, action, "v2", "c")
        self.assertEqual(self.send("h", "verify", "s", "c"), "verified")

    def test_interleaved_claims(self):
        self.match()
        original = self.db.transact_write_items

        def race(**kwargs):
            # Commit a competing claim after reading but before writing the stale snapshot.
            with patch.object(self.db, "transact_write_items", original):
                self.send("other", "accept", "winner", "c")
            return original(**kwargs)

        with patch.object(self.db, "transact_write_items", race):
            with self.assertRaisesRegex(ValueError, "Invalid actor"):
                self.send("stale", "accept", "loser", "c")
        self.assertIsNone(self.read("event#stale"))
        self.assertEqual(self.read("jobs#c")["volunteer"], "winner")
