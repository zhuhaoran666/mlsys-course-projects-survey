import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from postal import mailbag

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(mailbag(*([['send', 'p', 1, 'east'], ['cancel', 'p', 4], ['send', 'p', 3, 'west']],)),{})

    def test_observable_2(self):
        self.assertEqual(mailbag(*([['send', 'x', 2, 'u']],)),{'x': 'u'})
