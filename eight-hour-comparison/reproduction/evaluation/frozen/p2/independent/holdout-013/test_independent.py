import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from interval_settings import interval

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(interval(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.toml'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(interval(request,config_path),answer)

    def test_regression_1(self):
        self.check_config('fallback="5ms"\n[timeouts]\na="7m"\n','b',5)

    def test_regression_2(self):
        self.check_config('fallback="2m"\n[timeouts]\na="8s"\n','a',8000)
