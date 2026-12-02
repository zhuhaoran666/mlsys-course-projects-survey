import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_scan_csv import scan_csv

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(scan_csv(*('"a""b",c',)),['a"b', 'c'])

    def test_observable_2(self):
        self.assertEqual(scan_csv(*('a,,',)),['a', '', ''])
