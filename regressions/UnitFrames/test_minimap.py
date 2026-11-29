"""UnitFrames 1.3.0: the minimap button (the user's choice, 2026-11-29). A click opens
its menu: Target cast bar, Energy ticks and Class colours through the page, Settings;
a right-click opens the page; a drag saves the angle; the page's switch hides it, and
it shows from the first login.
"""
import unittest
from ff_env import load


def open_menu(lua):
    lua.execute("UnitFrames_Minimap:Click()")
    return lua.eval("menu:texts()")


class Menu(unittest.TestCase):
    def test_the_switches_go_through_the_page(self):
        lua = load()
        self.assertEqual(open_menu(lua), "UnitFrames|Target cast bar|Energy ticks|Class colours|-|Settings")
        self.assertTrue(lua.eval("menu:item('Energy ticks'):selected()"))
        lua.execute("menu:item('Energy ticks'):pick()")
        self.assertFalse(lua.eval("UnitFramesDB.energyTicks"))
        self.assertFalse(lua.eval("Settings.GetSetting('UnitFrames_energyTicks'):GetValue()"))
        open_menu(lua)
        self.assertFalse(lua.eval("menu:item('Energy ticks'):selected()"))

    def test_settings_and_a_right_click_open_the_page(self):
        lua = load()
        open_menu(lua)
        lua.execute("menu:item('Settings'):pick()")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "UnitFrames")
        lua.execute("settingsWindow.opened = nil UnitFrames_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "UnitFrames")


class Button(unittest.TestCase):
    def test_it_shows_from_the_first_login(self):
        lua = load(world=False)
        self.assertTrue(lua.eval("UnitFrames_Minimap:IsShown()"))

    def test_a_drag_saves_the_angle_and_the_switch_hides_it(self):
        lua = load()
        lua.execute("b = UnitFrames_Minimap run(b, 'OnDragStart') "
                    "cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("UnitFramesDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"))
        lua.execute("settingsWindow.use('UnitFrames_minimap', false)")
        self.assertFalse(lua.eval("UnitFrames_Minimap:IsShown()"))
        again = load("UnitFramesDB = { minimap = false, minimapAngle = 90 }")
        self.assertFalse(again.eval("UnitFrames_Minimap:IsShown()"))
        self.assertEqual(again.eval("(select(5, UnitFrames_Minimap:GetPoint(1)))"), 80)


if __name__ == "__main__":
    unittest.main()
