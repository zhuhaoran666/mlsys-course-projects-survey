import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from drafts import snapshots

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(snapshots(*([['add', 'b', 1], ['add', 'b', 2], ['save'], ['drop', 'b', 1], ['add', 'c', 3], ['save']],)),[{'b': [1, 2]}, {'b': [2], 'c': [3]}])

    def test_regression_2(self):
        self.assertEqual(snapshots(*([],)),[])
