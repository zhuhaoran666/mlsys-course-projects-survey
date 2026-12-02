import unittest
from src.charges import invoice


class Public(unittest.TestCase):
    def test_two_brief_stays(self):
        row = invoice([(0,12), (39,49)])["days"][0]
        self.assertEqual(row, {"day":0, "minutes":22, "blocks":1, "cents":90})

    def test_nested(self):
        self.assertEqual(invoice([(1,36),(3,9)])["days"][0]["minutes"], 35)

    def test_zero(self):
        self.assertEqual(invoice([(0,0)]), {"days":[], "total":0})
