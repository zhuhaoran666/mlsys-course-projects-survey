import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from reader_log import lending

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(lending(*([['take', 'A', 'p'], ['take', 'A', 'p'], ['return', 'A', 'p']],)),{'A': 1})

    def test_observable_2(self):
        self.assertEqual(lending(*([],)),{})
