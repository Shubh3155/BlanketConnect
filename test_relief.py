import unittest
from concurrent.futures import ThreadPoolExecutor

from src.relief import Relief


class Flow(unittest.TestCase):
    def setUp(self):
        self.r = Relief()
        self.send = self.r.apply
        self.send("d", "donate", "Priya", quantity=5)
        self.send("r", "request", "Savera", quantity=8)
        self.job = self.send("m", "match", "system", donor="Priya", shelter="Savera")

    def test_partial_allocation_and_retry(self):
        self.assertEqual(self.send("d", "donate", "Priya", quantity=5), 5)
        self.assertEqual(self.r.stock["Priya"], 0)
        self.assertEqual(self.r.needs["Savera"], 3)
        with self.assertRaises(ValueError):
            self.send("d", "donate", "Priya", quantity=6)
        with self.assertRaises(ValueError):
            self.send("m2", "match", "system", donor="Priya", shelter="Savera")

    def test_handoff(self):
        self.send("1", "decline", "Dev", self.job)
        with self.assertRaises(ValueError):
            self.send("2", "accept", "Dev", self.job)
        self.send("3", "accept", "Zoya", self.job)
        with self.assertRaises(ValueError):
            self.send("4", "pickup", "Dev", self.job)
        self.send("5", "pickup", "Zoya", self.job)
        with self.assertRaises(ValueError):
            self.send("6", "verify", "Savera", self.job)
        self.send("7", "deliver", "Zoya", self.job)
        with self.assertRaises(ValueError):
            self.send("8", "verify", "Zoya", self.job)
        self.assertEqual(self.send("9", "verify", "Savera", self.job), "verified")

    def test_competing_claims(self):
        def claim(i):
            try:
                return self.send(str(i), "accept", str(i), self.job)
            except ValueError:
                return "rejected"

        with ThreadPoolExecutor(max_workers=12) as pool:
            self.assertEqual(list(pool.map(claim, range(100))).count("assigned"), 1)

    def test_bad_quantities(self):
        for qty in (True, 1.5, 0, -1):
            with self.assertRaises(ValueError):
                self.send("invalid", "donate", "Priya", quantity=qty)
