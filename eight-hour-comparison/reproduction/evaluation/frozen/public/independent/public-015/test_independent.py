import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_015 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve([['a', 'done'], ['b', 'done'], ['a', 'done'], ['a', 'pending'], ['b', 'pending']]),[1, 2, 2, 1, 0])
    def test_examples_1(self):
        self.assertEqual(solve([]),[])
