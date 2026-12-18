import unittest

from src.language import details, parse


class Language(unittest.TestCase):
    def test_priority(self):
        for message, priority in [
            ("We urgently need 5 blankets in Dadar", "urgent"),
            ("Urgent! We need 5 blankets in Dadar tonight", "urgent"),
            ("हमें दादर में आज रात ५ कंबल चाहिए", "today"),
            ("Mujhe Dadar mein turant 5 kambal chahiye", "urgent"),
            ("REQUEST 5 near Dadar, not urgent", "normal"),
            ("Dadar mein 5 kambal chahiye, jaldi nahi hai", "normal"),
            ("दादर में ५ कंबल चाहिए, जल्दी नहीं है", "normal"),
        ]:
            with self.subTest(message=message):
                self.assertEqual(details(message), (("request", 5), {"area": "Dadar", "urgency": priority}))

    def test_no_implied_urgency(self):
        self.assertEqual(details("REQUEST 900"), (("request", 900), {}))
        for message in ["urgent REQUEST 5 no rush", "not urgently needed",
                        "We do not need 5 blankets urgently", "urgent REQUEST 3 or 5",
                        "हमें अभी ५ कंबल नहीं चाहिए", "URGENT REQUEST 5?"]:
            self.assertEqual(details(message), (None, {}))

    def test_areas(self):
        for message, area in [("In Navi Mumbai, we need 5 blankets", "Navi Mumbai"),
                              ("हमें दादर में ५ कंबल चाहिए", "Dadar"),
                              ("Bandra ke paas mujhe 5 kambal chahiye", "Bandra")]:
            self.assertEqual(details(message), (("request", 5), {"area": area}))

    def test_no_guessing_places(self):
        for message in ["REQUEST 5 in Delhi, Mumbai", "REQUEST 5 near unknown",
                        "REQUEST 5 in Dadar or Bandra", "REQUEST 5 at 12 Main Street"]:
            self.assertEqual(details(message), (None, {}))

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
