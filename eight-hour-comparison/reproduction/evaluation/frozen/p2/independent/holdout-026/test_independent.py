import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_gaps import gaps

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(gaps(*(2, 18, [(0, 12), (4, 7), (10, 9), (12, 20)])),[])

    def test_regression_2(self):
        self.assertEqual(gaps(*(0, 4, [(8, 9), (-4, -1)])),[(0, 4)])
