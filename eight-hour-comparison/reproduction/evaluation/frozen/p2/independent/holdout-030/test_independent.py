import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from profiles_settings import profiles

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(profiles(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.json'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(profiles(request,config_path),answer)

    def test_regression_1(self):
        self.check_config({'base': {'s': {'x': 1, 'y': 2}}, 'profiles': {'p': {'s': {'x': 0}}}},['p', 's', 'y'],2)

    def test_regression_2(self):
        self.check_config({'base': {}, 'profiles': {}},['p', 's', 'x'],None)
