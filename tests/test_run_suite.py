"""run_suite.py misses no failure, and --all tells a dead suite from a passing one."""
import contextlib
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1] / "tools"
SPEC = importlib.util.spec_from_file_location("run_suite", TOOLS / "run_suite.py")
SUITE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SUITE)

SUITE_FILE = '''
import unittest
class Odd(unittest.TestCase):
    def test_doc(self):
        """A docstring."""
        self.fail("no")
    def test_fine(self):
        print("test_fine (x) ... FAIL")
    def test_sub(self):
        for i in range(3):
            with self.subTest(i=i):
                self.assertNotEqual(i, 1)
class Setup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raise ValueError("no addon")
    def test_never(self):
        pass
'''
PASS = [("test_x.T.test_a", "ok", ""), ("test_x.T.test_b", "ok", "")]
GONE = [("test_x.T.test_a", "ERROR", "FileNotFoundError: AutoBG_Timers.lua")]


class RunsEverySuite(unittest.TestCase):
    def run_file(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "test_x.py").write_text(text, encoding="utf-8")
            return SUITE.run(Path(tmp), "test*.py", tmp)

    def test_no_kind_of_failure_is_missed(self):
        # Until 2026-12-04 the report was read as text: a failing subtest or
        # setUpClass was in no line it knew, and the suite read "all pass".
        self.assertEqual(self.run_file(SUITE_FILE), [
            ("setUpClass (test_x.Setup)", "ERROR", "ValueError: no addon"),
            ("test_x.Odd.test_doc", "FAIL", "AssertionError: no"),
            ("test_x.Odd.test_fine", "ok", ""),
            ("test_x.Odd.test_sub (i=1)", "FAIL", "AssertionError: 1 == 1"),
        ])

    def test_a_run_that_stops_or_cannot_import_fails(self):
        stopped = self.run_file("import os, unittest\nclass T(unittest.TestCase):\n def test_a(self): os._exit(3)\n")
        self.assertEqual(stopped, [("the run stopped", "ERROR", "exit code 3")])
        missing = self.run_file("import nowhere_at_all\n")
        self.assertEqual([(outcome, why) for _, outcome, why in missing],
                         [("ERROR", "ModuleNotFoundError: No module named 'nowhere_at_all'")])

    def test_verdicts(self):
        self.assertEqual(SUITE.verdict(PASS), (True, "2 passed"))
        self.assertEqual(SUITE.verdict(PASS + GONE), (False, "1 of 3 failed"))
        self.assertEqual(SUITE.verdict(GONE), (False, "all 1 failed: does the suite test code that is gone?"))
        self.assertEqual(SUITE.verdict([]), (False, "no tests ran"))

    def test_a_suite_with_no_addon_or_with_every_test_failing_is_named(self):
        # The five suites of the addons before their rebuilds: EasyPoisons had no
        # addon any more, the old AutoBG suite failed every test (2026-11-25).
        with tempfile.TemporaryDirectory() as tmp:
            regressions, addons = Path(tmp) / "regressions", Path(tmp) / "AddOns"
            for suite in ("Bags", "EasyPoisons", "AutoBG", "ErrorLog"):
                (regressions / suite).mkdir(parents=True)
                (regressions / suite / "test_x.py").write_text("", encoding="utf-8")
            for addon in ("Bags", "AutoBG", "!ErrorLog"):
                (addons / addon).mkdir(parents=True)
                (addons / addon / "X.toc").write_text("## Interface: 11200\n", encoding="utf-8")
            (regressions / "__pycache__").mkdir()          # no test files: not a suite
            outputs = {"Bags": PASS, "AutoBG": GONE, "ErrorLog": PASS}
            seen = {}

            def run(suite, pattern, addon_root):
                seen[suite.name] = addon_root.name
                return outputs[suite.name]
            with mock.patch.object(SUITE, "run", side_effect=run), mock.patch.object(SUITE, "KnownAPI"), \
                    contextlib.redirect_stdout(io.StringIO()) as printed:
                code = SUITE.run_all(addons, regressions)
        self.assertEqual(code, 1)
        self.assertEqual(seen, {"Bags": "Bags", "AutoBG": "AutoBG", "ErrorLog": "!ErrorLog"})
        lines = printed.getvalue().splitlines()
        self.assertIn("EasyPoisons  no installed addon: the suite tests nothing", lines)
        self.assertIn("AutoBG       all 1 failed: does the suite test code that is gone?, 0 lint errors, 0 warnings", lines)
        self.assertIn("ErrorLog     2 passed, 0 lint errors, 0 warnings", lines)
        self.assertEqual(lines[-1], "4 suites, 2 not passing: AutoBG, EasyPoisons.")

    def test_a_check_lints_and_runs_the_tests_on_the_addon_it_is_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            addon, suite = Path(tmp) / "Demo", Path(tmp) / "suite"
            addon.mkdir()
            suite.mkdir()
            (addon / "Demo.toc").write_text("## Interface: 11200\nCore.lua\n", encoding="utf-8")
            (addon / "Core.lua").write_text("return 1\n", encoding="utf-8")
            (suite / "test_x.py").write_text(
                "import os, unittest\nclass T(unittest.TestCase):\n def test_x(self):\n"
                "  self.assertIn('return 1', open(os.environ['VANILLAFORGE_ADDON_ROOT'] + '/Core.lua').read())\n",
                encoding="utf-8")
            known = mock.MagicMock(loaded=True)
            self.assertEqual(SUITE.check(addon, suite, known), (True, "1 passed, 0 lint errors, 0 warnings", []))
            (addon / "Core.lua").write_text("return )\n", encoding="utf-8")
            fine, line, wrong = SUITE.check(addon, suite, known)
            self.assertEqual((fine, line), (False, "all 1 failed: does the suite test code that is gone?, "
                                                   "1 lint errors, 0 warnings"))
            self.assertTrue(wrong[0].startswith("Core.lua:1 SYNTAX"))
            self.assertTrue(wrong[1].startswith("test_x.T.test_x\n      AssertionError"))
            self.assertEqual(SUITE.check(addon, None, known)[1], "no suite, 1 lint errors, 0 warnings")


if __name__ == "__main__":
    unittest.main()
