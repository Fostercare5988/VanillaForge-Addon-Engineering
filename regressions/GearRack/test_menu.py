"""Menus and one item (spec 4.5 tests 4 and 5): what a menu lists, how it
closes, its buttons' look, and a choice that cannot happen now waits."""
import unittest
from gr_env import load, values

# A menu button's textures: draw layer, file and blend.
TEXTURES = '''(function(b) local t = {} for _, w in ipairs(widgets) do
    if w.parent == b and w.kind == "Texture" then
        t[#t + 1] = tostring(w.layer) .. "=" .. tostring(w.texture) .. (w.blend and ("/" .. w.blend) or "") end end
    table.sort(t) return table.concat(t, ",") end)(menuButton(1))'''


class Look(unittest.TestCase):
    def test_menu_items_wear_the_square_frame_the_glow_and_their_rarity_ring(self):
        lua = load()
        lua.execute("hover(GearRackGear16)")
        self.assertEqual(lua.eval("menuButton(1).entry.guid"), "0xE")  # epic
        self.assertEqual(values(lua, "menuButton(1).ring.border"), [0.85, 0.2, 1, 1])
        self.assertEqual(lua.eval("menuButton(1).ring.backdrop.edgeSize"), 16)
        textures = lua.eval(TEXTURES).split(",")
        self.assertIn("ARTWORK=Interface\\Buttons\\UI-Quickslot2", textures)
        self.assertIn("HIGHLIGHT=Interface\\Buttons\\ButtonHilight-Square/ADD", textures)
        self.assertIn("BACKGROUND=icon:Anasterian's Legacy", textures)

    def test_the_drawer_has_the_trinket_bars_smaller_ring(self):
        lua = load()
        lua.execute("hover(GearRackTrinket13)")
        self.assertEqual(lua.eval("menuItems()"), "0x13")
        self.assertEqual(lua.eval("menuButton(1).ring.backdrop.edgeSize"), 12)
        self.assertEqual(values(lua, "menuButton(1).ring.border"), [0.85, 0.2, 1, 1])
        lua.execute("leave(GearRackTrinket13) hover(GearRackGear16)")
        self.assertEqual(lua.eval("menuButton(1).ring.backdrop.edgeSize"), 16, "a reused button takes the gear size")

    def test_the_take_off_button_shows_the_empty_slot_and_no_ring(self):
        # Entry 6 is an epic item's first, then the empty button's (a pooled entry).
        lua = load(setup='item("0x19", 1016, "Spare Dagger", "INVTYPE_WEAPON", 4); carry(2, 1, "0x19")')
        lua.execute("hover(GearRackGear16)")
        self.assertEqual(len(lua.eval("menuItems()").split(",")), 7)
        lua.execute("bags[2][1] = nil fire('BAG_UPDATE_DELAYED')")
        self.assertEqual(lua.eval("menuItems()").split(",")[-1], "off")
        off = "menuButton(6)"
        self.assertTrue(lua.eval(f"{off}.entry.off"))
        self.assertEqual(lua.eval(f"{off}.icon.texture"), "slotTex:MainHandSlot")
        self.assertEqual(lua.eval(f"{off}.ring.border[4]"), 0)


class Menu(unittest.TestCase):
    def test_bag_items_that_fit_and_can_be_worn_never_the_one_in_the_slot(self):
        lua = load()
        lua.execute("hover(GearRackGear16)")
        items = lua.eval("menuItems()").split(",")
        # The off hand's dagger, the bag daggers, both copies of Twin Blade; not
        # the Ripper (worn there), not the axe (cannot be worn); the empty button last.
        self.assertEqual(sorted(items[:-1]), sorted(["0xB", "0xD", "0xE", "0xF1", "0xF2"]))
        self.assertEqual(items[-1], "off")
        self.assertEqual(items[:2], ["0xE", "0xD"], "epic first, then by name")

    def test_a_one_hander_in_the_off_hand_only_with_dual_wield(self):
        lua = load(setup="dualWield = false")
        lua.execute("hover(GearRackGear17)")
        self.assertEqual(lua.eval("menuItems()"), "off")
        lua.execute("leave(GearRackGear17) dualWield = true hover(GearRackGear17)")
        self.assertIn("0xF1", lua.eval("menuItems()"))

    def test_with_the_repair_hammer_no_menu_and_a_click_repairs(self):
        lua = load(setup="repairing = true")
        lua.execute("hover(GearRackGear16)")
        self.assertFalse(lua.eval("GearRackMenu:IsShown()"), "as 1.x: no menu over the hammer")
        lua.execute("click(GearRackTrinket14)")
        self.assertEqual(lua.eval("cursor"), "0x12", "the character window's pickup, which repairs")
        self.assertIsNone(lua.eval("used[1]"), "the trinket is not used")
        lua.execute("cursor = nil leave(GearRackGear16) repairing = false hover(GearRackGear16)")
        self.assertTrue(lua.eval("GearRackMenu:IsShown()"))

    def test_an_open_menu_hears_no_swap_event_of_its_own(self):
        lua = load()
        lua.execute("hover(GearRackGear16)")
        self.assertTrue(lua.eval("GearRackMenu:IsEventRegistered('PLAYER_EQUIPMENT_CHANGED')"))
        self.assertFalse(lua.eval("GearRackMenu:IsEventRegistered('EQUIPMENT_SWAP_FINISHED')"))

    def test_no_empty_button_for_an_empty_slot_and_no_menu_with_nothing(self):
        lua = load(setup="worn[18] = nil")
        lua.execute("hover(GearRackGear18)")
        self.assertFalse(lua.eval("GearRackMenu:IsShown()"))

    def test_the_sets_menu_by_name_with_the_worn_set_marked(self):
        lua = load(setup='makeSet("PVP", "I1", {}) makeSet("Instant", "I2", {})')
        lua.execute("for s = 1, 19 do sets[2].slots[s] = 'ignored' end hover(GearRackSets)")
        self.assertEqual(lua.eval("menuItems()"), "set:Instant,set:PVP")
        self.assertEqual(values(lua, "menuButton(1).ring.border"), [1, 0.82, 0, 1], "the worn set: a gold ring")
        self.assertEqual(lua.eval("menuButton(2).ring.border[4]"), 0)
        self.assertEqual(lua.eval("menuButton(1).label.text"), "Instant")
        lua.execute("click(menuButton(2))")
        self.assertEqual(lua.eval("usedSets[1]"), "PVP")

    def test_it_closes_when_the_pointer_leaves_owner_and_menu_and_stays_between(self):
        lua = load()
        lua.execute("hover(GearRackGear16) GearRackGear16.mouse = false GearRackMenu.mouse = true"
                    " run(GearRackGear16, 'OnLeave') step(0.11)")
        self.assertTrue(lua.eval("GearRackMenu:IsShown()"))
        lua.execute("leave(GearRackMenu)")
        self.assertFalse(lua.eval("GearRackMenu:IsShown()"))
        self.assertEqual(lua.eval("tickers()"), 0)
        self.assertFalse(lua.eval("GearRackMenu:IsEventRegistered('BAG_UPDATE_DELAYED')"))

    def test_an_open_menu_follows_the_bags(self):
        lua = load()
        lua.execute("hover(GearRackGear16)")
        self.assertEqual(lua.eval("menuItems()"), "0xE,0xD,0xB,0xF1,0xF2,off")
        lua.execute("bags[0][1] = nil fire('BAG_UPDATE_DELAYED')")
        self.assertEqual(lua.eval("menuItems()"), "0xE,0xB,0xF1,0xF2,off")

    def test_a_bar_menu_is_a_narrow_column_above_the_button(self):
        lua = load()
        lua.execute("hover(GearRackGear16)")  # six items: two wide, three high
        self.assertEqual(lua.eval("GearRackMenu:GetWidth()"), 4 * 2 + 40 + 36)
        self.assertEqual(lua.eval("GearRackMenu:GetHeight()"), 4 * 2 + 3 * 40 - 4)
        # The first item sits right above the button, the next beside it, then up.
        self.assertEqual(lua.eval("{ menuButton(1):GetPoint(1) }")[4], 4)
        self.assertEqual(lua.eval("{ menuButton(1):GetPoint(1) }")[5], 4)
        self.assertEqual(lua.eval("{ menuButton(3):GetPoint(1) }")[5], 44)
        # The trinket bar stands upright: its drawer is one line away from it.
        lua.execute("leave(GearRackGear16) hover(GearRackTrinket13)")
        self.assertEqual(lua.eval("GearRackMenu:GetWidth()"), 4 * 2 + 36)
        self.assertEqual(lua.eval("GearRackMenu:GetHeight()"), 4 * 2 + 36)

    def test_a_menu_opens_away_from_the_screen_edge(self):
        lua = load()
        lua.execute("hover(GearRackGear16)")  # a bar across, in the lower half
        self.assertEqual(lua.eval("(select(1, GearRackMenu:GetPoint(1)))"), "BOTTOMLEFT")
        lua.execute("leave(GearRackGear16) GearRackTrinket13.left, GearRackTrinket13.top = 100, 500")
        lua.execute("hover(GearRackTrinket13)")  # a bar down, in the left half
        self.assertEqual(lua.eval("(select(3, GearRackMenu:GetPoint(1)))"), "TOPRIGHT")


class OneItem(unittest.TestCase):
    def test_a_click_equips_that_copy(self):
        lua = load()
        lua.execute("hover(GearRackGear16) pick('0xF2')")
        self.assertEqual(lua.eval("equips[1]"), "0xF2>16")
        self.assertEqual(lua.eval("worn[16]"), "0xF2")
        self.assertFalse(lua.eval("GearRackMenu:IsShown()"))

    def test_right_click_on_a_trinket_gives_the_other_slot(self):
        lua = load()
        lua.execute("hover(GearRackTrinket13) pick('0x13', 'RightButton')")  # Hand of Justice
        self.assertEqual(lua.eval("equips[1]"), "0x13>14")

    def test_in_combat_a_weapon_at_once_and_armor_after_combat(self):
        lua = load(setup="combat = true")
        lua.execute("hover(GearRackGear16) pick('0xD')")
        self.assertEqual(lua.eval("worn[16]"), "0xD")
        lua.execute("hover(CharacterHeadSlot) pick('0x17')")
        self.assertEqual(lua.eval("worn[1]"), "0x16")
        lua.execute("combat = false fire('PLAYER_REGEN_ENABLED')")
        self.assertEqual(lua.eval("worn[1]"), "0x17")

    def test_dead_until_alive(self):
        lua = load(setup="dead = true")
        lua.execute("hover(GearRackGear16) pick('0xD')")
        self.assertEqual(lua.eval("worn[16]"), "0xA")
        self.assertEqual(lua.eval("GearRackGear16.wait.texture"), "icon:Satyr Claw")
        self.assertTrue(lua.eval("GearRackGear16.wait:IsShown()"))
        lua.execute("dead = false fire('PLAYER_ALIVE')")
        self.assertEqual(lua.eval("worn[16]"), "0xD")
        self.assertFalse(lua.eval("GearRackGear16.wait:IsShown()"))

    def test_a_locked_item_at_item_lock_changed(self):
        lua = load(setup="locked['0xD'] = true")
        lua.execute("hover(GearRackGear16) pick('0xD')")
        self.assertIsNone(lua.eval("equips[1]"))
        lua.execute("locked['0xD'] = nil fire('ITEM_LOCK_CHANGED')")
        self.assertEqual(lua.eval("worn[16]"), "0xD")

    def test_a_new_choice_replaces_and_the_same_again_cancels(self):
        lua = load(setup="dead = true")
        lua.execute("hover(GearRackGear16) pick('0xD') hover(GearRackGear16) pick('0xE')")
        self.assertEqual(lua.eval("GearRackGear16.wait.texture"), "icon:Anasterian's Legacy")
        lua.execute("leave(GearRackGear16) hover(GearRackGear16) pick('0xE')")
        self.assertFalse(lua.eval("GearRackGear16.wait:IsShown()"))
        lua.execute("dead = false fire('PLAYER_ALIVE')")
        self.assertEqual(lua.eval("worn[16]"), "0xA")

    def test_an_item_gone_from_the_bags_drops_the_choice(self):
        lua = load(setup="dead = true")
        lua.execute("hover(GearRackGear16) pick('0xD')")
        lua.execute("bags[0][1] = nil fire('BAG_UPDATE_DELAYED')")
        self.assertFalse(lua.eval("GearRackGear16.wait:IsShown()"))
        self.assertNotIn("ITEM_LOCK_CHANGED", lua.eval("allEvents()"))

    def test_three_refusals_give_up_with_a_chat_line(self):
        lua = load(setup="refuse['0xD'] = true")
        lua.execute("hover(GearRackGear16) pick('0xD')")
        for _ in range(3):
            lua.execute("fire('ITEM_LOCK_CHANGED')")
        self.assertEqual(lua.eval("#equips"), 3)
        self.assertIn("Could not put on", lua.eval("chatText()"))
        self.assertFalse(lua.eval("GearRackGear16.wait:IsShown()"))

    def test_the_waiting_events_go_when_nothing_waits(self):
        lua = load(setup="dead = true")
        waiting = ("ITEM_LOCK_CHANGED", "PLAYER_ALIVE", "PLAYER_UNGHOST", "BAG_UPDATE_DELAYED")
        for e in waiting:
            self.assertNotIn(e, lua.eval("allEvents()").split(","))
        lua.execute("hover(GearRackGear16) pick('0xD') leave(GearRackGear16)")
        for e in waiting:
            self.assertIn(e, lua.eval("allEvents()").split(","))
        lua.execute("dead = false fire('PLAYER_UNGHOST')")
        for e in waiting:
            self.assertNotIn(e, lua.eval("allEvents()").split(","))

    def test_the_empty_button_takes_the_item_off_into_a_free_bag(self):
        lua = load(setup="for s = 1, 16 do if not bags[0][s] then bags[0][s] = 'full' end end bagFamily[1] = 0")
        lua.execute("items.full = { name = 'x' } hover(CharacterBackSlot) pick('off')")
        self.assertIsNone(lua.eval("worn[15]"))
        self.assertEqual(lua.eval("bags[1][4]"), "0x18")

    def test_take_off_with_full_bags_says_so(self):
        lua = load(setup="for b = 0, 4 do for s = 1, 16 do bags[b][s] = bags[b][s] or 'full' end end")
        lua.execute("items.full = { name = 'x' } hover(CharacterBackSlot) pick('off')")
        self.assertEqual(lua.eval("worn[15]"), "0x18")
        self.assertIn("bags are full", lua.eval("chatText()"))


if __name__ == "__main__":
    unittest.main()
