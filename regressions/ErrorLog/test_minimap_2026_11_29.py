"""!ErrorLog 1.10.0: the minimap button (the user's choice, 2026-11-29). Minimap.lua on
the shared game model, with ErrorLog.lua's public table stood in: a click opens the
errors, a right-click the stutter report; the tooltip counts the new errors and says
when the profiler is on; it is placed and shown once the saved data loads (our
ADDON_LOADED's onLoad list); a drag saves the angle; the options page's switch hides it.
"""
from pathlib import Path
import os
import unittest
import wowkit

ROOT = Path(os.environ["VANILLAFORGE_ADDON_ROOT"])

STAND_IN = '''
opened, unseen = nil, 0
ErrorLog = { onLoad = {} }
function ErrorLog.Unseen() return unseen end
function ErrorLog.OpenErrors() opened = "errors" end
function ErrorLog.OpenStutters() opened = "stutters" end
CreateFrame("Frame", "ErrorLogOptionsEntry")
ErrorLogOptionsEntryMinimapText = { SetText = function(self, t) self.text = t end }
'''


def load(saved="{ errors = {} }", loaded=True):
    lua = wowkit.runtime()
    lua.execute(STAND_IN)
    wowkit.load_files(lua, ROOT, ["Minimap.lua"], "!ErrorLog")
    if loaded:
        lua.execute(f"ErrorLog_DB = {saved} for _, fn in ipairs(ErrorLog.onLoad) do fn(ErrorLog_DB) end")
    return lua


def tip(lua):
    lua.execute("run(ErrorLog_Minimap, 'OnEnter')")
    return lua.eval("table.concat(GameTooltip.lines, '|')")


class Button(unittest.TestCase):
    def test_hidden_until_the_saved_data_loads(self):
        lua = load(loaded=False)
        self.assertFalse(lua.eval("ErrorLog_Minimap:IsShown()"))
        lua.execute("ErrorLog_DB = { errors = {} } for _, fn in ipairs(ErrorLog.onLoad) do fn(ErrorLog_DB) end")
        self.assertTrue(lua.eval("ErrorLog_Minimap:IsShown()"))
        self.assertTrue(lua.eval("ErrorLog_DB.minimap"))

    def test_clicks_open_the_errors_and_the_stutters(self):
        lua = load()
        lua.execute("ErrorLog_Minimap:Click()")
        self.assertEqual(lua.eval("opened"), "errors")
        lua.execute("ErrorLog_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("opened"), "stutters")

    def test_the_tooltip_counts_new_errors_and_names_the_profiler(self):
        lua = load()
        self.assertIn("No new errors", tip(lua))
        lua.execute("unseen = 3 ErrorLog_DB.profile = true")
        lines = tip(lua)
        self.assertIn("3 new errors", lines)
        self.assertIn("Stutter profiler is on", lines)

    def test_a_drag_saves_the_angle_and_the_switch_hides_it(self):
        lua = load()
        lua.execute("b = ErrorLog_Minimap run(b, 'OnDragStart') "
                    "cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("ErrorLog_DB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"))
        lua.execute("s = ErrorLogOptionsEntryMinimap run(s, 'OnShow')")
        self.assertTrue(lua.eval("s:GetChecked()"))
        lua.execute("s:SetChecked(false) run(s, 'OnClick')")
        self.assertFalse(lua.eval("ErrorLog_Minimap:IsShown()"))
        again = load("{ errors = {}, minimap = false, minimapAngle = 90 }")
        self.assertFalse(again.eval("ErrorLog_Minimap:IsShown()"))
        self.assertEqual(again.eval("(select(5, ErrorLog_Minimap:GetPoint(1)))"), 80)


if __name__ == "__main__":
    unittest.main()
