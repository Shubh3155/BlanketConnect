import test_store
from test_inbound import record, text
from src.chat import receiver
from src.inbound import consume
from src.store import Store


class Chat(test_store.TableFixture):
    def test_whatsapp_to_verified_delivery(self):
        from src.matching import dispatch, reserve
        store = Store(self.db, "relief")
        messages = [text("I can donate 3 blankets in Dadar"),
                    text("हमें दादर में तुरंत ५ कंबल चाहिए", "home", "m2")]
        self.assertFalse(self.batch(messages)["batchItemFailures"])
        reserve(store, "trip")
        self.assertEqual(dispatch(store, {"helper1": "Dadar"}), {"trip": "helper1"})
        for action in ("pickup", "deliver"):
            store.apply(action, action, "helper1", "trip")
        self.assertEqual(store.apply("confirm", "verify", "s", "trip"), "verified")
        self.assertEqual(self.read("needs#s"), 2)
        self.assertEqual(self.read("jobs#trip")["urgency"], "urgent")

    def test_priority_is_per_message(self):
        messages = [text("हमें दादर में तुरंत ५ कंबल चाहिए", "home"),
                    text("We need two blankets in Kurla today", "home", "m2")]
        for _ in range(2):
            self.assertFalse(self.batch(messages)["batchItemFailures"])
        self.assertEqual(self.read("needs#s"), 7)
        first, second = self.out
        self.assertIn("Dadar · तुरंत", self.out[first][1])
        self.assertEqual(self.read("event#" + first)["attributes"],
                         {"urgency": "urgent", "area": "Dadar"})
        self.assertEqual(self.read("event#" + second)["attributes"],
                         {"urgency": "today", "area": "Kurla"})
        with self.assertRaises(ValueError):
            self.send(first, "request", "s", quantity=5, area="Dadar", urgency="normal")

    def test_area_receipt(self):
        for _ in range(2):
            self.assertFalse(self.batch([text("I have 5 blankets to donate near Andheri, Mumbai.")])["batchItemFailures"])
        self.assertEqual(self.read("stock#d"), 5)
        key = next(iter(self.out))
        self.assertEqual(self.read("event#" + key)["attributes"], {"area": "Andheri"})
        with self.assertRaises(ValueError):
            self.send(key, "donate", "d", quantity=5, area="Dadar")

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

    def test_multilingual_replay_and_replies(self):
        messages = [text("मैं पाँच कंबल दान करना चाहती हूँ।"),
                    text("Humein ८ blankets chahiye", "home", "m2"),
                    text("We need two blankets", "home", "m3"),
                    text("Main teen kambal de sakta hu", mid="m4")]
        for _ in range(2):
            self.assertFalse(self.batch(messages)["batchItemFailures"])
        self.assertEqual(self.read("stock#d"), 8)
        self.assertEqual(self.read("needs#s"), 10)
        replies = [answer for sender, answer in self.out.values()]
        self.assertEqual(len(replies), 4)
        for prefix in ("दान दर्ज", "अनुरोध दर्ज", "Request recorded", "3 kambal"):
            self.assertTrue(any(answer.startswith(prefix) for answer in replies))

    def test_multilingual_clarifications_and_permissions(self):
        messages = [text("हमें दो कंबल चाहिए"), text("I can donate 5 blankets", "home", "2"),
                    text("Mujhe 5 ya 6 kambal chahiye", "home", "3"),
                    text("मुझे कंबल नहीं चाहिए", "home", "4"),
                    text("We need five blankets", "unknown", "5")]
        self.assertFalse(self.batch(messages)["batchItemFailures"])
        self.assertEqual(self.db.scan(TableName="relief")["Count"], 0)
        replies = [answer for sender, answer in self.out.values()]
        for fragment in ("अनुमति", "registered role", "Ek exact", "कुछ दर्ज", "NGO"):
            self.assertTrue(any(fragment in answer for answer in replies))
