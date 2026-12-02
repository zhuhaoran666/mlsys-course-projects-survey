import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_014 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve([None, 5, -3, None, None, 8, 0]),[5, 2, 8, 8])
    def test_examples_1(self):
        self.assertEqual(solve([0, None, 0]),[0, 0])
    def test_examples_2(self):
        self.assertEqual(solve([]),[])
