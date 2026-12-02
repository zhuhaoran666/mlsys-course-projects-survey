import unittest
from src.endpoint import apply, fulfill


class Blind(unittest.TestCase):
    def test_repeated_item_and_rollback(self):
        events = [["receive", "x", "b", 2], ["receive", "x", "a", 3],
                  ["order", [["x", 3], ["x", 3]]], ["order", [["x", 4]]]]
        rows = apply(events)
        self.assertEqual(rows[2], {"ok":False, "lots":{"x":[["b",2],["a",3]]}, "used":[]})
        self.assertEqual(rows[3], {"ok":True, "lots":{"x":[["a",1]]}, "used":[["x","b",2],["x","a",2]]})
        self.assertEqual(rows[0]["lots"], {"x":[["b",2]]})

    def test_underflow_on_second_line(self):
        stock = {"x":[["1",3]], "y":[["2",2]]}
        self.assertEqual(fulfill(stock, [["x",2],["y",3]]), (False, []))
        self.assertEqual(stock, {"x":[["1",3]], "y":[["2",2]]})
        self.assertEqual(fulfill(stock, []), (True, []))

    def test_validation_rolls_back(self):
        stock = {"x":[["1",3]]}
        with self.assertRaises(ValueError):
            fulfill(stock, [["x",1],["x",0]])
        self.assertEqual(stock, {"x":[["1",3]]})
