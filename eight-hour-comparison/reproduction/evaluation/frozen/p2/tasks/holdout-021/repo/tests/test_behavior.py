import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_select_row import select_row

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(select_row(*([(3, 'a'), (3, 'b'), (7, 'c')], 3)),'b')

    def test_observable_2(self):
        self.assertEqual(select_row(*([], 0)),None)
