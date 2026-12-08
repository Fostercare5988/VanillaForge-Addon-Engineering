"""!ErrorLog 1.0: the stutter profiler (spec K4-K9, N1, N3, N4; C_AddOnProfiler
for each addon's CPU, read again at the build, 2026-11-30)."""
import unittest
from el_env import load, walk


def ready(lua):
    """Past the 5 quiet seconds after the loading screen, frames walked."""
    lua.execute("now = now + 6")
    walk(lua)


class Off(unittest.TestCase):
    def test_nothing_runs_or_is_hooked_at_rest(self):
        lua = load(setup="realHook, realAfter = hooksecurefunc, C_Timer.After")
        lua.execute('f = addonFrame("Raid", "Interface\\\\AddOns\\\\Raid\\\\Grid.lua:40") '
                    'fire("ZONE_CHANGED_NEW_AREA") fire("PLAYER_ENTERING_WORLD") for _ = 1, 10 do step(0.5) end')
        self.assertEqual(lua.eval("(function() local n = 0 for _, w in ipairs(widgets) do "
                                  "if w.scripts.OnUpdate then n = n + 1 end n = n + hooks(w) end return n end)()"), 0)
        self.assertTrue(lua.eval("hooksecurefunc == realHook and C_Timer.After == realAfter"))
        self.assertIsNone(lua.eval("EventRegistry.callbacks['Settings.CategoryChanged']"))
        self.assertEqual(lua.eval("#timers"), 0)
        self.assertEqual(lua.eval("chat[1]"), None)

    def test_the_report_shows_the_games_own_counts(self):
        lua = load(setup="metrics.Raid = { [0] = 0.4, [4] = 120, [9] = 2 } metrics.Bags = { [0] = 0.1, [4] = 30, [9] = 0 }")
        body = lua.eval("report()")
        self.assertIn("every frame: 8.5 ms on average, longest 310 ms, 4 of 100 ms or more", body)
        self.assertLess(body.index("Raid"), body.index("Bags"), "the longest frame first")
        self.assertIn("is off", lua.eval("(select(2, EL.Report()))"))

    def test_logout_saves_the_games_counts_even_when_off(self):
        lua = load(setup="metrics.Raid = { [0] = 0.4, [4] = 120, [9] = 2 }")
        lua.execute('fire("PLAYER_LOGOUT")')
        self.assertEqual(lua.eval("ErrorLog_DB.addons.Raid.over100"), 2)
        self.assertEqual(lua.eval("ErrorLog_DB.game.peak"), 310)
        self.assertIsNone(lua.eval("ErrorLog_DB.cpu"))


class Timing(unittest.TestCase):
    def setUp(self):
        self.lua = load(profile=True)
        self.lua.execute('''
            raidFn = function() spend(3) alloc(2) end
            raidFrame = addonFrame("Raid", "Interface\\\\AddOns\\\\Raid\\\\Grid.lua:40", "OnEvent", raidFn)
            raidFrame:RegisterEvent("UNIT_HEALTH")
            gameFrame = CreateFrame("Frame", "PlayerFrame")
            gameFrame.source = "Interface\\\\FrameXML\\\\PlayerFrame.xml:4"
            gameFrame:SetScript("OnUpdate", function() spend(1) end)
            gameFrame:SetScript("OnShow", function() spend(1) end)
            gameFrame:SetScript("OnHide", function() spend(1) end)
        ''')
        ready(self.lua)

    def test_every_script_is_timed_and_getscript_is_untouched(self):
        lua = self.lua
        self.assertTrue(lua.eval("raidFrame:GetScript('OnEvent') == raidFn"))
        self.assertEqual(lua.eval("hooks(raidFrame)"), 2)
        self.assertEqual(lua.eval("hooks(gameFrame)"), 6)
        self.assertIn("timed", lua.eval("(select(2, EL.Report()))").lower())

    def test_a_slow_frame_is_saved_with_what_ran(self):
        lua = self.lua
        lua.execute('zone, party, combat = "Arathi Basin", 3, 1 '
                    'spend(140) fire("UNIT_HEALTH", "party1") fire("UNIT_HEALTH", "party2") '
                    'gameFrame:Hide() step(0.016)')
        h = "ErrorLog_DB.hitches[1]"
        self.assertEqual(lua.eval(f"{h}.zone"), "Arathi Basin")
        self.assertEqual((lua.eval(f"{h}.group"), lua.eval(f"{h}.combat")), ("party", True))
        self.assertGreater(lua.eval(f"{h}.ms"), 140)
        # two events at 3, the OnHide, and PlayerFrame's OnUpdate that ran after the last tick
        self.assertAlmostEqual(lua.eval(f"{h}.lua"), 8, places=3)
        self.assertTrue(lua.eval(f"{h}.top").startswith("Raid 6.0 ms over 2 calls (worst Grid.lua:40 OnEvent)"))
        self.assertIn("FrameXML 2.0 ms over 2 calls (worst PlayerFrame.xml:4 OnUpdate)", lua.eval(f"{h}.top"))
        self.assertEqual(lua.eval(f"{h}.events"), "UNIT_HEALTH x2")
        self.assertEqual(lua.eval(f"{h}.fires"), 2)
        self.assertGreaterEqual(lua.eval(f"{h}.gap"), 140)
        self.assertEqual(lua.eval(f"{h}.gapFrom"), "FrameXML PlayerFrame.xml:4 OnUpdate")
        self.assertEqual(lua.eval(f"{h}.gapTo"), "Raid Grid.lua:40 OnEvent")
        self.assertEqual(lua.eval(f"{h}.evTo"), "UNIT_HEALTH")

    def test_back_to_back_slow_frames_are_one_run(self):
        lua = self.lua
        lua.execute('for i = 1, 3 do spend(100 + i * 10) step(0.016) end step(0.016) spend(150) step(0.016)')
        self.assertEqual(lua.eval("#ErrorLog_DB.hitches"), 2)
        self.assertEqual(lua.eval("ErrorLog_DB.hitches[2].frames"), 3)
        self.assertGreater(lua.eval("ErrorLog_DB.hitches[2].ms"), 130)
        self.assertEqual(lua.eval("ErrorLog_DB.hitches[1].frames"), 1)

    def test_nothing_is_saved_near_a_loading_screen_and_40_are_kept(self):
        lua = self.lua
        lua.execute('fire("PLAYER_ENTERING_WORLD") spend(500) step(0.016)')
        self.assertEqual(lua.eval("#ErrorLog_DB.hitches"), 0)
        lua.execute('now = now + 6 for i = 1, 41 do spend(200) step(0.016) step(0.016) end')
        self.assertEqual(lua.eval("#ErrorLog_DB.hitches"), 40)

    def test_a_nested_script_is_charged_to_its_own_addon(self):
        lua = self.lua
        lua.execute('''
            bagFn = tag(function() spend(4) alloc(5) end, "Bags")
            bag = CreateFrame("Frame") bag:SetScript("OnShow", bagFn) bag:Hide()
            raidFrame:SetScript("OnEvent", tag(function() spend(2) alloc(1) bag:Show() end, "Raid"))
            step(0.016) spend(150) fire("UNIT_HEALTH", "party1") step(0.016)''')
        top = lua.eval("ErrorLog_DB.hitches[1].top")
        self.assertIn("Bags 4.0 ms", top)
        self.assertIn("Raid 2.0 ms", top)
        lua.execute('fire("PLAYER_LOGOUT")')
        self.assertGreater(lua.eval("ErrorLog_DB.garbage.Bags"), lua.eval("ErrorLog_DB.garbage.Raid"))

    def test_a_handler_set_after_login_is_timed_and_one_removed_costs_nothing(self):
        lua = self.lua
        lua.execute('late = addonFrame("Bags", "Bag.lua:9", "OnUpdate", function() spend(1) end) '
                    'for _ = 1, 20 do step(0.016) end')
        self.assertEqual(lua.eval("hooks(late)"), 2)
        lua.execute('late:SetScript("OnUpdate", nil) raidFrame:SetScript("OnEvent", nil) '
                    'step(0.016) spend(150) fire("UNIT_HEALTH", "party1") step(0.016)')
        self.assertEqual(lua.eval("ErrorLog_DB.hitches[1].lua"), 1, "PlayerFrame's OnUpdate only")

    def test_after_the_first_pass_the_walk_is_slow(self):
        # 1.0.0 as built walked 100 frames a tick for good: 34 ms/s of its own at
        # 100 fps in play (2026-11-30). Now 100 a tick until a pass ends, then 10.
        lua = load(profile=True, setup='for i = 1, 300 do CreateFrame("Frame") end')
        lua.execute('''
            calls = 0
            local enumerate = EnumerateFrames
            EnumerateFrames = function(f) calls = calls + 1 return enumerate(f) end
            step(0.016) first = calls
            for _ = 1, 10 do step(0.016) end
            calls = 0 step(0.016)''')
        self.assertEqual(lua.eval("first"), 100, "the first pass is fast")
        self.assertLessEqual(lua.eval("calls"), 11, "then slow")

    def test_a_click_and_a_size_change_are_timed(self):
        """/lag 2026-12-08: the Settings window opened from the Game Menu stuttered 129
        and 137 ms with 113 and 122 ms in no timed script, after the Game Menu closed:
        the button's OnClick and the layout a frame does on its first size (OnSizeChanged)
        were not timed. Fails on 1.0.1 (neither is hooked), and on hooking them without
        HasScript (a Frame's GetScript("OnClick") raises, so its OnSizeChanged is never hooked)."""
        lua = self.lua
        lua.execute('''
            box = CreateFrame("Frame")
            box.source = "Interface\\\\AddOns\\\\!!!ClassicAPI\\\\FrameXML\\\\Scroll\\\\ScrollBox.xml:20"
            box:SetScript("OnSizeChanged", tag(function() spend(90) end, "!!!ClassicAPI"))
            button = CreateFrame("Button")
            button.source = "Interface\\\\AddOns\\\\!!!ClassicAPI\\\\Settings\\\\Blizzard_Registration.lua:44"
            button:SetScript("OnClick", tag(function() spend(30) run(box, "OnSizeChanged", 920, 724) end, "!!!ClassicAPI"))
            for _ = 1, 30 do step(0.016) end
            button:Click() step(0.016)''')
        self.assertEqual(lua.eval("hooks(box)"), 2)
        h = "ErrorLog_DB.hitches[1]"
        self.assertAlmostEqual(lua.eval(f"{h}.lua"), 121, places=3, msg="and PlayerFrame's OnUpdate")
        self.assertTrue(lua.eval(f"{h}.top").startswith(
            "!!!ClassicAPI 120.0 ms over 2 calls (worst ScrollBox.xml:20 OnSizeChanged)"))
        self.assertEqual(lua.eval("ErrorLog_DB.slow['!!!ClassicAPI Blizzard_Registration.lua:44 OnClick'].worst"), 30)

    def test_a_settings_page_shown_in_a_slow_call_is_named(self):
        """/lag 2026-12-08: a page opened by a slash command cost 109 and 137 ms in the
        window's SETTINGS_PANEL_OPEN, and the report did not say which page. The window's
        OnShow shows its first page, then the event the asked one: the call and the
        stutter name the last, with ", first time" at its first showing. Fails on 1.0.1."""
        lua = self.lua
        lua.execute('''
            arathi, interact = settingsPage("Arathi Basin (AutoPVP)"), settingsPage("Interact Key")
            panel = CreateFrame("Frame") panel:Hide()
            panel.source = "Interface\\\\AddOns\\\\!!!ClassicAPI\\\\Settings\\\\Blizzard_SettingsPanel.xml:19"
            panel:SetScript("OnShow", tag(function() spend(4)
                EventRegistry:TriggerEvent("Settings.CategoryChanged", interact) end, "!!!ClassicAPI"))
            panel:SetScript("OnEvent", tag(function() panel:Show() spend(110)
                EventRegistry:TriggerEvent("Settings.CategoryChanged", arathi) end, "!!!ClassicAPI"))
            panel:RegisterEvent("SETTINGS_PANEL_OPEN")
            for _ = 1, 30 do step(0.016) end
            fire("SETTINGS_PANEL_OPEN") step(0.016)
            panel:Hide() step(0.016)
            fire("SETTINGS_PANEL_OPEN") step(0.016)''')
        key = "!!!ClassicAPI Blizzard_SettingsPanel.xml:19 OnEvent, page Arathi Basin (AutoPVP)"
        self.assertEqual(lua.eval(f"ErrorLog_DB.slow['{key}, first time'].worst"), 110)
        self.assertEqual(lua.eval(f"ErrorLog_DB.slow['{key}'].count"), 1, "the second opening")
        self.assertEqual(lua.eval("ErrorLog_DB.hitches[2].page"), "Arathi Basin (AutoPVP), first time")
        self.assertEqual(lua.eval("ErrorLog_DB.hitches[1].page"), "Arathi Basin (AutoPVP)")
        self.assertIn("worst Blizzard_SettingsPanel.xml:19 OnEvent, page Arathi Basin (AutoPVP))",
                      lua.eval("ErrorLog_DB.hitches[1].top"))
        body = lua.eval("report()")
        self.assertIn("    Settings page shown: Arathi Basin (AutoPVP), first time", body)
        self.assertIn("OnEvent, page Arathi Basin (AutoPVP), first time (SETTINGS_PANEL_OPEN)", body)

    def test_a_slow_frame_without_events_has_no_event_pause(self):
        lua = self.lua
        lua.execute('spend(150) step(0.016)')
        self.assertIsNone(lua.eval("ErrorLog_DB.hitches[1].evGap"))
        self.assertNotIn("between events", lua.eval("report()"))

    def test_a_garbage_collection_names_the_innermost_call(self):
        lua = self.lua
        lua.execute('raidFrame:SetScript("OnEvent", tag(function() alloc(500) collect(3000) spend(120) end, "Raid")) '
                    'step(0.016) fire("UNIT_HEALTH", "party1") step(0.016)')
        h = "ErrorLog_DB.hitches[1]"
        self.assertEqual(lua.eval(f"{h}.gcIn"), "Raid")
        self.assertGreater(lua.eval(f"{h}.gc"), 2)
        s = lua.eval("ErrorLog_DB.slow['Raid Grid.lua:40 OnEvent']")
        self.assertTrue(s.gc)
        self.assertEqual(s.event, "UNIT_HEALTH")

    def test_calls_over_5_ms_are_listed_up_to_200(self):
        lua = self.lua
        lua.execute('for i = 1, 210 do local f = addonFrame("Bags", "Bag.lua:" .. i, "OnShow", function() spend(6) end) '
                    'f:Hide() end for _ = 1, 30 do step(0.016) end '  # the slow walk reaches them
                    'for _, w in ipairs(widgets) do if w.source and string.find(w.source, "^Bag") then w:Show() end end')
        self.assertEqual(lua.eval("(function() local n = 0 for _ in pairs(ErrorLog_DB.slow) do n = n + 1 end return n end)()"), 200)

    def test_logout_saves_the_numbers_and_lag_clear_empties_them(self):
        lua = self.lua
        lua.execute('metrics.Raid = { [1] = 0.5, [4] = 40, [9] = 0 } '
                    'for _ = 1, 120 do fire("UNIT_HEALTH", "party1") step(0.016) end fire("PLAYER_LOGOUT")')
        db = "ErrorLog_DB"
        self.assertGreater(lua.eval(f"{db}.seconds"), 1)
        # two samples of the last 60 ticks at 0.5 ms each, over the seconds since start
        self.assertAlmostEqual(lua.eval(f"{db}.cpu.Raid * {db}.seconds"), 60, places=3)
        self.assertGreater(lua.eval(f"{db}.garbage.Raid"), 0)
        self.assertIsNotNone(lua.eval(f"{db}.garbageBy['Raid Grid.lua:40 OnEvent']"))
        self.assertGreater(lua.eval(f"{db}.coverage.scripts"), 3)
        lua.execute('SlashCmdList.ERRORLOGLAG("clear")')
        self.assertIsNone(lua.eval(f"{db}.cpu"))
        self.assertEqual(lua.eval(f"#{db}.hitches"), 0)
        self.assertIn("SLOWEST CALLS", lua.eval("report()"))

    def test_timers_and_hooks_are_timed_by_the_line_that_set_them(self):
        lua = self.lua
        lua.execute('''
            stackLine = "Interface\\\\AddOns\\\\Raid\\\\Grid.lua:127: in function <x>"
            tick = tag(function(h) got = h spend(7) end, "Raid")
            t = C_Timer.NewTimer(1, tick)
            stackLine = "Interface\\\\AddOns\\\\Bags\\\\Bag.lua:12: in function <x>"
            hooksecurefunc("Foo", tag(function() spend(6) end, "Bags"))
            step(1) ''')
        self.assertTrue(lua.eval("got == t"), "the timer still gets its handle")
        self.assertEqual(lua.eval("ErrorLog_DB.slow['Raid Grid.lua:127 timer'].worst"), 7)
        self.assertEqual(lua.eval("EL and 1"), 1)

    def test_a_timer_counts_for_its_addon_not_the_profiler(self):
        # Review 2026-11-30: the game counts a timer for the addon that made it
        # (### C_AddOnProfiler.GetAddOnMetric), and the real C_Timer is called by
        # the profiler's wrapper, so the game put every addon's timers on !ErrorLog.
        lua = self.lua
        lua.execute('metrics["!ErrorLog"] = { [1] = 7 / 60 } '
                    'C_Timer.After(0, tag(function() spend(7) end, "Raid")) '
                    'for _ = 1, 60 do step(0.016) end fire("PLAYER_LOGOUT")')
        db = "ErrorLog_DB"
        self.assertAlmostEqual(lua.eval(f"{db}.cpu.Raid * {db}.seconds"), 7, places=3)
        self.assertAlmostEqual(lua.eval(f"({db}.cpu['!ErrorLog'] or 0) * {db}.seconds"), 0, places=3)

    def test_a_timer_made_inside_a_timed_call_counts_for_the_file_that_set_it(self):
        """/lag 2026-12-06: Mail's and AutoPVP's timers, set in their events, were named
        !ErrorLog (garbage, CPU, slow calls): a function made while a timed call runs
        carries the profiler's tag, so the line that set it names the addon."""
        lua = self.lua
        lua.execute('''
            metrics["!ErrorLog"] = { [1] = 7 / 60 }
            stackLine = "Interface\\\\AddOns\\\\Mail\\\\Send.lua:367: in function <x>"
            C_Timer.After(0, tag(function() spend(7) alloc(3) end, "!ErrorLog"))
            stackLine = "Interface\\\\FrameXML\\\\UIParent.lua:80: in function <x>"
            C_Timer.After(0, tag(function() spend(6) end, "!ErrorLog"))
            for _ = 1, 60 do step(0.016) end fire("PLAYER_LOGOUT")''')
        db = "ErrorLog_DB"
        self.assertEqual(lua.eval(f"{db}.slow['Mail Send.lua:367 timer'].worst"), 7)
        self.assertIsNotNone(lua.eval(f"{db}.garbageBy['Mail Send.lua:367 timer']"))
        self.assertAlmostEqual(lua.eval(f"{db}.cpu.Mail * {db}.seconds"), 7, places=3)
        self.assertIsNone(lua.eval(f"{db}.garbage['!ErrorLog']"))
        self.assertIsNotNone(lua.eval(f"{db}.slow['FrameXML UIParent.lua:80 timer']"))

    def test_a_container_timer_is_timed_and_its_own_container_returned(self):
        """2026-12-08: Bags, GearRack, RaidFrames, BattleText, ThreatMeter, Mail and
        AutoLazy pass containers made once to C_Timer (a Lua function makes a new
        one each time); 1.1.0 timed Lua functions only, so their timers left /lag."""
        lua = self.lua
        lua.execute('''
            stackLine = "Interface\\\\AddOns\\\\Bags\\\\Window.lua:109: in function <x>"
            runs, got = 0, nil
            box = tag(C_FunctionContainers.CreateCallback(function(a) runs = runs + 1; got = a; spend(8) end), "Bags")
            C_Timer.After(0, box) step(0.016)
            back = C_Timer.NewTimer(0, box) step(0.016)
            for _ = 1, 3 do C_Timer.After(0, box) step(0.016) end
            made = C_FunctionContainers.made
            C_Timer.After(0, box) step(0.016)
            madeOnce = C_FunctionContainers.made - made
            fire("PLAYER_LOGOUT")''')
        self.assertEqual(lua.eval("runs"), 6)
        self.assertTrue(lua.eval("back == box"), "the addon's own container comes back")
        self.assertEqual(lua.eval("madeOnce"), 0, "ours is made once")
        self.assertEqual(lua.eval("ErrorLog_DB.slow['Bags Window.lua:109 timer'].count"), 6)
        lua.execute("box:Cancel() C_Timer.After(0, box) step(0.016) step(0.016)")
        self.assertEqual(lua.eval("runs"), 6, "a cancelled container does not run")
        self.assertEqual(lua.eval("liveTimers()"), 0)

    def test_a_timed_timer_makes_no_garbage(self):
        lua = self.lua
        lua.execute("plain = tag(function() end, 'Raid') box = tag(C_FunctionContainers.CreateCallback(plain), 'Raid') "
                    "C_Timer.After(0, box) step(0.016)")
        self.assertEqual(lua.eval("garbage(function() C_Timer.After(0, box) step(0.016) end)"), 0)

    def test_a_handler_made_inside_a_timed_call_counts_for_its_frames_file(self):
        lua = self.lua
        lua.execute('raidFrame:SetScript("OnEvent", tag(function() spend(120) end, "!ErrorLog")) '
                    'step(0.016) fire("UNIT_HEALTH", "party1") step(0.016)')
        self.assertEqual(lua.eval("ErrorLog_DB.slow['Raid Grid.lua:40 OnEvent'].worst"), 120)
        self.assertTrue(lua.eval("ErrorLog_DB.hitches[1].top").startswith("Raid "))

    def test_an_error_in_a_timed_timer_reaches_the_log_and_stops_nothing(self):
        lua = self.lua
        lua.execute('C_Timer.After(0, tag(function() error("tick broke") end, "Raid")) '
                    'C_Timer.After(0, function() second = true end) step(0.016)')
        self.assertIn("tick broke", lua.eval("ErrorLog_DB.errors[1].msg"))
        self.assertTrue(lua.eval("second"))
        lua.execute('spend(150) fire("UNIT_HEALTH", "party1") step(0.016)')
        self.assertAlmostEqual(lua.eval("ErrorLog_DB.hitches[1].lua"), 4, places=3, msg="the stack closed")

    def test_a_profiled_call_makes_no_garbage(self):
        lua = self.lua
        lua.execute('for _ = 1, 50 do fire("UNIT_HEALTH", "party1") step(0.016) end')
        self.assertEqual(lua.eval('garbage(function() fire("UNIT_HEALTH", "party1") end)'), 0,
                         "bytes a timed call makes")


if __name__ == "__main__":
    unittest.main()
