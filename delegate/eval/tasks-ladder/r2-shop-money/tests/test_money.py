import unittest

from shop.errors import ShopError
from shop.money import Money


class MoneyTest(unittest.TestCase):
    def test_value_type(self):
        self.assertEqual(Money(120), Money(120, "USD"))
        self.assertNotEqual(Money(120, "USD"), Money(120, "EUR"))
        self.assertEqual(len({Money(5), Money(5), Money(6)}), 2)
        with self.assertRaises(Exception):
            Money(5).cents = 6

    def test_arithmetic(self):
        self.assertEqual(Money(120) + Money(95), Money(215))
        self.assertEqual(Money(120) - Money(200), Money(-80))
        self.assertEqual(Money(120) * 3, Money(360))
        self.assertEqual(3 * Money(120), Money(360))
        self.assertEqual(sum([Money(1), Money(2)], Money.zero()), Money(3))
        self.assertEqual(Money.zero("EUR"), Money(0, "EUR"))

    def test_mixing_currencies_raises(self):
        with self.assertRaises(ShopError):
            Money(1, "USD") + Money(1, "EUR")
        with self.assertRaises(ShopError):
            Money(1, "USD") < Money(2, "EUR")

    def test_compare(self):
        self.assertTrue(Money(1) < Money(2) <= Money(2))
        self.assertEqual(min(Money(500), Money(399)), Money(399))

    def test_validation(self):
        for bad in [(1.5,), ("12",), (True,), (1, "usd"), (1, "US"), (1, "")]:
            with self.assertRaises(ShopError, msg=bad):
                Money(*bad)

    def test_percent_rounds_half_up(self):
        self.assertEqual(Money(399).percent(10), Money(40))        # 39.9
        self.assertEqual(Money(250).percent("1"), Money(3))        # 2.5
        self.assertEqual(Money(1000).percent("8.25"), Money(83))   # 82.5

    def test_str(self):
        self.assertEqual(str(Money(399)), "3.99")
        self.assertEqual(str(Money(5)), "0.05")
        self.assertEqual(str(Money(0)), "0.00")
        self.assertEqual(str(Money(-40)), "-0.40")
