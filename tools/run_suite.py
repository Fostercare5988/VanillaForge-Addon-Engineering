#!/usr/bin/env python3
"""Check an addon: lint it and run its regression suite, or some of its files.

    python -B tools/run_suite.py Tweaks                        # lint and the whole suite
    python -B tools/run_suite.py Tweaks "test_saved_keys*.py"  # some files
    python -B tools/run_suite.py Tweaks test_x.py --old HEAD~1  # prove they fail before
    python -B tools/run_suite.py --all                         # every addon, one line each

It prints what is wrong and one line that sums up. The addon is read from the AddOns
folder in .private/workspace.json, or from --folder (a rebuild that is not installed);
the tests from regressions/<Addon>, which see the addon through
VANILLAFORGE_ADDON_ROOT. An addon without a suite is only linted.

--all checks every installed addon that has a suite, after a change to the kit
(regressions/wowkit.py, wowlua.py) or to a tool. A suite with no
installed addon, or whose every test fails, tests code that is gone: five such
suites (the addons before their rebuilds) sat in regressions/ for days and were
still being edited (2026-11-25).

--old runs the same tests against the addon as it was at that commit, unpacked
with `git archive` into a temporary folder. Never stash for this: with
core.autocrlf a stash and pop can turn an LF file to CRLF. A new test for a bug
must fail there and pass now (VANILLAFORGE.md section 5). The report gives each
test's first error line, so a failure of the test's own setup (a helper that
slices at a comment the old code lacks) is told apart from the bug it pins.
Exit code: 0 when every test passes (now), or when every test fails (--old).
"""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True
import argparse
import io
import json
import os
import re
import subprocess
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGRESSIONS = ROOT / "regressions"
WORKSPACE = ROOT / ".private" / "workspace.json"
sys.path.insert(0, str(ROOT / "tools"))
from known_api import KnownAPI  # noqa: E402
from lint import lint  # noqa: E402

# Run in a process of its own: it prints unittest's own record, not its report.
CHILD = """
import json, sys, unittest
found = []
class Result(unittest.TestResult):
    def addSuccess(self, test):
        found.append((test.id(), "ok", ""))
result = Result()
unittest.defaultTestLoader.discover(sys.argv[1], sys.argv[2]).run(result)
for outcome, tests in (("FAIL", result.failures), ("ERROR", result.errors), ("skip", result.skipped)):
    found += [(test.id(), outcome, why) for test, why in tests]
print()
print(json.dumps(found))
"""
ERROR_LINE = re.compile(r"^[\w.]*(?:Error|Exception)\b.*", re.M)


def addons_folder():
    if WORKSPACE.is_file():
        return Path(json.loads(WORKSPACE.read_text("utf-8"))["addons"])
    raise SystemExit("No AddOns folder: write .private/workspace.json or pass --folder")


def unpack(addon_dir, rev, into):
    """The addon's tree at `rev`, extracted into `into` (bytes as committed)."""
    data = subprocess.run(["git", "-C", str(addon_dir), "archive", "--format=tar", rev],
                          capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(into, filter="data")


def run(suite, pattern, addon_root):
    """[(test, outcome, its error line)]. A run that stops before its end is an ERROR."""
    env = os.environ.copy()
    env["VANILLAFORGE_ADDON_ROOT"] = str(addon_root)
    env["PYTHONPATH"] = os.pathsep.join([str(REGRESSIONS), str(suite)] +
                                        ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    done = subprocess.run([sys.executable, "-B", "-c", CHILD, str(suite), pattern],
                          cwd=REGRESSIONS, capture_output=True, text=True, errors="replace", env=env)
    if done.returncode:
        return [("the run stopped", "ERROR", (done.stderr.strip() or "exit code %d" % done.returncode)[-200:])]
    return sorted((test, outcome, (ERROR_LINE.findall(why) or [why])[-1].strip()[:200])
                  for test, outcome, why in json.loads(done.stdout.splitlines()[-1]))


def suites(regressions=REGRESSIONS):
    """Every suite: a folder of regressions/ with test files."""
    return sorted(p for p in regressions.iterdir() if p.is_dir() and any(p.glob("test_*.py")))


def installed(name, folder):
    """The installed folder a suite tests. A suite drops the folder's load-order
    "!" (regressions/ErrorLog runs !ErrorLog)."""
    for candidate in (folder / name, folder / ("!" + name.lstrip("!"))):
        if candidate.is_dir():
            return candidate
    return None


def verdict(found):
    """(fine?, one line) for a suite's results."""
    failed = sum(1 for _, outcome, _ in found if outcome in ("FAIL", "ERROR"))
    if not found:
        return False, "no tests ran"
    if failed == len(found):
        return False, "all %d failed: does the suite test code that is gone?" % failed
    if failed:
        return False, "%d of %d failed" % (failed, len(found))
    return True, "%d passed" % len(found)


def check(folder, suite, known):
    """(fine?, one line, what is wrong) for an addon folder and its suite (or None)."""
    errors, warnings = lint(folder, known)
    found = run(suite, "test*.py", folder) if suite else []
    fine, tests = verdict(found) if suite else (True, "no suite")
    wrong = errors + warnings + ["%s\n      %s" % (key, why) for key, outcome, why in found if outcome in ("FAIL", "ERROR")]
    line = "%s, %d lint errors, %d warnings%s" % (tests, len(errors), len(warnings),
                                                  "" if known.loaded else ", API names not checked (no doc copies)")
    return fine and not errors, line, wrong


def run_all(folder, regressions=REGRESSIONS):
    """Every suite against its installed addon, side by side; 0 when all is well."""
    rows, jobs, known = {}, {}, KnownAPI()
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 4)) as pool:
        for suite in suites(regressions):
            addon = installed(suite.name, folder)
            if addon is None:
                rows[suite.name] = (False, "no installed addon: the suite tests nothing")
            else:
                jobs[suite.name] = pool.submit(check, addon, suite, known)
        for name, job in jobs.items():
            rows[name] = job.result()[:2]
    width = max(map(len, rows), default=0)
    for name in sorted(rows):
        print("%-*s  %s" % (width, name, rows[name][1]))
    bad = [name for name, (ok, _) in rows.items() if not ok]
    print("%d suites, %s." % (len(rows), "all pass" if not bad else "%d not passing: %s" % (len(bad), ", ".join(sorted(bad)))))
    return 1 if bad else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("addon", nargs="?", help="the addon's folder name, as under regressions/")
    parser.add_argument("pattern", nargs="?", help="test files (unittest -p); default all, and lint")
    parser.add_argument("--old", metavar="REV", help="run the tests against the addon at this commit instead")
    parser.add_argument("--all", action="store_true", help="every addon that has a suite, one line each")
    parser.add_argument("--folder", type=Path, help="the addon's folder, when it is not an installed one")
    args = parser.parse_args(argv)
    if args.all:
        if args.addon or args.old:
            parser.error("--all takes no addon, pattern or --old")
        return run_all(addons_folder())
    if not args.addon:
        parser.error("name an addon, or give --all")
    folder = args.folder or installed(args.addon, addons_folder())
    if folder is None or not folder.is_dir():
        raise SystemExit("No addon folder for %s" % args.addon)
    suite = REGRESSIONS / args.addon.lstrip("!")
    if not (args.pattern or args.old):
        fine, line, wrong = check(folder, suite if suite.is_dir() else None, KnownAPI())
        print("\n".join(wrong + ["%s: %s" % (args.addon, line)]))
        return 0 if fine else 1
    with tempfile.TemporaryDirectory() as tmp:
        root = folder
        if args.old:
            root = Path(tmp) / args.addon
            unpack(folder, args.old, root)
        found = run(suite, args.pattern or "test*.py", root)
    for key, outcome, error in found:
        print("%-5s %s%s" % (outcome, key, ("\n      " + error) if error else ""))
    print("%s: %s" % ("On " + args.old if args.old else "Now", verdict(found)[1]))
    if args.old:
        passing = [key for key, outcome, _ in found if outcome == "ok"]
        if passing:
            print("These pass on the old code too (controls, or not a reproduction): " + ", ".join(passing))
        return 1 if passing or not found else 0
    return 0 if verdict(found)[0] else 1


if __name__ == "__main__":
    raise SystemExit(main())
