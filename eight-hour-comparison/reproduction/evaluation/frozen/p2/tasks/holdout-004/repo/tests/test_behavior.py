import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_unpack import unpack

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(unpack(*('5-3,4,7',)),[5, 4, 3, 7])

    def test_observable_2(self):
        self.assertEqual(unpack(*('2-4',)),[2, 3, 4])
