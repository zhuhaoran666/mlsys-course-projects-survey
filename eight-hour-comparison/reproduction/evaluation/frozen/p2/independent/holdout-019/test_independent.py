import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from blueprint_settings import blueprint

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(blueprint(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.json'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(blueprint(request,config_path),answer)

    def test_regression_1(self):
        self.check_config({'defaults': {'a': 'X'}, 'templates': {'f': '[{a}]'}},['f', {'a': ''}],'[]')

    def test_regression_2(self):
        self.check_config({'defaults': {}, 'templates': {'q': '{n}/{n}'}},['q', {'n': '7'}],'7/7')
