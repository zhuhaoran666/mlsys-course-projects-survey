import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_002 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve((8, -2, 8, 0, -2)),[8, -2, 0])
    def test_examples_1(self):
        self.assertEqual(solve((1, 1, 0)),[1, 0])
    def test_examples_2(self):
        self.assertEqual(solve(()),[])
