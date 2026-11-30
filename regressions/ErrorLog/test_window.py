"""!ErrorLog 1.0: the window, the counter, the minimap button, the page and the
slash words (spec K10, K11, K12, N5, N6; the minimap button of 1.10.0)."""
import unittest
from el_env import load


def three(lua):
    """Three errors, a second apart in their last time (the window sorts by it)."""
    lua.execute('raise("first") ErrorLog_DB.errors[1].last = "2026-11-30 10:00:01" '
                'raise("second") ErrorLog_DB.errors[1].last = "2026-11-30 10:00:02" '
                'raise("|cffff0000third|r") ErrorLog_DB.errors[1].last = "2026-11-30 10:00:03"')


class Window(unittest.TestCase):
    def test_err_pages_through_newest_first_and_reads_them(self):
        lua = load()
        three(lua)
        self.assertTrue(lua.eval("ErrorLogButton:IsShown()"))
        lua.execute('SlashCmdList.ERRORLOG("")')
        self.assertTrue(lua.eval("ErrorLogWindow:IsShown()"))
        self.assertEqual(lua.eval("EL.Unseen()"), 2, "the one shown is read")
        lua.execute("older = nil for _, w in ipairs(widgets) do if w.text == 'Older >' then older = w end end")
        lua.execute("run(older, 'OnClick') run(older, 'OnClick')")
        self.assertEqual(lua.eval("EL.Unseen()"), 0)
        self.assertFalse(lua.eval("ErrorLogButton:IsShown()"), "no unread errors, no profiler: hidden")
        self.assertFalse(lua.eval("older:IsEnabled()"), "the oldest is the last")

    def test_copy_puts_the_page_on_the_clipboard_without_colours(self):
        lua = load()
        three(lua)
        lua.execute('EL.OpenErrors() for _, w in ipairs(widgets) do if w.text == "Copy" then run(w, "OnClick") end end')
        clip = lua.eval("clipboard")
        self.assertTrue(clip.startswith("Error 1 of 3  ?\nthird\n"), clip[:40])
        self.assertNotIn("|c", clip)
        self.assertIn("Stack:", clip)

    def test_clear_and_err_clear_empty_the_list(self):
        lua = load()
        three(lua)
        lua.execute('SlashCmdList.ERRORLOG("clear")')
        self.assertEqual(lua.eval("#ErrorLog_DB.errors"), 0)
        three(lua)
        lua.execute('EL.OpenErrors() for _, w in ipairs(widgets) do if w.text == "Clear" then run(w, "OnClick") end end')
        self.assertEqual(lua.eval("#ErrorLog_DB.errors"), 0)
        lua.execute('raise("again")')
        self.assertEqual(lua.eval("ErrorLog_DB.errors[1].msg"), "again", "the cleared message is new again")

    def test_escape_closes_it_and_the_switch_turns_pages(self):
        lua = load()
        self.assertIn("ErrorLogWindow", list(lua.eval("UISpecialFrames").values()))
        lua.execute('EL.OpenErrors() for _, w in ipairs(widgets) do if w.text == "Stutters" then sw = w end end '
                    'run(sw, "OnClick")')
        self.assertEqual(lua.eval("sw.text"), "Errors")
        self.assertIn("STUTTERS", lua.eval("report()"))

    def test_an_error_repeating_on_the_page_stays_quiet(self):
        # Review 2026-11-30: the page marked it read, so each repeat (an OnUpdate
        # error: every frame) wrote an "again" line and redrew the window.
        lua = load()
        lua.execute('raise("loop") SlashCmdList.ERRORLOG("") before = #chat')
        lua.execute('for _ = 1, 5 do raise("loop") end')
        self.assertEqual(lua.eval("#chat - before"), 0, "no chat line per repeat while it is read")
        self.assertEqual(lua.eval("EL.Unseen()"), 0)
        self.assertEqual(lua.eval("ErrorLog_DB.errors[1].count"), 6)
        lua.execute('ErrorLogWindow:Hide() raise("loop")')
        self.assertIn("again in", lua.eval("chat[#chat]"), "closed: a repeat says so once")

    def test_a_new_error_leaves_the_page_being_read(self):
        lua = load()
        three(lua)
        lua.execute('EL.OpenErrors() for _, w in ipairs(widgets) do if w.text == "Older >" then run(w, "OnClick") end end '
                    'raise("fourth") for _, w in ipairs(widgets) do if w.text == "Copy" then run(w, "OnClick") end end')
        self.assertTrue(lua.eval("clipboard").startswith("Error 3 of 4  ?\nsecond\n"), lua.eval("clipboard")[:40])
        lua.execute('builds, scrolls, report = 0, 0, EL.Report '
                    'EL.Report = function() builds = builds + 1 return report() end '
                    'ErrorLogScroll.SetVerticalScroll = function() scrolls = scrolls + 1 end '
                    'EL.OpenStutters() builds, scrolls = 0, 0 raise("fifth")')
        self.assertEqual((lua.eval("builds"), lua.eval("scrolls")), (0, 0), "the report is not rebuilt for an error")

    def test_the_counter_shows_p_while_profiling(self):
        lua = load(profile=True)
        self.assertTrue(lua.eval("ErrorLogButton:IsShown()"))
        texts = [w for w in lua.eval("(function() local t = {} for _, w in ipairs(widgets) do "
                                     "if w.parent == ErrorLogButton and w.text then t[#t + 1] = w.text end end "
                                     "return table.concat(t, ',') end)()").split(",")]
        self.assertEqual(texts, ["P"])


class Minimap(unittest.TestCase):
    def test_click_right_click_tooltip_and_drag(self):
        lua = load()
        lua.execute('raise("x")')
        lua.execute("run(ErrorLog_Minimap, 'OnEnter')")
        self.assertEqual(list(lua.eval("GameTooltip.lines").values()),
                         ["!ErrorLog", "1 new error", "Click: errors. Right-click: stutter report. Drag: move."])
        lua.execute("ErrorLog_Minimap:Click('RightButton')")
        self.assertIn("STUTTERS", lua.eval("(select(3, EL.Report()))"))
        self.assertEqual(lua.eval("ErrorLogWindow:IsShown() and 1"), 1)
        lua.execute("run(ErrorLog_Minimap, 'OnDragStart') cx, cy = Minimap:GetCenter() "
                    "cursorX, cursorY = cx, cy + 50 step(0.02) run(ErrorLog_Minimap, 'OnDragStop')")
        self.assertEqual(lua.eval("ErrorLog_DB.minimapAngle"), 90)
        self.assertIsNone(lua.eval("ErrorLog_Minimap:GetScript('OnUpdate')"))


class Page(unittest.TestCase):
    def test_the_page_has_two_switches_and_two_buttons(self):
        lua = load()
        cat = "settingsWindow.find('!ErrorLog')"
        self.assertIsNotNone(lua.eval(cat))
        lua.execute(f"settingsWindow.click(settingsWindow.row({cat}, 'Errors'))")
        self.assertTrue(lua.eval("ErrorLogWindow:IsShown()"))
        lua.execute(f"settingsWindow.click(settingsWindow.row({cat}, 'Stutter report'))")
        lua.execute("settingsWindow.use('ErrorLog_minimap', false)")
        self.assertFalse(lua.eval("ErrorLog_Minimap:IsShown()"))
        lua.execute(f"settingsWindow.defaults({cat})")
        self.assertTrue(lua.eval("ErrorLog_Minimap:IsShown()"))
        self.assertEqual(lua.eval("reloads"), 0, "Defaults with the profiler off reloads nothing")

    def test_the_profiler_switch_reloads(self):
        lua = load()
        lua.execute("settingsWindow.use('ErrorLog_profile', true)")
        self.assertEqual((lua.eval("ErrorLog_DB.profile"), lua.eval("reloads")), (True, 1))
        on = load(profile=True)
        on.execute("settingsWindow.defaults(settingsWindow.find('!ErrorLog'))")
        self.assertEqual((on.eval("ErrorLog_DB.profile"), on.eval("reloads")), (False, 1))

    def test_lag_on_and_off(self):
        lua = load()
        lua.execute('SlashCmdList.ERRORLOGLAG("off")')
        self.assertEqual(lua.eval("reloads"), 0)
        self.assertIn("already off", lua.eval("chat[#chat]"))
        lua.execute('SlashCmdList.ERRORLOGLAG("on")')
        self.assertEqual((lua.eval("ErrorLog_DB.profile"), lua.eval("reloads")), (True, 1))
        on = load(profile=True)
        on.execute('SlashCmdList.ERRORLOGLAG("off")')
        self.assertEqual((on.eval("ErrorLog_DB.profile"), on.eval("reloads")), (False, 1))


if __name__ == "__main__":
    unittest.main()
