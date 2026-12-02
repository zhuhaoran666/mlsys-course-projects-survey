import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_001 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve((['a', 'b', 'c', 'd', 'e'], 3)),[['a', 'b', 'c'], ['d', 'e']])
    def test_examples_1(self):
        self.assertEqual(solve(([], 4)),[])
    def test_examples_2(self):
        self.assertEqual(solve(([0], 2)),[[0]])
    def test_invalid(self):
        with self.assertRaises(ValueError):
            solve(([1, 2], 0))
