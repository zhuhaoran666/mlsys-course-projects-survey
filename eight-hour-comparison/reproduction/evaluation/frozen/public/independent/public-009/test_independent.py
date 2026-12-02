import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from repair_009 import solve
class PublicRegression(unittest.TestCase):
    def test_examples_0(self):
        self.assertEqual(solve(-7),-3)
    def test_examples_1(self):
        self.assertEqual(solve(0),4)
    def test_examples_2(self):
        self.assertEqual(solve(14),18)
    def test_reload(self):
        path=Path(__file__).resolve().parents[1]/'config/settings.json'
        blob=path.read_text()
        config=json.loads(blob)
        self.assertIs(type(config['offset']),int)
        self.assertEqual(config['offset'],4)
        try:
            config['offset']=9
            path.write_text(json.dumps(config))
            self.assertEqual(solve(2),11)
        finally:
            path.write_text(blob)
