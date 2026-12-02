import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from handbook_reader import handbook

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(handbook(*(['[north]', 'token=x=y'],)),{'north': {'token': 'x=y'}})

    def test_observable_2(self):
        self.assertEqual(handbook(*(['# c', 'a=1'],)),{'': {'a': '1'}})
