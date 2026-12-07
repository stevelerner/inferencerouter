import unittest
from library import Library


class H(unittest.TestCase):
    def setUp(self):
        self.lib = lib = Library()
        lib.add_book("x", "Emma", "Austen")
        lib.add_book("y", "Ulysses", "Joyce", 2)
        for member in "pqr":
            lib.add_member(member, member.upper())

    def test_refused_actions(self):
        lib = self.lib
        lib.checkout("x", "p", 0)
        lib.suspend("p")
        lib.suspend("p")
        for call in (lambda: lib.checkout("y", "p", 1), lambda: lib.renew("x", "p", 1),
                     lambda: lib.place_hold("y", "p")):
            with self.assertRaises(PermissionError):
                call()
        self.assertEqual((lib.loans_of("p"), lib.holds_of("p"), lib.due_date("x", "p")), (["x"], [], 14))
        self.assertEqual(lib.return_book("x", "p", 16), 2)
        lib.pay_fine("p", 10)
        self.assertEqual(lib.fine("p"), 0)

    def test_holds_skipped_and_restored(self):
        lib = self.lib
        lib.checkout("x", "p", 0)
        lib.place_hold("x", "q")
        lib.suspend("q")
        self.assertEqual((lib.waiting_list("x"), lib.holds_of("q")), ([], ["x"]))
        self.assertEqual(lib.renew("x", "p", 1), 15)
        lib.place_hold("x", "r")
        lib.return_book("x", "p", 2)
        self.assertEqual(lib.next_in_line("x"), "r")
        lib.reinstate("q")
        self.assertEqual((lib.waiting_list("x"), lib.next_in_line("x")), (["q", "r"], "q"))
        lib.suspend("q")
        lib.checkout("x", "r", 3)
        lib.reinstate("q")
        self.assertEqual(lib.waiting_list("x"), ["q"])

    def test_walk_in_ignores_suspended_hold(self):
        lib = self.lib
        lib.place_hold("x", "q")
        lib.suspend("q")
        self.assertIsNone(lib.next_in_line("x"))
        lib.checkout("x", "p", 0)
        lib.cancel_hold("x", "q")
        self.assertEqual(lib.holds_of("q"), [])

    def test_reports(self):
        lib = self.lib
        lib.place_hold("y", "q")
        lib.checkout("x", "p", 0)
        lib.suspend("q")
        self.assertEqual(lib.popular_books(1), ["x"])
        self.assertEqual(lib.active_members(), ["p", "r"])
        self.assertIs(lib.member_report("q")["suspended"], True)
        self.assertIs(lib.member_report("p")["suspended"], False)
        self.assertEqual(lib.export_members_csv().splitlines()[:3],
                         ["id,name,fine,loans,suspended", "p,P,0,1,no", "q,Q,0,0,yes"])
        for call in (lambda: lib.suspend("zz"), lambda: lib.reinstate("zz")):
            with self.assertRaises(KeyError):
                call()
        lib.reinstate("p")
