import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from currency_settings import currency

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(currency(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.json'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(currency(request,config_path),answer)

    def test_regression_1(self):
        self.check_config({'rates': {'t': 5}, 'default_percent': 12},['q', 103],12)

    def test_regression_2(self):
        self.check_config({'rates': {'t': 5}, 'default_percent': 12},['t', -199],-9)
