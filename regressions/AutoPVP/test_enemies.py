"""The enemy roster and its rows, the carriers, the scoreboard names (spec 4.4
tests 9-11). From AutoBG's suite. Claude plays for the Horde, so
the scoreboard's enemies are faction 1."""
import unittest
from pvp_env import load

ROGUE = "0x0000000000000A01"
MAGE = "0x0000000000000A02"


def match(lua, extra=""):
    lua.execute("scores = { { 'Thandril-NZ', 1, 'Night Elf', 'Rogue' }, { 'Ashka', 1, 'Human', 'Mage' },"
                " { 'Claude', 0, 'Orc', 'Rogue' }, { 'Mate', 1, 'Human', 'Priest' }, { 'Grom', 0, 'Orc', 'Warrior' } }"
                "; unit('0x0000000000000050', { name = 'Mate', player = true, inGroup = true })" + extra)
    lua.execute("enter('Warsong Gulch'); fire('UPDATE_BATTLEFIELD_SCORE'); step()")


def names(lua):
    return lua.eval(f'''(function()
        local out = {{}}
        for _, r in ipairs(AutoPVP_Enemies.rows) do if r:IsShown() then out[#out + 1] = r.name.text end end
        return table.concat(out, '|')
    end)()''')


def seen(lua, guid, extra=""):
    lua.execute(f"enemy('{guid}', {{ name = '{'Thandril-NZ' if guid == ROGUE else 'Ashka'}', class = '{'ROGUE' if guid == ROGUE else 'MAGE'}',"
                f" race = '{'NightElf' if guid == ROGUE else 'Human'}' {extra} }})")
    return lua.eval(f"plate('{guid}')")


class Roster(unittest.TestCase):
    def test_the_scoreboard_less_you_your_group_and_your_own_team(self):
        lua = load()
        match(lua)
        self.assertEqual(names(lua), "Ashka|Thandril")
        self.assertEqual(lua.eval("AutoPVP_Enemies.title.text"), "Enemies 2/2")
        self.assertTrue(lua.eval("AutoPVP_Enemies:IsShown()"))

    def test_hide_realm_names_off_shows_them(self):
        lua = load("AutoPVPDB = { places = { wsg = { realm = true } } }")
        match(lua)
        self.assertEqual(names(lua), "Ashka|Thandril-NZ")

    def test_a_teammate_of_the_other_faction_leaves_when_seen(self):
        lua = load()
        match(lua)
        lua.execute(f"unit('{MAGE}', {{ name = 'Ashka', player = true, class = 'MAGE' }}); plate('{MAGE}')")
        self.assertEqual(names(lua), "Thandril")
        lua.execute("fire('UPDATE_BATTLEFIELD_SCORE'); step()")
        self.assertEqual(names(lua), "Thandril")

    def test_a_killed_enemy_is_no_teammate_when_his_corpse_or_ghost_is_seen(self):
        # 2026-11-24, the player: the carrier killed left the frames for minutes.
        # A corpse and a ghost cannot be attacked, like a teammate.
        lua = load()
        match(lua)
        seen(lua, ROGUE)
        lua.execute(f"units['{ROGUE}'].dead, units['{ROGUE}'].enemy = true, nil; plate('{ROGUE}'); setTarget('{ROGUE}')")
        lua.execute("fire('UPDATE_BATTLEFIELD_SCORE'); step()")
        self.assertEqual(names(lua), "Ashka|Thandril")
        lua.execute(f"units['{ROGUE}'].dead, units['{ROGUE}'].ghost = nil, true; plate('{ROGUE}')")
        self.assertEqual(names(lua), "Ashka|Thandril")

    def test_a_hostile_player_seen_joins_and_the_scoreboard_is_asked(self):
        lua = load()
        match(lua)
        lua.execute("log = {}; enemy('0x0000000000000A09', { name = 'Zed', class = 'WARRIOR' }); plate('0x0000000000000A09'); step(1)")
        self.assertEqual(names(lua), "Ashka|Thandril|Zed")
        self.assertTrue(lua.eval("said('RequestScores')"))
        lua.execute("fire('UPDATE_BATTLEFIELD_SCORE'); step()")
        self.assertIn("Zed", names(lua))

    def test_the_guids_are_registered_once_per_frame_never_an_ally(self):
        lua = load()
        match(lua)
        seen(lua, ROGUE)
        seen(lua, MAGE)
        f = "(function() for _, w in ipairs(widgets) do local ok, g = w:IsGUIDEventRegistered('UNIT_SPELLCAST_START'); if ok then return { w:IsGUIDEventRegistered('UNIT_SPELLCAST_START') } end end end)()"
        got = list(lua.eval(f).values())
        self.assertEqual(sorted(got[1:]), sorted([ROGUE, MAGE]))
        self.assertNotIn("0x0000000000000050", got)

    def test_a_guid_from_a_members_target(self):
        lua = load()
        match(lua)
        lua.execute(f"enemy('{ROGUE}', {{ name = 'Thandril-NZ', class = 'ROGUE' }}); tokens.party1target = '{ROGUE}';"
                    " fire('UNIT_TARGET', 'party1'); step()")
        self.assertEqual(lua.eval(f"__addon_ns.Track.byGUID['{ROGUE}'].name"), "Thandril-NZ")
        self.assertEqual(lua.eval("row(2).count.text"), "1")

    def test_with_target_count_off_a_target_change_counts_nothing_and_draws_no_row(self):
        """/lag 2026-12-06: the count's timer (Track.lua:408 then) was in a 75 ms frame
        in Alterac Valley. Unticked, it neither counts nor redraws; ticked, it catches up."""
        lua = load()
        match(lua)
        seen(lua, ROGUE)
        lua.execute("settingsWindow.tick('AutoPVP_wsg_parts', 'Target count', false)")
        lua.execute("writes = 0; local set = row(2).name.SetText; row(2).name.SetText = function(s, t) writes = writes + 1; set(s, t) end")
        lua.execute(f"tokens.party1target = '{ROGUE}'; fire('UNIT_TARGET', 'party1'); step()")
        self.assertEqual(lua.eval("writes"), 0)
        self.assertIsNone(lua.eval(f"__addon_ns.Track.byGUID['{ROGUE}'].count"))
        lua.execute("settingsWindow.tick('AutoPVP_wsg_parts', 'Target count', true); step()")
        self.assertEqual(lua.eval("row(2).count.text"), "1")

    def test_with_cast_bars_off_no_cast_is_followed(self):
        """Off, a cast built a timer and drew his row twice for a bar never shown (the
        frame is off in Alterac Valley on all three accounts, 2026-12-07)."""
        lua = load()
        match(lua)
        seen(lua, ROGUE)
        casts = "(function() for _, w in ipairs(widgets) do if w:IsGUIDEventRegistered('UNIT_SPELLCAST_START') then return true end end return false end)()"
        self.assertTrue(lua.eval(casts))
        lua.execute("settingsWindow.tick('AutoPVP_wsg_parts', 'Cast bars', false); step()")
        self.assertFalse(lua.eval(casts))
        self.assertTrue(lua.eval("(function() for _, w in ipairs(widgets) do if w:IsGUIDEventRegistered('UNIT_SPELLCAST_SUCCEEDED') then return true end end return false end)()"))
        lua.execute("settingsWindow.tick('AutoPVP_wsg_parts', 'Cast bars', true); step()")
        lua.execute(f"units['{ROGUE}'].cast = {{ name = 'Frostbolt', icon = 'i', from = now, to = now + 2.5 }}; fireGUID('UNIT_SPELLCAST_START', '{ROGUE}')")
        self.assertTrue(lua.eval("row(2).cast:IsShown()"))

    def test_an_uncached_name_is_not_listed(self):
        lua = load()
        match(lua)
        lua.execute("enemy('0x0000000000000A0F', { name = 'Unknown' }); plate('0x0000000000000A0F')")
        self.assertEqual(names(lua), "Ashka|Thandril")


class Rows(unittest.TestCase):
    def setUp(self):
        self.lua = load()
        match(self.lua)
        seen(self.lua, ROGUE)
        self.r = "row(2)"

    def test_health_by_guid(self):
        lua = self.lua
        lua.execute(f"units['{ROGUE}'].hp = 40; fireGUID('UNIT_HEALTH', '{ROGUE}')")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "40%")
        self.assertAlmostEqual(lua.eval(f"{self.r}.health.value"), 0.4)

    def test_dead_counts_to_the_wave_and_comes_back_unless_the_body_is_in_view(self):
        lua = self.lua
        lua.execute("healerTime = 20; fire('AREA_SPIRIT_HEALER_IN_RANGE')")
        lua.execute(f"units['{ROGUE}'].dead = true; fireGUID('UNIT_HEALTH', '{ROGUE}')")
        self.assertEqual(lua.eval(f"clock({self.r}.status)"), "DEAD 20")
        self.assertEqual(lua.eval("AutoPVP_Enemies.title.text"), "Enemies 1/2")
        lua.execute("step(20.1)")
        self.assertEqual(lua.eval(f"clock({self.r}.status)"), "DEAD 30")  # the body lies in view
        lua.execute(f"units['{ROGUE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', false); step(30)")
        self.assertEqual(lua.eval(f"clock({self.r}.status)"), "100%")

    def test_a_guessed_wave_revives_nobody(self):
        lua = self.lua
        lua.execute("tokens.raid3 = '0x0000000000000050'; units['0x0000000000000050'].dead = true; fire('UNIT_HEALTH', 'raid3');"
                    " units['0x0000000000000050'].dead = nil; fire('UNIT_HEALTH', 'raid3')")  # a rough wave
        lua.execute(f"units['{ROGUE}'].dead = true; units['{ROGUE}'].visible = false; fireGUID('UNIT_HEALTH', '{ROGUE}')")
        self.assertEqual(lua.eval(f"clock({self.r}.status)"), "DEAD ~30")
        lua.execute("step(31)")
        self.assertEqual(lua.eval(f"string.sub(clock({self.r}.status), 1, 4)"), "DEAD")

    def test_stealth_from_an_aura_by_id_ended_by_its_removal_or_by_coming_into_view_without_it(self):
        lua = self.lua
        lua.execute(f"units['{ROGUE}'].yards = 20; stealthID = aura('{ROGUE}', 1787); auraEvent('{ROGUE}', {{ stealthID }})")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "|cffc7b5ffSTEALTH|r")
        # The spell's icon at the row's left, not dimmed (the player, 2026-11-23).
        self.assertTrue(lua.eval(f"{self.r}.stealthIcon:IsShown()"))
        self.assertEqual(lua.eval(f"{self.r}:GetAlpha()"), 1)
        lua.execute("step(1)")  # still in view a moment later: you detect him
        self.assertTrue(lua.eval("said('sound:RaidWarning')"))
        lua.execute(f"removeAura('{ROGUE}', stealthID); auraEvent('{ROGUE}', nil, {{ stealthID }})")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "100%")
        lua.execute(f"auraEvent('{ROGUE}', {{ aura('{ROGUE}', 11327) }})")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "|cffd2c2ffVANISH|r")
        lua.execute(f"units['{ROGUE}'].auras = {{}}; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', true)")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "100%")

    def test_stealth_and_vanish_from_their_casts_when_no_aura_reaches_us(self):
        """2026-11-23, the player: no STEALTH/PROWL on the rows. The enemy leaves
        view as he stealths, so his aura often never arrives; the cast does.
        Fails on fc7ba38."""
        lua = self.lua
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 1787);"
                    f" units['{ROGUE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', false)")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "|cffc7b5ffSTEALTH|r")
        # The spell's icon at the row's left, not dimmed (the player, 2026-11-23).
        self.assertTrue(lua.eval(f"{self.r}.stealthIcon:IsShown()"))
        self.assertEqual(lua.eval(f"{self.r}:GetAlpha()"), 1)
        lua.execute(f"units['{ROGUE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', true)")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "100%")
        lua.execute(f"step(9); fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 1856)")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "|cffd2c2ffVANISH|r")

    def test_sap_on_click_is_a_rogues_switch_off_by_default(self):
        """2026-11-27, the player: the card for everyone, "the Sap on click should be
        the toggle that is off as default and can be enabled (only Rogues can use it)"."""
        lua = self.lua
        card = "AutoPVP_StealthCard"
        row = "settingsWindow.row(settingsWindow.find('Warsong Gulch'), 'Sap on click')"
        lua.execute(f"units['{ROGUE}'].yards = 8; fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 1787); step(1); {card}:Click('LeftButton')")
        self.assertTrue(lua.eval("said('^target:Thandril%-NZ$')"))
        self.assertFalse(lua.eval("said('^spell:')"))
        self.assertTrue(lua.eval(f"settingsWindow.visible({row})"))  # you play a Rogue
        # On: the card on screen casts Sap on him; the target stays.
        lua.execute(f"settingsWindow.use('AutoPVP_wsg_sapClick', true); log = {{}}; {card}:Click('LeftButton')")
        self.assertTrue(lua.eval("said('^spell:Sap:Thandril%-NZ$')"))
        self.assertFalse(lua.eval("said('^target:')"))
        # Another class: no switch, and the click targets.
        lua.execute(f"me.class = 'MAGE'; __addon_ns.Apply(); log = {{}}; {card}:Click('LeftButton')")
        self.assertTrue(lua.eval("said('^target:Thandril%-NZ$')"))
        self.assertIsNone(load(setup="me.class = 'MAGE'").eval(row))

    def test_abg_sap_saps_the_enemy_on_the_card_for_a_macro(self):
        """2026-11-27, the player: the card's Sap "on a Keybind"; with /aa sap one macro."""
        lua = self.lua
        lua.execute("SlashCmdList.AUTOPVP('sap')")  # nobody on the card: nothing
        self.assertFalse(lua.eval("said('^cast:')"))
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 1787); step(1); SlashCmdList.AUTOPVP('sap')")
        self.assertTrue(lua.eval("said('^cast:Sap:Thandril%-NZ$')"))
        self.assertFalse(lua.eval("said('^target:')"))  # your target stays

    def test_the_stealth_card_stands_while_you_see_him_wall_or_not(self):
        """2026-11-27, the player: "often I play with no sound or my attention is
        elsewhere... make the popup go away if we cant see the enemy, and make it
        appear WHENEVER we see them"; a wall does not matter."""
        lua = self.lua
        shown = "AutoPVP_StealthCard:IsShown()"
        # He stealths in your view, behind a wall, and stays in it: the card a moment
        # later, with a sound.
        lua.execute(f"units['{ROGUE}'].yards = 15; units['{ROGUE}'].blocked = true; fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 1787)")
        self.assertFalse(lua.eval(shown))
        lua.execute("step(0.6)")
        self.assertTrue(lua.eval(shown))
        self.assertIn("is stealthed 15 yd away", lua.eval("AutoPVP_StealthCard.line.text"))
        self.assertEqual(lua.eval("count('sound:RaidWarning')"), 1)
        # It stands while you see him, his yards following; a click targets him.
        lua.execute(f"step(10); units['{ROGUE}'].yards = 22; step(0.5)")
        self.assertTrue(lua.eval(shown))
        self.assertIn("is stealthed 22 yd away", lua.eval("AutoPVP_StealthCard.line.text"))
        lua.execute("AutoPVP_StealthCard:Click('LeftButton')")
        self.assertTrue(lua.eval("said('^target:Thandril%-NZ$')"))
        # Out of your view: the card goes. Seen again: back at once, and quiet (one
        # hider rings once a minute outside arenas).
        lua.execute(f"units['{ROGUE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', false)")
        self.assertFalse(lua.eval(shown))
        lua.execute(f"sid = aura('{ROGUE}', 1787, 'Stealth'); units['{ROGUE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', true)")
        self.assertTrue(lua.eval(shown))
        self.assertEqual(lua.eval("count('sound:RaidWarning')"), 1)
        # Out of stealth: the card goes.
        lua.execute(f"removeAura('{ROGUE}', sid); auraEvent('{ROGUE}', nil, {{ sid }})")
        self.assertFalse(lua.eval(shown))

    def test_a_hidden_enemy_you_see_pops_the_card_at_any_distance(self):
        """2026-12-02, the player: "a user of the addon does not need a limit". Seen
        at 70 yards, the card stands while he moves and goes only when you lose
        sight of him. Fails on bf58e9c (1.1.3, its 40-yard rule)."""
        lua = self.lua
        shown = "AutoPVP_StealthCard:IsShown()"
        lua.execute(f"units['{ROGUE}'].yards = 70; fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 1787); step(0.6)")
        self.assertTrue(lua.eval(shown))
        self.assertEqual(lua.eval("count('sound:RaidWarning')"), 1)
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "|cffc7b5ffSTEALTH|r")
        lua.execute(f"units['{ROGUE}'].yards = 120; step(0.2)")
        self.assertTrue(lua.eval(shown))
        self.assertEqual(lua.eval("count('sound:RaidWarning')"), 1)  # one sound per sighting
        lua.execute(f"units['{ROGUE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', false)")
        self.assertFalse(lua.eval(shown))

    def test_a_hider_who_leaves_your_view_as_he_hides_pops_no_card(self):
        """2026-12-06, the player: "In AV I get the Stealth Card popup+sound very
        often and I am NOT seeing anybody". His cast and aura reach us before the
        server takes him out of view: the card and its sound came for a moment
        each time anyone in sight hid. Fails on 2a18017."""
        lua = self.lua
        shown = "AutoPVP_StealthCard:IsShown()"
        lua.execute(f"units['{ROGUE}'].yards = 90; fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 1787); step(0.1)")
        self.assertFalse(lua.eval(shown))
        lua.execute(f"units['{ROGUE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', false); step(1)")
        self.assertFalse(lua.eval(shown))
        self.assertEqual(lua.eval(f"__addon_ns.Track.byGUID['{ROGUE}'].stealth"), "STEALTH")  # his row says it
        # The same by an aura: an invisibility potion drunk in sight.
        seen(lua, MAGE)
        lua.execute(f"auraEvent('{MAGE}', {{ aura('{MAGE}', 3680) }}); step(0.2); units['{MAGE}'].visible = false;"
                    f" fireGUID('UNIT_VISIBILITY_CHANGED', '{MAGE}', false); step(1)")
        self.assertFalse(lua.eval(shown))
        self.assertFalse(lua.eval("said('sound:RaidWarning')"))

    def test_an_enemy_who_left_his_stealth_out_of_view_comes_back_with_no_card(self):
        """2026-12-06, the player (above). Coming into view, his old stealth was drawn
        before his auras were read: the card and its sound for a moment. Fails on 2a18017."""
        lua = self.lua
        lua.execute(f"sid = aura('{ROGUE}', 1787, 'Stealth'); auraEvent('{ROGUE}', {{ sid }}); units['{ROGUE}'].visible = false;"
                    f" fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', false); step(20); removeAura('{ROGUE}', sid); log = {{}}")
        lua.execute(f"units['{ROGUE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', true); step(1)")
        self.assertFalse(lua.eval("said('sound:RaidWarning')"))
        self.assertFalse(lua.eval("AutoPVP_StealthCard:IsShown()"))
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "100%")

    def test_one_hider_rings_once_a_minute_outside_arenas(self):
        """A hider at the edge of your sight comes and goes with each step: the card
        follows him, the sound comes once a minute (old AutoBG's rule). Fails on 2a18017."""
        lua = self.lua
        shown = "AutoPVP_StealthCard:IsShown()"
        lua.execute(f"aura('{ROGUE}', 1787, 'Stealth')")
        for wait in (5, 5, 5, 60):
            lua.execute(f"units['{ROGUE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', false); step({wait});"
                        f" units['{ROGUE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', true)")
            self.assertTrue(lua.eval(shown))
            self.assertEqual(lua.eval("count('sound:RaidWarning')"), 1 if wait == 5 else 2)

    def test_a_cast_only_stealth_ends_when_an_aura_goes_in_view(self):
        lua = self.lua
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 5215)")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "|cffd2c2ffPROWL|r")
        lua.execute(f"id = aura('{ROGUE}', 1, 'Thorns'); removeAura('{ROGUE}', id); auraEvent('{ROGUE}', nil, {{ id }})")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "100%")

    def test_a_hidden_enemy_shows_his_spells_icon_not_a_dimmed_row(self):
        """2026-11-23, the player: STEALTH rows were dimmed with no icon; the old
        addon showed the spell's icon. Fails on 01feb36."""
        lua = self.lua
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 5215)")
        self.assertEqual(lua.eval(f"{self.r}.stealthIcon.texture"), lua.eval("select(3, GetSpellInfo(5215))"))
        self.assertTrue(lua.eval(f"{self.r}.stealthIcon:IsShown()"))
        self.assertEqual(lua.eval(f"{self.r}:GetAlpha()"), 1)
        self.assertEqual(lua.eval(f"(select(4, {self.r}.name:GetPoint(1)))"), 25)  # after the icon, a 25-pixel row
        lua.execute(f"units['{ROGUE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', true)")
        self.assertFalse(lua.eval(f"{self.r}.stealthIcon:IsShown()"))
        self.assertEqual(lua.eval(f"(select(4, {self.r}.name:GetPoint(1)))"), 6)

    def test_the_yards_move_ten_times_a_second(self):
        """2026-11-23, the player: the yards felt clunky at twice a second."""
        lua = self.lua
        lua.execute(f"units['{ROGUE}'].yards = 40; step(0.1)")
        self.assertIn("40 yd", lua.eval(f"{self.r}.yards.text"))
        lua.execute(f"units['{ROGUE}'].yards = 37; step(0.1)")
        self.assertIn("37 yd", lua.eval(f"{self.r}.yards.text"))

    def test_an_invisibility_potion_ends_after_15_seconds(self):
        lua = self.lua
        lua.execute(f"auraEvent('{ROGUE}', {{ aura('{ROGUE}', 3680) }}); step(14.9)")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "|cff00ffffINVIS POT|r")
        lua.execute("step(0.2)")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "100%")

    def test_casts_start_stop_and_channel_and_one_with_no_stop_leaves_at_its_end(self):
        lua = self.lua
        cast = f"{self.r}.cast"
        lua.execute(f"units['{ROGUE}'].cast = {{ name = 'Frostbolt', icon = 'Interface@@Icons@@Spell_Frost_FrostBolt02', from = now, to = now + 2.5 }};"
                    f" fireGUID('UNIT_SPELLCAST_START', '{ROGUE}')")
        self.assertTrue(lua.eval(f"{cast}:IsShown()"))
        self.assertEqual(lua.eval(f"{cast}.text.text"), "Frostbolt")
        # 2026-11-23, the player: the spell's icon beside the cast bar, as the old addon had.
        self.assertEqual(lua.eval(f"{cast}.icon.texture"), "Interface@@Icons@@Spell_Frost_FrostBolt02")
        self.assertEqual(list(lua.eval(f"{cast}.barColor").values()), [1, 0.55, 0.1])
        lua.execute(f"fireGUID('UNIT_SPELLCAST_INTERRUPTED', '{ROGUE}')")
        self.assertFalse(lua.eval(f"{cast}:IsShown()"))
        lua.execute(f"units['{ROGUE}'].cast = {{ name = 'Drain', channel = true, from = now, to = now + 5, locked = true }}; fireGUID('UNIT_SPELLCAST_CHANNEL_START', '{ROGUE}')")
        self.assertEqual(list(lua.eval(f"{cast}.barColor").values()), [0.55, 0.55, 0.55])
        lua.execute("step(5.2)")
        self.assertFalse(lua.eval(f"{cast}:IsShown()"))

    def test_a_click_on_the_cast_bar_targets_the_caster(self):
        """2026-11-23, the player: a heal or an Opening seen on the cast bar should
        be one click from targeting him. Fails on faf52b9."""
        lua = self.lua
        lua.execute(f"units['{ROGUE}'].cast = {{ name = 'Opening', from = now, to = now + 5 }}; fireGUID('UNIT_SPELLCAST_START', '{ROGUE}')")
        lua.execute(f"{self.r}.castButton:Click('LeftButton')")
        self.assertTrue(lua.eval("said('^target:Thandril%-NZ$')"))
        lua.execute(f"{self.r}.castButton:Click('RightButton')")
        self.assertTrue(lua.eval("said('^focus:Thandril%-NZ$')"))

    def test_the_trinket_from_the_immune_aura_one_use_per_two_reports(self):
        lua = self.lua
        lua.execute(f"log = {{}}; auraEvent('{ROGUE}', {{ aura('{ROGUE}', 52317) }}); fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 52317)")
        self.assertEqual(lua.eval(f"{self.r}.trinket.cd.cdDuration"), 180)
        self.assertEqual(lua.eval("count('SetCooldown')"), 1)
        lua.execute(f"fireGUID('UNIT_HEALTH', '{ROGUE}')")
        self.assertEqual(lua.eval("count('SetCooldown')"), 1)

    def test_cooldown_numbers_fit_inside_their_icons(self):
        """2026-11-23, the player's screenshot: "2:54" and "1:02:43" ran into each
        other (the cooldown's own font is size 16 on a 20-pixel icon). "3m" above a
        minute, seconds below, in a font sized to the icon. Fails on ea596d7."""
        lua = self.lua
        cd = f"{self.r}.trinket.cd"
        self.assertEqual(lua.eval(f"{cd}.countdownFormatter:FormatNumber(174)"), "3m")
        self.assertEqual(lua.eval(f"{cd}.countdownFormatter:FormatNumber(61)"), "2m")
        self.assertEqual(lua.eval(f"{cd}.countdownFormatter:FormatNumber(45)"), "45")
        self.assertEqual(lua.eval(f"{cd}.countdownText.fontSize"), 13)  # a 25-pixel row
        self.assertEqual(lua.eval(f"{self.r}.racial.cd.countdownText.fontSize"), 13)

    def test_yards_go_grey_when_a_wall_is_between(self):
        """2026-11-23: line of sight on the yards (UnitXP "inSight"), as the Nampower
        Spy colours its distances. Fails on 368a882."""
        lua = self.lua
        lua.execute(f"units['{ROGUE}'].yards = 24; step(0.5)")
        self.assertEqual(lua.eval(f"{self.r}.yards.text"), "|cffffffff24 yd|r")
        # Two sizes above the row's text, bold (2026-11-27).
        self.assertEqual(lua.eval(f"{self.r}.yards.fontSize"), 22)
        self.assertEqual(lua.eval(f"{self.r}.yards.fontFlags"), "THICKOUTLINE")
        lua.execute(f"units['{ROGUE}'].blocked = true; step(0.5)")
        self.assertEqual(lua.eval(f"{self.r}.yards.text"), "|cff80808024 yd|r")
        lua.execute(f"units['{ROGUE}'].blocked = nil; step(0.5)")
        self.assertEqual(lua.eval(f"{self.r}.yards.text"), "|cffffffff24 yd|r")

    def test_a_feigning_hunter_is_not_dead(self):
        """2026-11-23: UnitIsFeignDeath (ClassicAPI), as the Nampower Spy tells Feign
        Death from death. Fails on 368a882."""
        lua = self.lua
        lua.execute(f"units['{ROGUE}'].dead = true; units['{ROGUE}'].feign = true; fireGUID('UNIT_HEALTH', '{ROGUE}')")
        self.assertEqual(lua.eval(f"{self.r}.status.text"), "|cffffd100FEIGN|r")
        self.assertEqual(lua.eval("AutoPVP_Enemies.title.text"), "Enemies 2/2")
        lua.execute(f"units['{ROGUE}'].feign = nil; fireGUID('UNIT_HEALTH', '{ROGUE}')")
        self.assertEqual(lua.eval(f"clock({self.r}.status)"), "DEAD")

    def test_the_racial_from_the_race_and_its_use(self):
        lua = self.lua
        self.assertTrue(lua.eval(f"{self.r}.racial:IsShown()"))
        self.assertEqual(lua.eval(f"{self.r}.racial.tex.texture"), "Icon20580")
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 20580)")
        self.assertEqual(lua.eval(f"{self.r}.racial.cd.cdDuration"), 60)

    def test_the_yards_follow_the_distance_look_and_each_size_can_hide_them(self):
        """2026-11-23, players asked for the distance on the enemy frames."""
        lua = self.lua
        lua.execute(f"units['{ROGUE}'].yards = 24.4; step(0.5)")
        self.assertIn("24 yd", lua.eval(f"{self.r}.yards.text"))
        lua.execute(f"units['{ROGUE}'].yards = 71; step(0.5)")
        self.assertIn("71 yd", lua.eval(f"{self.r}.yards.text"))
        lua.execute(f"units['{ROGUE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', false)")
        self.assertEqual(lua.eval(f"{self.r}.yards.text"), "")
        lua.execute(f"units['{ROGUE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', true);"
                    " settingsWindow.tick('AutoPVP_wsg_parts', 'Distance', false); step(0.5)")
        self.assertEqual(lua.eval(f"{self.r}.yards.text"), "")
        self.assertTrue(lua.eval("AutoPVPDB.places.ab.yards"))

    def test_a_racial_switched_off_is_not_shown(self):
        lua = self.lua
        lua.execute("settingsWindow.tick('AutoPVP_wsg_racials', 'Shadowmeld', false)")
        self.assertFalse(lua.eval(f"{self.r}.racial:IsShown()"))
        self.assertTrue(lua.eval("row(1).racial:IsShown()"))  # Ashka, a Human: Perception
        lua.execute("settingsWindow.defaults()")
        self.assertTrue(lua.eval(f"{self.r}.racial:IsShown()"))

    def test_a_racial_switched_off_and_used_is_not_swept(self):
        """2026-11-27, Warsong Gulch: a Troll's Berserking switched off broke the row (/err, 9x)."""
        lua = self.lua
        lua.execute("settingsWindow.tick('AutoPVP_wsg_racials', 'Shadowmeld', false)")
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 20580)")
        self.assertFalse(lua.eval(f"{self.r}.racial:IsShown()"))
        self.assertIsNone(lua.eval(f"{self.r}.racial.cd.cdDuration"))
        lua.execute("settingsWindow.defaults()")
        self.assertEqual(lua.eval(f"{self.r}.racial.cd.cdDuration"), 60)

    def test_raid_icons_borders_and_the_range_stripe(self):
        lua = self.lua
        lua.execute(f"units['{ROGUE}'].mark = 8; fire('RAID_TARGET_UPDATE')")
        self.assertEqual(lua.eval(f"{self.r}.mark.markIndex"), 8)
        lua.execute(f"setTarget('{ROGUE}')")
        self.assertEqual(lua.eval(f"{self.r}.edge.texture"), 1)
        self.assertTrue(lua.eval(f"{self.r}.edge:IsShown()"))
        lua.execute(f"units['{ROGUE}'].yards = 60; step(0.5)")
        self.assertTrue(lua.eval(f"{self.r}.stripe:IsShown()"))
        self.assertIn("1 in range", lua.eval("AutoPVP_Enemies.title.text"))
        lua.execute(f"units['{ROGUE}'].yards = 90; step(0.5)")
        self.assertFalse(lua.eval(f"{self.r}.stripe:IsShown()"))

    def test_clicks_bind_the_guid_and_a_name_only_row_selects_by_name(self):
        lua = self.lua
        self.assertEqual(lua.eval(f"{self.r}:GetAttribute('unit')"), ROGUE)
        self.assertEqual(lua.eval(f"{self.r}:GetAttribute('type2')"), "focus")
        self.assertIsNone(lua.eval("row(1):GetAttribute('unit')"))
        lua.execute(f"enemy('{MAGE}', {{ name = 'Ashka', class = 'MAGE' }}); row(1):Click('LeftButton')")
        self.assertTrue(lua.eval("said('^target:Ashka$')"))

    def test_the_title_drags_only_out_of_combat(self):
        lua = self.lua
        lua.execute("inCombat = true; run(AutoPVP_Enemies, 'OnDragStart')")
        self.assertFalse(lua.eval("AutoPVP_Enemies.moving"))
        lua.execute("inCombat = false; run(AutoPVP_Enemies, 'OnDragStart')")
        self.assertTrue(lua.eval("AutoPVP_Enemies.moving"))


class Carriers(unittest.TestCase):
    def test_pickups_set_the_cards_and_drops_clear_them(self):
        lua = load()
        match(lua)
        seen(lua, ROGUE)
        lua.execute("line('The Horde flag was picked up by Thandril-NZ!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE')")
        self.assertTrue(lua.eval("AutoPVP_AllianceCarrier:IsShown()"))
        self.assertIn("Thandril", lua.eval("AutoPVP_AllianceCarrier.name.text"))
        self.assertEqual(lua.eval("AutoPVP_AllianceCarrier:GetAttribute('unit')"), ROGUE)
        # The stacks come with his auras, the health with UNIT_HEALTH (the review, 2026-11-26).
        lua.execute(f"units['{ROGUE}'].hp = 30; local id = aura('{ROGUE}', 1, 'Focused Assault', 'HARMFUL'); units['{ROGUE}'].auras[1].applications = 3;"
                    f" auraEvent('{ROGUE}', {{ id }}); fireGUID('UNIT_HEALTH', '{ROGUE}')")
        self.assertAlmostEqual(lua.eval("AutoPVP_AllianceCarrier.health.value"), 0.3)
        self.assertEqual(lua.eval("AutoPVP_AllianceCarrier.stacks.text"), "3x")
        self.assertEqual(lua.eval("AutoPVP_AllianceCarrier.pct.text"), "30%")
        lua.execute("SlashCmdList.AUTOPVP('efc')")
        self.assertTrue(lua.eval("said('^target:Thandril%-NZ$')"))
        lua.execute("line('The Horde flag was dropped by Thandril-NZ!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE')")
        self.assertFalse(lua.eval("AutoPVP_AllianceCarrier:IsShown()"))

    def test_the_card_is_see_through_in_the_sides_colour_with_a_big_flag(self):
        """2026-11-27, the player: the rounded class-colour card "looks like crap" and
        two shamans made both cards blue; the old black see-through card, a big flag."""
        lua = load()
        match(lua)
        seen(lua, ROGUE)
        c = "AutoPVP_AllianceCarrier"
        lua.execute("line('The Horde flag was picked up by Thandril-NZ!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE')")
        self.assertEqual(lua.eval(f"{c}.health.barColor[3]"), 1)  # the Alliance's blue, not a rogue's yellow
        self.assertEqual(lua.eval(f"{c}.health.barColor[4]"), 0.5)
        self.assertEqual(lua.eval(f"{c}.flag.texture"), "Interface\\WorldStateFrame\\HordeFlag")
        self.assertEqual(lua.eval(f"{c}.flag:GetHeight()"), 26)
        self.assertIsNone(lua.eval(f"{c}.name.color"))  # white

    def test_the_yards_are_white_to_150_then_orange_big_and_bold(self):
        """2026-11-27, the player: the yards "more visible", white until 150 yards."""
        lua = load()
        match(lua)
        seen(lua, ROGUE)
        y = "AutoPVP_AllianceCarrier.yards"
        lua.execute(f"units['{ROGUE}'].yards = 150; line('The Horde flag was picked up by Thandril-NZ!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE'); step(0.2)")
        self.assertEqual(lua.eval(f"{y}.text"), "|cffffffff150 yd|r")
        self.assertEqual(lua.eval(f"{y}.fontFlags"), "THICKOUTLINE")
        lua.execute(f"units['{ROGUE}'].yards = 151; step(0.2)")
        self.assertEqual(lua.eval(f"{y}.text"), "|cffff7733151 yd|r")

    def test_the_flags_placed_at_their_bases_clear_both(self):
        lua = load()
        match(lua)
        lua.execute("line('The Alliance flag was picked up by Grom!'); line('The Horde flag was picked up by Ashka!')")
        self.assertTrue(lua.eval("AutoPVP_HordeCarrier:IsShown() and AutoPVP_AllianceCarrier:IsShown()"))
        lua.execute("line('The flags are now placed at their bases.')")
        self.assertFalse(lua.eval("AutoPVP_HordeCarrier:IsShown() or AutoPVP_AllianceCarrier:IsShown()"))

    def test_joined_after_the_pickups_the_flags_they_wear_name_both(self):
        """2026-11-23, the player: joining with both flags out, the cards never
        showed, though the enemy carrier could be targeted. Fails on 59c79f4,
        which knew carriers only from the pickup lines."""
        lua = load()
        lua.execute("unit('0x0000000000000051', { name = 'Grom', player = true, inGroup = true, class = 'WARRIOR' });"
                    " tokens.raid2 = '0x0000000000000051'; aura('0x0000000000000051', 23335, 'Silverwing Flag')")
        match(lua)
        self.assertTrue(lua.eval("AutoPVP_HordeCarrier:IsShown()"))
        self.assertIn("Grom", lua.eval("AutoPVP_HordeCarrier.name.text"))
        self.assertFalse(lua.eval("AutoPVP_AllianceCarrier:IsShown()"))
        lua.execute(f"enemy('{ROGUE}', {{ name = 'Thandril-NZ', class = 'ROGUE' }}); flagID = aura('{ROGUE}', 23333, 'Warsong Flag');"
                    f" setTarget('{ROGUE}')")
        self.assertTrue(lua.eval("AutoPVP_AllianceCarrier:IsShown()"))
        self.assertEqual(lua.eval("AutoPVP_AllianceCarrier:GetAttribute('unit')"), ROGUE)
        lua.execute(f"removeAura('{ROGUE}', flagID); auraEvent('{ROGUE}', nil, {{ flagID }})")
        self.assertFalse(lua.eval("AutoPVP_AllianceCarrier:IsShown()"))
        self.assertTrue(lua.eval("AutoPVP_HordeCarrier:IsShown()"))

    def test_a_card_with_no_guid_yet_selects_by_name_with_either_button(self):
        """2026-11-23, seen in play (Enemies.lua:58): a unit button's click with no
        verb reaches its handler with no arguments; it read self and button."""
        lua = load()
        match(lua)
        lua.execute("line('The Horde flag was picked up by Ashka!')")
        self.assertIsNone(lua.eval("AutoPVP_AllianceCarrier:GetAttribute('unit')"))
        lua.execute(f"enemy('{MAGE}', {{ name = 'Ashka', class = 'MAGE' }}); AutoPVP_AllianceCarrier:Click('RightButton')")
        self.assertTrue(lua.eval("said('^focus:Ashka$')"))

    def test_an_enemy_carrier_out_of_view_has_the_maps_yards_once_play_proves_them(self):
        """The server sends both carriers' places for the map. Whether the client names
        each flag by its carrier's side, and the yards come out right, play proves first
        (the player, 2026-11-30: "I dont want ANY guessing to happen"): while he is in
        view, his own yards check the map's, one look each 2 s."""
        lua = load()
        match(lua)
        seen(lua, ROGUE, ", yards = 50")
        y = "AutoPVP_AllianceCarrier.yards.text"
        # You in the middle of a map 1000 by 2000 yards; his flag 30 east, 40 north: 50 yards.
        lua.execute("mapPos = { 0.5, 0.5 }; flags = { { 0.4, 0.9, 'AllianceFlag' }, { 0.53, 0.48, 'HordeFlag' } }")
        lua.execute("line('The Horde flag was picked up by Thandril-NZ!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE'); step(0.2)")
        self.assertEqual(lua.eval(y), "|cffffffff50 yd|r")
        out = f"units['{ROGUE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', false); step(0.2)"
        back = f"units['{ROGUE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', true); step(0.2)"
        lua.execute(out)
        self.assertEqual(lua.eval(y), "")  # one look agrees: not proven yet
        lua.execute(back + "; step(8.5)")
        self.assertEqual(lua.eval("AutoPVPDB.carrierMap[1]"), 5)
        lua.execute(out)
        self.assertEqual(lua.eval(y), "|cff80808050 yd|r")  # grey: out of view
        lua.execute("flags[2] = { 0.5, 0.45, 'HordeFlag' }; step(0.2)")
        self.assertEqual(lua.eval(y), "|cff808080100 yd|r")
        lua.execute("flags = {}; step(0.2)")
        self.assertEqual(lua.eval(y), "")  # the map has his flag no more
        again = load("AutoPVPDB = { carrierMap = { 5, 0 } }")
        self.assertEqual(again.eval("AutoPVPDB.carrierMap[1]"), 5)  # kept across logins

    def test_a_map_that_disagrees_shows_no_yards(self):
        """A flag the client names otherwise (by his faction on a cross-faction team)
        puts the map's place 50 yards or more from his own: it counts against."""
        lua = load("AutoPVPDB = { carrierMap = { 5, 0 } }")
        match(lua)
        seen(lua, ROGUE, ", yards = 50")
        lua.execute("mapPos = { 0.5, 0.5 }; flags = { { 0.5, 0.4, 'HordeFlag' } }")  # 200 yards
        lua.execute("line('The Horde flag was picked up by Thandril-NZ!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE'); step(0.2)")
        self.assertEqual(lua.eval("AutoPVPDB.carrierMap[2]"), 1)
        lua.execute(f"units['{ROGUE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', false); step(0.2)")
        self.assertEqual(lua.eval("AutoPVP_AllianceCarrier.yards.text"), "")

    def test_keys_target_either_carrier(self):
        lua = load()
        lua.execute("unit('0x0000000000000051', { name = 'Grom', player = true, inGroup = true, class = 'WARRIOR' })")
        match(lua)
        seen(lua, ROGUE)
        lua.execute("log = {}; AutoPVP.Carrier(); AutoPVP.Carrier(true)")
        self.assertTrue(lua.eval("heard('No enemy flag carrier is known') ~= nil"))
        self.assertTrue(lua.eval("heard('No flag carrier of ours is known') ~= nil"))
        lua.execute("line('The Horde flag was picked up by Thandril-NZ!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE');"
                    " line('The Alliance flag was picked up by Grom!', 'CHAT_MSG_BG_SYSTEM_HORDE')")
        lua.execute("log = {}; AutoPVP.Carrier()")
        self.assertTrue(lua.eval("said('^target:Thandril%-NZ$')"))
        lua.execute("log = {}; SlashCmdList.AUTOPVP('fc')")
        self.assertTrue(lua.eval("said('^target:Grom$')"))
        self.assertEqual(lua.eval("BINDING_NAME_AUTOPVP_EFC"), "Target the enemy flag carrier")

    def test_a_teammate_carrying_out_of_view_shows_his_last_sent_yards_never_0(self):
        """ClassicAPI 1.24.1 (### UnitDistanceSquared(unit)): a group member out of
        view is measured at the last place the server sent, and gives (0, true)
        while that is not known. Unknown is no yards, not "0 yd"; known, grey, and
        it follows him. Fails on 346ebd3 ("0 yd", then the yards stood still)."""
        lua = load()
        lua.execute("unit('0x0000000000000051', { name = 'Grom', player = true, inGroup = true, visible = false });"
                    " tokens.raid2 = '0x0000000000000051'; aura('0x0000000000000051', 23335, 'Silverwing Flag')")
        match(lua)
        y = "AutoPVP_HordeCarrier.yards"
        lua.execute("step(0.2)")
        self.assertTrue(lua.eval("AutoPVP_HordeCarrier:IsShown()"))
        self.assertEqual(lua.eval(f"{y}.text"), "")
        lua.execute("units['0x0000000000000051'].far = 180; step(0.2)")
        self.assertEqual(lua.eval(f"{y}.text"), "|cff808080180 yd|r")
        lua.execute("units['0x0000000000000051'].far = 150; step(0.2)")
        self.assertEqual(lua.eval(f"{y}.text"), "|cff808080150 yd|r")
        lua.execute("units['0x0000000000000051'].visible = true; units['0x0000000000000051'].yards = 40;"
                    " fireGUID('UNIT_VISIBILITY_CHANGED', '0x0000000000000051', true); step(0.2)")
        self.assertEqual(lua.eval(f"{y}.text"), "|cffffffff40 yd|r")

    def test_the_look_asks_nothing_of_the_view(self):
        """UNIT_VISIBILITY_CHANGED tells each card and row when he comes into view or
        leaves it (### UNIT_VISIBILITY_CHANGED event); the ten-a-second look read
        UnitIsVisible for each carrier besides. Fails on 8cd1d52."""
        lua = load()
        lua.execute("unit('0x0000000000000051', { name = 'Grom', player = true, inGroup = true, visible = false, far = 120 });"
                    " tokens.raid2 = '0x0000000000000051'; aura('0x0000000000000051', 23335, 'Silverwing Flag')")
        match(lua)
        seen(lua, ROGUE, ", yards = 30")
        lua.execute("line('The Horde flag was picked up by Thandril-NZ!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE'); step(0.1)")
        lua.execute("asked = 0; local is = UnitIsVisible; UnitIsVisible = function(u) asked = asked + 1; return is(u) end; step(1)")
        self.assertEqual(lua.eval("asked"), 0)
        self.assertEqual(lua.eval("AutoPVP_HordeCarrier.yards.text"), "|cff808080120 yd|r")
        self.assertIn("30 yd", lua.eval("AutoPVP_AllianceCarrier.yards.text"))
        lua.execute(f"units['{ROGUE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', false); step(0.2)")
        self.assertEqual(lua.eval("AutoPVP_AllianceCarrier.yards.text"), "")
        lua.execute(f"units['{ROGUE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', true); step(0.2)")
        self.assertIn("30 yd", lua.eval("AutoPVP_AllianceCarrier.yards.text"))

    def test_a_flag_picked_up_in_sight_of_the_group(self):
        lua = load()
        lua.execute("unit('0x0000000000000051', { name = 'Grom', player = true, inGroup = true }); tokens.raid2 = '0x0000000000000051'")
        match(lua)
        lua.execute("id = aura('0x0000000000000051', 23335, 'Silverwing Flag'); fire('UNIT_AURA_DELTA', 'raid2', { addedAuraInstanceIDs = { id } })")
        self.assertTrue(lua.eval("AutoPVP_HordeCarrier:IsShown()"))
        lua.execute("enter('Arathi Basin'); fire('UNIT_AURA_DELTA', 'raid2', { addedAuraInstanceIDs = { id } })")
        self.assertFalse(lua.eval("AutoPVP_HordeCarrier:IsShown()"))


class Scoreboard(unittest.TestCase):
    def test_names_in_class_colour_realm_left_off(self):
        lua = load()
        match(lua)
        lua.execute("WorldStateScoreFrame_Update()")
        self.assertIn("Thandril|r", lua.eval("WorldStateScoreButton1NameButtonName.text"))
        self.assertTrue(lua.eval("string.find(WorldStateScoreButton1NameButtonName.text, '^|cff') ~= nil"))
        self.assertNotIn("-NZ", lua.eval("WorldStateScoreButton1NameButtonName.text"))

    def test_each_update_colours_the_names_the_stock_code_wrote_again(self):
        """2026-11-23, fails on the first build: the stock update writes every name
        each time (WorldStateFrame.lua:493), and a name written once was skipped, so
        from the second update on the names were plain, with their realms."""
        stock = ("function WorldStateScoreFrame_Update() for i = 1, 3 do local s = scores[i];"
                 " if s then _G['WorldStateScoreButton' .. i .. 'NameButtonName']:SetText(s[1]) end end end")
        lua = load(setup=stock)
        match(lua)
        lua.execute("WorldStateScoreFrame_Update(); WorldStateScoreFrame_Update()")
        self.assertTrue(lua.eval("string.find(WorldStateScoreButton1NameButtonName.text, '^|cff.*Thandril|r$') ~= nil"))


class Preview(unittest.TestCase):
    OF = {"wsg": ("AutoPVP_Enemies AutoPVP_Flags AutoPVP_HordeCarrier AutoPVP_AllianceCarrier AutoPVP_Queue AutoPVP_StealthCard", 10),
          "ab": ("AutoPVP_Enemies AutoPVP_Bases AutoPVP_Estimate AutoPVP_FlagCard AutoPVP_Queue AutoPVP_StealthCard", 15),
          "av": ("AutoPVP_Enemies AutoPVP_Alterac AutoPVP_Start AutoPVP_Wave AutoPVP_Queue AutoPVP_StealthCard", 40),
          "arena": ("AutoPVP_Enemies AutoPVP_Queue AutoPVP_StealthCard", 3),
          "world": ("AutoPVP_Spy AutoPVP_Queue AutoPVP_StealthCard", None)}
    ALL = sorted({f for frames, _ in OF.values() for f in frames.split()})

    def shown(self, lua):
        return [f for f in self.ALL if lua.eval(f"{f}:IsShown()")]

    def test_each_place_shows_its_own_frames_from_anywhere_and_ends_with_the_window(self):
        """2026-12-04: each place has its own positions, so its frames are placed
        from anywhere, and only its own are shown."""
        lua = load()
        for place, (frames, rows) in self.OF.items():
            extra = {"AutoPVP_Start", "AutoPVP_Wave"} if place in ("wsg", "ab", "av") else set()
            lua.execute(f"__addon_ns.Preview('{place}')")
            self.assertEqual(self.shown(lua), sorted(set(frames.split()) | extra), place)
            if rows:
                self.assertEqual(lua.eval("(function() local n = 0 for _, r in ipairs(AutoPVP_Enemies.rows) do"
                                          " if r:IsShown() then n = n + 1 end end return n end)()"), rows, place)
        lua.execute("SettingsPanel:Show(); SettingsPanel:Hide()")
        self.assertEqual(self.shown(lua), [])

    def test_the_real_enemies_are_untouched_by_a_preview(self):
        lua = load()
        match(lua)
        lua.execute("__addon_ns.Preview('av'); step(1)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 2)
        lua.execute("__addon_ns.Preview(nil)")
        self.assertEqual(names(lua), "Ashka|Thandril")

    def test_the_cards_stand_over_the_window_until_the_preview_ends(self):
        """2026-11-28, the player: the cards did not appear. The stealth and flag
        cards went after 4.5 s, and every frame was under the Settings window
        (HIGH, toplevel), the carrier cards on MEDIUM."""
        lua = load(setup="Widget.SetFrameStrata = function(self, s) self.strata = s end")
        for place, cards in (("ab", "AutoPVP_StealthCard AutoPVP_FlagCard"), ("wsg", "AutoPVP_HordeCarrier AutoPVP_AllianceCarrier")):
            lua.execute(f"__addon_ns.Preview('{place}'); step(10)")
            for name in cards.split():
                self.assertTrue(lua.eval(f"{name}:IsShown()"), name)
                self.assertEqual(lua.eval(f"{name}.strata"), "DIALOG", name)
        lua.execute("SettingsPanel:Show(); SettingsPanel:Hide()")
        self.assertEqual(lua.eval("AutoPVP_StealthCard.strata"), "HIGH")
        self.assertEqual(lua.eval("AutoPVP_HordeCarrier.strata"), "MEDIUM")


class Healers(unittest.TestCase):
    def test_one_seen_healing_two_of_his_team_with_mana_is_marked(self):
        """BattleGroundEnemies shows each enemy's role; here the role comes from what
        he does: two heals on players of his team with a spell that costs mana."""
        lua = load()
        lua.execute("spells[2061] = { mana = 100 }; spells[746] = {}; spells[755] = { power = -2, mana = 50 }")
        match(lua)
        seen(lua, ROGUE)
        seen(lua, MAGE)
        heal = "fire('SPELL_HEAL_BY_OTHER', '{t}', '{c}', {s}, 500, 0, 0); step()"
        lua.execute(heal.format(t=ROGUE, c=MAGE, s=2061))
        self.assertEqual(lua.eval("row(1).name.text"), "Ashka")  # once is no healer yet
        for spell, target in ((2061, MAGE), (746, ROGUE), (755, ROGUE), (2061, "0x0000000000000BAD")):
            lua.execute(heal.format(t=target, c=MAGE, s=spell))  # himself, a bandage, Health Funnel, no player
        self.assertEqual(lua.eval("row(1).name.text"), "Ashka")
        lua.execute(heal.format(t=ROGUE, c=MAGE, s=2061))
        self.assertEqual(lua.eval("row(1).name.text"), "|cff59ff72+|rAshka")
        lua.execute("AutoPVPDB.places.wsg.healers = false; __addon_ns.Apply(); step()")
        self.assertEqual(lua.eval("row(1).name.text"), "Ashka")

    def test_with_the_mark_off_heals_mark_nobody(self):
        lua = load("AutoPVPDB = { places = { wsg = { healers = false } } }")
        match(lua)
        lua.execute("spells[2061] = { mana = 100 }")
        seen(lua, ROGUE)
        seen(lua, MAGE)
        for _ in range(2):
            lua.execute(f"fire('SPELL_HEAL_BY_OTHER', '{ROGUE}', '{MAGE}', 2061, 500, 0, 0); step()")
        self.assertEqual(lua.eval("row(1).name.text"), "Ashka")

    def test_the_preview_shows_a_healer(self):
        lua = load()
        lua.execute("__addon_ns.Preview('wsg'); step()")
        self.assertIn("|cff59ff72+|rMorwenna", names(lua))


class FrameOff(unittest.TestCase):
    def test_with_its_switch_off_the_frame_draws_no_row_and_measures_nobody(self):
        """/lag, 2026-12-06: with Alterac Valley's enemy frame switched off, its rows
        were drawn anyway (8 to 12 ms a redraw) and their yards measured ten times a
        second. Turned on, the frame draws the team and measures again."""
        lua = load("AutoPVPDB = { places = { wsg = { show = false } } }")
        lua.execute("looks = 0; local d = UnitDistanceSquared;"
                    " UnitDistanceSquared = function(u) looks = looks + 1; return d(u) end")
        match(lua)
        seen(lua, ROGUE, ", yards = 20")
        lua.execute("step(1)")
        self.assertEqual(lua.eval("#AutoPVP_Enemies.rows"), 0)
        self.assertFalse(lua.eval("AutoPVP_Enemies:IsShown()"))
        self.assertEqual(lua.eval("looks"), 0)
        lua.execute("settingsWindow.use('AutoPVP_wsg_show', true); step(0.2)")
        self.assertEqual(names(lua), "Ashka|Thandril")
        self.assertGreater(lua.eval("looks"), 0)
        self.assertIn("20 yd", lua.eval("row(2).yards.text"))
        lua.execute("settingsWindow.use('AutoPVP_wsg_show', false); step(0.2); looks = 0; step(1)")
        self.assertEqual(lua.eval("looks"), 0)
        self.assertFalse(lua.eval("AutoPVP_Enemies:IsShown()"))
        self.assertIsNone(lua.eval("row(2).entry"))

    def test_the_stealth_card_measures_its_hider_with_the_frame_off(self):
        """The card follows his yards by itself, so it needs no enemy frame."""
        lua = load("AutoPVPDB = { places = { wsg = { show = false } } }")
        match(lua)
        seen(lua, ROGUE, ", yards = 30")
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 1787); step(0.6)")
        self.assertIn("is stealthed 30 yd away", lua.eval("AutoPVP_StealthCard.line.text"))
        lua.execute(f"units['{ROGUE}'].yards = 12; step(0.2)")
        self.assertIn("is stealthed 12 yd away", lua.eval("AutoPVP_StealthCard.line.text"))
        lua.execute(f"units['{ROGUE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{ROGUE}', false); step();"
                    " looks = 0; local d = UnitDistanceSquared;"
                    " UnitDistanceSquared = function(u) looks = looks + 1; return d(u) end; step(1)")
        self.assertFalse(lua.eval("AutoPVP_StealthCard:IsShown()"))
        self.assertEqual(lua.eval("looks"), 0)  # no look left running


if __name__ == "__main__":
    unittest.main()
