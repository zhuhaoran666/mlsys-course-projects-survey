import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from epochs_settings import epochs

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(epochs(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.json'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(epochs(request,config_path),answer)

    def test_regression_1(self):
        self.check_config(None,11,'early')

    def test_regression_2(self):
        self.check_config(None,12,'core')

    def test_regression_3(self):
        self.check_config({'timings': {'m': 0, 'n': 2}},2,'n')
