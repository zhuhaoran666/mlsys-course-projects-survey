import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from dispatch import batches

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(batches(*([7, 1, 1, 3, None, 4, 1], 5)),[[7], [1, 1, 3], [4, 1]])

    def test_regression_2(self):
        self.assertEqual(batches(*([2, 3, 1], 5)),[[2, 3], [1]])
