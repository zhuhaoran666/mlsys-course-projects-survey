import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from directory import roster

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(roster(*({'a': ['@b', '@c'], 'b': ['x', '@c'], 'c': ['y', 'x', '@a']}, 'a')),['x', 'y'])

    def test_regression_2(self):
        self.assertEqual(roster(*({'s': ['@missing', 'joe']}, 's')),['joe'])
