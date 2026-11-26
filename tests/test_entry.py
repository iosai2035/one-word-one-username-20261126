"""Tests for the Handle Profiler entry (main.py).

Stdlib unittest only. No network, no randomness, no secrets.

Run from the repository root:

    python3 -m unittest discover -s tests -v
"""

import os
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(REPO, "main.py")

sys.path.insert(0, REPO)

import main as profiler  # noqa: E402


def run_main(output_dir):
    """Run main.py once with OUTPUT_DIR pointed at a temp directory."""
    env = dict(os.environ, OUTPUT_DIR=output_dir)
    return subprocess.run(
        [sys.executable, MAIN],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


class TestEntryFile(unittest.TestCase):
    def test_entry_is_exactly_the_handle(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = run_main(tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            path = os.path.join(tmp, "entry.txt")
            with open(path, "rb") as fh:
                data = fh.read()
            self.assertEqual(data, b"iosai2035")
            self.assertEqual(len(data), 9)

    def test_entry_has_no_trailing_newline(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_main(tmp)
            with open(os.path.join(tmp, "entry.txt"), "rb") as fh:
                data = fh.read()
            self.assertFalse(data.endswith(b"\n"))
            self.assertFalse(data.endswith(b"\r"))

    def test_deterministic_across_runs(self):
        """Two runs must produce byte-identical entry.txt."""
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            run_main(first)
            run_main(second)
            with open(os.path.join(first, "entry.txt"), "rb") as fh:
                first_bytes = fh.read()
            with open(os.path.join(second, "entry.txt"), "rb") as fh:
                second_bytes = fh.read()
            self.assertEqual(first_bytes, second_bytes)

    def test_report_printed_to_stdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = run_main(tmp)
            self.assertIn("iosai2035", proc.stdout)
            self.assertIn("5/5 criteria", proc.stdout)
            self.assertIn("Entry written to", proc.stdout)

    def test_output_dir_created_when_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            nested = os.path.join(tmp, "a", "b")
            self.assertFalse(os.path.exists(nested))
            proc = run_main(nested)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(os.path.isfile(os.path.join(nested, "entry.txt")))


class TestGate(unittest.TestCase):
    def test_handle_passes_gate(self):
        ok, failures = profiler.check_gate("iosai2035")
        self.assertTrue(ok)
        self.assertEqual(failures, [])

    def test_empty_fails(self):
        ok, _ = profiler.check_gate("")
        self.assertFalse(ok)

    def test_whitespace_only_fails(self):
        ok, failures = profiler.check_gate("   ")
        self.assertFalse(ok)
        self.assertIn("only whitespace", failures)

    def test_spaces_fail(self):
        ok, failures = profiler.check_gate("one word here")
        self.assertFalse(ok)
        self.assertIn("not a single word", failures)

    def test_too_long_fails(self):
        ok, failures = profiler.check_gate("a" * 31)
        self.assertFalse(ok)
        self.assertTrue(any("length" in f for f in failures))

    def test_exactly_30_chars_passes(self):
        ok, _ = profiler.check_gate("a" * 30)
        self.assertTrue(ok)

    def test_control_character_fails(self):
        ok, failures = profiler.check_gate("ios\x01ai2035")
        self.assertFalse(ok)
        self.assertIn("contains control characters", failures)


class TestScoring(unittest.TestCase):
    def test_length_band_sweet_spot(self):
        ok, _ = profiler.check_length_band("iosai2035")
        self.assertTrue(ok)
        ok, _ = profiler.check_length_band("ab")
        self.assertFalse(ok)
        ok, _ = profiler.check_length_band("a" * 20)
        self.assertFalse(ok)

    def test_radio_test(self):
        ok, _ = profiler.check_radio_test("iosai2035")
        self.assertTrue(ok)
        ok, _ = profiler.check_radio_test("iOS_AI-2035")
        self.assertFalse(ok)
        ok, _ = profiler.check_radio_test("hello world")
        self.assertFalse(ok)

    def test_single_idea(self):
        ok, _ = profiler.check_single_idea("iosai2035")
        self.assertTrue(ok)
        ok, _ = profiler.check_single_idea("xqvztplm")
        self.assertFalse(ok)

    def test_digits_year_like_passes(self):
        ok, _ = profiler.check_digits("iosai2035")
        self.assertTrue(ok)
        ok, _ = profiler.check_digits("user123")
        self.assertFalse(ok)
        ok, _ = profiler.check_digits("nodigits")
        self.assertTrue(ok)

    def test_pronounceable(self):
        ok, _ = profiler.check_pronounceable("iosai2035")
        self.assertTrue(ok)
        ok, _ = profiler.check_pronounceable("xqz9")
        self.assertFalse(ok)
        ok, _ = profiler.check_pronounceable("bcdfghjk")
        self.assertFalse(ok)

    def test_profile_full_pass(self):
        result = profiler.profile("iosai2035")
        self.assertTrue(result["gate_ok"])
        self.assertEqual(result["length"], 9)
        self.assertEqual(result["criteria_passed"], result["criteria_total"])
        self.assertEqual(result["checks_passed"], result["checks_total"])

    def test_profile_bad_handle_fails(self):
        result = profiler.profile("two words")
        self.assertFalse(result["gate_ok"])
        self.assertLess(result["criteria_passed"], result["criteria_total"])

    def test_report_mentions_every_criterion(self):
        text = profiler.report(profiler.profile("iosai2035"))
        for name, _, _ in profiler.CRITERIA:
            self.assertIn(name.split(". ", 1)[1][:20], text)


class TestNoForbiddenImports(unittest.TestCase):
    """Static guard: the entry must stay stdlib-only, offline, deterministic."""

    def test_only_safe_stdlib_imports(self):
        import ast

        with open(MAIN, "r", encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        forbidden = {
            "socket", "urllib", "http", "requests", "random", "secrets",
            "subprocess", "time", "datetime",
        }
        self.assertEqual(imported & forbidden, set())
        self.assertTrue(imported.issubset({"os", "re", "sys", "__future__"}))

    def test_entry_decodes_as_utf8_single_word(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_main(tmp)
            with open(os.path.join(tmp, "entry.txt"), "rb") as fh:
                data = fh.read()
            text = data.decode("utf-8")
            self.assertEqual(len(text), 9)
            self.assertEqual(len(text.split()), 1)


if __name__ == "__main__":
    unittest.main()
