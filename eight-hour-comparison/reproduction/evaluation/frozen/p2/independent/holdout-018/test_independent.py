import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_round_robin import round_robin

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(round_robin(*([[1, 2], [3], [4, 5, 6]],)),[1, 3, 4, 2, 5, 6])

    def test_regression_2(self):
        self.assertEqual(round_robin(*([],)),[])

    def test_regression_3(self):
        self.assertEqual(round_robin(*([[], []],)),[])
