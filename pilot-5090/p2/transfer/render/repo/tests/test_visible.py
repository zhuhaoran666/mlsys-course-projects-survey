import unittest
from src.render import render


class Public(unittest.TestCase):
    def test_three_level_profile(self):
        self.assertEqual(render(["a","b"], [[1,None]], "archive"), "1;-\n")

    def test_disable_header(self):
        self.assertEqual(render(["a"], [[2]], overrides={"header":False}), "2\n")

    def test_default(self):
        self.assertEqual(render(["a"], [[None]]), "a\nNA\n")
