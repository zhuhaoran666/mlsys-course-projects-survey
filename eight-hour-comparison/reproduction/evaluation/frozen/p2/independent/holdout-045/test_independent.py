import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from importer import reading

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(reading(*(['a', 'b\\', 'c\\', 'd', '', 'e\\', '', 'f'],)),['a bcd', 'e', 'f'])

    def test_regression_2(self):
        self.assertEqual(reading(*(['a', 'b'],)),['a b'])
