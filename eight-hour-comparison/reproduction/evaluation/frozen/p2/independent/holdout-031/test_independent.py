import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from wire import packets

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(packets(*(['', '03', '0102', '0300', '02ff'],)),['010203', ''])

    def test_regression_2(self):
        self.assertEqual(packets(*(['01ab01cd'],)),['ab', 'cd'])
