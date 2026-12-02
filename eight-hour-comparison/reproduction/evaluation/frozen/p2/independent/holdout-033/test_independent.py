import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from pick_codec_settings import pick_codec

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(pick_codec(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.toml'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(pick_codec(request,config_path),answer)

    def test_regression_1(self):
        self.check_config('preferences=["a","b"]\n',['C', 'B'],'B')

    def test_regression_2(self):
        self.check_config('preferences=["X"]\n',['A'],None)

    def test_regression_3(self):
        self.check_config('preferences=["Z","V"]\n',['V', 'z'],'z')
