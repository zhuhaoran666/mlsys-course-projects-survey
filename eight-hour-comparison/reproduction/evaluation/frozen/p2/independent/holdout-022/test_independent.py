import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from order_fee_settings import order_fee

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(order_fee(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.json'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(order_fee(request,config_path),answer)

    def test_regression_1(self):
        self.check_config(None,['van', 4],505)

    def test_regression_2(self):
        self.check_config(None,['pickup', 3],70)

    def test_regression_3(self):
        self.check_config({'per_extra': 5, 'base': {'f': 1}},['f', 7],31)
