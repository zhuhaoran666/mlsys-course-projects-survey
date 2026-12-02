import json
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from ladder_settings import ladder

class Contract(unittest.TestCase):
    def check_config(self, custom, request, answer):
        if custom is None:
            self.assertEqual(ladder(request), answer)
            return
        with tempfile.TemporaryDirectory() as folder:
            config_path=Path(folder)/'settings.json'
            text=json.dumps(custom) if isinstance(custom,dict) else custom
            config_path.write_text(text)
            self.assertEqual(ladder(request,config_path),answer)

    def test_regression_1(self):
        self.check_config({'tiers': [[5, 3], [0, 9], [2, 6]]},5,3)

    def test_regression_2(self):
        self.check_config({'tiers': [[5, 3], [0, 9], [2, 6]]},1,9)

    def test_regression_3(self):
        self.check_config({'tiers': [[2, 7], [0, 8]]},2,7)
