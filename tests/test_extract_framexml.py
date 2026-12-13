"""FrameXML extraction stays private, follows archive order and reports gaps."""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
SPEC = importlib.util.spec_from_file_location("extract_framexml", TOOLS / "extract_framexml.py")
EXTRACT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EXTRACT)

UNIT = "Interface\\FrameXML\\UnitFrame.lua"
BUFF = "Interface\\FrameXML\\BuffFrame.lua"


class FakeArchive:
    contents = {}

    def __init__(self, path):
        if self.contents.get(Path(path).name) is None:
            raise ValueError("not an MPQ")
        self.files = self.contents[Path(path).name]

    def read_file(self, name):
        return self.files.get(name)

    def close(self):
        pass


class ExtractFrameXMLTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.client = self.root / "client"
        (self.client / "Data").mkdir(parents=True)
        self.output = self.root / "private-framexml"

    def archives(self, contents):
        for name in contents:
            (self.client / "Data" / name).write_bytes(b"fixture")
        return mock.patch.object(FakeArchive, "contents", contents)

    def run_main(self, *extra):
        with mock.patch.object(EXTRACT, "MPQArchive", FakeArchive), \
             contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = EXTRACT.main(["--client", str(self.client), "--output", str(self.output), *extra])
        return code, out.getvalue(), err.getvalue()

    def test_later_archive_wins_and_sources_are_recorded_without_hashes(self):
        everything = {name: b"base " + name.encode() for name in (UNIT, BUFF)}
        with self.archives({"interface.MPQ": everything, "patch-4.mpq": {UNIT: b"patched"}}):
            code, out, _ = self.run_main("--file", UNIT, "--file", BUFF)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("FrameXML: 2 extracted, 0 missing, 0 archive errors"))
        self.assertEqual((self.output / "Interface" / "FrameXML" / "UnitFrame.lua").read_bytes(), b"patched")
        record = json.loads((self.output / "sources.json").read_text("utf-8"))
        self.assertEqual(record["files"][UNIT]["archive"], "patch-4.mpq")
        self.assertNotIn("sha256", json.dumps(record))

    def test_archives_follow_the_clients_priority(self):
        # ENGINE_REFERENCE, Data archives: every patch-?.MPQ, by name with case
        # ignored, over patch.MPQ and the base archives; base.MPQ is never opened.
        only_base = "Interface\\FrameXML\\OnlyInBase.lua"
        with self.archives({"base.MPQ": {only_base: b"unread"}, "interface.MPQ": {UNIT: b"base", BUFF: b"base"},
                            "patch.MPQ": {UNIT: b"patch"}, "patch-9.mpq": {UNIT: b"nine", BUFF: b"nine"},
                            "patch-a.mpq": {UNIT: b"a"}, "patch-B.MPQ": {UNIT: b"B"}}):
            code, _, _ = self.run_main("--file", UNIT, "--file", BUFF, "--file", only_base)
        self.assertEqual(code, 1)
        record = json.loads((self.output / "sources.json").read_text("utf-8"))
        self.assertEqual(record["files"][UNIT]["archive"], "patch-B.MPQ")
        self.assertEqual(record["files"][BUFF]["archive"], "patch-9.mpq")
        self.assertEqual(record["missing"], [only_base])

    def test_a_new_extraction_names_its_changes_and_drops_what_the_client_lost(self):
        toc, added = "Interface\\FrameXML\\FrameXML.toc", "Interface\\FrameXML\\New.lua"
        with self.archives({"interface.MPQ": {toc: b"UnitFrame.lua\nBuffFrame.lua\n", UNIT: b"old", BUFF: b"x"}}):
            self.run_main("--all")
        with self.archives({"interface.MPQ": {toc: b"UnitFrame.lua\nNew.lua\n", UNIT: b"new", added: b"x"}}):
            code, out, _ = self.run_main("--all")
        self.assertEqual(code, 0)
        record = json.loads((self.output / "sources.json").read_text("utf-8"))
        self.assertEqual(record["changes"], {"new": [added], "changed": [toc, UNIT], "removed": [BUFF]})
        self.assertFalse((self.output / "Interface" / "FrameXML" / "BuffFrame.lua").exists())
        self.assertIn("removed: " + BUFF, out)
        # An archive that cannot be read hides what the client loads: nothing is deleted.
        with self.archives({"interface.MPQ": {toc: b"New.lua\n", added: b"x"}, "patch.MPQ": None}):
            code, _, _ = self.run_main("--all")
        self.assertEqual(code, 1)
        self.assertTrue((self.output / "Interface" / "FrameXML" / "UnitFrame.lua").exists())

    def test_missing_files_and_damaged_archives_fail_but_keep_other_archives(self):
        with self.archives({"interface.MPQ": {UNIT: b"x"}, "patch.MPQ": None}):
            code, out, _ = self.run_main("--file", UNIT, "--file", "Interface/FrameXML/BuffFrame.lua")
        self.assertEqual(code, 1)
        record = json.loads((self.output / "sources.json").read_text("utf-8"))
        self.assertIn("Interface\\FrameXML\\BuffFrame.lua", record["missing"])
        self.assertEqual(record["archive_errors"][0]["archive"], "patch.MPQ")
        self.assertIn(UNIT, record["files"])

    def test_all_follows_toc_xml_includes_and_blizzard_addons(self):
        (self.client / "Interface" / "AddOns" / "Blizzard_RaidUI").mkdir(parents=True)
        files = {
            "Interface\\FrameXML\\FrameXML.toc": b"## Interface: 11200\nGlobalStrings.lua\nUIParent.xml\n",
            "Interface\\FrameXML\\GlobalStrings.lua": b"X = 1",
            "Interface\\FrameXML\\UIParent.xml": b'<Ui><Script file="UIParent.lua"/><Include file="Sub\\Child.xml"/></Ui>',
            "Interface\\FrameXML\\UIParent.lua": b"y = 2",
            "Interface\\FrameXML\\Sub\\Child.xml": b"<Ui/>",
            "Interface\\AddOns\\Blizzard_RaidUI\\Blizzard_RaidUI.toc": b"Blizzard_RaidUI.lua\n",
            "Interface\\AddOns\\Blizzard_RaidUI\\Blizzard_RaidUI.lua": b"z = 3",
        }
        with self.archives({"interface.MPQ": files}):
            code, out, _ = self.run_main("--all")
        self.assertEqual(code, 0)
        for rel in ("FrameXML/GlobalStrings.lua", "FrameXML/UIParent.lua", "FrameXML/Sub/Child.xml",
                    "AddOns/Blizzard_RaidUI/Blizzard_RaidUI.lua"):
            self.assertTrue((self.output / "Interface" / Path(rel)).is_file(), rel)

    def test_output_cannot_enter_repository_outside_private_or_the_client(self):
        for destination in (EXTRACT.ROOT / "tools" / "framexml", self.client / "extracted"):
            with self.subTest(destination=destination):
                self.output = destination
                code, _, err = self.run_main()
                self.assertEqual(code, 2)
                self.assertIn("FrameXML extraction failed", err)
                self.assertFalse(destination.exists())

    def test_invalid_archive_closes_handle_when_constructor_fails(self):
        path = self.client / "Data" / "bad.mpq"
        path.write_bytes(b"not an MPQ")
        handle = path.open("rb")
        self.addCleanup(handle.close)
        with mock.patch("builtins.open", return_value=handle):
            with self.assertRaises(ValueError):
                EXTRACT.MPQArchive(path)
        self.assertTrue(handle.closed)

    def test_default_output_is_ignored_private_folder(self):
        self.assertEqual(EXTRACT.DEFAULT_OUTPUT, EXTRACT.ROOT / ".private" / "framexml")
        self.assertIn("/.private/", (EXTRACT.ROOT / ".gitignore").read_text("utf-8").splitlines())


if __name__ == "__main__":
    unittest.main()
