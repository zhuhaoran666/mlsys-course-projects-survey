import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_unpack import unpack

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(unpack(*('1, 2-0,,6-6',)),[1, 2, 0, 6])

    def test_regression_2(self):
        self.assertEqual(unpack(*('',)),[])

    def test_regression_3(self):
        self.assertEqual(unpack(*('7-6,6-5',)),[7, 6, 5])
