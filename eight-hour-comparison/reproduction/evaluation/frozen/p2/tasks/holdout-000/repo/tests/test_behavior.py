import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from editor import revise

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(revise(*([['edit', 'a', '1'], ['edit', 'a', '2'], ['undo', 'a'], ['edit', 'a', '3'], ['read', 'a'], ['redo', 'a'], ['read', 'a']],)),['3', '3'])

    def test_observable_2(self):
        self.assertEqual(revise(*([['read', 'v']],)),[''])
