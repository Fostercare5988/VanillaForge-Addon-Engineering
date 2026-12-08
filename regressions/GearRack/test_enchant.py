"""Items light up for a waiting enchant (spec-enchant-targets-2026-12-08, GearRack
1.3.0): on the bars, in the menus and on the character window, the items an
enchant, oil or stone fits are lit and the rest dimmed until it ends; a menu
click puts it on that copy. And the next-frame timers pass containers made once.
"""
import unittest
from gr_env import load


def lit(lua, f):
    return lua.eval(f"({f}).lit ~= nil and ({f}).lit:IsShown() and true or false")


def dim(lua, f):
    return lua.eval(f"({f}).icon.desaturated and ({f}).ring.alpha == 0.25 and true or false")


class Bars(unittest.TestCase):
    def test_the_worn_item_it_fits_is_lit_the_rest_dimmed_and_all_back_after(self):
        lua = load()
        lua.execute("startEnchant({ '0xA' })")  # the main hand's dagger
        self.assertTrue(lit(lua, "GearRackGear16"))
        self.assertFalse(dim(lua, "GearRackGear16"))
        for f in ("GearRackGear17", "GearRackTrinket13", "GearRackTrinket14"):
            self.assertTrue(dim(lua, f), f)
            self.assertFalse(lit(lua, f), f)
        lua.execute("endEnchant()")
        for f in ("GearRackGear16", "GearRackGear17", "GearRackTrinket13"):
            self.assertFalse(lit(lua, f), f)
            self.assertIsNone(lua.eval(f"{f}.icon.desaturated"), f)
            self.assertEqual(lua.eval(f"{f}.ring.alpha or 1"), 1, f)

    def test_a_weapon_put_on_while_it_waits_shows_its_own_fit(self):
        lua = load()
        lua.execute("startEnchant({ '0xD' })")
        self.assertTrue(dim(lua, "GearRackGear16"))
        lua.execute("move('0xD', 16)")
        self.assertTrue(lit(lua, "GearRackGear16"))

    def test_a_spell_that_is_not_an_enchant_asks_nothing(self):
        lua = load()
        lua.execute("targeting = true; fire('UPDATE_SPELL_TARGET_ITEM_CONTEXT')")
        self.assertIsNone(lua.eval("calls.match"))
        self.assertFalse(dim(lua, "GearRackGear17"))


class Menus(unittest.TestCase):
    def test_bag_copies_it_fits_are_lit_and_take_it_on_a_click(self):
        lua = load()
        lua.execute("startEnchant({ '0xD', '0xA' }); hover(GearRackGear16)")
        buttons = {lua.eval(f"menuButton({i}).entry.guid") or "off": f"menuButton({i})"
                   for i in range(1, 7) if lua.eval(f"menuButton({i}) ~= nil")}
        self.assertTrue(lit(lua, buttons["0xD"]))
        self.assertTrue(dim(lua, buttons["0xE"]))
        self.assertTrue(dim(lua, buttons["off"]), "Take off is dimmed")
        lua.execute("pick('0xD')")
        self.assertEqual(lua.eval("picked[1]"), "0:1", "that copy, in bag 0 slot 1")
        self.assertIsNone(lua.eval("equips[1]"), "nothing equipped")
        self.assertEqual(lua.eval("worn[16]"), "0xA")

    def test_take_off_does_nothing_while_it_waits(self):
        lua = load()
        lua.execute("startEnchant({ '0xA' }); hover(GearRackGear16); pick('off')")
        self.assertEqual(lua.eval("worn[16]"), "0xA")
        self.assertIsNone(lua.eval("cursor"))

    def test_an_open_menu_follows_the_enchant(self):
        lua = load()
        lua.execute("hover(GearRackGear16)")
        lua.execute("startEnchant({ '0xD' })")
        self.assertTrue(lit(lua, "menuButton(2)") or lit(lua, "menuButton(1)"))
        lua.execute("endEnchant()")
        for i in range(1, 6):
            self.assertFalse(lit(lua, f"menuButton({i})"))
            self.assertIsNone(lua.eval(f"menuButton({i}).icon.desaturated"))

    def test_the_sets_menu_is_left_alone(self):
        lua = load()
        lua.execute("C_EquipmentSet.CreateEquipmentSet('PVE'); startEnchant({}); hover(GearRackSets)")
        self.assertFalse(lit(lua, "menuButton(1)"))
        self.assertIsNone(lua.eval("menuButton(1).icon.desaturated"))


class CharacterWindow(unittest.TestCase):
    def test_its_slots_are_lit_or_covered_while_it_shows_and_bare_after(self):
        lua = load()
        lua.execute("CharacterFrame:Show(); startEnchant({ '0xA' })")
        self.assertTrue(lua.eval("CharacterMainHandSlot.grLit:IsShown()"))
        self.assertFalse(lua.eval("CharacterMainHandSlot.grDim:IsShown()"))
        self.assertTrue(lua.eval("CharacterSecondaryHandSlot.grDim:IsShown()"))
        self.assertIsNone(lua.eval("CharacterNeckSlot.grLit"), "an empty slot stays as it is")
        lua.execute("endEnchant()")
        self.assertFalse(lua.eval("CharacterMainHandSlot.grLit:IsShown()"))
        self.assertFalse(lua.eval("CharacterSecondaryHandSlot.grDim:IsShown()"))

    def test_opened_while_it_waits(self):
        lua = load()
        lua.execute("startEnchant({ '0xA' })")
        self.assertIsNone(lua.eval("CharacterMainHandSlot.grLit"), "closed: nothing made")
        lua.execute("CharacterFrame:Show(); PaperDollFrame:Hide(); PaperDollFrame:Show()")
        self.assertTrue(lua.eval("CharacterMainHandSlot.grLit:IsShown()"))


class Garbage(unittest.TestCase):
    def test_next_frame_timers_pass_containers_made_once(self):
        lua = load()
        lua.execute("made0, fn0 = C_FunctionContainers.made, C_FunctionContainers.fromFunctions")
        for _ in range(3):
            lua.execute("hover(GearRackGear16); leave(GearRackGear16); leave(GearRackMenu)")
            lua.execute("fire('EQUIPMENT_SETS_CHANGED'); fire('UNIT_SPELLCAST_STOP', 'player'); step(0.01)")
        self.assertEqual(lua.eval("C_FunctionContainers.fromFunctions - fn0"), 0)
        self.assertEqual(lua.eval("C_FunctionContainers.made - made0"), 0)


if __name__ == "__main__":
    unittest.main()
