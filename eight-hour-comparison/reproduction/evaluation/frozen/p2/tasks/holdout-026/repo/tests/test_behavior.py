import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_gaps import gaps

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(gaps(*(0, 15, [(1, 10), (3, 5), (11, 13)])),[(0, 1), (10, 11), (13, 15)])

    def test_observable_2(self):
        self.assertEqual(gaps(*(1, 4, [])),[(1, 4)])
