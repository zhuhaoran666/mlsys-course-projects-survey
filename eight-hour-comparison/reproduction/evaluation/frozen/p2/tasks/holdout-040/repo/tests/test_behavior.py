import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from station_sync import backfill

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(backfill(*([{'version': 1, 'rows': [{'name': ' Z', 'when': 6, 'rev': 4, 'amount': 10}]}, {'version': 2, 'rows': [{'station': 'z', 'clock': {'at': 7, 'revision': 1}, 'measurement': {'value': 0}}]}],)),[['z', 0]])

    def test_observable_2(self):
        self.assertEqual(backfill(*([],)),[])
