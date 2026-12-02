import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_006 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve([-3, 0]),-1.5)
    def test_examples_1(self):
        self.assertEqual(solve([]),0)
    def test_examples_2(self):
        self.assertEqual(solve([0.5, 1.5, 4]),2)
