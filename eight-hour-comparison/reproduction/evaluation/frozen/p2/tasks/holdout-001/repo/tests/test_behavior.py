import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_layouts import layouts

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(layouts(*(['ab', 'cd', 'e'], 4)),['ab', 'cd e'])

    def test_observable_2(self):
        self.assertEqual(layouts(*([], 9)),[])
