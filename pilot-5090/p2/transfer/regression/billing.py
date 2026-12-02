import unittest
from src.charges import invoice


class Blind(unittest.TestCase):
    def test_midnight_cap(self):
        stays = [(1450,1462),(1400,1445),(1402,1404),(1452,1460),(1470,1480)]
        got = invoice(stays, block=9, price=35, cap=100)
        self.assertEqual(got, {"days":[{"day":0,"minutes":40,"blocks":5,"cents":100},{"day":1,"minutes":27,"blocks":3,"cents":100}],"total":200})

    def test_union_and_day_breaks(self):
        rows = invoice([(1439,1441),(1440,1441),(1441,1442),(2900,2904)], block=2, price=3)
        self.assertEqual(rows["total"],12)
        self.assertEqual([r["minutes"] for r in rows["days"]],[1,2,4])
        self.assertEqual(invoice([(1,40)],price=0)["total"],0)
        with self.assertRaises(ValueError):
            invoice([(10,9)])
