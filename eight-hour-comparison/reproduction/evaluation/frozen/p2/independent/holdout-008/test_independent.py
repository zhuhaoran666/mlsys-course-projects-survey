import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from flags_settings import flags

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(flags(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.json'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(flags(request,config_path),answer)

    def test_regression_1(self):
        self.check_config(None,['done', 'x', 'done'],'D|?|D')

    def test_regression_2(self):
        self.check_config(None,[],'')

    def test_regression_3(self):
        self.check_config({'separator': ';', 'codes': {'done': 'Y'}},['done', 'late'],'Y;?')
