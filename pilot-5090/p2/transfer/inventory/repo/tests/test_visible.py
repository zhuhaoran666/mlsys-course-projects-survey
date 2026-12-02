import unittest
from src.endpoint import apply


class Public(unittest.TestCase):
    def test_shortage(self):
        events = [["receive","tea","A",4],["order",[["tea",2],["milk",1]]]]
        result = apply(events)
        self.assertFalse(result[-1]["ok"])
        self.assertEqual(result[-1]["lots"], {"tea":[["A",4]]})

    def test_success(self):
        result = apply([["receive","tea","A",4],["order",[["tea",3]]]])
        self.assertEqual(result[-1], {"ok":True, "lots":{"tea":[["A",1]]}, "used":[["tea","A",3]]})
