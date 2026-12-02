import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from drafts import snapshots

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(snapshots(*([['add', 'x', 'a'], ['save'], ['add', 'x', 'b'], ['save']],)),[{'x': ['a']}, {'x': ['a', 'b']}])

    def test_observable_2(self):
        self.assertEqual(snapshots(*([['save']],)),[{}])
