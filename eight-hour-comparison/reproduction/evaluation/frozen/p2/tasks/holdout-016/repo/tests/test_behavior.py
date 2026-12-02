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

    def test_observable_1(self):
        self.check_config(None,-5,'-0,05')

    def test_observable_2(self):
        self.check_config({'version': 2, 'formatting': {'decimal': ':'}},123,'1:23')
