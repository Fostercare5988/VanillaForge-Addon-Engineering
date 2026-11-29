"""Bags 1.2.0: the minimap button (the user's choice, 2026-11-29). A click opens or
closes the bags; a right-click opens the page; the tooltip counts the free slots
of the bags any item fits and shows the money; a drag moves it round the minimap
and saves the angle; the page's switch hides it, and it shows from the first login.
"""
import unittest
from bags_env import load


def shown(lua):
    return bool(lua.eval("window('inventory'):IsShown()"))


class Button(unittest.TestCase):
    def test_a_click_opens_and_closes_the_bags(self):
        lua = load()
        lua.execute("Bags_Minimap:Click()")
        self.assertTrue(shown(lua))
        lua.execute("Bags_Minimap:Click()")
        self.assertFalse(shown(lua))

    def test_a_right_click_opens_the_page(self):
        lua = load()
        lua.execute("Bags_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Bags")
        self.assertFalse(shown(lua), "the bags stay shut")

    def test_the_tooltip_counts_free_slots_but_not_a_quiver(self):
        # Claude's backpack (16) and satchel (20) hold four items; a quiver of 10 is not counted.
        lua = load(setup="bags[2] = { size = 10, family = 1, slots = {} }")
        lua.execute("run(Bags_Minimap, 'OnEnter')")
        lines = lua.eval("table.concat(GameTooltip.lines, '|')")
        self.assertIn("32 of 36 slots free", lines)
        self.assertIn(lua.eval("GetCoinTextureString(GetMoney())"), lines)

    def test_it_shows_from_the_first_login(self):
        lua = load(world=False)
        self.assertTrue(lua.eval("Bags_Minimap:IsShown()"), "before the page registers its switch")

    def test_a_drag_saves_the_angle_and_the_switch_hides_it(self):
        lua = load()
        lua.execute("b = Bags_Minimap run(b, 'OnDragStart') "
                    "cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("BagsDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"), "no OnUpdate once let go")
        lua.execute("settingsWindow.use('Bags_minimap', false)")
        self.assertFalse(lua.eval("Bags_Minimap:IsShown()"))
        again = load("BagsDB = { minimap = false, minimapAngle = 90 }")
        self.assertFalse(again.eval("Bags_Minimap:IsShown()"))
        self.assertEqual(again.eval("(select(5, Bags_Minimap:GetPoint(1)))"), 80)


if __name__ == "__main__":
    unittest.main()
