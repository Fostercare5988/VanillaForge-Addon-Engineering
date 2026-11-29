"""Auras 1.4.0: the minimap button (the user's choice, 2026-11-29). A click opens
its menu: Watched auras (the list), Place icons and the loss of control alert
as ticks, Settings; a right-click opens the page; a drag moves it round the
minimap and saves the angle per character; the page's switch hides it, and it
shows from the first login.
"""
import unittest
from auras_env import load


def open_menu(lua):
    lua.execute("Auras_Minimap:Click()")
    return lua.eval("menu:texts()")


class Menu(unittest.TestCase):
    def test_the_list_place_icons_and_the_alert(self):
        lua = load()
        self.assertEqual(open_menu(lua), "Auras|Watched auras|Place icons|Loss of control alert|-|Settings")
        lua.execute("menu:item('Watched auras'):pick()")
        self.assertTrue(lua.eval("AurasList:IsShown()"))
        self.assertFalse(lua.eval("menu:item('Place icons'):selected()"))
        lua.execute("menu:item('Place icons'):pick()")
        open_menu(lua)
        self.assertTrue(lua.eval("menu:item('Place icons'):selected()"), "placing: ticked")
        lua.execute("menu:item('Place icons'):pick()")
        open_menu(lua)
        self.assertFalse(lua.eval("menu:item('Place icons'):selected()"))

    def test_the_alert_goes_through_the_page(self):
        lua = load()
        open_menu(lua)
        self.assertTrue(lua.eval("menu:item('Loss of control alert'):selected()"))
        lua.execute("menu:item('Loss of control alert'):pick()")
        self.assertFalse(lua.eval("AurasDB.lossOfControl"))
        self.assertFalse(lua.eval("Settings.GetSetting('Auras_lossOfControl'):GetValue()"))

    def test_settings_and_a_right_click_open_the_page(self):
        lua = load()
        open_menu(lua)
        lua.execute("menu:item('Settings'):pick()")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Auras")
        lua.execute("settingsWindow.opened = nil Auras_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Auras")


class Button(unittest.TestCase):
    def test_it_shows_from_the_first_login(self):
        lua = load(world=False)
        self.assertTrue(lua.eval("Auras_Minimap:IsShown()"), "before the page registers its switch")

    def test_a_drag_saves_the_angle_and_the_switch_hides_it(self):
        lua = load()
        lua.execute("b = Auras_Minimap run(b, 'OnDragStart') "
                    "cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("AurasDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"), "no OnUpdate once let go")
        lua.execute("settingsWindow.use('Auras_minimap', false)")
        self.assertFalse(lua.eval("Auras_Minimap:IsShown()"))
        again = load("AurasDB = { minimap = false, minimapAngle = 90 }")
        self.assertFalse(again.eval("Auras_Minimap:IsShown()"))
        self.assertEqual(again.eval("(select(5, Auras_Minimap:GetPoint(1)))"), 80)


if __name__ == "__main__":
    unittest.main()
