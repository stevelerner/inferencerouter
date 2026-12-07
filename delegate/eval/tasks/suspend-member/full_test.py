import unittest
from library import Library


class T(unittest.TestCase):
    def setUp(self):
        self.lib = lib = Library()
        lib.add_book("i", "Dune", "Herbert")
        lib.add_book("j", "Kim", "Kipling")
        for member, name in (("a", "Ann"), ("b", "Ben"), ("c", "Cat")):
            lib.add_member(member, name)

    def test_suspend(self):
        lib = self.lib
        lib.suspend("a")
        with self.assertRaises(PermissionError):
            lib.checkout("i", "a", 1)
        lib.reinstate("a")
        lib.reinstate("a")
        self.assertEqual(lib.checkout("i", "a", 1), 15)

    def test_refused_and_allowed(self):
        lib = self.lib
        lib.checkout("i", "a", 10)
        lib.suspend("a")
        lib.suspend("a")
        for call in (lambda: lib.checkout("j", "a", 11), lambda: lib.renew("i", "a", 11),
                     lambda: lib.place_hold("j", "a")):
            with self.assertRaises(PermissionError):
                call()
        self.assertEqual((lib.holds_of("a"), lib.due_date("i", "a")), ([], 24))
        lib.return_book("i", "a", 25)
        lib.pay_fine("a", 5)
        for call in (lambda: lib.suspend("nobody"), lambda: lib.reinstate("nobody")):
            with self.assertRaises(KeyError):
                call()

    def test_holds(self):
        lib = self.lib
        lib.place_hold("i", "b")
        lib.place_hold("i", "c")
        lib.suspend("b")
        self.assertEqual((lib.waiting_list("i"), lib.next_in_line("i"), lib.holds_of("b")), (["c"], "c", ["i"]))
        lib.reinstate("b")
        self.assertEqual((lib.waiting_list("i"), lib.next_in_line("i")), (["b", "c"], "b"))
        lib.suspend("b")
        lib.suspend("c")
        self.assertIsNone(lib.next_in_line("i"))
        lib.checkout("i", "a", 0)
        self.assertEqual(lib.renew("i", "a", 2), 16)
        lib.cancel_hold("i", "c")
        lib.reinstate("b")
        self.assertEqual(lib.waiting_list("i"), ["b"])
        with self.assertRaises(ValueError):
            lib.renew("i", "a", 3)

    def test_reports(self):
        lib = self.lib
        lib.place_hold("j", "b")
        self.assertEqual(lib.popular_books(1), ["j"])
        lib.suspend("b")
        self.assertEqual(lib.popular_books(1), ["i"])
        self.assertEqual(lib.active_members(), ["a", "c"])
        self.assertIs(lib.member_report("b")["suspended"], True)
        self.assertIs(lib.member_report("a")["suspended"], False)
        self.assertEqual(lib.export_members_csv(),
                         "id,name,fine,loans,suspended\na,Ann,0,0,no\nb,Ben,0,0,yes\nc,Cat,0,0,no")
