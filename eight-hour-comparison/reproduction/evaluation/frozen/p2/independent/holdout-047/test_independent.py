import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from aliases_settings import aliases

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(aliases(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.toml'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(aliases(request,config_path),answer)

    def test_regression_1(self):
        self.check_config('[aliases]\na="b"\nb="a"\n[targets]\nx="one"\n','a',None)

    def test_regression_2(self):
        self.check_config('[aliases]\nk="m"\nm="n"\nn="z"\n[targets]\nz="ok"\n','k','ok')

    def test_regression_3(self):
        self.check_config('[aliases]\n[targets]\n','missing',None)
