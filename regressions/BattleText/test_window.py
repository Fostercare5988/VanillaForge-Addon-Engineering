"""The BattleText window (stage 1c of the deep addon, 2026-12-05): the Lines tab
edits each kind of line (on, area, text, colour, sizes, pop; db.kinds keeps only what
differs), the Spells tab a spell's own seconds, Never merge and name. Hidden spells
is test_filters.py. Every test logs in fresh.
"""
import unittest
from bt_env import load

RED = "|cffff0000-|r"


def says(lua, code):
    lua.execute("forget() " + code + " step(0.3)")
    return lua.eval("texts()")


def kind(lua, label):
    """Pick the line of the shown group with this name."""
    lua.execute(f"for _, l in ipairs(__addon_ns.kindLines) do if l.kind and l.kind.label == '{label}' then "
                "run(l, 'OnClick') end end")


class Lines(unittest.TestCase):
    def setUp(self):
        self.lua = load()
        self.lua.execute("__addon_ns.Window('lines')")

    def shown(self):
        return self.lua.eval("(function() local t = {} for _, l in ipairs(__addon_ns.kindLines) do "
                             "if l:IsShown() then t[#t + 1] = l.label:GetText() end end return table.concat(t, ',') end)()")

    def test_the_groups_list_their_kinds_by_name(self):
        lua = self.lua
        self.assertTrue(lua.eval("BattleTextWindow:IsShown()"))
        self.assertEqual(lua.eval("selected(__addon_ns.menus.group)"), "Your hits")
        self.assertIn("Melee hit", self.shown().split(","))
        self.assertIn("Spell resist", lua.eval("(function() local t = {} for _, k in pairs(__addon_ns.kinds) do "
                                               "if k.group == 'OUT' then t[#t + 1] = k.label end end "
                                               "return table.concat(t, ',') end)()").split(","))
        lua.execute("pick(__addon_ns.menus.group, 'Alerts')")
        self.assertEqual(self.shown(), "Clearcasting!,Cooldown ready,Low Health!,Low Mana!,Ready alerts,Windfury!")

    def test_off_text_colour_size_area_and_pop_and_only_the_change_is_saved(self):
        lua = self.lua
        hit = "cleu('SWING_DAMAGE', you, mob, 100, 0, 1)"
        kind(lua, "Melee hit")
        lua.execute("BattleTextKindText:SetText('Hit %a!') BattleTextKindText:GetScript('OnEnterPressed')()")
        self.assertEqual(says(lua, hit), "Hit 100!")
        lua.execute("pick(__addon_ns.menus.size, '30') pick(__addon_ns.menus.area, 'Notices')")
        self.assertEqual(lua.eval("last().fontSize"), 20, "the line before the change")
        says(lua, hit)
        self.assertEqual(lua.eval("last().fontSize"), 30)
        self.assertTrue(lua.eval("lineOf(last()) == __addon_ns.areas.Notification.lines[__addon_ns.areas.Notification.nextLine - 1]"))
        self.assertEqual(lua.eval("BattleTextDB.kinds.OUT_HIT.text"), "Hit %a!")
        self.assertEqual(lua.eval("BattleTextDB.kinds.OUT_HIT.size"), 30)
        self.assertIsNone(lua.eval("BattleTextDB.kinds.OUT_HIT.r"))
        # The game's colour picker.
        lua.execute("ColorPickerFrame = CreateFrame('Frame') ColorPickerFrame:Hide() "
                    "function ColorPickerFrame:SetColorRGB(r, g, b) self.rgb = { r, g, b } end "
                    "function ColorPickerFrame:GetColorRGB() return 0, 0.5, 1 end "
                    "function ShowUIPanel(f) f:Show() end "
                    "run(__addon_ns.kindPanel.colour, 'OnClick')")
        self.assertTrue(lua.eval("ColorPickerFrame:IsShown()"))
        self.assertEqual(list(lua.eval("ColorPickerFrame.rgb").values()), [1, 1, 1])
        lua.execute("ColorPickerFrame.func()")
        # Blue is the default's (white: 1, 1, 1), so only red and green are saved.
        self.assertEqual((lua.eval("BattleTextDB.kinds.OUT_HIT.r"), lua.eval("BattleTextDB.kinds.OUT_HIT.g"),
                          lua.eval("BattleTextDB.kinds.OUT_HIT.b")), (0, 0.5, None))
        says(lua, hit)
        self.assertEqual(list(lua.eval("last().color").values())[:3], [0, 0.5, 1])
        lua.execute("ColorPickerFrame.cancelFunc(ColorPickerFrame.previousValues)")
        self.assertIsNone(lua.eval("BattleTextDB.kinds.OUT_HIT.r"), "back to the default: nothing saved")
        # Off, then Reset.
        lua.execute("for _, l in ipairs(__addon_ns.kindLines) do if l.kind and l.kind.id == 'OUT_HIT' then "
                    "l.on:SetChecked(false) run(l.on, 'OnClick') end end")
        self.assertEqual(says(lua, hit), "")
        self.assertIs(lua.eval("BattleTextDB.kinds.OUT_HIT.on"), False)
        lua.execute("run(__addon_ns.kindPanel.reset, 'OnClick')")
        self.assertIsNone(lua.eval("BattleTextDB.kinds.OUT_HIT"))
        self.assertEqual(says(lua, hit), "100")

    def test_a_text_it_cannot_show_is_refused(self):
        lua = self.lua
        kind(lua, "Melee hit")
        for bad in ("%d hits", "%a %a", "50%", ""):
            lua.execute(f"BattleTextKindText:SetText('{bad}') BattleTextKindText:GetScript('OnEnterPressed')()")
            self.assertIsNone(lua.eval("BattleTextDB.kinds.OUT_HIT"), bad)
            self.assertEqual(lua.eval("BattleTextKindText:GetText()"), "%a", bad)
        lua.execute("BattleTextKindText:SetText('%a (100%%)%s%n') BattleTextKindText:GetScript('OnEnterPressed')()")
        self.assertEqual(lua.eval("BattleTextDB.kinds.OUT_HIT.text"), "%a (100%%)%s%n")
        self.assertEqual(says(lua, "cleu('SWING_DAMAGE', you, mob, 7, 0, 1)"), "7 (100%) (Defias Thug)")

    def test_pop_makes_an_ordinary_line_pop(self):
        lua = self.lua
        kind(lua, "Melee hit")
        lua.execute("__addon_ns.kindPanel.pop:SetChecked(true) run(__addon_ns.kindPanel.pop, 'OnClick')")
        says(lua, "cleu('SWING_DAMAGE', you, mob, 100, 0, 1)")
        self.assertTrue(lua.eval("lineOf(last()) == __addon_ns.areas.Outgoing.crits[1]"))


class Saved(unittest.TestCase):
    def test_a_bad_change_goes_and_a_good_one_is_used(self):
        lua = load("BattleTextDB = { kinds = { OUT_HIT = { text = '%d', size = 99, r = 0.5, on = 'x', g = 1, pop = true },"
                   " NOPE = { size = 20 }, IN_HIT = 'x', OUT_SPELL = { area = 'Pet' } } }")
        self.assertEqual(lua.eval("(function() local t = {} for k, v in pairs(BattleTextDB.kinds.OUT_HIT) do "
                                  "t[#t + 1] = k end table.sort(t) return table.concat(t, ',') end)()"), "pop,r")
        self.assertIsNone(lua.eval("BattleTextDB.kinds.NOPE"))
        self.assertIsNone(lua.eval("BattleTextDB.kinds.IN_HIT"))
        self.assertIsNone(lua.eval("BattleTextDB.kinds.OUT_SPELL"))
        says(lua, "cleu('SWING_DAMAGE', you, mob, 100, 0, 1)")
        self.assertEqual(list(lua.eval("last().color").values())[:3], [0.5, 1, 1])
        self.assertTrue(lua.eval("lineOf(last()) == __addon_ns.areas.Outgoing.crits[1]"))


class Spells(unittest.TestCase):
    def test_a_spell_added_gets_its_seconds_never_merge_and_name(self):
        lua = load("BattleTextDB = { spells = {} }")
        lua.execute("__addon_ns.Window('spells') BattleTextSpellsName:SetText('Instant Poison') "
                    "BattleTextSpellsName:GetScript('OnEnterPressed')()")
        line = "__addon_ns.spellLines[1]"
        self.assertEqual(lua.eval(f"{line}.name:GetText()"), "Instant Poison")
        self.assertEqual(lua.eval(f"selected({line}.seconds)"), "Like its kind")
        lua.execute(f"pick({line}.seconds, '2 s') BattleTextSpellsRename1:SetText(' IP ') "
                    "BattleTextSpellsRename1:GetScript('OnEnterPressed')()")
        self.assertEqual(lua.eval("BattleTextDB.spells['Instant Poison'].throttle"), 2)
        self.assertEqual(lua.eval("BattleTextDB.spells['Instant Poison'].rename"), "IP")
        lua.execute("forget() cleu('SPELL_DAMAGE', you, mob, 8680, 'Instant Poison', 8, 40, 0, 8) step(1) "
                    "cleu('SPELL_DAMAGE', you, mob, 8680, 'Instant Poison', 8, 40, 0, 8) step(1.1)")
        self.assertEqual(lua.eval("texts()"), "|cff44FF4480|r [2 Hits]")
        self.assertIsNone(lua.eval("BattleTextDB.spells['Instant Poison'].name"), "the list's own, not saved")
        lua.execute(f"run({line}.remove, 'OnClick')")
        self.assertIsNone(lua.eval("BattleTextDB.spells['Instant Poison']"))
        self.assertFalse(lua.eval(f"{line}:IsShown()"))

    def test_a_spell_with_nothing_set_is_gone_at_the_next_login(self):
        lua = load("BattleTextDB = { spells = { Renew = { spellID = 139 }, Hamstring = { noMerge = true, name = 'x' } } }")
        self.assertIsNone(lua.eval("BattleTextDB.spells.Renew"))
        self.assertIsNone(lua.eval("BattleTextDB.spells.Hamstring.name"))
        self.assertTrue(lua.eval("BattleTextDB.spells.Hamstring.noMerge"))


if __name__ == "__main__":
    unittest.main()
