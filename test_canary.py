import unittest
from canary import evaluate


class Policy(unittest.TestCase):
    def decision(self, a, b, n=100000):
        return evaluate([("s", "base", n, a), ("s", "trial", n, b)])["decision"]

    def test_sparse(self):
        self.assertEqual(self.decision(0, 0, 30), "hold")

    def test_clear(self):
        self.assertEqual(self.decision(500, 500), "promote")

    def test_noisy(self):
        self.assertEqual(self.decision(500, 1000), "hold")

    def test_bad(self):
        self.assertEqual(self.decision(500, 3000), "rollback")

    def test_missing(self):
        self.assertEqual(evaluate([("s", "base", 20, 0)])["decision"], "hold")

    def test_local_regression(self):
        rows = [
            ("a", "base", 900000, 9000),
            ("a", "trial", 900000, 2700),
            ("b", "base", 100000, 1000),
            ("b", "trial", 100000, 4000),
        ]
        self.assertEqual(evaluate(rows)["decision"], "rollback")
        self.assertEqual(evaluate(rows), evaluate(reversed(rows)))

    def test_invalid(self):
        for rows in (
            [],
            [("s", "trial", 0, 0)],
            [("s", "trial", 2, 3)],
            [("s", "base", 1, 1)] * 2,
        ):
            with self.assertRaises(ValueError):
                evaluate(rows)

    def test_wilson_reference(self):
        from canary import bounds

        lo, hi = bounds(0, 100, 2)
        self.assertAlmostEqual(lo, 0)
        self.assertAlmostEqual(hi, 4 / 104)
        self.assertAlmostEqual(bounds(100, 100, 2)[0], 100 / 104)


class Report(unittest.TestCase):
    def test_label(self):
        from report import render

        html = render(evaluate([("<script>", "trial", 10, 0)]))
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
