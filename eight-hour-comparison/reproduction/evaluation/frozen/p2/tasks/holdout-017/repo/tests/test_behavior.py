import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from dispatch import batches

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(batches(*([3, None, 2, 2], 5)),[[3], [2, 2]])

    def test_observable_2(self):
        self.assertEqual(batches(*([None, None], 4)),[])
