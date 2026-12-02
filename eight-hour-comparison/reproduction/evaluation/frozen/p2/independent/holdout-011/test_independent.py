import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from stockroom import transfers

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(transfers(*({'a': 1, 'b': 1}, [['a', 'b', 1], ['b', 'c', 2], ['c', 'c', 1]])),([True, True, False], {'a': 0, 'b': 0, 'c': 2}))

    def test_regression_2(self):
        self.assertEqual(transfers(*({'z': 3}, [['z', 'w', 0]])),([False], {'z': 3}))
