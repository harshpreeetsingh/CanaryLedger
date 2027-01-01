import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from canary import bounds, evaluate, load_rows
from report import render

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "rollout.csv"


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
        lo, hi = bounds(0, 100, 2)
        self.assertAlmostEqual(lo, 0)
        self.assertAlmostEqual(hi, 4 / 104)
        self.assertAlmostEqual(bounds(100, 100, 2)[0], 100 / 104)

    def test_strips_segment_and_arm_whitespace(self):
        result = evaluate(
            [
                (" mobile ", " base ", 100000, 1000),
                ("mobile", "trial", 100000, 4000),
            ]
        )
        self.assertEqual(result["decision"], "rollback")
        self.assertEqual(result["segments"][0]["segment"], "mobile")

    def test_whitespace_does_not_hide_duplicate_arm(self):
        with self.assertRaises(ValueError):
            evaluate(
                [
                    ("mobile", "base", 100000, 1000),
                    (" mobile", "base", 100000, 1100),
                    ("mobile", "trial", 100000, 1000),
                ]
            )

    def test_rejects_non_integer_counts(self):
        for rows in (
            [("s", "base", 1000.5, 10), ("s", "trial", 1000, 10)],
            [("s", "base", True, 0), ("s", "trial", 1000, 10)],
            [("s", "base", "1_000", 10), ("s", "trial", 1000, 10)],
            [("s", "base", "+1000", 10), ("s", "trial", 1000, 10)],
            [("s", "base", "10.0", 10), ("s", "trial", 1000, 10)],
        ):
            with self.assertRaises(ValueError):
                evaluate(rows)

    def test_policy_validation(self):
        rows = [("s", "base", 1000, 10), ("s", "trial", 1000, 10)]
        for kwargs in (
            {"budget": 0},
            {"budget": 1},
            {"budget": float("nan")},
            {"budget": float("inf")},
            {"minimum": 0},
            {"minimum": 1.5},
            {"minimum": True},
        ):
            with self.assertRaises(ValueError):
                evaluate(rows, **kwargs)

    def test_records_policy_in_result(self):
        result = evaluate(
            [("s", "base", 1000, 10), ("s", "trial", 1000, 10)],
            budget=0.01,
            minimum=200,
        )
        self.assertEqual(result["budget_pp"], 1.0)
        self.assertEqual(result["minimum"], 200)

    def test_sample_rollout_matches_documented_decision(self):
        result = evaluate(load_rows(SAMPLE))
        documented = json.loads((ROOT / "decision.json").read_text(encoding="utf-8"))
        self.assertEqual(result, documented)


class CsvLoad(unittest.TestCase):
    def write(self, text):
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False, encoding="utf-8"
        )
        with handle:
            handle.write(text)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        return handle.name

    def test_header_whitespace_and_blank_lines(self):
        path = self.write(
            "segment, arm, requests, errors\n"
            "s,base,100000,500\n"
            "\n"
            "s,trial,100000,500\n"
        )
        result = evaluate(load_rows(path))
        self.assertEqual(result["decision"], "promote")

    def test_short_row(self):
        path = self.write("segment,arm,requests,errors\ns,base,100\n")
        with self.assertRaises(ValueError):
            load_rows(path)


class Report(unittest.TestCase):
    def test_label(self):
        html = render(evaluate([("<script>", "trial", 10, 0)]))
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)

    def test_attribute_and_quote_escaping(self):
        html = render(evaluate([('"><img src=x onerror=alert(1)>', "trial", 10, 0)]))
        self.assertNotIn("<img", html)
        self.assertIn("&quot;&gt;&lt;img src=x onerror=alert(1)&gt;", html)

    def test_includes_sample_floor(self):
        html = render(evaluate([("s", "base", 1000, 10), ("s", "trial", 1000, 10)]))
        self.assertIn("Sample floor: 500 requests per arm.", html)


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "canary.py"), *args],
            capture_output=True,
            text=True,
            cwd=ROOT,
            check=False,
        )

    def test_sample_rollback_exit(self):
        proc = self.run_cli(str(SAMPLE), "--budget", "0.005")
        self.assertEqual(proc.returncode, 4)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["decision"], "rollback")

    def test_html_keeps_exit_code(self):
        proc = self.run_cli(str(SAMPLE), "--html")
        self.assertEqual(proc.returncode, 4)
        self.assertIn("<!doctype html>", proc.stdout)
        self.assertIn("Roll back", proc.stdout)

    def test_invalid_input_exit(self):
        proc = self.run_cli("missing.csv")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("missing.csv", proc.stderr)

    def test_promote_exit(self):
        path = Path(tempfile.mkstemp(suffix=".csv")[1])
        self.addCleanup(lambda: path.unlink(missing_ok=True))
        path.write_text(
            "segment,arm,requests,errors\n"
            "s,base,100000,500\n"
            "s,trial,100000,500\n",
            encoding="utf-8",
        )
        proc = self.run_cli(str(path))
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout)["decision"], "promote")
