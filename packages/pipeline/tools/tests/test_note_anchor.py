import json
import unittest

from tools.core import notes


class NoteAnchor(unittest.TestCase):
    def test_a_pin_keeps_its_node_only_with_a_place_on_it(self):
        full = notes.parse_detail(json.dumps({"node": "hand.L", "local": [0, 1, 2]}))
        self.assertEqual(full, {"node": "hand.L", "local": [0.0, 1.0, 2.0]})
        self.assertEqual(notes.parse_detail(json.dumps({"node": "hand.L"})), {})
        self.assertEqual(notes.parse_detail(json.dumps({"local": [0, 1, 2]})), {})


if __name__ == "__main__":
    unittest.main()
