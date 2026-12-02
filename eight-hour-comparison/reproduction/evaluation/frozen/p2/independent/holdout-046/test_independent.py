import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_bracket import bracket

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(bracket(*([(-4, 2), (0, 10), (2, 6)], -2)),6)

    def test_regression_2(self):
        self.assertEqual(bracket(*([(3, 8), (5, 4)], 5)),4)

    def test_regression_3(self):
        self.assertEqual(bracket(*([(2, 1), (4, 3)], 10)),3)
