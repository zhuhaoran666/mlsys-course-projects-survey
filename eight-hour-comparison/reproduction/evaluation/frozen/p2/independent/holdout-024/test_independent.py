import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_match_label import match_label

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(match_label(*(['Maße', 'MASSE'], 'masse')),'Maße')

    def test_regression_2(self):
        self.assertEqual(match_label(*(['ﬂ', 'X'], 'FL')),'ﬂ')

    def test_regression_3(self):
        self.assertEqual(match_label(*(['one'], 'two')),None)
