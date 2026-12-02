import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_local_hour import local_hour

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(local_hour(*([-62, 1439, 1440], 1)),[(0, 2), (22, 1)])

    def test_regression_2(self):
        self.assertEqual(local_hour(*([0, 20], -30)),[(23, 2)])
