import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_rollup import rollup

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(rollup(*([('u', 5), ('v', 8), ('u', 1), ('v', 11), ('u', 4)],)),{'u': 4, 'v': 3})

    def test_regression_2(self):
        self.assertEqual(rollup(*([('a', 0), ('a', 0)],)),{'a': 0})
