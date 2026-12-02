import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from dashboard import summarize

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(summarize(*([[('b', True)], [('b', False), ('a', True)]],)),[('b', 1, 2), ('a', 1, 1)])

    def test_observable_2(self):
        self.assertEqual(summarize(*([],)),[])
