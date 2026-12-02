import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from handbook_reader import handbook

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(handbook(*(['[a]', 'x=1', '[b]', 'y=', '=v=2', '[a]', 'x==2'],)),{'a': {'x': '=2'}, 'b': {'y': '', '': 'v=2'}})

    def test_regression_2(self):
        self.assertEqual(handbook(*([],)),{})
