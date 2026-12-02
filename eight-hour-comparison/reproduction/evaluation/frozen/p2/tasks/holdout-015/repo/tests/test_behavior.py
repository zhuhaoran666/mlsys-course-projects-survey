import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_route import route

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(route(*({'b': ['a'], 'd': []},)),['a', 'b', 'd'])

    def test_observable_2(self):
        self.assertEqual(route(*({'p': ['p']},)),None)
