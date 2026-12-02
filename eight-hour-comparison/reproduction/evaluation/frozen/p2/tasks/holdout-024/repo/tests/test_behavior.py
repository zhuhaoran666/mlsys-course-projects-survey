import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_match_label import match_label

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(match_label(*(['Straße', 'ROAD'], 'STRASSE')),'Straße')

    def test_observable_2(self):
        self.assertEqual(match_label(*(['Ａ'], 'A')),'Ａ')
