import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_settle import settle

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(settle(*(['-1.005', '2.675'],)),167)

    def test_regression_2(self):
        self.assertEqual(settle(*(['3.335', '0.005'],)),335)

    def test_regression_3(self):
        self.assertEqual(settle(*([],)),0)
