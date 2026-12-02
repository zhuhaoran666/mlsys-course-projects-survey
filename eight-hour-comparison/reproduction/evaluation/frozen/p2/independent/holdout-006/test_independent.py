import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from postal import mailbag

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(mailbag(*([['cancel', 'a', 5], ['send', 'a', 5, 'old'], ['send', 'b', 1, 'b1'], ['send', 'a', 6, 'new'], ['cancel', 'a', 4]],)),{'b': 'b1', 'a': 'new'})

    def test_regression_2(self):
        self.assertEqual(mailbag(*([],)),{})

    def test_regression_3(self):
        self.assertEqual(mailbag(*([['send', 'X', 2, 'w'], ['cancel', 'X', 8], ['send', 'X', 7, 'y'], ['send', 'Q', 4, 'west']],)),{'Q': 'west'})
