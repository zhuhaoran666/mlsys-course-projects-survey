import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from tools_month_step import month_step

class Contract(unittest.TestCase):

    def test_regression_1(self):
        self.assertEqual(month_step(*('2024-12-31', 2)),'2025-02-28')

    def test_regression_2(self):
        self.assertEqual(month_step(*('2024-03-31', -1)),'2024-02-29')

    def test_regression_3(self):
        self.assertEqual(month_step(*('2020-02-29', 12)),'2021-02-28')
