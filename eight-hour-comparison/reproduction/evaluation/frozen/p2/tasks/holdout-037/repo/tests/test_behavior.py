import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from scheduler import cycle_jobs

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(cycle_jobs(*([('a', 5), ('b', 1), ('c', 2)], 2)),['b', 'c', 'a'])

    def test_observable_2(self):
        self.assertEqual(cycle_jobs(*([], 1)),[])
