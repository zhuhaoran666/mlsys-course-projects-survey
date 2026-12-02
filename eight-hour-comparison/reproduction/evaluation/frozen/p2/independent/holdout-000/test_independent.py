import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from editor import revise

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(revise(*([['edit', 'b', 'B'], ['undo', 'b'], ['edit', 'b', 'N'], ['read', 'b'], ['undo', 'b'], ['read', 'b'], ['redo', 'b'], ['read', 'b'], ['read', 'q']],)),['N', '', 'N', ''])

    def test_regression_2(self):
        self.assertEqual(revise(*([],)),[])
