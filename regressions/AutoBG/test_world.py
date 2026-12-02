"""The flag watch, stealth warnings, Spy, the arena, positions at a first login
and what runs at rest (spec 4.4 tests 12-18). AutoBG 1.0, written new 2026-11-22."""
import unittest
from abg_env import load

FOE = "0x0000000000000B01"
SPOTS = "AutoBGDB = { queueOnLogin = false, spots = { [529] = { Stables = { x = 1167, y = 1201, n = 10 }, Farm = { x = 805, y = 874, n = 10 } } } }"


def arathi(lua, at=(1167, 1201)):
    lua.execute("scores = { { 'Foe', 1, 'Human', 'Rogue' } }; enter('Arathi Basin'); fire('UPDATE_BATTLEFIELD_SCORE'); step()")
    lua.execute(f"enemy('{FOE}', {{ name = 'Foe', class = 'ROGUE', pos = {{ {at[0]}, {at[1]} }} }}); plate('{FOE}')")


class FlagWatch(unittest.TestCase):
    def test_a_visible_opening_names_the_nearest_base(self):
        lua = load(SPOTS)
        arathi(lua, (1170, 1199))
        lua.execute(f"units['{FOE}'].cast = {{ name = 'Opening', from = now, to = now + 5 }}; fireGUID('UNIT_SPELLCAST_START', '{FOE}')")
        self.assertTrue(lua.eval("AutoBG_FlagAlert:IsShown()"))
        self.assertEqual(lua.eval("AutoBG_FlagAlert.line.text"), "Foe is opening the Stables")
        self.assertTrue(lua.eval("said('sound:igPVPUpdate')"))
        self.assertEqual(lua.eval("row(1, 15).status.text"), "|cffff4040OPENING|r")
        lua.execute("ctrl = true; AutoBG_FlagAlert:Click('LeftButton')")
        self.assertTrue(lua.eval("said('^say:BATTLEGROUND:Foe is opening the Stables$')"))
        lua.execute(f"fireGUID('UNIT_SPELLCAST_STOP', '{FOE}')")
        self.assertEqual(lua.eval("row(1, 15).status.text"), "100%")

    def test_the_gold_mine_is_not_the_lumber_mill(self):
        """2026-11-23, seen in play: Bibs opening the Gold Mine, 441 yards away, was
        called the Lumber Mill: the Gold Mine's spot read the wrong way round lands on
        the Lumber Mill's. Claude's learned spots. Fails on 35dc4bf. ClassicAPI 1.24.1
        gives positionX (north) first (its commit 0e70023 swapped the values);
        fails on 346ebd3, which read y first."""
        spots = ("AutoBGDB = { queueOnLogin = false, spots = { [529] = { ['Gold Mine'] = { x = 1146.3, y = 848.9, n = 10 },"
                 " ['Lumber Mill'] = { x = 855.5, y = 1149.4, n = 10 } } } }")
        lua = load(spots)
        arathi(lua, (1146, 850))
        lua.execute(f"units['{FOE}'].cast = {{ name = 'Opening', from = now, to = now + 5 }}; fireGUID('UNIT_SPELLCAST_START', '{FOE}')")
        self.assertEqual(lua.eval("AutoBG_FlagAlert.line.text"), "Foe is opening the Gold Mine")

    def test_with_no_spots_it_is_a_flag(self):
        lua = load("AutoBGDB = { queueOnLogin = false }")
        arathi(lua)
        lua.execute(f"units['{FOE}'].cast = {{ name = 'Opening', from = now, to = now + 5 }}; fireGUID('UNIT_SPELLCAST_START', '{FOE}')")
        self.assertEqual(lua.eval("AutoBG_FlagAlert.line.text"), "Foe is opening a flag")

    def test_out_of_stealth_at_a_flag_his_side_does_not_hold_and_standing_warns(self):
        lua = load(SPOTS)
        arathi(lua)
        lua.execute(f"units['{FOE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', false)")
        lua.execute(f"units['{FOE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', true)")
        self.assertFalse(lua.eval("AutoBG_FlagAlert:IsShown()"))
        lua.execute("step(0.5)")
        self.assertEqual(lua.eval("AutoBG_FlagAlert.line.text"), "Foe is opening the Stables")
        lua.execute(f"units['{FOE}'].pos = {{ 1180, 1201 }}; step(0.5)")
        self.assertEqual(lua.eval("row(1, 15).status.text"), "100%")
        self.assertEqual(lua.eval("liveTimers() < 6"), True)

    def test_at_his_own_sides_flag_nothing_and_moving_away_clears_it(self):
        lua = load(SPOTS)
        arathi(lua)
        lua.execute("line('Ally claims the Stables! If left unchallenged, the Alliance will control it in 1 minute!')")
        lua.execute(f"fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', true); step(0.5)")
        self.assertFalse(lua.eval("AutoBG_FlagAlert:IsShown()"))

    def test_spots_learn_from_assault_and_defend_lines_not_taken(self):
        lua = load("AutoBGDB = { queueOnLogin = false }")
        arathi(lua, (900, 900))
        lua.execute("line('Foe has assaulted the Blacksmith!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE')")
        self.assertEqual(lua.eval("AutoBGDB.spots[529].Blacksmith.n"), 1)
        lua.execute(f"units['{FOE}'].pos = {{ 910, 900 }}; line('Foe has defended the Blacksmith!')")
        self.assertEqual(lua.eval("AutoBGDB.spots[529].Blacksmith.x"), 905)
        lua.execute("line('The Alliance has taken the Blacksmith!')")
        self.assertEqual(lua.eval("AutoBGDB.spots[529].Blacksmith.n"), 2)
        lua.execute("line('Foe has assaulted the Farm!')")  # within 15 yards of the Blacksmith: refused
        self.assertIsNone(lua.eval("AutoBGDB.spots[529].Farm"))

    def test_a_spot_is_learned_only_from_you_or_a_teammate_in_view(self):
        """ClassicAPI 1.24.1: a teammate out of view has the last place the server
        sent, in whole yards, maybe from before he reached the flag; it is not
        averaged into a spot. Fails on 346ebd3."""
        lua = load("AutoBGDB = { queueOnLogin = false }")
        arathi(lua)
        lua.execute("unit('0x0000000000000052', { name = 'Mate', player = true, inGroup = true, visible = false, pos = { 1150, 850 } })")
        lua.execute("line('Mate has assaulted the Gold Mine!')")
        self.assertIsNone(lua.eval("AutoBGDB.spots[529]['Gold Mine']"))
        lua.execute("units['0x0000000000000052'].visible = true; line('Mate has defended the Gold Mine!')")
        self.assertEqual(lua.eval("AutoBGDB.spots[529]['Gold Mine'].x"), 1150)
        lua.execute("me.pos = { 976, 1047 }; line('Claude has assaulted the Blacksmith!')")
        self.assertEqual(lua.eval("AutoBGDB.spots[529].Blacksmith.y"), 1047)

    def test_outside_arathi_nothing(self):
        lua = load(SPOTS)
        lua.execute("enter('Warsong Gulch')")
        lua.execute(f"enemy('{FOE}', {{ name = 'Foe', pos = {{ 1167, 1201 }} }}); plate('{FOE}')")
        lua.execute(f"units['{FOE}'].cast = {{ name = 'Opening', from = now, to = now + 5 }}; fireGUID('UNIT_SPELLCAST_START', '{FOE}')")
        self.assertFalse(lua.eval("AutoBG_FlagAlert:IsShown()"))


class Spy(unittest.TestCase):
    def test_sightings_newest_on_top_never_the_group_dim_then_gone(self):
        lua = load("AutoBGDB = { queueOnLogin = false }")
        lua.execute("enemy('0x0000000000000C01', { name = 'Leuka', class = 'PALADIN' }); plate('0x0000000000000C01')")
        lua.execute("enemy('0x0000000000000C02', { name = 'Zoe', class = 'ROGUE', level = 58 }); setTarget('0x0000000000000C02')")
        lua.execute("unit('0x0000000000000C03', { name = 'Mate', player = true, enemy = true, inGroup = true }); setTarget('0x0000000000000C03')")
        self.assertEqual(lua.eval("AutoBG_SpyFrame.title.text"), "Spy  2")
        first = lua.eval("(function() for _, w in ipairs(widgets) do if w.parent == AutoBG_SpyFrame and w.entry then return w.name.text end end end)()")
        self.assertEqual(first, "58  Zoe")
        self.assertTrue(lua.eval("said('sound:MapPing')"))
        lua.execute("units['0x0000000000000C02'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '0x0000000000000C02', false); step(5.1)")
        self.assertEqual(lua.eval("AutoBG_SpyFrame.title.text"), "Spy  2")
        lua.execute("step(25)")
        self.assertEqual(lua.eval("AutoBG_SpyFrame.title.text"), "Spy  1")

    def test_far_sightings_from_nampower_and_a_stealth_warning(self):
        lua = load("AutoBGDB = { queueOnLogin = false }")
        lua.execute("enemy('0x0000000000000C05', { name = 'Far', class = 'MAGE' }); fire('SPELL_GO_OTHER', 0, 133, '0x0000000000000C05', '0x0000000000000000')")
        self.assertEqual(lua.eval("AutoBG_SpyFrame.title.text"), "Spy  1")
        lua.execute("fire('SPELL_GO_OTHER', 0, 133, '0xF130000000000C06', '0x0000000000000000')")  # a creature
        # A dead enemy cannot be attacked: not listed, but looked at again once alive.
        lua.execute("enemy('0x0000000000000C08', { name = 'Corpse', class = 'MAGE', dead = true }).enemy = false;"
                    " fire('SPELL_GO_OTHER', 0, 133, '0x0000000000000C08', '0x0000000000000000')")
        self.assertEqual(lua.eval("AutoBG_SpyFrame.title.text"), "Spy  1")
        lua.execute("units['0x0000000000000C08'].dead, units['0x0000000000000C08'].enemy = nil, true;"
                    " fire('SPELL_GO_OTHER', 0, 133, '0x0000000000000C08', '0x0000000000000000')")
        self.assertEqual(lua.eval("AutoBG_SpyFrame.title.text"), "Spy  2")
        lua.execute("enemy('0x0000000000000C07', { name = 'Sneak', class = 'ROGUE', yards = 25 }); aura('0x0000000000000C07', 1787);"
                    " fire('BUFF_ADDED_OTHER', '0x0000000000000C07', 1, 1787, 1, 60, 3, 0); step(1)")
        self.assertTrue(lua.eval("AutoBG_SpyAlertWindow:IsShown()"))
        self.assertIn("Sneak", lua.eval("AutoBG_SpyAlertWindow.line.text"))
        self.assertTrue(lua.eval("said('sound:RaidWarning')"))

    def test_a_loading_screen_ends_what_you_saw_before_it(self):
        """A loading screen fires no UNIT_VISIBILITY_CHANGED (### UNIT_VISIBILITY_CHANGED):
        read UnitIsVisible at PLAYER_ENTERING_WORLD. Enemies seen before a portal, a
        boat or a dungeon stayed "in view": never dimmed or forgotten, the stealth
        card stood, and the distance look ran ten times a second for good. Fails on 8cd1d52."""
        lua = load("AutoBGDB = { queueOnLogin = false }")
        lua.execute("enemy('0x0000000000000C01', { name = 'Leuka', class = 'PALADIN', yards = 30 }); plate('0x0000000000000C01')")
        lua.execute("enemy('0x0000000000000C07', { name = 'Sneak', class = 'ROGUE', yards = 25 }); aura('0x0000000000000C07', 1787);"
                    " fire('BUFF_ADDED_OTHER', '0x0000000000000C07', 1, 1787, 1, 60, 3, 0); step(1)")
        self.assertTrue(lua.eval("AutoBG_SpyAlertWindow:IsShown()"))
        lua.execute("units['0x0000000000000C01'].visible = false; units['0x0000000000000C07'].visible = false;"
                    " zone = { name = 'Wailing Caverns', kind = 'party', map = 43, inside = true };"
                    " fire('PLAYER_ENTERING_WORLD'); fire('ZONE_CHANGED_NEW_AREA'); step(0.1)")
        self.assertFalse(lua.eval("AutoBG_SpyAlertWindow:IsShown()"))
        self.assertEqual(lua.eval("AutoBG_SpyFrame.title.text"), "Spy  2")
        lua.execute("step(31)")
        self.assertFalse(lua.eval("AutoBG_SpyFrame:IsShown()"))
        self.assertEqual(lua.eval("liveTimers()"), 0)

    SNEAK = "0x0000000000000C07"
    SHOWN = "AutoBG_SpyAlertWindow:IsShown()"

    def test_an_enemy_found_already_hidden_pops_the_card(self):
        """A rogue in stealth walking up to you brings no new aura: the first sighting
        must read his auras (the player, 2026-12-02: the card did not pop "when we
        actually find enemies near us"). Fails on 842c30d (1.1.2)."""
        lua = load("AutoBGDB = { queueOnLogin = false }")
        lua.execute(f"enemy('{self.SNEAK}', {{ name = 'Sneak', class = 'ROGUE', yards = 9 }}); aura('{self.SNEAK}', 1787, 'Stealth'); plate('{self.SNEAK}')")
        self.assertTrue(lua.eval(self.SHOWN))
        self.assertIn("Sneak", lua.eval("AutoBG_SpyAlertWindow.line.text"))
        self.assertTrue(lua.eval("said('sound:RaidWarning')"))

    def test_a_full_aura_update_is_read_whole(self):
        """### UNIT_AURA_DELTA event: isFullUpdate holds no lists and asks for every
        aura again. Spy read nothing then, so a stealth arriving so was missed.
        Fails on 842c30d (1.1.2)."""
        lua = load("AutoBGDB = { queueOnLogin = false }")
        lua.execute(f"enemy('{self.SNEAK}', {{ name = 'Sneak', class = 'ROGUE', yards = 9 }}); plate('{self.SNEAK}')")
        self.assertFalse(lua.eval(self.SHOWN))
        lua.execute(f"aura('{self.SNEAK}', 1787, 'Stealth'); fireGUID('UNIT_AURA_DELTA', '{self.SNEAK}', {{ isFullUpdate = true }})")
        self.assertTrue(lua.eval(self.SHOWN))

    def test_a_stealth_far_off_is_the_lists_not_the_cards(self):
        """2026-12-02, the player: the card only for enemies near (within 40 yards).
        Fails on 842c30d (1.1.2)."""
        lua = load("AutoBGDB = { queueOnLogin = false }")
        lua.execute(f"enemy('{self.SNEAK}', {{ name = 'Sneak', class = 'ROGUE', yards = 70 }}); aura('{self.SNEAK}', 1787);"
                    f" fire('BUFF_ADDED_OTHER', '{self.SNEAK}', 1, 1787, 1, 60, 3, 0); step(0.2)")
        self.assertFalse(lua.eval(self.SHOWN))
        self.assertFalse(lua.eval("said('sound:RaidWarning')"))
        stealth = "(function() for _, w in ipairs(widgets) do if w.parent == AutoBG_SpyFrame and w.entry then return w.entry.stealth end end end)()"
        self.assertEqual(lua.eval(stealth), "STEALTH")
        lua.execute(f"units['{self.SNEAK}'].yards = 30; step(0.2)")
        self.assertTrue(lua.eval(self.SHOWN))

    def test_the_newest_seen_is_on_the_card_and_the_next_takes_his_place(self):
        """2026-11-27, the player: the card appears whenever we see a hidden enemy
        and goes when we cannot."""
        lua = load()
        lua.execute("a = { name = 'A', class = 'ROGUE', stealth = 'STEALTH', visible = true }; __addon_ns.Detect(a, true);"
                    " b = { name = 'B', class = 'DRUID', stealth = 'PROWL', visible = true }; __addon_ns.Detect(b, true)")
        self.assertIn("B", lua.eval("AutoBG_SpyAlertWindow.line.text"))
        self.assertIn("PROWL", lua.eval("AutoBG_SpyAlertWindow.title.text"))
        self.assertEqual(lua.eval("count('sound:RaidWarning')"), 2)
        lua.execute("step(10)")  # no fading: it stands while you see them
        self.assertTrue(lua.eval("AutoBG_SpyAlertWindow:IsShown()"))
        lua.execute("b.visible = nil; __addon_ns.Detect(b, true)")
        self.assertIn("A", lua.eval("AutoBG_SpyAlertWindow.line.text"))
        lua.execute("a.dead = true; __addon_ns.Detect(a, true)")
        self.assertFalse(lua.eval("AutoBG_SpyAlertWindow:IsShown()"))

    def test_warning_sounds_off_keeps_the_card_quiet_outside_battlegrounds(self):
        lua = load("AutoBGDB = { spySounds = false }")
        lua.execute("e = { name = 'A', class = 'DRUID', stealth = 'PROWL', visible = true }; __addon_ns.Detect(e, false); step(1)")
        self.assertTrue(lua.eval("AutoBG_SpyAlertWindow:IsShown()"))
        self.assertFalse(lua.eval("said('sound')"))

    def test_rests_in_battlegrounds_and_raids_and_with_its_switch_off(self):
        lua = load()
        lua.execute("enemy('0x0000000000000C01', { name = 'Leuka' }); plate('0x0000000000000C01')")
        lua.execute("enter('Warsong Gulch')")
        self.assertFalse(lua.eval("AutoBG_SpyFrame:IsShown()"))
        self.assertFalse(lua.eval("receives(AutoBG_SpyFrame, 'x') or __addon_ns.Spy.active"))
        lua.execute("zone = { name = 'Molten Core', kind = 'raid', map = 409, inside = true }; fire('PLAYER_ENTERING_WORLD')")
        self.assertFalse(lua.eval("__addon_ns.Spy.active"))
        lua.execute("enter(nil); settingsWindow.use('AutoBG_spy', false)")
        self.assertFalse(lua.eval("__addon_ns.Spy.active"))

    def test_the_list_holds_still_under_the_mouse_and_x_clears(self):
        lua = load()
        lua.execute("enemy('0x0000000000000C01', { name = 'Leuka' }); plate('0x0000000000000C01')")
        lua.execute("local r = AutoBG_SpyFrame; for _, w in ipairs(widgets) do if w.parent == r and w.entry then hoverRow = w end end")
        lua.execute("run(hoverRow, 'OnEnter'); enemy('0x0000000000000C02', { name = 'Zoe' }); plate('0x0000000000000C02')")
        self.assertEqual(lua.eval("AutoBG_SpyFrame.title.text"), "Spy  1")
        lua.execute("run(hoverRow, 'OnLeave')")
        self.assertEqual(lua.eval("AutoBG_SpyFrame.title.text"), "Spy  2")
        lua.execute("for _, w in ipairs(widgets) do if w.parent == AutoBG_SpyFrame and w.text and w.text.text == 'x' then run(w, 'OnClick') end end")
        self.assertFalse(lua.eval("AutoBG_SpyFrame:IsShown()"))

    def test_a_waiting_plate_is_read_on_its_name_update(self):
        lua = load()
        lua.execute("unit('0x0000000000000C09', { name = 'Unknown', player = true, faction = 'Alliance' }); token = plate('0x0000000000000C09')")
        self.assertFalse(lua.eval("AutoBG_SpyFrame:IsShown()"))
        lua.execute("units['0x0000000000000C09'].name = 'Late'; units['0x0000000000000C09'].enemy = true; fire('UNIT_NAME_UPDATE', token)")
        self.assertEqual(lua.eval("AutoBG_SpyFrame.title.text"), "Spy  1")

    def test_far_casts_come_with_the_list_and_no_client_setting(self):
        """NamPower README (CVars): since 4.5.0 a registered event is enabled, and
        NP_EnableSpellGoEvents is a deprecated toggle that stays on client-wide.
        The first build set it after EVENTS.md (2026-11-23); the list now registers
        SPELL_GO_OTHER and leaves the client's settings alone."""
        go = "(function() for _, w in ipairs(widgets) do if w.events['SPELL_GO_OTHER'] then return true end end return false end)()"
        lua = load()
        self.assertTrue(lua.eval(go))
        self.assertIsNone(lua.eval("cvars.NP_EnableSpellGoEvents"))
        self.assertFalse(load("AutoBGDB = { spy = false }").eval(go))

    def test_health_moves_its_bar_and_another_aura_going_keeps_the_stealth(self):
        """2026-11-23, the stealth part fails on the first build: any aura removed
        cleared the stealth line."""
        lua = load()
        guid = "0x0000000000000C01"
        lua.execute(f"enemy('{guid}', {{ name = 'Zoe', class = 'ROGUE' }}); plate('{guid}')")
        lua.execute("for _, w in ipairs(widgets) do if w.parent == AutoBG_SpyFrame and w.entry then spyRow = w end end")
        lua.execute(f"units['{guid}'].hp = 40; fireGUID('UNIT_HEALTH', '{guid}')")
        self.assertAlmostEqual(lua.eval("spyRow.health.value"), 0.4)
        lua.execute(f"stealthID = aura('{guid}', 1787); auraEvent('{guid}', {{ stealthID }})")
        lua.execute(f"other = aura('{guid}', 1, 'Thorns'); auraEvent('{guid}', {{ other }}); auraEvent('{guid}', nil, {{ other }})")
        self.assertEqual(lua.eval("spyRow.entry.stealth"), "STEALTH")
        lua.execute(f"auraEvent('{guid}', nil, {{ stealthID }})")
        self.assertIsNone(lua.eval("spyRow.entry.stealth"))


class AtRest(unittest.TestCase):
    def test_nothing_runs_in_the_open_world_after_login_a_zone_change_and_a_loading_screen(self):
        lua = load("AutoBGDB = { queueOnLogin = false }")
        lua.execute("fire('ZONE_CHANGED_NEW_AREA'); enter('Warsong Gulch'); enter(nil); step(1)")
        self.assertEqual(lua.eval("liveTimers()"), 0)
        self.assertEqual(lua.eval("onUpdates()"), 0)
        for e in ("CHAT_MSG_BG_SYSTEM_NEUTRAL", "UPDATE_WORLD_STATES", "UPDATE_BATTLEFIELD_SCORE", "UNIT_TARGET",
                  "NAME_PLATE_UNIT_ADDED", "PLAYER_FLAGS_CHANGED"):
            busy = lua.eval(f"(function() for _, w in ipairs(widgets) do if w.events['{e}'] and w ~= AutoBG_SpyFrame then return w end end end)()")
            if e == "NAME_PLATE_UNIT_ADDED":
                continue  # Spy's sightings, in the open world
            self.assertIsNone(busy, e)

    FRAMES = ("AutoBG_QueueFrame", "AutoBG_RespawnFrame", "AutoBG_StartTimerFrame", "AutoBG_NodeFrame", "AutoBG_AVNodeFrame",
              "AutoBG_WSGFlagFrame", "AutoBG_ABProjectionFrame", "AutoBG_AllianceFC", "AutoBG_HordeFC",
              "AutoBG_TargetsMainFrame10", "AutoBG_TargetsMainFrame15", "AutoBG_TargetsMainFrame40",
              "AutoBG_FlagAlert", "AutoBG_SpyAlertWindow", "AutoBG_SpyFrame")

    def test_every_frame_comes_up_at_its_own_place_at_a_first_login_and_the_client_saves_none(self):
        world = ", ".join(f"{n} = {{ {i * 10}, -{i * 5} }}" for i, n in enumerate(self.FRAMES, 1))
        lua = load(f"AutoBGDB = {{ places = {{ world = {{ {world} }} }} }}")
        for i, name in enumerate(self.FRAMES, 1):
            self.assertEqual(lua.eval(f"placed({name})"), f"TOPLEFT {i * 10} -{i * 5}", name)
            self.assertTrue(lua.eval(f"{name}:GetDontSavePosition()"), name)

    def test_each_battleground_keeps_its_own_places(self):
        """2026-11-26, the player: Warsong, Arathi and Alterac each their own
        places, so no frame is moved again in another battleground. A battleground
        where a frame was never moved uses its place from outside them."""
        lua = load("AutoBGDB = { places = { world = { AutoBG_RespawnFrame = { 700, -90 } } } }")
        drag = "local g = AutoBG_RespawnFrame; run(g, 'OnDragStart'); g.left, g.top = {x}, {top}; run(g, 'OnDragStop')"
        lua.execute("enter('Warsong Gulch')")
        self.assertEqual(lua.eval("placed(AutoBG_RespawnFrame)"), "TOPLEFT 700 -90")  # never moved here: outside's
        lua.execute(drag.format(x=300, top=500))
        self.assertEqual(lua.eval("AutoBGDB.places['Warsong Gulch'].AutoBG_RespawnFrame[2]"), -268)
        self.assertFalse(lua.eval("AutoBG_RespawnFrame:IsUserPlaced()"))
        lua.execute("enter('Alterac Valley')")
        self.assertEqual(lua.eval("placed(AutoBG_RespawnFrame)"), "TOPLEFT 700 -90")
        lua.execute(drag.format(x=40, top=700))
        lua.execute("enter('Warsong Gulch')")
        self.assertEqual(lua.eval("placed(AutoBG_RespawnFrame)"), "TOPLEFT 300 -268")
        lua.execute("enter('Alterac Valley')")
        self.assertEqual(lua.eval("placed(AutoBG_RespawnFrame)"), "TOPLEFT 40 -68")
        lua.execute("enter(nil)")
        self.assertEqual(lua.eval("placed(AutoBG_RespawnFrame)"), "TOPLEFT 700 -90")
        # Moved outside: every battleground where it was never moved follows; Warsong keeps its own.
        lua.execute(drag.format(x=10, top=760) + "; enter('Arathi Basin')")
        self.assertEqual(lua.eval("placed(AutoBG_RespawnFrame)"), "TOPLEFT 10 -8")
        lua.execute("enter('Warsong Gulch')")
        self.assertEqual(lua.eval("placed(AutoBG_RespawnFrame)"), "TOPLEFT 300 -268")

    def test_a_drag_on_a_row_places_its_frame_for_this_battleground(self):
        lua = load()
        lua.execute("queues[1] = { status = 'queued', map = 'Warsong Gulch' }; enter('Arathi Basin'); fire('UPDATE_BATTLEFIELD_STATUS')")
        lua.execute("local g = AutoBG_QueueFrame; run(g.rows[1], 'OnDragStart'); g.left, g.top = 120, 600; run(g.rows[1], 'OnDragStop')")
        self.assertEqual(lua.eval("AutoBGDB.places['Arathi Basin'].AutoBG_QueueFrame[1]"), 120)
        lua.execute("scores = { { 'Ashka', 1, 'Human', 'Mage' } }; fire('UPDATE_BATTLEFIELD_SCORE'); step()")
        lua.execute("local m = AutoBG_TargetsMainFrame15; run(m.rows[1], 'OnDragStart'); m.left, m.top = 900, 400; run(m.rows[1], 'OnDragStop')")
        self.assertEqual(lua.eval("AutoBGDB.places['Arathi Basin'].AutoBG_TargetsMainFrame15[2]"), -368)
        self.assertIsNone(lua.eval("AutoBGDB.places.world"))

    def test_odd_data_no_target_empty_raid_and_a_score_row_with_no_class(self):
        lua = load()
        lua.execute("scores = { { 'Nobody', 1, nil, nil } }; enter('Alterac Valley'); fire('UPDATE_BATTLEFIELD_SCORE'); step()")
        self.assertEqual(lua.eval("row(1, 40).name.text"), "Nobody")
        lua.execute("fire('PLAYER_TARGET_CHANGED'); fire('UNIT_TARGET', 'raid1'); step(); fire('RAID_TARGET_UPDATE')")
        lua.execute("row(1, 40):Click('LeftButton')")


if __name__ == "__main__":
    unittest.main()
