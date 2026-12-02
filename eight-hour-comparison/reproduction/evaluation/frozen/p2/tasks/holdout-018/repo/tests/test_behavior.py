import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_round_robin import round_robin

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(round_robin(*([[], [1, 2], [3]],)),[1, 3, 2])

    def test_observable_2(self):
        self.assertEqual(round_robin(*([[1], [2]],)),[1, 2])
