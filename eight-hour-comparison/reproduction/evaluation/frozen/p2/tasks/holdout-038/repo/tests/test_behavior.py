import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_settle import settle

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(settle(*(['1.005', '1.005'],)),202)

    def test_observable_2(self):
        self.assertEqual(settle(*(['2.40'],)),240)
