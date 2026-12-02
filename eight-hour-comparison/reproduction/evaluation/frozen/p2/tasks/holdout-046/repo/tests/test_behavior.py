import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_bracket import bracket

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(bracket(*([(2, 10), (4, 20), (8, 0)], 3)),15)

    def test_observable_2(self):
        self.assertEqual(bracket(*([(2, 10)], 1)),10)
