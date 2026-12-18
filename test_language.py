import unittest

from src.language import parse


class Language(unittest.TestCase):
    def test_offers(self):
        for body, count in [
            ("I have five blankets to donate.", 5), ("We can donate 12 blankets!", 12),
            ("मैं पाँच कंबल दान करना चाहती हूँ।", 5), ("हम १० कम्बल दे सकते हैं", 10),
            ("Main paanch blankets donate karna chahta hoon", 5),
            ("Mai 3 kambal de sakti hu", 3), ("DONATE ४", 4),
        ]:
            with self.subTest(body=body):
                self.assertEqual(parse(body), ("donate", count))

    def test_needs(self):
        for body, count in [
            ("We need twenty warm blankets for our shelter.", 20),
            ("Please send us one blanket", 1), ("हमें १२ कंबल चाहिए।", 12),
            ("मुझे दो कंबल की ज़रूरत है", 2), ("Humein das blankets chahiye", 10),
            ("mujhe ३ kambal chaiye", 3), ("REQUEST 20", 20),
        ]:
            with self.subTest(body=body):
                self.assertEqual(parse(body), ("request", count))

    def test_unsupported_or_uncertain(self):
        for body in ["I have 5 blankets", "We need 0 blankets", "need -5 blankets",
                     "I can donate 2.5 blankets", "We need 5 or 6 blankets",
                     "मुझे ५ कंबल नहीं चाहिए", "mujhe 5 ya 6 kambal chahiye",
                     "I can donate 2 blankets?", "I cannot donate 5 blankets",
                     "donate 3 request 2", "need 1000000 blankets", "need 4 meals",
                     "maybe 5", "कंबल चाहिए", "REQUEST 0002", "need 5-10 blankets"]:
            with self.subTest(body=body):
                self.assertIsNone(parse(body))
