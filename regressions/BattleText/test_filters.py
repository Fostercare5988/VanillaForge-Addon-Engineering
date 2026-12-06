"""Hidden spells (BattleText 1.2.0, the user, 2026-12-05: "a whole system to create
filters to NOT show"): the list and where each entry hides, the window that edits
it (Filters.lua) with its Recent menu, and Hide full overheals. Every test logs in
fresh.
"""
import unittest
from bt_env import load

RED = "|cffff0000-|r"
FIRE_STRIKE_OUT = "cleu('SPELL_DAMAGE', you, mob, 7714, 'Fire Strike', 4, 4, 0, 4)"
FIRE_STRIKE_IN = "cleu('SPELL_DAMAGE', mob, you, 7714, 'Fire Strike', 4, 4, 0, 4)"
SEVEN = ["Strength of Earth", "Stoneskin", "Healing Stream", "Mana Spring", "Lightning Shield",
         "Judgement of Wisdom", "Vigor"]


def says(lua, code):
    lua.execute("forget() " + code + " step(0.3)")
    return lua.eval("texts()")


def names(lua):
    return lua.eval("(function() local t = {} for _, f in ipairs(BattleTextDB.filters) do "
                    "t[#t + 1] = f.name .. '=' .. f.where end return table.concat(t, ',') end)()")


def shown_lines(lua):
    return lua.eval("(function() local t = {} for _, l in ipairs(__addon_ns.filterLines) do "
                    "if l:IsShown() then t[#t + 1] = l.name:GetText() end end return table.concat(t, ',') end)()")


class List(unittest.TestCase):
    def test_a_first_login_starts_with_the_seven_everywhere(self):
        lua = load()
        self.assertEqual(names(lua), ",".join(n + "=all" for n in SEVEN))

    def test_a_saved_list_is_kept_and_a_broken_entry_goes(self):
        lua = load("BattleTextDB = { filters = { { name = 'Fire Strike', where = 'out', spellID = 7714, school = 4 },"
                   " { name = 'x', where = 'nowhere' }, { where = 'all' }, 'Vigor', { name = '', where = 'all' },"
                   " { name = 'Renew', where = 'in', spellID = 'a' } } }")
        self.assertEqual(names(lua), "Fire Strike=out,Renew=in")
        self.assertEqual(lua.eval("BattleTextDB.filters[1].spellID"), 7714)
        self.assertIsNone(lua.eval("BattleTextDB.filters[2].spellID"))

    def test_an_emptied_list_stays_empty(self):
        lua = load("BattleTextDB = { filters = {} }")
        self.assertEqual(names(lua), "")
        self.assertNotEqual(says(lua, "cleu('SPELL_AURA_APPLIED', nil, you, 8076, 'Strength of Earth', 8, 'BUFF')"), "")


class Where(unittest.TestCase):
    def test_your_hits_only(self):
        lua = load("BattleTextDB = { filters = { { name = 'Fire Strike', where = 'out' } } }")
        self.assertEqual(says(lua, FIRE_STRIKE_OUT), "")
        self.assertEqual(says(lua, "cleu('SPELL_MISSED', you, mob, 7714, 'Fire Strike', 4, 'RESIST')"), "")
        self.assertEqual(says(lua, FIRE_STRIKE_IN), RED + "|cffFF44444|r")

    def test_hits_on_you_only(self):
        lua = load("BattleTextDB = { filters = { { name = 'Renew', where = 'in' } } }")
        self.assertEqual(says(lua, "cleu('SPELL_PERIODIC_HEAL', {'0xP', 'Halfwit', 0x512}, you, 139, 'Renew', 2, "
                                   "300, 0, 0)"), "")
        self.assertEqual(says(lua, "cleu('SPELL_PERIODIC_HEAL', you, {'0xP', 'Halfwit', 0x512}, 139, 'Renew', 2, "
                                   "300, 0, 0)"), "+300")

    def test_notices_only(self):
        lua = load("BattleTextDB = { filters = { { name = 'Slice and Dice', where = 'notices' } } }")
        self.assertEqual(says(lua, "cleu('SPELL_AURA_APPLIED', you, you, 6774, 'Slice and Dice', 1, 'BUFF')"), "")
        self.assertEqual(says(lua, "cleu('SPELL_AURA_REMOVED', you, you, 6774, 'Slice and Dice', 1, 'BUFF')"), "")
        self.assertEqual(says(lua, "cleu('SPELL_ENERGIZE', you, you, 6774, 'Slice and Dice', 1, 40, 3)"), "")
        self.assertEqual(says(lua, "cleu('SPELL_DAMAGE', you, mob, 6774, 'Slice and Dice', 1, 9, 0, 1)"), "9")

    def test_part_of_a_name_and_any_case(self):
        lua = load("BattleTextDB = { filters = { { name = 'totem', where = 'all' } } }")
        self.assertEqual(says(lua, "cleu('SPELL_AURA_APPLIED', nil, you, 8836, 'Grace of Air Totem', 8, 'BUFF')"), "")
        self.assertEqual(says(lua, "cleu('SPELL_AURA_APPLIED', nil, you, 8836, 'Grace of Air', 8, 'BUFF')"),
                         "[Grace of Air]")


class Window(unittest.TestCase):
    def setUp(self):
        self.lua = load("BattleTextDB = { filters = {} }")

    def type(self, text):
        self.lua.execute(f"BattleTextHiddenName:SetText('{text}') "
                         "BattleTextHiddenName:GetScript('OnEnterPressed')()")

    def test_bt_filters_and_the_lines_page_open_it(self):
        lua = self.lua
        self.assertFalse(lua.eval("BattleTextWindow:IsShown()"))
        lua.execute("SlashCmdList.BATTLETEXT(' filters ')")
        self.assertTrue(lua.eval("BattleTextWindow:IsShown()"))
        lua.execute("BattleTextWindow:Hide() settingsWindow.click(settingsWindow.row("
                    "settingsWindow.find('BattleText'), 'Hidden spells'))")
        self.assertTrue(lua.eval("BattleTextWindow:IsShown()"))
        self.assertIn("BattleTextWindow", lua.eval("table.concat(UISpecialFrames, ',')").split(","))

    def test_a_typed_name_hides_at_once_and_twice_is_once(self):
        lua = self.lua
        self.assertNotEqual(says(lua, FIRE_STRIKE_OUT), "")  # worked out once, then remembered
        lua.execute("__addon_ns.Window('hidden')")
        self.type("  fire strike ")
        self.type("Fire Strike")
        self.assertEqual(names(lua), "fire strike=all")
        self.assertEqual(shown_lines(lua), "fire strike")
        self.assertEqual(says(lua, FIRE_STRIKE_OUT), "")

    def test_a_typed_spell_id_takes_its_name(self):
        lua = self.lua
        lua.execute("spellNames[6774] = 'Slice and Dice' icons[6774] = 'Interface\\\\Icons\\\\Ability_Rogue_SliceDice'"
                    " __addon_ns.Window('hidden')")
        self.type("6774")
        self.type("999999")
        self.assertEqual(names(lua), "Slice and Dice=all")
        line = "__addon_ns.filterLines[1].icon"
        self.assertEqual(lua.eval(f"{line}.texture"), "Interface\\Icons\\Ability_Rogue_SliceDice")

    def test_recent_lists_the_spells_seen_newest_first_with_the_fixed_icon(self):
        lua = self.lua
        lua.execute(r"icons[7714] = 'Interface\\Icons\\Spell_Shadow_ShadowBolt'")
        says(lua, FIRE_STRIKE_OUT + " cleu('SPELL_DAMAGE', you, mob, 133, 'Fireball', 4, 300, 0, 4) "
             + FIRE_STRIKE_OUT + " cleu('SWING_DAMAGE', you, mob, 100, 0, 1)")
        lua.execute("__addon_ns.Window('hidden')")
        recent = "__addon_ns.menus.recent"
        self.assertEqual(lua.eval(f"menuTexts({recent})"),
                         "|TInterface\\Icons\\Spell_Fire_FlameBolt:16:16|t Fireball|"
                         "|TInterface\\Icons\\Spell_Fire_Fire:16:16|t Fire Strike")
        lua.execute(f"pick({recent}, 'Fire Strike')")
        self.assertEqual(names(lua), "Fire Strike=all")
        self.assertEqual(lua.eval("__addon_ns.filterLines[1].icon.texture"), "Interface\\Icons\\Spell_Fire_Fire")
        self.assertEqual(lua.eval(f"menuTexts({recent})"), "|TInterface\\Icons\\Spell_Fire_FlameBolt:16:16|t Fireball")
        lua.execute(f"pick({recent}, 'Fireball')")
        self.assertEqual(lua.eval(f"menuTexts({recent})"), "No new spells yet")

    def test_recent_keeps_twenty(self):
        lua = self.lua
        says(lua, " ".join(f"cleu('SPELL_DAMAGE', you, mob, {i}, 'Spell {i}', 1, 5, 0, 1)" for i in range(1, 26)))
        self.assertEqual(lua.eval("#__addon_ns.recent"), 20)
        self.assertEqual(lua.eval("__addon_ns.recent[1].name"), "Spell 25")

    def test_the_place_menu_and_remove(self):
        lua = self.lua
        lua.execute("__addon_ns.Window('hidden')")
        self.type("Fire Strike")
        where = "__addon_ns.filterLines[1].where"
        self.assertEqual(lua.eval(f"selected({where})"), "Everywhere")
        self.assertEqual(lua.eval(f"menuTexts({where})"), "Everywhere|Your hits|Hits on you|Notices")
        lua.execute(f"pick({where}, 'Hits on you')")
        self.assertEqual(names(lua), "Fire Strike=in")
        self.assertNotEqual(says(lua, FIRE_STRIKE_OUT), "")
        self.assertEqual(says(lua, FIRE_STRIKE_IN), "")
        lua.execute("run(__addon_ns.filterLines[1].remove, 'OnClick')")
        self.assertEqual(names(lua), "")
        self.assertEqual(shown_lines(lua), "")
        self.assertNotEqual(says(lua, FIRE_STRIKE_IN), "")

    def test_a_long_list_scrolls(self):
        lua = self.lua
        lua.execute("for i = 1, 15 do table.insert(BattleTextDB.filters, { name = 'Spell ' .. i, where = 'all' }) end "
                    "__addon_ns.Window('hidden')")
        self.assertEqual(shown_lines(lua).split(",")[0], "Spell 1")
        self.assertEqual(len(shown_lines(lua).split(",")), 12)
        lua.execute("run(__addon_ns.filterLines[1].parent, 'OnMouseWheel', -1)")
        self.assertEqual(shown_lines(lua).split(",")[0], "Spell 2")
        self.type("Spell 16")
        self.assertEqual(shown_lines(lua).split(",")[-1], "Spell 16")


class Overheals(unittest.TestCase):
    FULL = "cleu('SPELL_HEAL', {'0xD', 'Demelli', 0x512}, you, 2054, 'Heal', 2, 132, 132, 0)"

    def test_a_heal_that_healed_nothing_is_hidden_until_the_row_is_off(self):
        lua = load()
        self.assertEqual(says(lua, self.FULL), "")
        self.assertEqual(says(lua, "cleu('SPELL_HEAL', {'0xD', 'Demelli', 0x512}, you, 2054, 'Heal', 2, 200, 50, 0)"),
                         "+150 (Demelli)|cff00B47F <50>|r")
        lua.execute("settingsWindow.use('BattleText_hideOverheals', false)")
        self.assertEqual(says(lua, self.FULL), "+0 (Demelli)|cff00B47F <132>|r")


if __name__ == "__main__":
    unittest.main()
