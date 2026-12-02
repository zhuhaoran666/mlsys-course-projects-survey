import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_005 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve((3, 3, 7)),3)
    def test_examples_1(self):
        self.assertEqual(solve((-9, -2, 1)),-2)
    def test_examples_2(self):
        self.assertEqual(solve((100, 2, 2)),2)
    def test_invalid(self):
        with self.assertRaises(ValueError):
            solve((5, 9, -1))
