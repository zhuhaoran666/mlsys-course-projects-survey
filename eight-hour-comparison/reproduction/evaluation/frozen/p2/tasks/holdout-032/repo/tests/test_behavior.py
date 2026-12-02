import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_records import records

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(records(*([('a', 3, 'p'), ('a', 3, 'q')],)),['p'])

    def test_observable_2(self):
        self.assertEqual(records(*([('b', 1, 'old'), ('b', 2, 'new')],)),['new'])
