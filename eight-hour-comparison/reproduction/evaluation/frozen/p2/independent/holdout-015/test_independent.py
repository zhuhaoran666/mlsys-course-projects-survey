import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_route import route

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(route(*({'x': ['a', 'b'], 'a': [], 'b': [], 'z': []},)),['a', 'b', 'x', 'z'])

    def test_regression_2(self):
        self.assertEqual(route(*({},)),[])

    def test_regression_3(self):
        self.assertEqual(route(*({'b': ['a'], 'a': ['b'], 'z': []},)),None)
