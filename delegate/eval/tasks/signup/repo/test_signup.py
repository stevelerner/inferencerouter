import unittest
from signup import validate, ValidationError


class T(unittest.TestCase):
    def test_ok(self):
        out = validate({"name": " Ann ", "age": 30, "email": "Ann@Example.COM"})
        self.assertEqual(out, {"name": "Ann", "age": 30, "email": "Ann@example.com", "tags": []})

    def test_bad(self):
        with self.assertRaises(ValidationError):
            validate({})
