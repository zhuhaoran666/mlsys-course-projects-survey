import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_local_hour import local_hour

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(local_hour(*([-1, 0, 60], 0)),[(0, 1), (1, 1), (23, 1)])

    def test_observable_2(self):
        self.assertEqual(local_hour(*([], 30)),[])
