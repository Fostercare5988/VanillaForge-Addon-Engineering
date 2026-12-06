"""RaidFrames 1.2.0: the minimap button (the user's choice, 2026-11-29). A click opens
its menu: Use the grid through the page, the preview of the place you are in while
the grid is on (1.5.0), a ready check for a raid's leader or assistant, Settings; a
right-click opens the page of the place you are in; a drag saves the angle; the
page's switch hides it, and it shows from the first login.
"""
import unittest
from fr_env import load, in_raid

LEADS = "leader, officer, checks = false, false, 0 " \
        "function IsRaidLeader() return leader end function IsRaidOfficer() return officer end " \
        "function DoReadyCheck() checks = checks + 1 end"


def open_menu(lua):
    lua.execute("RaidFrames_Minimap:Click()")
    return lua.eval("menu:texts()")


class Menu(unittest.TestCase):
    def test_the_grid_and_the_preview_of_this_place(self):
        lua = load(setup=LEADS)
        self.assertEqual(open_menu(lua), "RaidFrames|Use the grid|Party preview|-|Settings")
        lua.execute("menu:item('Party preview'):pick()")
        open_menu(lua)
        self.assertTrue(lua.eval("menu:item('Party preview'):selected()"))
        lua.execute("menu:item('Party preview'):pick()")
        self.assertIsNone(lua.eval("__addon_ns.Previewing()"), "a second pick ends it")
        open_menu(lua)
        lua.execute("menu:item('Use the grid'):pick()")
        self.assertFalse(lua.eval("RaidFramesDB.enabled"))
        self.assertFalse(lua.eval("Settings.GetSetting('RaidFrames_enabled'):GetValue()"))
        self.assertEqual(open_menu(lua), "RaidFrames|Use the grid|-|Settings", "no previews of a grid that is off")

    def test_a_ready_check_for_the_raids_leader_or_assistant(self):
        lua = in_raid(load(setup=LEADS), [("Claude", "ROGUE", 1), ("Mira", "PRIEST", 1)])
        self.assertNotIn("Ready check", open_menu(lua), "a plain member")
        lua.execute("officer = true")
        self.assertIn("Ready check", open_menu(lua))
        self.assertIn("Raid preview", open_menu(lua), "in a raid, the raid's preview")
        lua.execute("menu:item('Ready check'):pick()")
        self.assertEqual(lua.eval("checks"), 1)
        lua.execute("officer, leader = false, true")
        self.assertIn("Ready check", open_menu(lua))

    def test_settings_and_a_right_click_open_the_page(self):
        lua = load(setup=LEADS)
        open_menu(lua)
        lua.execute("menu:item('Settings'):pick()")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Party")
        lua.execute("settingsWindow.opened = nil RaidFrames_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Party")


class Button(unittest.TestCase):
    def test_it_shows_from_the_first_login(self):
        lua = load(world=False)
        self.assertTrue(lua.eval("RaidFrames_Minimap:IsShown()"))

    def test_a_drag_saves_the_angle_and_the_switch_hides_it(self):
        lua = load()
        lua.execute("b = RaidFrames_Minimap run(b, 'OnDragStart') "
                    "cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("RaidFramesDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"))
        lua.execute("settingsWindow.use('RaidFrames_minimap', false)")
        self.assertFalse(lua.eval("RaidFrames_Minimap:IsShown()"))
        again = load("RaidFramesDB = { minimap = false, minimapAngle = 90 }")
        self.assertFalse(again.eval("RaidFrames_Minimap:IsShown()"))
        self.assertEqual(again.eval("(select(5, RaidFrames_Minimap:GetPoint(1)))"), 80)


if __name__ == "__main__":
    unittest.main()
