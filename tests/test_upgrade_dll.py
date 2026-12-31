"""upgrade_dll.py tells what a release means for the addons (no network: the pure parts)."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import upgrade_dll as upgrade  # noqa: E402
from find_holes import Addon  # noqa: E402


class Releases(unittest.TestCase):
    def data(self, **changes):
        return dict({"tag_name": "v5.0.0", "name": "nampower", "body": None, "assets": [
            {"name": "nampower.zip", "digest": "sha256:aa"}, {"name": "nampower.dll", "digest": "sha256:bb"}]}, **changes)

    def test_the_dll_is_the_download_that_counts(self):
        self.assertEqual(upgrade.release_of(self.data()),
                         {"version": "5.0.0", "tag": "v5.0.0", "notes": "", "sha256": "bb"})

    def test_superwow_tags_every_release_the_same(self):
        data = self.data(tag_name="Release", name="SuperWoW 2.2", assets=[{"name": "SuperWoW.zip", "digest": "sha256:cc"}])
        release = upgrade.release_of(data)
        self.assertEqual((release["version"], release["sha256"]), ("2.2", "cc"))
        self.assertFalse(upgrade.is_new({"version": "2.2", "sha256": "cc"}, release))
        self.assertTrue(upgrade.is_new({"version": "2.2", "sha256": "old"}, release), "released again under its tag")

    def test_every_dll_is_pinned(self):
        config = json.loads((ROOT / "UPSTREAM_VERSIONS.json").read_text("utf-8"))
        self.assertEqual(set(config), set(upgrade.DOCS))
        for name, entry in config.items():
            self.assertEqual(set(entry), {"repository", "version", "commit", "sha256"}, name)
            self.assertRegex(entry["commit"], r"^[0-9a-f]{40}$")
            self.assertRegex(entry["sha256"], r"^[0-9a-f]{64}$")


class ChangedNames(unittest.TestCase):
    def test_api_shaped_names_only(self):
        text = ("`C_AddOnProfiler.GetAddOnMetric(name, metric)` and GetDefaultNamePlateSize; "
                "SPELL_RANGE_CHECK_UPDATE fires; the nameplateShowClassColor cvar. "
                "Until the Frame shows, Use it in Interface/AddOns with ClassicAPI.")
        self.assertEqual(upgrade.api_names(text), {
            "C_AddOnProfiler", "GetAddOnMetric", "GetDefaultNamePlateSize",
            "SPELL_RANGE_CHECK_UPDATE", "nameplateShowClassColor"})

    def test_a_function_that_answers_differently_under_the_same_heading(self):
        before = "## Spells\n### IsSpellUsable(spell)\nReturns 1 or 0.\n### GetSpellRec(id)\nA table.\n"
        after = before.replace("1 or 0", "1 or nil")
        self.assertEqual(upgrade.changed_names(before, after), {"IsSpellUsable"})

    def test_a_namespaced_function_a_method_and_an_event(self):
        before = "### `C_Spell.GetSpellInfo(id)`\na\n### frame:GetName(1)\nb\n### SPELL_GO_SELF and SPELL_GO_OTHER\nc\n"
        self.assertEqual(upgrade.changed_names(before, ""), {
            "C_Spell.GetSpellInfo", "C_Spell", "GetSpellInfo", "GetName", "SPELL_GO_SELF", "SPELL_GO_OTHER"})

    def test_a_name_the_docs_dropped_and_one_only_the_notes_name(self):
        notes = "Solo, `SetRaidTarget(unit, index)` fires it. Delete `Interface/AddOns/NampowerSettings`; `copy` is a flag."
        self.assertEqual(upgrade.changed_names("- `NP_EnableSpellGoEvents` - a toggle\n", "", notes),
                         {"NP_EnableSpellGoEvents", "SetRaidTarget"})

    def test_a_code_blocks_comment_is_no_heading(self):
        self.assertEqual(list(upgrade.sections("## Toc\n```\n## Interface: 11200\n```\n")), ["Toc"])

    def test_a_section_that_only_moved_is_no_change(self):
        # ClassicAPI 1.24.4: API.md's "### `X`" became "## `X`" in docs/api/Quest.md,
        # and its links point at the new pages.
        before = "# API\n## Quest\n### `IsOnQuest(id)`\nSee [Gossip](API.md#gossip).\n"
        after = "# Quest\n## `IsOnQuest(id)`\nSee [Gossip](Gossip.md).\n"
        self.assertEqual(upgrade.changed_names(before, after), set())
        self.assertEqual(upgrade.changed_names(before, after.replace("See", "Read")), {"IsOnQuest"})

    def test_where_the_addons_use_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "Mine"
            folder.mkdir()
            (folder / "Mine.toc").write_text("## Interface: 11200\nA.lua\n")
            (folder / "A.lua").write_text('-- IsSpellUsable, in a comment\nf:RegisterEvent("SPELL_GO_OTHER")\n'
                                          "local a = C_Spell.GetSpellInfo(1)\nGetSpellInfo(2)\n")
            names = {"IsSpellUsable", "SPELL_GO_OTHER", "C_Spell.GetSpellInfo"}
            self.assertEqual(upgrade.addon_uses([Addon(folder)], names), {
                "C_Spell.GetSpellInfo": {"Mine": ["A.lua:3"]}, "SPELL_GO_OTHER": {"Mine": ["A.lua:2"]}})

    def test_a_list_of_names_taken_out_says_nothing_of_them(self):
        # ClassicAPI 1.27.7's README: 1,654 names went, each still described on its page.
        before = "# Full API reference\n- `GetSpellRec(id)`\n# Spells\nGetSpellRec gives a table.\n"
        self.assertEqual(upgrade.changed_names(before, before.replace("- `GetSpellRec(id)`", "See docs/api.")), set())

    def test_a_line_for_each_name_with_its_commits(self):
        uses = {"SetPoint": dict.fromkeys("ABCDE", ["A.lua:1"]),
                "SendMail": {"Mail": ["Send.lua:%d" % n for n in range(1, 5)], "Bags": ["Core.lua:9"]}}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            upgrade.report_uses(uses, {"SendMail": ["ac1355ed", "8ff2e692"]})
        self.assertEqual(out.getvalue().splitlines()[2:], [
            "  SendMail (ac1355ed, 8ff2e692): Mail Send.lua:1, Send.lua:2, Send.lua:3 ...; Bags Core.lua:9",
            "  SetPoint: 5 addons"])


class Release(unittest.TestCase):
    """A release like ClassicAPI 1.27.8: what it changed for TargetNearestEnemy was in a commit that
    GitHub's notes left out, and in a new line under a heading that names another thing."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.page = self.folder / "docs" / "api" / "Targeting.md"
        self.page.parent.mkdir(parents=True)
        upgrade.git(self.folder, "init", "--quiet")
        self.old = self.commit("# Targeting\n## Scored Tab targeting (`TargetNearestUseNew`)\nThe best first.\n", "pinned")
        self.fix = self.commit(self.page.read_text() + "- `TargetNearestEnemy`: your last enemy.\n",
                               "fix(target): Shift-Tab\n\nTargetLastEnemy's test, by C_Unit.Last in ClassicAPI.")
        self.new = self.commit(self.page.read_text() + "## `TargetLastFriend()`\n", "feat: TargetLastEnemy's friend (#2)")

    def commit(self, page, message):
        self.page.write_text(page)
        upgrade.git(self.folder, "add", "--all")
        upgrade.git(self.folder, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "--quiet", "--message", message)
        return upgrade.git(self.folder, "rev-parse", "--short", "HEAD").strip()

    def test_every_commit_and_the_names_in_its_message(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            named = upgrade.report_commits(self.folder, self.old, self.new)
        self.assertEqual(out.getvalue().splitlines()[1:], [
            "The commits (2):", f"  {self.new} feat: TargetLastEnemy's friend (#2)", f"  {self.fix} fix(target): Shift-Tab"])
        self.assertEqual(named, {"TargetLastEnemy": [self.new, self.fix], "C_Unit.Last": [self.fix]})

    def test_the_sections_and_the_names_on_their_new_lines(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            changed, added = upgrade.report_docs("classicapi", self.folder, self.old, self.new, "", self.folder / "a.diff")
        self.assertEqual(out.getvalue().splitlines()[2:4], [
            "  + `TargetLastFriend()`", "  ~ Scored Tab targeting (`TargetNearestUseNew`)"])
        self.assertEqual(changed, {"TargetNearestUseNew", "TargetNearestEnemy"})
        self.assertEqual(added, {"TargetNearestEnemy", "TargetLastFriend"})


class Gaps(unittest.TestCase):
    GAPS = [
        {"where": "Nameplates Core.lua:202", "text": "a DLL should give C_NamePlate.GetDefaultNamePlateSize()"},
        {"where": "AutoBG Core.lua:230", "text": "no event (UNIT_DISTANCE_CHECK_UPDATE is for your group)"},
    ]

    def test_only_a_gap_that_names_what_the_release_adds(self):
        # UNIT_DISTANCE_CHECK_UPDATE was documented before: comparing old and
        # new docs keeps a gap that only mentions it from being a hit.
        hits = upgrade.gap_hits(self.GAPS, {"GetDefaultNamePlateSize", "UnitCombatReach"})
        self.assertEqual(hits, [dict(self.GAPS[0], names=["GetDefaultNamePlateSize"])])

    def test_the_report_puts_the_hits_first_and_lists_every_code_gap(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            upgrade.report_gaps(self.GAPS, {"GetDefaultNamePlateSize"})
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[1], "Gaps that name an API the newer docs add (1; read these first):")
        self.assertEqual(lines[2], "  Nameplates Core.lua:202: GetDefaultNamePlateSize")
        self.assertEqual(lines[4], "Every gap in the maintained addons (2; does the release do one of them?):")
        self.assertEqual(len(lines), 7)


class DocDiff(unittest.TestCase):
    def test_a_new_diff_replaces_the_last_one_of_its_kind(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("upgrade-classicapi-1.24.5-1.25.2.diff", "upgrade-classicapi-1.25.2-next.diff",
                         "upgrade-nampower-5.0.1-5.0.2.diff"):
                (folder / name).write_text("", "utf-8")
            path = upgrade.diff_file(folder, "classicapi", "1.25.2", "1.25.5")
            self.assertEqual(path, folder / "upgrade-classicapi-1.25.2-1.25.5.diff")
            self.assertEqual(sorted(p.name for p in folder.iterdir()), [
                "upgrade-classicapi-1.25.2-next.diff", "upgrade-nampower-5.0.1-5.0.2.diff"])
            upgrade.diff_file(folder, "classicapi", "1.25.2", "next")
            self.assertEqual(sorted(p.name for p in folder.iterdir()), ["upgrade-nampower-5.0.1-5.0.2.diff"])


if __name__ == "__main__":
    unittest.main()
