import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_010 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve(-77),-5)
    def test_examples_1(self):
        self.assertEqual(solve(0),0)
    def test_examples_2(self):
        self.assertEqual(solve(-5),-5)
    def test_reload(self):
        path=Path(__file__).resolve().parents[1]/'config/settings.json'
        blob=path.read_text()
        config=json.loads(blob)
        self.assertIs(type(config['minimum']),int)
        self.assertEqual(config['minimum'],-5)
        try:
            config['minimum']=-10
            path.write_text(json.dumps(config))
            self.assertEqual(solve(-7),-7)
        finally:
            path.write_text(blob)
