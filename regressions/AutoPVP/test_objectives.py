"""Objective bars, the game start, the spirit wave, the Arathi Basin estimate and
your side on mixed teams (spec 4.4 tests 5-8). From AutoBG's suite."""
import unittest
from pvp_env import load

CLAUDES_TICKS = "AutoPVPDB = { ticks = { [1] = { gain = 10, every = 12, n = 1 }, [2] = { gain = 10, every = 9, n = 1 }, [3] = { gain = 10, every = 5, n = 1 }, [4] = { gain = 10, every = 3, n = 1 } } }"


def labels(lua, frame):
    return lua.eval(f'''(function()
        local out = {{}}
        for _, r in ipairs({frame}.rows) do if r:IsShown() then out[#out + 1] = r.label.text end end
        return table.concat(out, '|')
    end)()''')


class Bars(unittest.TestCase):
    def test_a_claim_runs_60_seconds_in_its_sides_colour_and_a_capture_ends_it(self):
        lua = load()
        lua.execute("eventLag = 0")  # exact times: GetTime() reads no later during events (wowkit)
        lua.execute("enter('Arathi Basin'); line('Grom claims the Stables! If left unchallenged, the Horde will control it in 1 minute!', 'CHAT_MSG_BG_SYSTEM_HORDE')")
        self.assertEqual(labels(lua, "AutoPVP_Bases"), "Stables")
        r = "AutoPVP_Bases.rows[1]"
        self.assertEqual(lua.eval(f"clock({r}.clock)"), "1:00")
        self.assertIn("Stables_Horde", lua.eval(f"{r}.icon.texture"))
        lua.execute("step(39.5)")
        self.assertEqual(lua.eval(f"clock({r}.clock)"), "21")
        lua.execute("step(12)")
        self.assertEqual(lua.eval(f"clock({r}.clock)"), "|cffffd1009|r")
        lua.execute("line('The Horde has taken the Stables!', 'CHAT_MSG_BG_SYSTEM_HORDE')")
        self.assertFalse(lua.eval("AutoPVP_Bases:IsShown()"))

    def test_ctrl_click_announces(self):
        lua = load()
        lua.execute("eventLag = 0")  # exact times: GetTime() reads no later during events (wowkit)
        lua.execute("enter('Arathi Basin'); line('Grom has assaulted the Blacksmith!', 'CHAT_MSG_BG_SYSTEM_HORDE'); step(9)")
        lua.execute("ctrl = true; run(AutoPVP_Bases.rows[1], 'OnClick', 'LeftButton')")
        self.assertTrue(lua.eval("said('^say:BATTLEGROUND:Blacksmith %(Horde%) captured in 51$')"))

    def test_the_close_warning_starts_nothing_and_a_start_line_counts(self):
        lua = load()
        lua.execute("eventLag = 0")  # exact times: GetTime() reads no later during events (wowkit)
        lua.execute("enter('Warsong Gulch'); line('Not enough players. This game will close in 30 seconds.')")
        self.assertFalse(lua.eval("AutoPVP_Start:IsShown()"))
        lua.execute("line('The battle for Warsong Gulch begins in 1 minute.')")
        self.assertEqual(lua.eval("clock(AutoPVP_Start.rows[1].clock)"), "1:00")
        lua.execute("line('The battle for Warsong Gulch has begun!')")
        self.assertFalse(lua.eval("AutoPVP_Start:IsShown()"))

    def test_an_alterac_mine_only_from_has_taken_and_short_names_only_in_arathi(self):
        lua = load()
        lua.execute("enter('Alterac Valley'); line('The Irondeep Mine is under attack!')")
        self.assertEqual(labels(lua, "AutoPVP_Alterac"), "")
        lua.execute("line('The Horde has taken the Irondeep Mine! Its supplies will now be used for reinforcements!', 'CHAT_MSG_MONSTER_YELL')")
        lua.execute("line('Grom claims the Snowfall Graveyard! If left unchallenged, the Horde will control it!')")
        self.assertEqual(labels(lua, "AutoPVP_Alterac"), "Irondeep Mine|Snowfall Graveyard")
        self.assertEqual(lua.eval("clock(AutoPVP_Alterac.rows[1].clock)"), "5:00")
        lua.execute("line('Grom claims the mine!')")
        self.assertEqual(labels(lua, "AutoPVP_Bases"), "")

    def test_a_warsong_flag_comes_back_in_23_seconds(self):
        lua = load()
        lua.execute("enter('Warsong Gulch'); line('Grom captured the Alliance flag!', 'CHAT_MSG_BG_SYSTEM_HORDE')")
        self.assertEqual(labels(lua, "AutoPVP_Flags"), "Alliance flag")
        self.assertEqual(lua.eval("clock(AutoPVP_Flags.rows[1].clock)"), "23")

    def test_a_dropped_flag_counts_down_once_two_returns_by_themselves_agree(self):
        """A dropped flag goes back by itself after the server's while (MaNGOS cores:
        10 s; UNVERIFIED on OctoWoW). Measured from each drop to a return no player
        made; counted down after a drop once the last two agree."""
        lua = load()
        lua.execute("eventLag = 0; enter('Warsong Gulch')")
        drop = "line('The Alliance Flag was dropped by Grom!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE')"
        lua.execute(drop + "; step(4); line('The Alliance Flag was returned to its base by Mate!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE')")
        lua.execute(drop + "; step(2); line('The Alliance Flag was picked up by Grom!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE')")
        self.assertEqual(lua.eval("#AutoPVPDB.flagReturn"), 0)  # a player's return, a pickup: no measure
        lua.execute(drop + "; step(10); line('The Alliance Flag is now placed at its base.')")
        self.assertEqual(labels(lua, "AutoPVP_Flags"), "")  # one measure: not proven
        lua.execute(drop + "; step(10.4); line('The Alliance Flag is now placed at its base.')")
        self.assertEqual(lua.eval("AutoPVPDB.flagReturn[2]"), 10.4)
        lua.execute(drop)
        self.assertEqual(labels(lua, "AutoPVP_Flags"), "Alliance flag")
        self.assertEqual(lua.eval("clock(AutoPVP_Flags.rows[1].clock)"), "11")  # 10.2 s
        lua.execute("step(3); line('The Alliance Flag was picked up by Droppedbear!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE')")
        self.assertEqual(labels(lua, "AutoPVP_Flags"), "")  # a name holding "dropped" is no drop

    def test_timers_switched_off_draw_no_row_and_keep_their_times(self):
        lua = load("AutoPVPDB = { places = { wsg = { objectives = false } } }")
        lua.execute("eventLag = 0; enter('Warsong Gulch'); line('Grom captured the Alliance flag!', 'CHAT_MSG_BG_SYSTEM_HORDE'); step(3)")
        self.assertFalse(lua.eval("AutoPVP_Flags:IsShown()"))
        self.assertFalse(lua.eval("AutoPVP_Flags.rows[1] and AutoPVP_Flags.rows[1]:IsShown() or false"))
        lua.execute("AutoPVPDB.places.wsg.objectives = true; __addon_ns.Apply()")
        self.assertEqual(labels(lua, "AutoPVP_Flags"), "Alliance flag")
        self.assertEqual(lua.eval("clock(AutoPVP_Flags.rows[1].clock)"), "20")

    def test_a_group_wakes_once_at_its_soonest_end_and_nothing_runs_between(self):
        lua = load()
        lua.execute("enter('Arathi Basin'); healerTime = 0")
        lua.execute("line('A claims the Farm! the Horde'); step(10); line('B claims the Stables! the Horde'); step()")
        live = lua.eval("liveTimers()")
        lua.execute("step(49.9)")
        self.assertEqual(labels(lua, "AutoPVP_Bases"), "Farm|Stables")
        lua.execute("step(0.2)")
        self.assertEqual(labels(lua, "AutoPVP_Bases"), "Stables")
        self.assertEqual(lua.eval("liveTimers()"), live)
        self.assertEqual(lua.eval("onUpdates()"), 0)


class Wave(unittest.TestCase):
    """2026-11-23: the wave as evidence ranks it. Fails on 59c79f4, which guessed
    a wave from the moment you loaded in, let a rough sighting move an exact
    one and counted 30 s for ever."""
    R = "AutoPVP_Wave.rows[1]"

    def healer(self, lua, left):
        lua.execute(f"healerTime = {left}; fire('AREA_SPIRIT_HEALER_IN_RANGE')")

    def test_nothing_until_a_wave_is_seen_then_the_healers_own_countdown(self):
        lua = load()
        lua.execute("enter('Warsong Gulch')")
        self.assertFalse(lua.eval("AutoPVP_Wave:IsShown()"))
        self.healer(lua, 12)
        self.assertEqual(lua.eval(f"clock({self.R}.clock)"), "12")
        lua.execute("step(12.5)")
        self.assertEqual(lua.eval(f"clock({self.R}.clock)"), "30")

    def test_a_reading_of_0_is_read_again(self):
        lua = load()
        lua.execute("enter('Arathi Basin'); healerTime = 0; fire('AREA_SPIRIT_HEALER_IN_RANGE'); healerTime = 9; step(0.5)")
        self.assertEqual(lua.eval(f"clock({self.R}.clock)"), "|cffffd1009|r")

    def test_spirit_heal_cast_by_a_guide_moves_nothing(self):
        """2026-11-23, seen in play: timed from the guides' Spirit Heal (22012) the
        bar said 17 while the death popup said 1. Fails on a6d6007."""
        lua = load()
        lua.execute("enter('Arathi Basin')")
        self.healer(lua, 1)
        lua.execute("step(0.5); fire('SPELL_GO_OTHER', 0, 22012, '0xF130000000000901', '0x0000000000000000')")
        self.assertEqual(lua.eval(f"clock({self.R}.clock)"), "|cffffd1001|r")

    def test_a_member_back_alive_is_rough_and_never_moves_an_exact_wave(self):
        lua = load()
        lua.execute("eventLag = 0")  # exact times: GetTime() reads no later during events (wowkit)
        lua.execute("unit('0x0000000000000077', { name = 'Mate', player = true, inGroup = true }); tokens.raid3 = '0x0000000000000077'")
        lua.execute("enter('Arathi Basin'); units['0x0000000000000077'].ghost = true; fire('UNIT_HEALTH', 'raid3'); step(7)")
        lua.execute("units['0x0000000000000077'].ghost = nil; fire('UNIT_HEALTH', 'raid3')")
        self.assertEqual(lua.eval(f"clock({self.R}.clock)"), "~30")
        lua.execute("step(3)")
        self.healer(lua, 30)
        self.assertEqual(lua.eval(f"clock({self.R}.clock)"), "30")
        lua.execute("step(5); units['0x0000000000000077'].ghost = true; fire('UNIT_HEALTH', 'raid3');"
                    " units['0x0000000000000077'].ghost = nil; fire('UNIT_HEALTH', 'raid3'); fire('PLAYER_UNGHOST')")
        self.assertEqual(lua.eval(f"clock({self.R}.clock)"), "25")

    def test_waves_on_one_period_of_run_time_in_two_matches_show_from_the_start_of_the_next(self):
        """MaNGOS cores keep one wave per battleground from when it was made
        (UNVERIFIED on OctoWoW): exact waves of two matches or more on one period of
        the run time prove it, and a match shows its waves at once after that."""
        lua = load()
        lua.execute("eventLag = 0; bgStart = now - 100; enter('Arathi Basin')")
        self.healer(lua, 20)  # run time 120: 4 x 30
        lua.execute("step(95)")
        self.healer(lua, 15)  # 210: 7 x 30
        lua.execute("enter(); step(60); bgStart = now - 50; enter('Warsong Gulch')")
        self.assertFalse(lua.eval("AutoPVP_Wave:IsShown()"))  # one match so far: unproven
        self.healer(lua, 10)  # 60: 2 x 30
        self.assertEqual(lua.eval("#AutoPVPDB.waves"), 3)
        lua.execute("enter(); step(60); bgStart = now - 75; enter('Alterac Valley')")
        self.assertTrue(lua.eval("AutoPVP_Wave:IsShown()"))
        self.assertEqual(lua.eval(f"clock({self.R}.clock)"), "15")  # 90 - 75
        lua.execute("step(15.5)")
        self.assertEqual(lua.eval(f"clock({self.R}.clock)"), "30")

    def test_waves_off_one_period_show_nothing_before_one_is_seen(self):
        lua = load("AutoPVPDB = { waves = { { 120, 1 }, { 240, 1 } } }")
        lua.execute("eventLag = 0; bgStart = now - 50; enter('Arathi Basin')")
        self.healer(lua, 17)  # 67: not on 30 s from the start
        lua.execute("enter(); step(60); bgStart = now - 75; enter('Arathi Basin')")
        self.assertFalse(lua.eval("AutoPVP_Wave:IsShown()"))

    def test_exact_readings_measure_a_period_a_little_over_30(self):
        lua = load()
        lua.execute("enter('Arathi Basin')")
        self.healer(lua, 10)
        for _ in range(4):
            lua.execute("step(30.4)")
            self.healer(lua, 10)
        lua.execute("step(40.3)")
        self.assertEqual(lua.eval(f"clock({self.R}.clock)"), "|cffffd1001|r")  # 30 s would have said 30 already
        lua.execute("step(0.2)")
        self.assertEqual(lua.eval(f"clock({self.R}.clock)"), "31")

    def test_one_that_disagrees_starts_the_measure_again(self):
        lua = load()
        lua.execute("eventLag = 0")  # exact times: GetTime() reads no later during events (wowkit)
        lua.execute("enter('Arathi Basin')")
        self.healer(lua, 10)
        lua.execute("step(40)")
        self.healer(lua, 10)
        lua.execute("step(30)")
        self.healer(lua, 10)
        lua.execute("step(15)")
        self.assertEqual(lua.eval(f"clock({self.R}.clock)"), "25")

    def test_never_in_an_arena(self):
        lua = load()
        lua.execute("enter('Lordaeron Arena', true)")
        self.healer(lua, 10)
        self.assertFalse(lua.eval("AutoPVP_Wave:IsShown()"))
        self.assertFalse(lua.eval("receives(AutoPVP_Wave, 'AREA_SPIRIT_HEALER_IN_RANGE')"))


class Estimate(unittest.TestCase):
    def states(self, lua, a, ab, h, hb):
        lua.execute(f"worldStates = {{ 'Bases: {ab}  Resources: {a}/2000', 'Bases: {hb}  Resources: {h}/2000' }}; fire('UPDATE_WORLD_STATES'); step()")

    def test_gone_after_the_match_even_while_the_zone_text_lags(self):
        """2026-11-23, the player: the estimate stayed up in Orgrimmar after Arathi
        Basin. The zone text can still name the battleground just after leaving,
        and a wake asked for before the loading screen can come after it.
        Fails on 007a05e."""
        lua = load(CLAUDES_TICKS)
        lua.execute("enter('Arathi Basin')")
        self.states(lua, 1000, 2, 1000, 3)
        self.assertTrue(lua.eval("AutoPVP_Estimate:IsShown()"))
        # A world state change, then the loading screen before its wake.
        lua.execute("fire('UPDATE_WORLD_STATES');"
                    " zone = { name = 'Arathi Basin', kind = 'none', map = 1, inside = false }; fire('PLAYER_ENTERING_WORLD'); step()")
        self.assertFalse(lua.eval("AutoPVP_Estimate:IsShown()"))
        lua.execute("zone = { name = 'Orgrimmar', kind = 'none', map = 1, inside = false }; fire('ZONE_CHANGED_NEW_AREA'); step(5)")
        self.assertFalse(lua.eval("AutoPVP_Estimate:IsShown()"))

    def test_the_verdict_finals_and_bases_from_learned_ticks(self):
        lua = load(CLAUDES_TICKS)
        lua.execute("enter('Arathi Basin')")
        self.states(lua, 1000, 2, 1000, 3)
        est = "AutoPVP_Estimate"
        self.assertTrue(lua.eval(f"{est}:IsShown()"))
        # Horde (you) at 3 bases, 2 per s, needs 500 s; the Alliance at 2 bases makes 555 by then.
        self.assertEqual(lua.eval(f"clock({est}.verdict)"), "|cff59ff72Win|r 8:20")
        # Small as the old one (2026-11-23, the player: the big card was "clumsy"),
        # the final scores Alliance blue over Horde red.
        self.assertEqual(lua.eval(f"{est}:GetWidth()"), 126)
        self.assertEqual(lua.eval(f"{est}.side.Alliance.text"), "1550")
        self.assertEqual(lua.eval(f"{est}.side.Horde.text"), "2000")
        self.assertGreater(lua.eval(f"{est}.side.Alliance.color[3]"), 0.9)  # blue
        self.assertGreater(lua.eval(f"{est}.side.Horde.color[1]"), 0.9)  # red
        self.assertEqual(lua.eval(f"{est}.advice.text"), "Hold 3 bases")
        lua.execute(f"ctrl = true; run({est}, 'OnClick')")
        # The old addon's words (2026-11-23, the player: "Win in xx:xx").
        self.assertTrue(lua.eval("said('^say:BATTLEGROUND:Win in 08:20$')"))

    def test_a_base_count_not_seen_is_a_guess(self):
        lua = load(CLAUDES_TICKS)
        lua.execute("enter('Arathi Basin')")
        self.states(lua, 100, 0, 1500, 5)
        self.assertEqual(lua.eval("clock(AutoPVP_Estimate.verdict)"), "|cff59ff72Win|r ~17")

    def test_an_assault_under_way_counts_and_a_late_tick_moves_the_average(self):
        lua = load(CLAUDES_TICKS)
        lua.execute("enter('Arathi Basin')")
        self.states(lua, 1000, 3, 1000, 2)
        lua.execute("step(5)")
        self.states(lua, 1010, 3, 1000, 2)
        lua.execute("step(6)")
        self.states(lua, 1020, 3, 1000, 2)
        self.assertEqual(lua.eval("AutoPVPDB.ticks[3].every"), 5.33)
        self.assertEqual(lua.eval("AutoPVPDB.ticks[3].n"), 3)

    def test_a_new_base_count_is_learned(self):
        lua = load()
        lua.execute("enter('Arathi Basin')")
        self.states(lua, 500, 4, 0, 0)
        lua.execute("step(3)")
        self.states(lua, 510, 4, 0, 0)
        lua.execute("step(3)")
        self.states(lua, 520, 4, 0, 0)
        self.assertEqual(lua.eval("AutoPVPDB.ticks[4].gain"), 10)
        self.assertEqual(lua.eval("AutoPVPDB.ticks[4].every"), 3)


class Side(unittest.TestCase):
    def test_a_group_member_carrying_the_horde_flag_makes_you_alliance_until_a_loading_screen(self):
        lua = load()
        lua.execute("enter('Warsong Gulch'); unit('0x0000000000000050', { name = 'Mate', player = true, inGroup = true, faction = 'Horde' })")
        self.assertEqual(lua.eval("__addon_ns.MySide()"), "Horde")
        lua.execute("line('The Horde flag was picked up by Mate!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE')")
        self.assertEqual(lua.eval("__addon_ns.MySide()"), "Alliance")
        lua.execute("enter(nil)")
        self.assertEqual(lua.eval("__addon_ns.MySide()"), "Horde")

    def test_an_enemy_claiming_a_base_settles_it_too(self):
        lua = load()
        lua.execute("enter('Arathi Basin'); enemy('0x0000000000000060', { name = 'Foe', faction = 'Horde' })")
        lua.execute("line('Foe claims the Farm! If left unchallenged, the Horde will control it in 1 minute!')")
        self.assertEqual(lua.eval("__addon_ns.MySide()"), "Alliance")


if __name__ == "__main__":
    unittest.main()
