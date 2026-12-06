"""Stage 5 of the deep addon (2026-12-06): profiles. BattleTextDB is the profile in
use; the others are in BattleTextProfiles. Using or copying one, or a reset,
reloads the interface; a test plays the reload by loading over saved(). A profile
moves between accounts as a line of text (Export, Import).
"""
import unittest
from bt_env import load


def reload(lua):
    assert lua.eval("reloads") == 1, "the interface reloads"
    return load(lua.eval("saved()"))


class Profiles(unittest.TestCase):
    def test_the_first_load_is_default_and_nothing_else_changes(self):
        lua = load("BattleTextDB = { size = 24 }")
        self.assertEqual((lua.eval("BattleTextDB.profile"), lua.eval("BattleTextDB.size")), ("Default", 24))
        self.assertEqual(lua.eval("table.concat(__addon_ns.ProfileNames(), ',')"), "Default")

    def test_new_use_and_back_again(self):
        lua = load("BattleTextDB = { size = 24, triggers = { { when = 'dodge', text = 'Dodged!' } } }")
        self.assertTrue(lua.eval("__addon_ns.NewProfile('PvP')"))
        self.assertFalse(lua.eval("__addon_ns.NewProfile('Default')"), "a name in use")
        self.assertEqual(lua.eval("BattleTextDB.profile"), "PvP")
        lua.execute("settingsWindow.use('BattleText_size', 30)")
        lua.execute("__addon_ns.UseProfile('Default')")
        lua = reload(lua)
        self.assertEqual((lua.eval("BattleTextDB.profile"), lua.eval("BattleTextDB.size")), ("Default", 24))
        self.assertEqual(lua.eval("BattleTextDB.triggers[1].text"), "Dodged!")
        self.assertEqual(lua.eval("BattleTextProfiles.PvP.size"), 30)
        self.assertIsNone(lua.eval("BattleTextProfiles.Default"), "the one in use lives in BattleTextDB")
        lua.execute("__addon_ns.UseProfile('PvP')")
        lua = reload(lua)
        self.assertEqual((lua.eval("BattleTextDB.profile"), lua.eval("BattleTextDB.size")), ("PvP", 30))

    def test_copy_into_rename_delete_and_reset(self):
        lua = load("BattleTextDB = { size = 24, profile = 'Main' } BattleTextProfiles = { Raid = { size = 14 } }")
        lua.execute("__addon_ns.CopyProfile('Raid')")
        lua = reload(lua)
        self.assertEqual((lua.eval("BattleTextDB.profile"), lua.eval("BattleTextDB.size")), ("Main", 14))
        self.assertTrue(lua.eval("__addon_ns.RenameProfile('Solo')"))
        self.assertFalse(lua.eval("__addon_ns.DeleteProfile('Solo')"), "not the one in use")
        self.assertTrue(lua.eval("__addon_ns.DeleteProfile('Raid')"))
        lua.execute("__addon_ns.ResetProfile()")
        lua = reload(lua)
        self.assertEqual((lua.eval("BattleTextDB.profile"), lua.eval("BattleTextDB.size")), ("Solo", 20))
        self.assertEqual(lua.eval("table.concat(__addon_ns.ProfileNames(), ',')"), "Solo")

    def test_a_bad_stored_profile_goes(self):
        lua = load("BattleTextDB = {} BattleTextProfiles = { Good = {}, [''] = {}, Bad = 3 }")
        self.assertEqual(lua.eval("table.concat(__addon_ns.ProfileNames(), ',')"), "Default,Good")


class ExportImport(unittest.TestCase):
    SETTINGS = ("BattleTextDB = { size = 26, numbers = 'short', kinds = { OUT_HIT = { text = '|cffff0000%a|r ~hit~', "
                "r = 0.5 } }, triggers = { { when = 'aura', spell = 'Sprint', value = 1, text = '%s!' } }, "
                "filters = { { name = 'Vigor', where = 'all' } } }")

    def test_a_profile_goes_to_another_account_and_back_as_it_was(self):
        lua = load(self.SETTINGS)
        text = lua.eval("__addon_ns.ExportProfile('Default')")
        self.assertTrue(text.startswith("BT1{"))
        self.assertNotIn("|", text, "no escape character in the line")
        other = load("BattleTextDB = {}")
        name = other.eval(f"__addon_ns.ImportProfile({text!r}, 'From Claude')")
        self.assertEqual(name, "From Claude")
        self.assertEqual(other.eval("__addon_ns.ImportProfile(" + repr(text) + ")"), "Imported")
        other.execute("__addon_ns.UseProfile('From Claude')")
        other = reload(other)
        self.assertEqual((other.eval("BattleTextDB.size"), other.eval("BattleTextDB.numbers")), (26, "short"))
        self.assertEqual(other.eval("BattleTextDB.kinds.OUT_HIT.text"), "|cffff0000%a|r ~hit~")
        self.assertEqual(other.eval("BattleTextDB.triggers[1].spell"), "Sprint")
        self.assertEqual(other.eval("BattleTextDB.profile"), "From Claude")

    def test_a_line_cut_short_or_changed_is_refused(self):
        lua = load(self.SETTINGS)
        text = lua.eval("__addon_ns.ExportProfile('Default')")
        for bad in (text[:-5], "hello", text.replace("s4:size", "s9:size"), "BT1{" + "{" * 20):
            name, why = lua.execute(f"return __addon_ns.ImportProfile({bad!r})")
            self.assertIsNone(name, bad[:30])
            self.assertTrue(why)
        self.assertEqual(lua.eval("table.concat(__addon_ns.ProfileNames(), ',')"), "Default")


class Window(unittest.TestCase):
    def test_the_tab_makes_uses_exports_and_imports(self):
        lua = load("BattleTextDB = { size = 24 }")
        lua.execute("__addon_ns.Window('profiles')")
        panel = "__addon_ns.profilePanel"
        self.assertFalse(lua.eval(f"{panel}.use:IsEnabled()"), "the one in use")
        lua.execute(f"BattleTextProfileName:SetText(' Arena ') run({panel}.new, 'OnClick')")
        self.assertEqual(lua.eval("__addon_ns.profileLines[1].label:GetText()"), "Arena (in use)")
        lua.execute("run(__addon_ns.profileLines[2], 'OnClick')")
        self.assertTrue(lua.eval(f"{panel}.use:IsEnabled()"))
        lua.execute(f"run({panel}.export, 'OnClick')")
        text = lua.eval("BattleTextProfileText:GetText()")
        self.assertTrue(text.startswith("BT1{"))
        lua.execute(f"BattleTextProfileName:SetText('Copy') run({panel}.import, 'OnClick')")
        self.assertEqual(lua.eval("table.concat(__addon_ns.ProfileNames(), ',')"), "Arena,Copy,Default")
        lua.execute(f"BattleTextProfileText:SetText('junk') run({panel}.import, 'OnClick')")
        self.assertEqual(lua.eval(f"{panel}.message:GetText()"), "That is not a BattleText profile.")
        lua.execute(f"run({panel}.use, 'OnClick')")
        self.assertEqual(lua.eval("reloads"), 1)


if __name__ == "__main__":
    unittest.main()
