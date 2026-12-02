import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from legacy_settings import legacy

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(legacy(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.json'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(legacy(request,config_path),answer)

    def test_regression_1(self):
        self.check_config({'decimal_mark': '/'},150,'1/50')

    def test_regression_2(self):
        self.check_config({'version': 1},0,'0.00')

    def test_regression_3(self):
        self.check_config({'version': 2, 'decimal_mark': ',', 'formatting': {}},-82,'-0.82')
