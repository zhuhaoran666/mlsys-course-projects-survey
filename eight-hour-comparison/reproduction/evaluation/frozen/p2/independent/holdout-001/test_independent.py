import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_layouts import layouts

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(layouts(*(['aaa', 'b', 'cc', 'xxx'], 5)),['aaa b', 'cc', 'xxx'])

    def test_regression_2(self):
        self.assertEqual(layouts(*(['longword', 'x'], 3)),['longword', 'x'])

    def test_regression_3(self):
        self.assertEqual(layouts(*(['a', 'b', 'c'], 3)),['a b', 'c'])
