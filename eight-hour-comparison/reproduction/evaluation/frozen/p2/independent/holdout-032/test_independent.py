import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_records import records

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(records(*([('y', 9, 1), ('x', 2, 2), ('y', 7, 3), ('x', 2, 8), ('y', 11, 5)],)),[5, 2])

    def test_regression_2(self):
        self.assertEqual(records(*([],)),[])
