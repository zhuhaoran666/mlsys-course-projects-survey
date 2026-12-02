import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_000 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve([-3, 0]),[-3, -2, -1, 0])
    def test_examples_1(self):
        self.assertEqual(solve([6, 6]),[6])
    def test_examples_2(self):
        self.assertEqual(solve([9, 3]),[])
