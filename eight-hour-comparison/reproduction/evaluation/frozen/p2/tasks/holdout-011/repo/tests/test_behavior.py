import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from stockroom import transfers

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(transfers(*({'x': 3}, [['x', 'y', 3]])),([True], {'x': 0, 'y': 3}))

    def test_observable_2(self):
        self.assertEqual(transfers(*({}, [['q', 'r', 4]])),([False], {}))
