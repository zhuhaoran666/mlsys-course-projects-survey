import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_coins import coins

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(coins(*(7, [1, 4, 3])),[1, 3, 3])

    def test_observable_2(self):
        self.assertEqual(coins(*(2, [1, 1, 1])),[1, 1, 0])
