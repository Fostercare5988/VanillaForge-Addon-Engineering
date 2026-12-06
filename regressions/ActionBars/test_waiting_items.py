"""Items that are not in the bags wait for them (spec K5; test 6)."""
import unittest
from fb_env import load

SAVED = '''ActionBarsDB = { profiles = {
    PVP = { actions = { [1] = { kind = 'item', id = 300 }, [2] = { kind = 'item', id = 400 } } },
    PVE = { actions = { [3] = { kind = 'item', id = 500 } } },
} }'''


class Waiting(unittest.TestCase):
    def test_the_slot_is_emptied_then_filled_when_the_item_arrives(self):
        lua = load(SAVED, "bars[1] = { kind = 'spell', id = 9 }")
        self.assertEqual(lua.eval("busyFrames()"), "", "nothing listens before a slot waits")
        lua.execute("ActionBars.LoadProfile('PVP')")
        self.assertIsNone(lua.eval("bars[1]"), "the other profile's button goes")
        self.assertIn("Shown until they reach your bags: Item 300, Item 400.", lua.eval("chatText()"))
        self.assertEqual(lua.eval("busyFrames()"), "ACTIONBAR_SLOT_CHANGED,BAG_UPDATE_DELAYED,PLAYER_REGEN_ENABLED")
        lua.execute("give(300) bagsChanged()")
        self.assertEqual(lua.eval("bars[1].kind .. bars[1].id"), "item300")
        self.assertIn("Placed Item 300.", lua.eval("chatText()"))
        self.assertNotEqual(lua.eval("busyFrames()"), "", "item 400 still waits")
        lua.execute("give(400) bagsChanged()")
        self.assertEqual(lua.eval("bars[2].id"), 400)
        self.assertEqual(lua.eval("busyFrames()"), "", "nothing listens once no slot waits")

    def test_a_new_load_ends_the_old_waits(self):
        lua = load(SAVED)
        lua.execute("ActionBars.LoadProfile('PVP') ActionBars.LoadProfile('PVE') give(300) bagsChanged()")
        self.assertIsNone(lua.eval("bars[1]"))
        lua.execute("give(500) bagsChanged()")
        self.assertEqual(lua.eval("bars[3].id"), 500)
        self.assertEqual(lua.eval("busyFrames()"), "")

    def test_a_slot_the_player_filled_is_left_alone(self):
        lua = load(SAVED)
        lua.execute("ActionBars.LoadProfile('PVP') bars[1] = { kind = 'spell', id = 9 } give(300) bagsChanged()")
        self.assertEqual(lua.eval("bars[1].kind"), "spell")

    def test_in_combat_it_waits_for_the_fight_to_end(self):
        lua = load(SAVED)
        lua.execute("ActionBars.LoadProfile('PVP') combat = true give(300) bagsChanged()")
        self.assertIsNone(lua.eval("bars[1]"))
        lua.execute("combat = nil fire('PLAYER_REGEN_ENABLED')")
        self.assertEqual(lua.eval("bars[1].id"), 300)

    def test_a_locked_item_that_arrives_is_tried_again(self):
        lua = load(SAVED)
        lua.execute("ActionBars.LoadProfile('PVP') give(300, 1, true) bagsChanged()")
        self.assertIsNone(lua.eval("bars[1]"))
        lua.execute("bags[1].locked = nil bagsChanged()")
        self.assertEqual(lua.eval("bars[1].id"), 300)

    def test_an_item_already_in_its_slot_stays_though_none_is_left(self):
        lua = load(SAVED, "bars[1] = { kind = 'item', id = 300 }")
        lua.execute("ActionBars.LoadProfile('PVP')")
        self.assertEqual(lua.eval("bars[1].id"), 300)
        self.assertIn("Item 400.", lua.eval("chatText()"))
        self.assertNotIn("Item 300", lua.eval("chatText()"))

    def test_an_item_with_none_left_moves_from_a_slot_the_profile_changes(self):
        lua = load(SAVED, "bars[1] = { kind = 'spell', id = 9 } bars[7] = { kind = 'item', id = 300 }")
        lua.execute("ActionBars.LoadProfile('PVP')")
        self.assertEqual(lua.eval("bars[1].kind .. bars[1].id"), "item300", "placed with none in the bags")
        self.assertIsNone(lua.eval("bars[7]"), "the spell went to slot 7, which the profile has empty")
        self.assertIsNone(lua.eval("cursor"))
        self.assertIn('Loaded "PVP": 2 buttons changed.', lua.eval("chatText()"))
        self.assertIn("Shown until they reach your bags: Item 400.", lua.eval("chatText()"))

    def test_a_moved_item_leaves_an_empty_slot_counted(self):
        lua = load(SAVED, "bars[7] = { kind = 'item', id = 400 }")
        lua.execute("ActionBars.LoadProfile('PVP')")
        self.assertEqual(lua.eval("bars[2].id"), 400)
        self.assertIsNone(lua.eval("bars[7]"))
        self.assertIn("2 buttons changed", lua.eval("chatText()"))

    def test_a_slot_the_profile_keeps_the_item_in_is_not_taken_from(self):
        lua = load("""ActionBarsDB = { profiles = { PVP = { actions = {
            [1] = { kind = 'item', id = 300 }, [2] = { kind = 'item', id = 300 } } } } }""",
                   "bars[1] = { kind = 'item', id = 300 }")
        lua.execute("ActionBars.LoadProfile('PVP')")
        self.assertEqual(lua.eval("bars[1].id"), 300)
        self.assertIsNone(lua.eval("bars[2]"))
        self.assertIn("Shown until they reach your bags: Item 300.", lua.eval("chatText()"))

    def test_a_waiting_slot_shows_its_item_greyed_with_none_left(self):
        # The player's wish (2026-12-06): a load sets every bar, items not in the
        # bags too. No 1.12 call puts an item you have none of on the cursor.
        lua = load(SAVED)
        lua.execute("ActionBars.LoadProfile('PVP')")
        self.assertEqual(lua.eval("ActionBarsDB.waiting[1]"), 300)
        b = "button('main', 1)"
        self.assertEqual(lua.eval(f"{b}.icon.texture"), "itemTex:300")
        self.assertEqual(lua.eval(f"{b}.usable"), 3, "greyed: not usable")
        self.assertEqual(lua.eval(f"{b}.shownCount"), 0)
        lua.execute(f"run({b}, 'OnEnter')")
        self.assertEqual(lua.eval("GameTooltip.shows"), "SetHyperlink item:300")
        self.assertIsNone(lua.eval("button('main', 3).icon.texture"), "a slot that waits for nothing stays empty")

    def test_the_waits_are_kept_over_a_logout(self):
        lua = load("ActionBarsDB = { waiting = { [1] = 300 } }")
        self.assertEqual(lua.eval("button('main', 1).icon.texture"), "itemTex:300")
        lua.execute("give(300) bagsChanged()")
        self.assertEqual(lua.eval("bars[1].id"), 300)
        self.assertIsNone(lua.eval("ActionBarsDB.waiting"))
        self.assertEqual(lua.eval("busyFrames()"), "", "nothing listens once no slot waits")

    def test_saving_keeps_the_items_that_wait(self):
        lua = load(SAVED)
        lua.execute("ActionBars.LoadProfile('PVP') StaticPopup_Show('ACTIONBARS_NEW') accept('Copy')")
        self.assertEqual(lua.eval("ActionBarsDB.profiles.Copy.actions[1].kind"), "item")
        self.assertEqual(lua.eval("ActionBarsDB.profiles.Copy.actions[2].id"), 400)

    def test_shift_right_click_ends_a_wait(self):
        lua = load(SAVED)
        lua.execute("ActionBars.LoadProfile('PVP') shift = true run(button('main', 1), 'OnClick', 'RightButton') shift = nil")
        self.assertIsNone(lua.eval("button('main', 1).icon.texture"))
        self.assertIsNone(lua.eval("ActionBarsDB.waiting[1]"))
        lua.execute("give(300) bagsChanged()")
        self.assertIsNone(lua.eval("bars[1]"))

    def test_a_button_dropped_on_a_waiting_slot_ends_its_wait(self):
        lua = load(SAVED)
        lua.execute("ActionBars.LoadProfile('PVP') bars[1] = { kind = 'spell', id = 9 } fire('ACTIONBAR_SLOT_CHANGED', 1)")
        self.assertIsNone(lua.eval("ActionBarsDB.waiting[1]"))
        lua.execute("bars[1] = nil fire('ACTIONBAR_SLOT_CHANGED', 1)")
        self.assertIsNone(lua.eval("button('main', 1).icon.texture"), "the item does not come back")
        lua.execute("bars[2] = { kind = 'spell', id = 9 } fire('ACTIONBAR_SLOT_CHANGED', 0)")
        self.assertIsNone(lua.eval("ActionBarsDB.waiting"), "a change of every slot ends the rest")
        self.assertEqual(lua.eval("busyFrames()"), "")


if __name__ == "__main__":
    unittest.main()
