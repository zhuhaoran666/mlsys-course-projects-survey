import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from allow_day_settings import allow_day

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(allow_day(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.json'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(allow_day(request,config_path),answer)

    def test_regression_1(self):
        self.check_config({'days': ['Tuesday', 'sUN']},1,True)

    def test_regression_2(self):
        self.check_config({'days': ['Sunday']},6,True)

    def test_regression_3(self):
        self.check_config({'days': []},4,False)
