import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_012 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve([['c', 2], ['z', 5], ['c', 9], ['z', 0]]),[2, 5, 9, 0])
    def test_examples_1(self):
        self.assertEqual(solve([]),[])
