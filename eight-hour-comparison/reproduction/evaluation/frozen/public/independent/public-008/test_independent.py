import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_008 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve(-4),-12)
    def test_examples_1(self):
        self.assertEqual(solve(0),0)
    def test_examples_2(self):
        self.assertEqual(solve(11),33)
    def test_reload(self):
        path=Path(__file__).resolve().parents[1]/'config/settings.json'
        blob=path.read_text()
        config=json.loads(blob)
        self.assertIs(type(config['multiplier']),int)
        self.assertEqual(config['multiplier'],3)
        try:
            config['multiplier']=7
            path.write_text(json.dumps(config))
            self.assertEqual(solve(-3),-21)
        finally:
            path.write_text(blob)
