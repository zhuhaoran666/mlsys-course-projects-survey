import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from ceilings_settings import ceilings

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(ceilings(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.toml'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(ceilings(request,config_path),answer)

    def test_regression_1(self):
        self.check_config('default=9\n[weeks]\n"3"=6\n"20"=7\n',20,7)

    def test_regression_2(self):
        self.check_config('default=2\n[weeks]\n"11"=4\n',10,2)
