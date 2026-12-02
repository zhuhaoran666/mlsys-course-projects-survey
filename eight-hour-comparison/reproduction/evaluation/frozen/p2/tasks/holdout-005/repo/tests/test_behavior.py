import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from titles_settings import titles

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(titles(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.json'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(titles(request,config_path),answer)

    def test_observable_1(self):
        self.check_config(None,['archive', 'Ada', 'Jones'],'Jones, Ada')

    def test_observable_2(self):
        self.check_config(None,['caption', 'Ian', 'Wu'],'Ian Wu')
