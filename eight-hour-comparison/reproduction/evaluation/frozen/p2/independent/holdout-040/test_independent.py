import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from station_sync import backfill

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(backfill(*([{'version': 2, 'rows': [{'station': ' A ', 'clock': {'at': 9, 'revision': 8}, 'measurement': {'value': 5}}, {'station': 'B', 'clock': {'at': 1}, 'measurement': {'value': -4}}]}, {'version': 1, 'rows': [{'name': 'A', 'when': 8, 'rev': 42, 'amount': 7}, {'name': ' a', 'when': 9, 'rev': 8, 'amount': 18}, {'name': 'B', 'when': 2, 'rev': 1, 'amount': 90, 'active': False}]}],)),[['a', 5], ['b', -4]])

    def test_regression_2(self):
        self.assertEqual(backfill(*([{'version': 1, 'rows': []}, {'version': 2, 'rows': []}],)),[])
