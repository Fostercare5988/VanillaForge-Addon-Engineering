"""AutoArena 1.1.0: the minimap button (the user's choice, 2026-11-29). A click opens
its menu: Show enemy frame, Preview frames, Warning sounds and Callouts as ticks,
Settings; a right-click opens the page; a drag moves it round the minimap and
saves the angle; the page's switch hides it, and it shows from the first login.
"""
import unittest
from aa_env import load


def open_menu(lua):
    lua.execute("AutoArena_Minimap:Click()")
    return lua.eval("menu:texts()")


class Menu(unittest.TestCase):
    def test_the_switches_go_through_the_page(self):
        lua = load()
        self.assertEqual(open_menu(lua), "AutoArena|Show enemy frame|Preview frames|Warning sounds|"
                         "Callouts to your team|-|Settings")
        self.assertTrue(lua.eval("menu:item('Show enemy frame'):selected()"))
        lua.execute("menu:item('Show enemy frame'):pick()")
        self.assertFalse(lua.eval("AutoArenaDB.show"))
        self.assertFalse(lua.eval("Settings.GetSetting('AutoArena_show'):GetValue()"))
        open_menu(lua)
        self.assertFalse(lua.eval("menu:item('Callouts to your team'):selected()"))
        lua.execute("menu:item('Callouts to your team'):pick()")
        self.assertTrue(lua.eval("AutoArenaDB.callouts"))

    def test_preview_starts_and_ends(self):
        lua = load()
        open_menu(lua)
        lua.execute("menu:item('Preview frames'):pick() step()")
        open_menu(lua)
        self.assertTrue(lua.eval("menu:item('Preview frames'):selected()"))
        self.assertTrue(lua.eval("AutoArena_Frame:IsShown()"), "the samples show")
        lua.execute("menu:item('Preview frames'):pick()")
        open_menu(lua)
        self.assertFalse(lua.eval("menu:item('Preview frames'):selected()"))

    def test_settings_and_a_right_click_open_the_page(self):
        lua = load()
        open_menu(lua)
        lua.execute("menu:item('Settings'):pick()")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "AutoArena")
        lua.execute("settingsWindow.opened = nil AutoArena_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "AutoArena")


class Button(unittest.TestCase):
    def test_it_shows_from_the_first_login(self):
        lua = load(world=False)
        self.assertTrue(lua.eval("AutoArena_Minimap:IsShown()"), "before the page registers its switch")

    def test_a_drag_saves_the_angle_and_the_switch_hides_it(self):
        lua = load()
        lua.execute("b = AutoArena_Minimap run(b, 'OnDragStart') "
                    "cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("AutoArenaDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"), "no OnUpdate once let go")
        lua.execute("settingsWindow.use('AutoArena_minimap', false)")
        self.assertFalse(lua.eval("AutoArena_Minimap:IsShown()"))
        again = load("AutoArenaDB = { minimap = false, minimapAngle = 90 }")
        self.assertFalse(again.eval("AutoArena_Minimap:IsShown()"))
        self.assertEqual(again.eval("(select(5, AutoArena_Minimap:GetPoint(1)))"), 80)


if __name__ == "__main__":
    unittest.main()
