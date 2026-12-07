import copy, unittest
from signup import validate, ValidationError

GOOD = {"name": "Bo", "age": 13, "email": "Bo.X+y@Mail.Example.ORG", "tags": ["a", "b-2", "a", "c", "d", "e"]}


class H(unittest.TestCase):
    def errors(self, payload):
        with self.assertRaises(ValueError) as caught:
            validate(payload)
        self.assertIsInstance(caught.exception, ValidationError)
        return set(caught.exception.errors)

    def test_ok(self):
        payload = copy.deepcopy(GOOD)
        out = validate(payload)
        self.assertEqual(out, {"name": "Bo", "age": 13, "email": "Bo.X+y@mail.example.org",
                               "tags": ["a", "b-2", "c", "d", "e"]})
        self.assertEqual(payload, GOOD)
        tags = ["z"]
        self.assertIsNot(validate({**GOOD, "tags": tags})["tags"], tags)
        self.assertEqual(validate({**GOOD, "name": "  " + "n" * 40 + "  ", "age": 120})["name"], "n" * 40)

    def test_each_field(self):
        bad = {"name": ["", "   ", "n" * 41, 5, None], "age": [12, 121, True, 20.0, "20", None],
               "email": ["", "a", "@b.co", "a@", "a@b", "a@.b.co", "a@b.co.", "a@@b.co", "a@b@c.co", "a b@c.co",
                         "a@c.co\n", " a@c.co", 7, None],
               "tags": [None, "a", ("a",), [""], ["A"], ["a" * 21], ["a_b"], ["a\n"], ["é"], [1], [["a"]],
                        ["a", "b", "c", "d", "e", "f"]]}
        for field, values in bad.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assertEqual(self.errors({**GOOD, field: value}), {field})

    def test_all_at_once(self):
        self.assertEqual(self.errors({"admin": True}), {"admin", "name", "age", "email"})
        for payload in (None, [], "x", 3):
            self.assertEqual(self.errors(payload), {"_"})
