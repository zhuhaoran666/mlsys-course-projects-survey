import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_window_max import window_max

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(window_max(*([9, 1, 2, 3], 2)),[9, 2, 3])

    def test_observable_2(self):
        self.assertEqual(window_max(*([1], 3)),[])
