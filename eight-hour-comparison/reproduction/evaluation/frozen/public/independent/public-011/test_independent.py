import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_011 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve(33),6)
    def test_examples_1(self):
        self.assertEqual(solve(-4),-4)
    def test_examples_2(self):
        self.assertEqual(solve(6),6)
    def test_reload(self):
        path=Path(__file__).resolve().parents[1]/'config/settings.json'
        blob=path.read_text()
        config=json.loads(blob)
        self.assertIs(type(config['maximum']),int)
        self.assertEqual(config['maximum'],6)
        try:
            config['maximum']=9
            path.write_text(json.dumps(config))
            self.assertEqual(solve(12),9)
        finally:
            path.write_text(blob)
