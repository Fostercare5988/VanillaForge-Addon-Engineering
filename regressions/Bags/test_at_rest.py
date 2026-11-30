"""Nothing at rest (spec 4.5, test 17): no OnUpdate, no repeating timer, a closed
window hears only its show events. Bags 1.0, written new 2026-11-22.
"""
import unittest
from bags_env import load, frame


class AtRest(unittest.TestCase):
    def test_no_onupdate_and_no_timer_after_login_a_zone_change_and_a_loading_screen(self):
        lua = load()
        lua.execute("fire('ZONE_CHANGED_NEW_AREA'); fire('PLAYER_ENTERING_WORLD'); step(1); step(1)")
        self.assertEqual(lua.eval("onUpdates()"), 0)
        self.assertEqual(lua.eval("liveTimers()"), 0)
        self.assertIsNone(lua.eval("luaErrors[1]"))

    def test_closed_windows_listen_to_nothing(self):
        lua = load()
        self.assertEqual(lua.eval("listening(BagsInventory)"), "")
        self.assertEqual(lua.eval("listening(BagsBank)"), "")
        lua.execute("ToggleBackpack(); ToggleBackpack()")
        self.assertEqual(lua.eval("listening(BagsInventory)"), "")

    def test_a_loot_burst_with_both_windows_closed_calls_no_container_function(self):
        lua = load()
        lua.execute("forget()")
        for i in range(12):
            lua.execute(f"fire('BAG_UPDATE', {i % 5}); fire('ITEM_LOCK_CHANGED'); fire('BAG_UPDATE_COOLDOWN')")
        lua.execute("fire('BAG_UPDATE_DELAYED'); fire('BAG_NEW_ITEMS_UPDATED')")
        frame(lua)
        self.assertEqual(lua.eval("count('GetContainerItemInfo')"), 0)
        self.assertEqual(lua.eval("count('GetItemTempEnchantInfo')"), 0)

    def test_an_open_window_coalesces_a_burst_into_one_timer_per_frame(self):
        lua = load()
        lua.execute("ToggleBackpack(); forget()")
        for _ in range(6):
            lua.execute("fire('ITEM_LOCK_CHANGED'); fire('BAG_UPDATE_COOLDOWN')")
        self.assertEqual(lua.eval("liveTimers()"), 1)
        frame(lua)
        self.assertEqual(lua.eval("liveTimers()"), 0)
        self.assertEqual(lua.eval("count('GetContainerItemInfo')"), 4, "the filled slots only")

    def test_the_stock_bank_frame_no_longer_opens(self):
        lua = load()
        self.assertFalse(lua.eval("receives(BankFrame, 'BANKFRAME_OPENED')"))

    def test_stray_saved_keys_are_swept(self):
        lua = load("BagsDB = { bagBar = { inventory = true, bank = false }, cols = 10, showSortButton = 0 }")
        self.assertIsNone(lua.eval("BagsDB.cols"))
        self.assertIsNone(lua.eval("BagsDB.showSortButton"))
        self.assertTrue(lua.eval("BagsDB.bagBar.inventory"))



# The audit of 2026-11-30: /lag measured 15 to 23 ms at the first opening (Window.lua
# OnShow), the slots being made then, three frames each.
COUNT_FRAMES = """
made = {}
local create = CreateFrame
function CreateFrame(kind, ...) made[kind] = (made[kind] or 0) + 1; return create(kind, ...) end
"""


class Cost(unittest.TestCase):
    def test_the_slots_are_made_under_the_loading_screen_not_at_the_first_opening(self):
        lua = load()
        self.assertEqual(lua.eval("#BagsInventory.holders[1].buttons"), 20, "made at PLAYER_ENTERING_WORLD")
        lua.execute(COUNT_FRAMES + "ToggleBackpack()")
        self.assertIsNone(lua.eval("made.Button"))
        self.assertEqual(lua.eval("shownButtons('inventory')"), 36)

    def test_a_slot_is_one_frame_until_it_needs_a_cooldown_or_a_border(self):
        lua = load()
        lua.execute("ToggleBackpack()")
        self.assertIsNone(lua.eval("button('inventory', 0, 5).cooldown"), "empty")
        self.assertIsNone(lua.eval("button('inventory', 0, 5).edge"))
        self.assertIsNone(lua.eval("button('inventory', 0, 1).edge"), "a common item")
        lua.execute("cds['0:1'] = { 200, 60, 1 }; fire('BAG_UPDATE_COOLDOWN')")
        frame(lua)
        self.assertEqual(lua.eval("button('inventory', 0, 1).cooldown.cdDuration"), 60)

    def test_opening_again_lays_nothing_out_unless_the_shape_changed(self):
        lua = load()
        lua.execute("ToggleBackpack(); ToggleBackpack()"
                    "; laid = 0; local clear = Widget.ClearAllPoints"
                    "; function Widget:ClearAllPoints() laid = laid + 1; return clear(self) end")
        lua.execute("ToggleBackpack()")
        self.assertEqual(lua.eval("laid"), 0)
        lua.execute("ToggleBackpack(); settingsWindow.use('Bags_columns', 13); ToggleBackpack()")
        self.assertEqual(lua.eval("BagsInventory:GetWidth()"), 13 * 40 + 13, "columns set while it was closed")

    def test_a_lock_pass_that_changes_nothing_writes_nothing(self):
        lua = load()
        lua.execute("ToggleBackpack(); writes = 0; local color = Widget.SetVertexColor"
                    "; function Widget:SetVertexColor(...) writes = writes + 1; return color(self, ...) end")
        lua.execute("fire('ITEM_LOCK_CHANGED')")
        frame(lua)
        self.assertEqual(lua.eval("writes"), 0)
        lua.execute("bags[0].slots[1].locked = true; fire('ITEM_LOCK_CHANGED')")
        frame(lua)
        self.assertEqual(lua.eval("writes"), 1, "the one slot that locked")

    def test_a_bank_visit_reads_each_bank_slot_once_to_draw_and_once_for_the_record(self):
        lua = load()
        lua.execute("forget(); openBank()")
        # 40 bank slots (24 and bag 5's 16) drawn and recorded, the inventory's 36 drawn.
        self.assertEqual(lua.eval("count('GetContainerItemInfo')"), 40 + 40 + 36)
        self.assertEqual(lua.eval("BagsStore[\"Y'Shaarj\"].Claude.bags[5][3]"), "13209,2")


if __name__ == "__main__":
    unittest.main()
