import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from visits import groups

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(groups(*([[0, 'a'], [1, 'b'], [2, 'a'], [4, 'a'], [6, 'b'], [7, 'a']], 2)),{'a': [3, 1], 'b': [1, 1]})

    def test_regression_2(self):
        self.assertEqual(groups(*([[0, 'x'], [0, 'x']], 0)),{'x': [2]})
