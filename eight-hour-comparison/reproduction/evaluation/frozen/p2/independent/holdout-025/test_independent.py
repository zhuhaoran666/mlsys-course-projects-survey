import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from reader_log import lending

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(lending(*([['return', 'A', 'x'], ['take', 'B', 'x'], ['take', 'A', 'x'], ['take', 'A', 'x'], ['return', 'A', 'x']],)),{'A': 1, 'B': 1})

    def test_regression_2(self):
        self.assertEqual(lending(*([['return', 'Q', 'p']],)),{'Q': 0})
