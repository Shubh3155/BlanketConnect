import test_store
from test_inbound import record, text
from src.chat import receiver
from src.inbound import consume
from src.store import Store


class Chat(test_store.TableFixture):
    def setUp(self):
        super().setUp()
        self.out = {}
        self.directory = {"synthetic": ("donor", "d"), "home": ("shelter", "s"),
                          "helper": ("volunteer", "v")}

    def batch(self, messages, sink=None):
        def reply(key, sender, body):
            self.out.setdefault(key, (sender, body))
        receive = receiver(Store(self.db, "relief"), self.directory, sink or reply)
        return consume({"Records": [record(messages, True)]}, "business", receive)

    def test_replay(self):
        items = [text("Donate 5"), text("REQUEST 9", "home", "m2")]
        for _ in range(2):
            self.assertFalse(self.batch(items)["batchItemFailures"])
        self.assertEqual(self.read("stock#d"), 5)
        self.assertEqual(self.read("needs#s"), 9)
        self.assertEqual(len(self.out), 2)
        self.assertNotIn("synthetic", str(self.db.scan(TableName="relief")["Items"]))

    def test_reply_timeout_after_commit(self):
        def timeout(*args):
            raise TimeoutError
        items = [text("donate 3")]
        self.assertTrue(self.batch(items, timeout)["batchItemFailures"])
        self.assertFalse(self.batch(items)["batchItemFailures"])
        self.assertEqual(self.read("stock#d"), 3)
        self.assertEqual(len(self.out), 1)

    def test_no_implicit_roles_or_guessed_quantities(self):
        items = [text("REQUEST 1"), text("DONATE 0", mid="2"),
                 text("DONATE 5", "unknown", "3"), text("DONATE 3", "helper", "4"),
                 text("maybe 5 or 6", mid="5")]
        self.assertFalse(self.batch(items)["batchItemFailures"])
        self.assertEqual(len(self.out), 5)
        self.assertEqual(self.db.scan(TableName="relief")["Count"], 0)
