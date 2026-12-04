"""lint.py finds each kind of fault where it is planted, and nothing in code without one."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from known_api import KnownAPI  # noqa: E402
from lint import lint  # noqa: E402
from lua_source import strip_lua  # noqa: E402

NOWHERE = Path(__file__).parent / "none"
NO_DOCS = KnownAPI(NOWHERE, NOWHERE)
TOC = "## Interface: 11200\nCore.lua\n"


class LintTests(unittest.TestCase):
    def lint(self, core="", known=NO_DOCS, **files):
        """["line rule"] of the errors, then of the warnings."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "Demo"
            for name, text in {"Demo__toc": TOC, "Core__lua": core, **files}.items():
                path = folder / name.replace("__", ".")
                path.parent.mkdir(exist_ok=True)
                path.write_text(text, "utf-8")
            return [[finding.split(":", 1)[1].split(": ")[0] for finding in kind] for kind in lint(folder, known)]

    def assertFinds(self, finding, *sources):
        for source in sources:
            with self.subTest(source=source):
                self.assertEqual(self.lint(source), [[], [finding]])

    def assertClean(self, *sources):
        for source in sources:
            with self.subTest(source=source):
                self.assertEqual(self.lint(source), [[], []])

    def test_lua_that_does_not_compile_is_an_error(self):
        self.assertEqual(self.lint("local a = 1\nlocal b = )\n"), [["2 SYNTAX"], []])
        self.assertEqual(self.lint("if f:GetScript and true then end\n"), [["1 SYNTAX"], []])
        self.assertEqual(self.lint("local b = »\n"), [["1 SYNTAX"], []])
        self.assertClean("﻿local text = [=[ if { ]] end ]=]\n")       # the client skips the mark too

    def test_lua_50_forms(self):
        self.assertFinds("1 A4", "local r = math.mod(5, 2)\n", "local r = mod(year, 4)\n", "local n = strlen(text)\n",
                         "for w in string.gfind(text, 'x') do end\n", "local n = string.len(text)\n",
                         "local f = getglobal(name)\n", "function f(...) return g(unpack(arg)) end\n")
        self.assertClean("local r = year % 4\n", "local n = frame:mod(2)\n", "local n = t.strlen(s)\n",
                         "return unpack(arg, 1, arg.n)\n", "local n = table.getn(t)\n",
                         "-- mod(5, 2)\nlocal s = 'mod(5, 2)'\n",
                         "local r = mod(5, 2) -- vanillaforge-ignore: A4\n")

    def test_a_backslash_lua_drops(self):
        # GearRack 2026-10-26: "Interface\Icons\X" reached the client as "InterfaceIconsX".
        self.assertFinds("2 A5", '\nlocal t = "Interface\\Icons\\X"\n')
        self.assertClean(r'local a = "Interface\\Icons\\X" .. "\n\t\"q\" \\ \65"' + "\n",
                         'local b = "Breath\\."\nlocal c = [[Interface\\Icons]] -- "a\\Icons"\n')

    def test_a_local_function_called_above_its_definition(self):
        # Tweaks 1.12.0: AnchorWeapon was called from an earlier function.
        self.assertFinds("2 A6", "local function A()\n    B(1)\nend\nlocal function B(x)\nend\n")
        self.assertClean("local B\nlocal function A()\n    B(1)\nend\nfunction B(x)\nend\n",
                         "local function A()\n    t.B(1); t:B(2)\nend\nlocal function B(x)\nend\n")

    def test_a_table_per_call(self):
        self.assertFinds("1 D1", "local all = { frame:GetRegions() }\n", "local all = { frame:GetChildren() }\n")
        self.assertFinds("2 D2", "function W.Update(unit)\n    local found = {}\nend\n",
                         'f:SetScript("OnUpdate", function()\n    local t = { 1 }\nend)\n')
        self.assertFinds("1 D2", 'f:SetScript("OnUpdate", function() Draw({ 1 }) end)\n')
        self.assertClean("local t = {}\nfunction W.Update()\n    table.wipe(t)\nend\n",
                         'f:SetScript("OnEvent", function(_, e) if ON[e] then ON[e]() end end)\nlocal t = {}\n',
                         "function W.Add(name)\n    table.insert(list, { name = name })\nend\n",
                         "function W.Update()\n    local t = {} -- vanillaforge-ignore: D2\nend\n")

    def test_english_only(self):
        self.assertFinds("1 L1", 'if GetLocale() == "deDE" then end\n')
        self.assertEqual(self.lint(deDE__lua="local x = 1\n"), [[], ["1 L1"]])
        self.assertEqual(self.lint(Demo__toc=TOC + "## Title-deDE: Demo\n"), [[], ["3 L1"]])

    def test_a_toc_the_client_cannot_load(self):
        self.assertEqual(self.lint(Demo__toc=TOC + "# Off.lua\nmodules\\Gone.lua\n"), [["4 TOC"], []])
        for interface in ("## Title: Demo", "## Interface: 30400", "## Interface: 112000"):
            self.assertEqual(self.lint(Demo__toc=interface + "\n"), [["1 TOC"], []])
        self.assertEqual(self.lint(Demo__toc="﻿## Interface: 30400, 11200\nCore.lua\n"), [[], []])

    def test_xml(self):
        self.assertEqual(self.lint(View__xml='<Ui>\n<Frame></Ui>'), [["2 XML"], []])
        self.assertEqual(self.lint(View__xml='<Ui><Script file="Core.lua"/><Include file="Gone.xml"/></Ui>'),
                         [["1 XML"], []])
        self.assertEqual(self.lint(View__xml='<Ui><Frame><Scripts><OnLoad>\nlocal x = )\n</OnLoad></Scripts></Frame></Ui>'),
                         [["2 SYNTAX"], []])

    def test_a_name_nothing_knows_is_an_error(self):
        with tempfile.TemporaryDirectory() as docs:
            (Path(docs) / "API.md").write_text("`CreateFrame`", "utf-8")
            self.assertEqual(self.lint("CreateFrame()\nInvented()\n", KnownAPI(Path(docs), NOWHERE)), [["2 K1"], []])

    def test_strip_lua_keeps_every_position(self):
        source = 'local a = "x -- y" -- note\n--[==[ a\n]] ]==] local b = [[\nz]]\n'
        for kept in (strip_lua(source), strip_lua(source, True)):
            self.assertEqual([len(line) for line in kept.split("\n")], [len(line) for line in source.split("\n")])
            self.assertNotIn("note", kept)
        self.assertIn("x -- y", strip_lua(source, True))
        self.assertNotIn("x -- y", strip_lua(source))


if __name__ == "__main__":
    unittest.main()
