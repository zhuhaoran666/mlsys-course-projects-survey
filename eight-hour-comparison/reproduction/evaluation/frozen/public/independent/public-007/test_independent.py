import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_007 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve([[9, 10], [-4, -1], [-1, 5], [1, 2], [8, 9]]),[[-4, 5], [8, 10]])
    def test_examples_1(self):
        self.assertEqual(solve([[1, 5], [2, 2], [5, 7]]),[[1, 7]])
    def test_examples_2(self):
        self.assertEqual(solve([]),[])
