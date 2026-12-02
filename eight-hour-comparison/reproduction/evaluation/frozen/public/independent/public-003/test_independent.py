import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_003 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve(' -12, , +8,0,,-3 '),[-12, 8, 0, -3])
    def test_examples_1(self):
        self.assertEqual(solve(',,,'),[])
    def test_examples_2(self):
        self.assertEqual(solve(' +14 '),[14])
