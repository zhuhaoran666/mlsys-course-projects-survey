import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from booking import leases

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(leases(*([[0, 'x', 0], [0, 'x', 0], [0, 'y', 5], [5, 'y', 2], [5, 'y', 1]],)),[True, True, True, True, False])

    def test_regression_2(self):
        self.assertEqual(leases(*([],)),[])
