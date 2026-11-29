"""Nameplates 1.1.0: the minimap button (the user's choice, 2026-11-29). A click opens
its menu: enemy and friendly plates as the client's options keep them
(NAMEPLATES_ON, FRIENDNAMEPLATES_ON, UpdateNameplates), then cast bars, auras and
enemy cooldowns through the page; a right-click opens the page; a drag saves the
angle; the page's switch hides it, and it shows from the first login.
"""
import unittest
from np_env import load

PLATES = "updates = 0 function UpdateNameplates() updates = updates + 1 end"


def open_menu(lua):
    lua.execute("Nameplates_Minimap:Click()")
    return lua.eval("menu:texts()")


class Menu(unittest.TestCase):
    def test_the_plates_and_our_parts(self):
        lua = load(setup=PLATES)
        self.assertEqual(open_menu(lua), "Nameplates|Enemy plates|Friendly plates|-|Cast bars|Auras|"
                         "Enemy cooldowns|-|Settings")
        self.assertFalse(lua.eval("menu:item('Enemy plates'):selected()"))
        lua.execute("menu:item('Enemy plates'):pick()")
        self.assertTrue(lua.eval("NAMEPLATES_ON"))
        self.assertEqual(lua.eval("updates"), 1)
        open_menu(lua)
        self.assertTrue(lua.eval("menu:item('Enemy plates'):selected()"))
        lua.execute("menu:item('Enemy plates'):pick()")
        self.assertIsNone(lua.eval("NAMEPLATES_ON"))
        lua.execute("menu:item('Cast bars'):pick()")
        self.assertFalse(lua.eval("NameplatesDB.casts"))
        self.assertFalse(lua.eval("Settings.GetSetting('Nameplates_casts'):GetValue()"))

    def test_settings_and_a_right_click_open_the_page(self):
        lua = load()
        open_menu(lua)
        lua.execute("menu:item('Settings'):pick()")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Nameplates")
        lua.execute("settingsWindow.opened = nil Nameplates_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Nameplates")


class Button(unittest.TestCase):
    def test_it_shows_from_the_first_login(self):
        lua = load(world=False)
        self.assertTrue(lua.eval("Nameplates_Minimap:IsShown()"))

    def test_a_drag_saves_the_angle_and_the_switch_hides_it(self):
        lua = load()
        lua.execute("b = Nameplates_Minimap run(b, 'OnDragStart') "
                    "cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("NameplatesDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"))
        lua.execute("settingsWindow.use('Nameplates_minimap', false)")
        self.assertFalse(lua.eval("Nameplates_Minimap:IsShown()"))
        again = load("NameplatesDB = { minimap = false, minimapAngle = 90 }")
        self.assertFalse(again.eval("Nameplates_Minimap:IsShown()"))
        self.assertEqual(again.eval("(select(5, Nameplates_Minimap:GetPoint(1)))"), 80)


if __name__ == "__main__":
    unittest.main()
