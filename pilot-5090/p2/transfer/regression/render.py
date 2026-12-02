import unittest
from src.render import render
from src.profiles import settings


class Blind(unittest.TestCase):
    def test_cycle(self):
        cfg = {"defaults":{"delimiter":",","header":True,"missing":"?"}, "profiles":{"a":{"extends":"b"}, "b":{"extends":"a"}}}
        with self.assertRaises(ValueError):
            settings(cfg, "a", {})

    def test_custom_chain_and_isolation(self):
        cfg = {"defaults":{"delimiter":",","header":True,"missing":"?"}, "profiles":{"a":{"missing":"(none)"}, "b":{"extends":"a","delimiter":"|"}, "c":{"extends":"b","header":False}, "d":{"extends":"c"}}}
        self.assertEqual(settings(cfg,"d",{}), {"delimiter":"|","header":False,"missing":"(none)"})
        self.assertEqual(settings(cfg,"d",{"header":True,"missing":""}), {"delimiter":"|","header":True,"missing":""})
        self.assertEqual(cfg["profiles"]["d"], {"extends":"c"})
        with self.assertRaises(ValueError):
            settings(cfg, "else", {})

    def test_csv(self):
        self.assertEqual(render(["v"], [["x;y"], [None]], "compact", {"missing":""}), 'v\n"x;y"\n""\n')
        with self.assertRaises(ValueError):
            render(["only"], [[1,2]])
