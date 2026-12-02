import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from journal_app import bookkeeping

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(bookkeeping(*([['open'], ['add', 'i', 'rack', 5], ['revert'], ['add', 'i', 'rack', 2], ['view']],)),[{'rack': 2}])

    def test_observable_2(self):
        self.assertEqual(bookkeeping(*([['add', 'a', 'x', 2], ['add', 'a', 'x', 2], ['view']],)),[{'x': 2}])
