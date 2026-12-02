import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_scan_csv import scan_csv

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(scan_csv(*('"x,""y""",,z',)),['x,"y"', '', 'z'])

    def test_regression_2(self):
        self.assertEqual(scan_csv(*('""',)),[''])

    def test_regression_3(self):
        self.assertEqual(scan_csv(*('a,"b,c",d',)),['a', 'b,c', 'd'])

    def test_regression_4(self):
        self.assertEqual(scan_csv(*('"e""f",g,',)),['e"f', 'g', ''])
