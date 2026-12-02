import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from directory import roster

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(roster(*({'A': ['f', '@B', 'p'], 'B': ['g', '@A']}, 'A')),['f', 'g', 'p'])

    def test_observable_2(self):
        self.assertEqual(roster(*({}, 'A')),[])
