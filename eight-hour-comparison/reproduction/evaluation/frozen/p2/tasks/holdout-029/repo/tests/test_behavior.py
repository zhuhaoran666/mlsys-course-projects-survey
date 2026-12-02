import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_month_step import month_step

class Contract(unittest.TestCase):

    def test_observable_1(self):
        self.assertEqual(month_step(*('2023-12-31', 2)),'2024-02-29')

    def test_observable_2(self):
        self.assertEqual(month_step(*('2024-05-01', 1)),'2024-06-01')
