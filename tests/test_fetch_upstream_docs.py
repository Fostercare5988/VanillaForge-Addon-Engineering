"""The doc copies hold the documentation of the pinned commit and nothing else."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import fetch_upstream_docs as fetch  # noqa: E402


class FetchUpstreamDocs(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.origin = self.root / "o" / "r"
        self.origin.mkdir(parents=True)
        self.git("init", "--quiet", "--initial-branch=main")
        self.commits = [self.commit("one"), self.commit("two")]
        for name, value in (("UPSTREAM", self.root / "upstream"), ("CONFIG", self.root / "versions.json"),
                            ("GITHUB", (self.root / "%s").as_posix())):
            patch = mock.patch.object(fetch, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.origin), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, text):
        for path in ("README.md", "EVENTS.md", "docs/API.md", "docs/api/Quest.md", "docs/raw_globals.txt", "nampower.dll", "nampower/main.cpp",
                     "src/embed/AddOns/!!!ClassicAPI/Settings/Page.lua", "src/embed/AddOns/!!!ClassicAPI/icon.blp"):
            target = self.origin / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message", text)
        return self.git("rev-parse", "HEAD")

    def fetch(self, name, commit):
        fetch.CONFIG.write_text(json.dumps({name: {"repository": "o/r", "version": "1", "commit": commit}}))
        with mock.patch("builtins.print"):
            fetch.main()
        folder = fetch.UPSTREAM / name
        return {p.relative_to(folder).as_posix(): p.read_text() for p in folder.rglob("*")
                if p.is_file() and ".git" not in p.relative_to(folder).parts}

    def test_documentation_only(self):
        self.assertEqual(set(self.fetch("nampower", self.commits[1])), {"README.md", "EVENTS.md"})
        # ClassicAPI's also cover the client's name lists and the embedded addons' Lua.
        self.assertEqual(set(self.fetch("classicapi", self.commits[1])), {
            "README.md", "docs/API.md", "docs/api/Quest.md", "docs/raw_globals.txt", "src/embed/AddOns/!!!ClassicAPI/Settings/Page.lua"})

    def test_the_pinned_commit_and_a_moved_pin(self):
        self.assertEqual(self.fetch("nampower", self.commits[0])["README.md"], "one")
        new = self.commit("three")  # the clone has to ask for it
        self.assertEqual(self.fetch("nampower", new)["README.md"], "three")

    def test_a_folder_that_is_no_clone_is_replaced(self):
        stale = fetch.UPSTREAM / "nampower" / "OLD.md"
        stale.parent.mkdir(parents=True)
        stale.write_text("old")
        self.assertNotIn("OLD.md", self.fetch("nampower", self.commits[0]))


if __name__ == "__main__":
    unittest.main()
