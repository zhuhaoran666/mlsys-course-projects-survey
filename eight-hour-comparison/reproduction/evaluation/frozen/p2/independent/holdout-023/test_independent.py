import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from journal_app import bookkeeping

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(bookkeeping(*([['add', 'p', 'x', 3], ['open'], ['add', 'q', 'x', 2], ['open'], ['add', 'r', 'y', 7], ['keep'], ['view'], ['revert'], ['add', 'r', 'y', -1], ['add', 'p', 'x', 2], ['view']],)),[{'x': 5, 'y': 7}, {'x': 3, 'y': -1}])

    def test_regression_2(self):
        self.assertEqual(bookkeeping(*([['keep'], ['revert'], ['open'], ['add', 'q', 'z', 1], ['keep'], ['add', 'q', 'z', 4], ['view']],)),[{'z': 1}])

    def test_regression_3(self):
        self.assertEqual(bookkeeping(*([],)),[])
