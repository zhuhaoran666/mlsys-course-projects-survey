import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_window_max import window_max

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(window_max(*([0, 7, 7, 1, -1], 2)),[7, 7, 7, 1])

    def test_regression_2(self):
        self.assertEqual(window_max(*([-3, -5, 2], 1)),[-3, -5, 2])
