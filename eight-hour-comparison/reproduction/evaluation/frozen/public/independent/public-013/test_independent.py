import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_013 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve([['remove', 4], ['add', 7], ['add', 7], ['add', 1], ['remove', 7], ['remove', 7]]),[[], [7], [7], [1, 7], [1], [1]])
    def test_examples_1(self):
        self.assertEqual(solve([]),[])
