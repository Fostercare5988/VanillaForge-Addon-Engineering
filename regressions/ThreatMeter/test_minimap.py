"""ThreatMeter 1.1.0: the minimap button (the user's choice, 2026-11-29). A click
turns ThreatMeter on or off as /tm on and /tm off do, through the page's
setting; a right-click opens the page; a drag moves it round the minimap and
saves the angle; the page's switch hides it, and that switch stays usable while
ThreatMeter is off.
"""
import unittest

from tm_env import load


class Button(unittest.TestCase):
    def test_a_click_turns_it_off_and_on_through_the_page(self):
        lua = load()
        lua.execute("ThreatMeter_Minimap:Click()")
        self.assertFalse(lua.eval("ThreatMeterDB.enabled"))
        self.assertFalse(lua.eval("Settings.GetSetting('ThreatMeter_enabled'):GetValue()"))
        self.assertIn("ThreatMeter|r is off.", lua.eval("chatText()"))
        lua.execute("ThreatMeter_Minimap:Click()")
        self.assertTrue(lua.eval("ThreatMeterDB.enabled"))
        self.assertIn("ThreatMeter|r is on.", lua.eval("chatText()"))

    def test_a_right_click_opens_the_page_and_switches_nothing(self):
        lua = load()
        lua.execute("ThreatMeter_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("settingsWindow.opened.name"), "ThreatMeter")
        self.assertTrue(lua.eval("ThreatMeterDB.enabled"))

    def test_a_drag_saves_the_angle_and_the_switch_hides_it(self):
        lua = load()
        lua.execute("b = ThreatMeter_Minimap run(b, 'OnDragStart') "
                    "cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("ThreatMeterDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"), "no OnUpdate once let go")
        lua.execute('settingsWindow.use("ThreatMeter_minimap", false)')
        self.assertFalse(lua.eval("ThreatMeter_Minimap:IsShown()"))
        again = load("ThreatMeterDB = { minimap = false, minimapAngle = 90 }")
        self.assertFalse(again.eval("ThreatMeter_Minimap:IsShown()"))
        self.assertEqual(again.eval("ThreatMeterDB.minimapAngle"), 90, "the sweep keeps it")

    def test_its_switch_stays_usable_while_threatmeter_is_off(self):
        lua = load()
        lua.execute('settingsWindow.use("ThreatMeter_enabled", false)')
        self.assertTrue(lua.eval('settingsWindow.enabled(settingsWindow.row(page(), "Minimap button"))'))


if __name__ == "__main__":
    unittest.main()
