import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_rollup import rollup

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(rollup(*([('z', 10), ('z', 14), ('z', 2)],)),{'z': 6})

    def test_observable_2(self):
        self.assertEqual(rollup(*([],)),{})
