import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from visits import groups

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(groups(*([[1, 'v'], [3, 'v'], [5, 'v']], 2)),{'v': [3]})

    def test_observable_2(self):
        self.assertEqual(groups(*([], 1)),{})
