import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_coins import coins

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(coins(*(16, [3, 1, 2, 4])),[5, 2, 3, 6])

    def test_regression_2(self):
        self.assertEqual(coins(*(0, [8, 2])),[0, 0])

    def test_regression_3(self):
        self.assertEqual(coins(*(3, [])),[])
