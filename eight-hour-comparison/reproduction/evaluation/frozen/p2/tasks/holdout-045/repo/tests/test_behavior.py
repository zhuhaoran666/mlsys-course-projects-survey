import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from importer import reading

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(reading(*(['co\\', 'operate', 'now', '', 'end'],)),['cooperate now', 'end'])

    def test_observable_2(self):
        self.assertEqual(reading(*([],)),[])
