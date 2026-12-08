"""Items light up for a waiting enchant (spec-enchant-targets-2026-12-08, Bags 1.3.0):
an enchant, oil or stone that waits for an item lights the bag items it fits and
dims the rest, opens the bags when something in them fits and shuts them again
when it ends; and the next-frame redraw makes no timer container per call.
"""
import unittest
from bags_env import load, frame

THUNDERFURY = "1:2"  # bag 1, slot 2: the item the stone fits


def icon(lua, bag, slot, field):
    return lua.eval(f"button('inventory', {bag}, {slot}).{field}")


class Light(unittest.TestCase):
    def test_a_fitting_enchant_opens_the_bags_lights_its_item_and_dims_the_rest(self):
        lua = load()
        lua.execute(f"startEnchant({{ '{THUNDERFURY}' }})")
        self.assertTrue(lua.eval("BagsInventory:IsShown()"))
        frame(lua)
        self.assertTrue(lua.eval("lit(button('inventory', 1, 2))"))
        self.assertEqual(icon(lua, 1, 2, "grey"), 1)
        for bag, slot in ((0, 1), (0, 16), (1, 16)):
            self.assertFalse(lua.eval(f"lit(button('inventory', {bag}, {slot}))"))
            self.assertEqual(icon(lua, bag, slot, "grey"), 0.3, "dimmed as a search dims")
            self.assertTrue(icon(lua, bag, slot, "icon.desaturated"))
        self.assertFalse(lua.eval("lit(button('inventory', 0, 2))"), "an empty slot stays as it is")
        self.assertNotEqual(icon(lua, 0, 2, "grey"), 0.3)
        self.assertIsNone(lua.eval("luaErrors[1]"))

    def test_its_end_shuts_the_bags_it_opened(self):
        lua = load()
        lua.execute(f"startEnchant({{ '{THUNDERFURY}' }})")
        frame(lua)
        lua.execute("endEnchant()")
        frame(lua)
        self.assertFalse(lua.eval("BagsInventory:IsShown()"))
        lua.execute("ToggleBackpack()")
        self.assertFalse(lua.eval("lit(button('inventory', 1, 2))"), "opened again later: nothing lit")
        self.assertEqual(icon(lua, 0, 1, "grey"), 1)

    def test_an_enchant_that_fits_nothing_in_the_bags_opens_nothing(self):
        lua = load()
        lua.execute("startEnchant({})")
        self.assertFalse(lua.eval("BagsInventory:IsShown()"))

    def test_bags_you_opened_stay_open_and_come_back_to_normal(self):
        lua = load()
        lua.execute(f"ToggleBackpack(); startEnchant({{ '{THUNDERFURY}' }})")
        frame(lua)
        self.assertTrue(lua.eval("lit(button('inventory', 1, 2))"))
        lua.execute("endEnchant()")
        frame(lua)
        self.assertTrue(lua.eval("BagsInventory:IsShown()"))
        self.assertFalse(lua.eval("lit(button('inventory', 1, 2))"))
        for bag, slot in ((0, 1), (0, 16), (1, 16)):
            self.assertEqual(icon(lua, bag, slot, "grey"), 1)
            self.assertFalse(icon(lua, bag, slot, "icon.desaturated"))

    def test_a_merchant_opening_them_meanwhile_keeps_them_open(self):
        lua = load()
        lua.execute(f"startEnchant({{ '{THUNDERFURY}' }}); OpenBackpack()")
        lua.execute("endEnchant()")
        frame(lua)
        self.assertTrue(lua.eval("BagsInventory:IsShown()"))
        lua.execute("CloseBackpack()")  # the merchant closing still shuts them
        self.assertFalse(lua.eval("BagsInventory:IsShown()"))

    def test_a_spell_that_is_not_an_enchant_changes_nothing(self):
        lua = load()
        lua.execute("ToggleBackpack(); forget(); fire('UPDATE_SPELL_TARGET_ITEM_CONTEXT')")
        frame(lua)
        self.assertEqual(lua.eval("count('DoesItemMatchTargetEnchantingSpell')"), 0)
        self.assertEqual(icon(lua, 0, 1, "grey"), 1)

    def test_the_bank_and_another_characters_bags_are_left_alone(self):
        lua = load()
        lua.execute("openBank()")
        lua.execute("startEnchant({ '-1:24', '1:2' })")
        frame(lua)
        self.assertFalse(lua.eval("lit(button('bank', -1, 24))"))
        self.assertNotEqual(lua.eval("button('bank', -1, 24).grey"), 0.3)
        self.assertTrue(lua.eval("lit(button('inventory', 1, 2))"))

    def test_a_closed_window_does_no_work_for_it(self):
        lua = load()
        lua.execute("forget(); enchanting = true; fire('UPDATE_SPELL_TARGET_ITEM_CONTEXT')")
        frame(lua)
        self.assertEqual(lua.eval("count('GetContainerItemInfo')"), 0)
        self.assertEqual(lua.eval("count('DoesItemMatchTargetEnchantingSpell')"), 0)


class Garbage(unittest.TestCase):
    def test_the_next_frame_redraw_passes_one_container_made_once(self):
        lua = load()
        lua.execute("ToggleBackpack(); step(0.01); before = C_FunctionContainers.fromFunctions")
        for _ in range(10):
            lua.execute("fire('ITEM_LOCK_CHANGED'); fire('BAG_UPDATE_COOLDOWN')")
            frame(lua)
        self.assertEqual(lua.eval("C_FunctionContainers.fromFunctions - before"), 0)
        self.assertEqual(lua.eval("liveTimers()"), 0)


if __name__ == "__main__":
    unittest.main()
