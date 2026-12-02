import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from dashboard import summarize

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(summarize(*([[('z', False), ('z', True)], [], [('q', True), ('z', True)]],)),[('z', 2, 3), ('q', 1, 1)])

    def test_regression_2(self):
        self.assertEqual(summarize(*([[], []],)),[])
