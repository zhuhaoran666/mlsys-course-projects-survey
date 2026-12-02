import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from booking import leases

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(leases(*([[3, 'a', 2], [5, 'a', 4]],)),[True, True])

    def test_observable_2(self):
        self.assertEqual(leases(*([[1, 'a', 4], [2, 'a', 3]],)),[True, False])
