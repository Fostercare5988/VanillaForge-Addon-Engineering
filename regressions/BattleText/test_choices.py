"""BattleText 1.1.0 (the user, 2026-11-29: "there are no settings"): the master
switch and /bt on, /bt off; text size, font, scroll speed and icons; each kind
of line on or off; hide numbers below; merging on or off; Test; cooldown
notices, off until turned on; the minimap button. Every test logs in fresh.
"""
import unittest
from bt_env import load

RED = "|cffff0000-|r"
PAGE = "settingsWindow.find('BattleText')"


def use(lua, key, value):
    lua.execute(f"settingsWindow.use('BattleText_{key}', {value})")


def flush(lua, code):
    """Run the events, then let the merge window close."""
    lua.execute("forget() " + code + " step(0.3)")


def says(lua, code, area=None):
    flush(lua, code)
    return lua.eval(f"texts({repr(area) if area else ''})")


class Master(unittest.TestCase):
    def test_off_shows_nothing_and_listens_only_to_login_and_the_spellbook(self):
        lua = load()
        use(lua, "enabled", "false")
        events = lua.eval("listening()")
        for e in ("COMBAT_LOG_EVENT", "PLAYER_IN_COMBAT_CHANGED", "PLAYER_XP_UPDATE", "CHAT_MSG_SKILL"):
            self.assertNotIn(f",{e},", events, e)
        for e in ("PLAYER_LOGIN", "PLAYER_ENTERING_WORLD", "SPELLS_CHANGED"):
            self.assertIn(f",{e},", events, e)
        self.assertEqual(says(lua, "cleu('SWING_DAMAGE', mob, you, 120, 0, 1) fire('PLAYER_IN_COMBAT_CHANGED', true)"), "")

    def test_turning_it_off_clears_the_lines_in_flight(self):
        lua = load()
        flush(lua, "cleu('SWING_DAMAGE', mob, you, 120, 0, 1)")
        self.assertGreater(lua.eval("playing()"), 0)
        use(lua, "enabled", "false")
        self.assertEqual(lua.eval("playing()"), 0)

    def test_bt_on_and_off_switch_the_page_and_say_so(self):
        lua = load()
        lua.execute("SlashCmdList.BATTLETEXT('off')")
        self.assertFalse(lua.eval("Settings.GetSetting('BattleText_enabled'):GetValue()"))
        self.assertIn("BattleText|r is off. Type /bt on to turn it on again.", lua.eval("chatText()"))
        self.assertNotIn(",COMBAT_LOG_EVENT,", lua.eval("listening()"))
        lua.execute("SlashCmdList.BATTLETEXT(' ON ')")
        self.assertTrue(lua.eval("BattleTextDB.enabled"))
        self.assertIn(",COMBAT_LOG_EVENT,", lua.eval("listening()"))
        self.assertEqual(says(lua, "cleu('SWING_DAMAGE', mob, you, 120, 0, 1)"), RED + "120")

    def test_the_rows_grey_with_it_but_the_minimap_switch(self):
        lua = load()
        row = f"settingsWindow.row({PAGE}, %r)"
        use(lua, "enabled", "false")
        for name in ("Text size", "Font", "Test", "Each line"):
            self.assertFalse(lua.eval(f"settingsWindow.enabled({row % name})"), name)
        self.assertTrue(lua.eval(f"settingsWindow.enabled({row % 'Minimap button'})"))


class Look(unittest.TestCase):
    def test_text_size_scales_every_kind(self):
        lua = load()
        use(lua, "size", 30)
        flush(lua, "cleu('SWING_DAMAGE', mob, you, 120, 0, 1)")
        self.assertEqual(lua.eval("last().fontSize"), 30)
        flush(lua, "cleu('SWING_DAMAGE', you, mob, 250, 0, 1, nil, nil, nil, 1)")
        self.assertEqual(lua.eval("last().fontSize"), 39, "a crit is 26 at size 20")

    def test_the_font(self):
        lua = load()
        choices = lua.eval(f"(function() local t = {{}} for _, c in ipairs(settingsWindow.choices(settingsWindow.row("
                           f"{PAGE}, 'Font'))) do t[#t + 1] = c.label end return table.concat(t, '|') end)()")
        self.assertEqual(choices, "Inter Bold|Friz Quadrata (the game's)|Arial Narrow|Morpheus|Skurri")
        use(lua, "font", "'FRIZ'")
        flush(lua, "cleu('SWING_DAMAGE', mob, you, 120, 0, 1)")
        self.assertEqual(lua.eval("last().font"), "Fonts\\FRIZQT__.TTF")

    def test_scroll_speed_sets_how_long_a_line_rises(self):
        lua = load()
        flush(lua, "cleu('SWING_DAMAGE', mob, you, 120, 0, 1)")
        self.assertAlmostEqual(lua.eval("lineOf(last()).move.duration"), 222 / 75)
        use(lua, "speed", 150)
        flush(lua, "cleu('SWING_DAMAGE', mob, you, 121, 0, 1)")
        self.assertAlmostEqual(lua.eval("lineOf(last()).move.duration"), 222 / 150)
        self.assertAlmostEqual(lua.eval("lineOf(last()).fade.delay"), 222 / 300)

    def test_icons_off(self):
        lua = load()
        use(lua, "icons", "false")
        flush(lua, "cleu('SPELL_DAMAGE', you, mob, 133, 'Fireball', 4, 300, 0, 4)")
        self.assertFalse(lua.eval("lineOf(last()).icon.shown"))


class Lines(unittest.TestCase):
    ROWS = (("inMelee", "cleu('SWING_DAMAGE', mob, you, 120, 0, 1)", "Incoming"),
            ("inSpells", "cleu('SPELL_DAMAGE', mob, you, 133, 'Fireball', 4, 300, 0, 4)", "Incoming"),
            ("inSpells", "cleu('ENVIRONMENTAL_DAMAGE', nil, you, 'FALLING', 300, 0, 1)", "Incoming"),
            ("inDots", "cleu('SPELL_PERIODIC_DAMAGE', mob, you, 172, 'Corruption', 32, 50, 0, 32)", "Incoming"),
            ("inMisses", "cleu('SWING_MISSED', mob, you, 'DODGE')", "Incoming"),
            ("inHeals", "cleu('SPELL_HEAL', priest, you, 2054, 'Heal', 2, 300, 0, 0)", "Incoming"),
            ("inHots", "cleu('SPELL_PERIODIC_HEAL', priest, you, 139, 'Renew', 2, 300, 0, 0)", "Incoming"),
            ("outMelee", "cleu('SWING_DAMAGE', you, mob, 100, 0, 1)", "Outgoing"),
            ("outSpells", "cleu('RANGE_DAMAGE', you, mob, 75, 'Auto Shot', 1, 100, 0, 1)", "Outgoing"),
            ("outSpells", "cleu('SPELL_DAMAGE', you, mob, 7714, 'Fire Strike', 4, 4, 0, 4)", "Outgoing"),
            ("outDots", "cleu('SPELL_PERIODIC_DAMAGE', you, mob, 172, 'Corruption', 32, 50, 0, 32)", "Outgoing"),
            ("outMisses", "cleu('SWING_MISSED', you, mob, 'PARRY')", "Outgoing"),
            ("outHeals", "cleu('SPELL_HEAL', you, priest, 2054, 'Heal', 2, 300, 0, 0)", "Outgoing"),
            ("outHots", "cleu('SPELL_PERIODIC_HEAL', you, priest, 139, 'Renew', 2, 300, 0, 0)", "Outgoing"),
            ("auras", "cleu('SPELL_AURA_APPLIED', priest, you, 1243, 'Power Word: Fortitude', 2, 'BUFF')", "Notification"),
            ("combat", "fire('PLAYER_IN_COMBAT_CHANGED', true)", "Notification"),
            ("power", "cleu('SPELL_ENERGIZE', you, you, 2457, 'Thistle Tea', 1, 40, 3)", "Notification"),
            ("progress", "xp = xp + 100 fire('PLAYER_XP_UPDATE')", "Notification"),
            ("honor", "fire('CHAT_MSG_COMBAT_HONOR_GAIN', 'You have been awarded 198 honor points.')", "Notification"),
            ("kills", "cleu('PARTY_KILL', you, mob)", "Notification"))

    def test_each_kind_of_line_has_its_row(self):
        lua = load()
        for key, code, area in self.ROWS:
            self.assertNotEqual(says(lua, code, area), "", key)
            use(lua, key, "false")
            self.assertEqual(says(lua, code, area), "", key + " off")
            use(lua, key, "true")

    def test_combo_points_for_a_rogue(self):
        lua = load(setup="targetGUID = '0xMOB' combo = 3")
        self.assertEqual(says(lua, "fire('PLAYER_COMBO_POINTS')"), "3 CP")
        use(lua, "combo", "false")
        self.assertEqual(says(lua, "fire('PLAYER_COMBO_POINTS')"), "")


class Numbers(unittest.TestCase):
    def test_hide_numbers_below_by_damage_heals_and_power(self):
        lua = load()
        use(lua, "minDamage", 100)
        self.assertEqual(says(lua, "cleu('SWING_DAMAGE', mob, you, 99, 0, 1) cleu('SWING_DAMAGE', you, mob, 50, 0, 1)"), "")
        self.assertEqual(says(lua, "cleu('SWING_DAMAGE', you, mob, 100, 0, 1) cleu('SWING_MISSED', mob, you, 'DODGE')"),
                         "100|Dodge!", "a miss has no number")
        self.assertEqual(says(lua, "cleu('SPELL_HEAL', priest, you, 2054, 'Heal', 2, 80, 0, 0)"), "+80 (Halfwit)")
        use(lua, "minHeals", 100)
        self.assertEqual(says(lua, "cleu('SPELL_HEAL', priest, you, 2054, 'Heal', 2, 80, 0, 0)"), "")
        self.assertEqual(says(lua, "cleu('SPELL_ENERGIZE', you, you, 2457, 'Thistle Tea', 1, 20, 3)"), "+20 Energy")
        use(lua, "minPower", 25)
        self.assertEqual(says(lua, "cleu('SPELL_ENERGIZE', you, you, 2457, 'Thistle Tea', 1, 20, 3)"), "")
        self.assertEqual(says(lua, "cleu('SPELL_ENERGIZE', you, you, 2457, 'Thistle Tea', 1, 40, 3)"), "+40 Energy")

    def test_number_styles(self):
        lua = load()
        hit = "cleu('SPELL_DAMAGE', you, mob, 133, 'Fireball', 4, 12345, 0, 4)"
        self.assertEqual(says(lua, hit), "|cffFF444412345|r")
        use(lua, "numbers", "'group'")
        self.assertEqual(says(lua, hit), "|cffFF444412,345|r")
        use(lua, "numbers", "'short'")
        self.assertEqual(says(lua, hit), "|cffFF444412K|r")
        self.assertEqual(says(lua, "cleu('SWING_DAMAGE', you, mob, 1234, 0, 1)"), "1.2K")

    def test_overkill(self):
        lua = load()
        kill = "cleu('SWING_DAMAGE', you, mob, 500, 300, 1)"
        self.assertEqual(says(lua, kill), "500")
        use(lua, "overkill", "true")
        self.assertEqual(says(lua, kill), "500|cffFF6060 (300 overkill)|r")
        self.assertEqual(says(lua, "cleu('SPELL_DAMAGE', you, mob, 1752, 'Sinister Strike', 1, 90, 40, 1)"),
                         "90|cffFF6060 (40 overkill)|r")
        self.assertEqual(says(lua, "cleu('SWING_DAMAGE', you, mob, 500, 0, 1)"), "500")

    def test_each_trailer_has_its_switch(self):
        lua = load()
        resisted = "cleu('SPELL_DAMAGE', mob, you, 133, 'Fireball', 4, 200, 0, 4, 60)"
        self.assertIn("resisted", says(lua, resisted))
        use(lua, "tailResist", "false")
        self.assertEqual(says(lua, resisted), RED + "|cffFF4444200|r")
        heal = "cleu('SPELL_HEAL', priest, you, 2054, 'Heal', 2, 300, 120, 0)"
        self.assertIn("<120>", says(lua, heal))
        use(lua, "tailOverheal", "false")
        self.assertEqual(says(lua, heal), "+180 (Halfwit)")

    def test_dot_ticks_collect_for_their_seconds_and_show_as_one(self):
        lua = load()
        use(lua, "throttleDots", 3)
        tick = "cleu('SPELL_PERIODIC_DAMAGE', you, mob, 172, 'Corruption', 32, 50, 0, 32)"
        lua.execute("forget() " + tick + " step(1) " + tick + " step(1) " + tick + " step(0.9)")
        self.assertEqual(lua.eval("texts()"), "")
        lua.execute("step(0.2)")
        self.assertEqual(lua.eval("texts()"), "|cff6600CC150|r [3 Hits]")
        lua.execute("forget() step(5)")
        self.assertEqual(lua.eval("texts()"), "", "nothing more, and no timer at rest")
        self.assertEqual(lua.eval("#timers"), 0)
        self.assertEqual(says(lua, "cleu('SWING_DAMAGE', you, mob, 100, 0, 1)"), "100", "melee does not wait")

    def test_hot_ticks_and_power_gains_collect(self):
        lua = load()
        use(lua, "throttleHots", 2)
        use(lua, "throttlePower", 2)
        lua.execute("forget() cleu('SPELL_PERIODIC_HEAL', priest, you, 139, 'Renew', 2, 100, 0, 0) "
                    "cleu('SPELL_ENERGIZE', you, you, 2457, 'Thistle Tea', 1, 40, 3) step(1) "
                    "cleu('SPELL_PERIODIC_HEAL', priest, you, 139, 'Renew', 2, 100, 0, 0) "
                    "cleu('SPELL_ENERGIZE', you, you, 14181, 'Relentless Strikes', 1, 25, 3) step(1.1)")
        self.assertEqual(sorted(lua.eval("texts()").split("|", 1)[0:1] + lua.eval("texts()").split("|", 1)[1:]),
                         sorted(["+200 (Halfwit) [2 Hits]", "+65 Energy"]))

    def test_a_spells_own_seconds_name_and_never_merge(self):
        lua = load("BattleTextDB = { spells = { ['Instant Poison'] = { throttle = 2, rename = 'IP' },"
                   " Corruption = { noMerge = true }, Bad = { throttle = -1 }, ['Fireball'] = 'x' } }")
        self.assertIsNone(lua.eval("BattleTextDB.spells.Bad"))
        self.assertIsNone(lua.eval("BattleTextDB.spells.Fireball"))
        lua.execute("forget() cleu('SPELL_DAMAGE', you, mob, 8680, 'Instant Poison', 8, 40, 0, 8) step(1) "
                    "cleu('SPELL_DAMAGE', you, mob, 8680, 'Instant Poison', 8, 40, 0, 8) step(1.1)")
        self.assertEqual(lua.eval("texts()"), "|cff44FF4480|r [2 Hits]")
        lua.execute("forget() cleu('SPELL_MISSED', you, mob, 8680, 'Instant Poison', 8, 'IMMUNE') step(2.1)")
        self.assertEqual(lua.eval("texts()"), "(IP) Immune!")
        lua.execute("forget() cleu('SPELL_DAMAGE', you, mob, 172, 'Corruption', 32, 50, 0, 32)")
        self.assertEqual(lua.eval("texts()"), "|cff6600CC50|r", "shown at once, not merged")

    def test_a_spells_own_name_shows_on_its_notices_too(self):
        # 1.6.0 renamed hits only: a buff picked from Recent and renamed kept its name.
        lua = load("BattleTextDB = { spells = { ['Slice and Dice'] = { rename = 'SnD' } } }")
        lua.execute("forget() cleu('SPELL_AURA_APPLIED', you, you, 6774, 'Slice and Dice', 1, 'BUFF') "
                    "cleu('SPELL_AURA_REMOVED', you, you, 6774, 'Slice and Dice', 1, 'BUFF')")
        self.assertEqual(lua.eval("texts()"), "[SnD]|-[SnD]")

    def test_a_loading_screen_drops_what_is_held(self):
        lua = load()
        use(lua, "throttleDots", 3)
        lua.execute("forget() cleu('SPELL_PERIODIC_DAMAGE', you, mob, 172, 'Corruption', 32, 50, 0, 32) "
                    "fire('PLAYER_ENTERING_WORLD') step(4)")
        self.assertEqual(lua.eval("texts()"), "")

    def test_merge_off_shows_each_at_once(self):
        lua = load()
        use(lua, "merge", "false")
        lua.execute("forget() cleu('SWING_DAMAGE', you, mob, 100, 0, 1) cleu('SWING_DAMAGE', you, mob, 150, 0, 1)")
        self.assertEqual(lua.eval("texts()"), "100|150")
        self.assertEqual(lua.eval("liveTimers()"), 0)


class TestButton(unittest.TestCase):
    def test_a_line_of_each_kind_in_its_area(self):
        lua = load()
        lua.execute(f"forget() settingsWindow.click(settingsWindow.row({PAGE}, 'Test'))")
        self.assertEqual(lua.eval("texts('Incoming')"), RED + "1234|+512 (Halfwit)")
        self.assertEqual(lua.eval("texts('Outgoing')"), "|cffFF44442345|r|420")
        self.assertEqual(lua.eval("texts('Notification')"), "[Sprint]|Riposte!")
        lua.execute("forget() SlashCmdList.BATTLETEXT('test')")
        self.assertNotEqual(lua.eval("texts()"), "")


class Cooldowns(unittest.TestCase):
    VANISH = "spellNames[1856] = 'Vanish' icons[1856] = 'Interface\\\\Icons\\\\Ability_Vanish' baseCooldowns[1856] = 300000"

    def on(self, setup):
        lua = load(setup=setup)
        use(lua, "alertCooldowns", "true")
        return lua

    def test_off_until_turned_on_and_then_it_listens(self):
        lua = load(setup=self.VANISH)
        self.assertFalse(lua.eval("BattleTextDB.alertCooldowns"))
        for e in ("UNIT_SPELLCAST_SUCCEEDED", "SPELL_UPDATE_COOLDOWN"):
            self.assertNotIn(f",{e},", lua.eval("listening()"), e)
        use(lua, "alertCooldowns", "true")
        self.assertTrue(lua.eval("listensFor('UNIT_SPELLCAST_SUCCEEDED', 'player')"))
        self.assertIn(",SPELL_UPDATE_COOLDOWN,", lua.eval("listening()"))

    def test_a_spell_says_ready_when_its_cooldown_ends(self):
        lua = self.on(self.VANISH)
        lua.execute("cooldowns[1856] = { GetTime(), 300 } castSpell(1856)")
        self.assertEqual(lua.eval("liveTimers()"), 1, "one timer, for its end")
        self.assertEqual(says(lua, "step(299)"), "")
        self.assertEqual(says(lua, "cooldowns[1856] = nil step(1.1)"), "Vanish ready!")
        self.assertEqual(lua.eval("lineOf(last()).icon.texture"), "Interface\\Icons\\Ability_Vanish")
        self.assertEqual(lua.eval("liveTimers()"), 0)

    def test_short_and_global_cooldowns_never_show(self):
        lua = self.on("spellNames[1752] = 'Sinister Strike' baseCooldowns[1752] = 0 "
                      "spellNames[99] = 'Quick' baseCooldowns[99] = 2000")
        lua.execute("cooldowns[1752] = { GetTime(), 1, true } castSpell(1752) cooldowns[99] = { GetTime(), 2 } castSpell(99)")
        self.assertEqual(lua.eval("liveTimers()"), 0)
        self.assertEqual(says(lua, "cooldowns[1752], cooldowns[99] = nil, nil step(3) fire('SPELL_UPDATE_COOLDOWN')"), "")

    def test_a_cooldown_that_starts_later_is_waited_for(self):
        # Stealth: its cooldown starts when you leave stealth.
        lua = self.on("spellNames[1784] = 'Stealth' baseCooldowns[1784] = 10000")
        lua.execute("castSpell(1784)")
        self.assertEqual(lua.eval("liveTimers()"), 0, "no cooldown yet: nothing to time")
        lua.execute("step(30) cooldowns[1784] = { GetTime(), 10 } fire('SPELL_UPDATE_COOLDOWN')")
        self.assertEqual(lua.eval("liveTimers()"), 1)
        self.assertEqual(says(lua, "cooldowns[1784] = nil step(10.1)"), "Stealth ready!")

    def test_a_cooldown_ended_early_shows_at_once(self):
        # Preparation ends the rogue's cooldowns.
        lua = self.on(self.VANISH)
        lua.execute("cooldowns[1856] = { GetTime(), 300 } castSpell(1856)")
        self.assertEqual(says(lua, "step(20) cooldowns[1856] = nil fire('SPELL_UPDATE_COOLDOWN')"), "Vanish ready!")
        self.assertEqual(says(lua, "step(300)"), "", "once")

    def test_off_again_forgets_and_stops_listening(self):
        lua = self.on(self.VANISH)
        lua.execute("cooldowns[1856] = { GetTime(), 300 } castSpell(1856)")
        use(lua, "alertCooldowns", "false")
        self.assertNotIn(",SPELL_UPDATE_COOLDOWN,", lua.eval("listening()"))
        self.assertEqual(says(lua, "cooldowns[1856] = nil step(301)"), "")


class MinimapButton(unittest.TestCase):
    def test_the_menu_switches_battle_text_and_opens_the_page(self):
        lua = load()
        lua.execute("BattleText_Minimap:Click()")
        self.assertEqual(lua.eval("menu:texts()"), "BattleText|Show battle text|Move text areas|Test|-|Settings")
        self.assertTrue(lua.eval("menu:item('Show battle text'):selected()"))
        lua.execute("menu:item('Show battle text'):pick()")
        self.assertFalse(lua.eval("BattleTextDB.enabled"))
        lua.execute("BattleText_Minimap:Click()")
        self.assertEqual(lua.eval("menu:texts()"), "BattleText|Show battle text|Move text areas|-|Settings")
        lua.execute("menu:item('Move text areas'):pick()")
        self.assertTrue(lua.eval("BattleTextMover:IsShown()"))
        lua.execute("menu:item('Settings'):pick()")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "BattleText")
        lua.execute("settingsWindow.opened = nil BattleText_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "BattleText")

    def test_the_tooltip_says_on_or_off(self):
        lua = load("BattleTextDB = { enabled = false }")
        lua.execute("run(BattleText_Minimap, 'OnEnter')")
        self.assertIn("Off", lua.eval("tooltipText()"))

    def test_a_drag_saves_the_angle_and_the_page_switch_hides_it(self):
        lua = load()
        lua.execute("b = BattleText_Minimap run(b, 'OnDragStart') "
                    "cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("BattleTextDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"), "no OnUpdate once let go")
        use(lua, "minimap", "false")
        self.assertFalse(lua.eval("BattleText_Minimap:IsShown()"))
        again = load("BattleTextDB = { minimapAngle = 90, minimap = false }")
        self.assertFalse(again.eval("BattleText_Minimap:IsShown()"))
        self.assertEqual(again.eval("BattleTextDB.minimapAngle"), 90, "the sweep keeps it")


if __name__ == "__main__":
    unittest.main()
