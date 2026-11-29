"""Tweaks 1.3.0: the minimap button (the user's choice, 2026-11-29). A click opens its
menu: Timestamps, Square minimap, Clock, Tidy minimap, and Auto Stance for a warrior
or a druid, each through the page; a right-click opens the page; a drag saves the
angle; the page's switch hides it, and it shows from the first login.
"""
import unittest
from ftr_env import load


def open_menu(lua):
    lua.execute("Tweaks_Minimap:Click()")
    return lua.eval("menu:texts()")


class Menu(unittest.TestCase):
    def test_the_switches_go_through_the_page(self):
        lua = load()
        self.assertEqual(open_menu(lua), "Tweaks|Timestamps|Square minimap|Clock|Tidy minimap|-|Settings")
        self.assertTrue(lua.eval("menu:item('Clock'):selected()"))
        lua.execute("menu:item('Clock'):pick()")
        self.assertFalse(lua.eval("TweaksDB.minimapClock"))
        self.assertFalse(lua.eval("Settings.GetSetting('Tweaks_minimapClock'):GetValue()"))
        self.assertFalse(lua.eval("MinimapClock:IsShown()"), "the clock follows")

    def test_auto_stance_for_a_druid(self):
        self.assertIn("|Auto Stance|", open_menu(load(cls="DRUID")))

    def test_settings_and_a_right_click_open_the_page(self):
        lua = load()
        open_menu(lua)
        lua.execute("menu:item('Settings'):pick()")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Tweaks")
        lua.execute("settingsWindow.opened = nil Tweaks_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Tweaks")


class Button(unittest.TestCase):
    def test_it_shows_from_the_first_login(self):
        lua = load(world=False)
        self.assertTrue(lua.eval("Tweaks_Minimap:IsShown()"))

    def test_a_drag_saves_the_angle_and_the_switch_hides_it(self):
        lua = load()
        # The minimap is scaled here (Minimap size 1.6): the pointer (this suite's cursorAt) is in screen units.
        lua.execute("b = Tweaks_Minimap run(b, 'OnDragStart') s = Minimap:GetEffectiveScale() "
                    "cx, cy = Minimap:GetCenter() cursorAt = { cx * s, (cy + 50) * s } step(0.02)")
        self.assertEqual(lua.eval("TweaksDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"))
        lua.execute("settingsWindow.use('Tweaks_minimap', false)")
        self.assertFalse(lua.eval("Tweaks_Minimap:IsShown()"))
        again = load("TweaksDB = { minimap = false, minimapAngle = 90 }")
        self.assertFalse(again.eval("Tweaks_Minimap:IsShown()"))
        self.assertEqual(again.eval("(select(5, Tweaks_Minimap:GetPoint(1)))"), 80)


if __name__ == "__main__":
    unittest.main()
