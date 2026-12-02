import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from scheduler import cycle_jobs

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(cycle_jobs(*([('z', 0), ('x', 3), ('p', 2), ('q', 6)], 2)),['z', 'p', 'x', 'q'])

    def test_regression_2(self):
        self.assertEqual(cycle_jobs(*([('a', 1), ('b', 1)], 2)),['a', 'b'])
