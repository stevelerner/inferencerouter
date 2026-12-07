import unittest
from signup import validate, ValidationError

BASE = {"name": "Cy", "age": 40, "email": "cy@host.net"}


class T(unittest.TestCase):
    def errors(self, payload):
        with self.assertRaises(ValidationError) as caught:
            validate(payload)
        self.assertIsInstance(caught.exception, ValueError)
        return set(caught.exception.errors)

    def test_ok(self):
        out = validate({"name": " Ann ", "age": 30, "email": "Ann@Example.COM"})
        self.assertEqual(out, {"name": "Ann", "age": 30, "email": "Ann@example.com", "tags": []})

    def test_empty(self):
        self.assertEqual(self.errors({}), {"name", "age", "email"})

    def test_not_a_dict_and_unknown(self):
        self.assertEqual(self.errors(["name"]), {"_"})
        self.assertEqual(self.errors({**BASE, "role": "x", "id": 1}), {"role", "id"})

    def test_name_and_age(self):
        for name in ("", " \t ", "x" * 41, 9):
            self.assertEqual(self.errors({**BASE, "name": name}), {"name"}, name)
        for age in (0, 12, 121, False, True, 30.5, "30"):
            self.assertEqual(self.errors({**BASE, "age": age}), {"age"}, age)
        self.assertEqual(validate({**BASE, "name": "x" * 40, "age": 120})["age"], 120)

    def test_email(self):
        for email in ("plain", "@x.io", "u@", "u@host", "u@.host.io", "u@host.io.", "u@@x.io", "u@x@y.io",
                      "u v@x.io", "u@x.io ", "u@x\t.io", 1):
            self.assertEqual(self.errors({**BASE, "email": email}), {"email"}, email)

    def test_tags(self):
        for tags in (None, "x", {"x"}, ["x", ""], ["Up"], ["y" * 21], ["sp ace"], ["x\n"], ["ß"], [2],
                     ["1", "2", "3", "4", "5", "6"]):
            self.assertEqual(self.errors({**BASE, "tags": tags}), {"tags"}, tags)
        given = ["q", "q", "r-1", "s", "t", "u", "q"]
        out = validate({**BASE, "tags": given})
        self.assertEqual(out["tags"], ["q", "r-1", "s", "t", "u"])
        self.assertEqual(len(given), 7)
        self.assertIsNot(out["tags"], given)
