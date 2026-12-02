import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_select_row import select_row

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(select_row(*([(0, 'x'), (5, 'y')], 0)),'x')

    def test_regression_2(self):
        self.assertEqual(select_row(*([(2, 4), (3, 8)], 4)),8)

    def test_regression_3(self):
        self.assertEqual(select_row(*([(2, 'k')], 1)),None)
