import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from curfew_settings import curfew

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(curfew(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.toml'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(curfew(request,config_path),answer)

    def test_regression_1(self):
        self.check_config('[windows]\nn=[22,1]\n',['n', 22],True)

    def test_regression_2(self):
        self.check_config('[windows]\nn=[22,1]\n',['n', 1],False)

    def test_regression_3(self):
        self.check_config('[windows]\na=[3,3]\n',['a', 3],False)
