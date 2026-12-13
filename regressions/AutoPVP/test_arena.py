"""Arenas, from AutoArena's suite: finding the other team before the gates,
the rows, the stealth tracker, pets and totems, and what runs at rest. Claude plays
for the Horde; his team is of two (`partySize = 1`) unless a test says otherwise."""
import unittest
from pvp_env import load

FOE = "0x0000000000000B01"
TWO = "0x0000000000000B02"
MATE = "0x0000000000000050"
SAVED = "AutoPVPDB = { callouts = true }"


def arena(saved=SAVED, size=1):
    lua = load(saved, setup=f"partySize = {size}")
    lua.execute("unit('%s', { name = 'Mate', player = true, inGroup = true }); enter('Blood Ring', true)" % MATE)
    return lua


def hold(lua):
    """A target of yours holds the sweep still."""
    lua.execute(f"setTarget('{MATE}')")


class Finding(unittest.TestCase):
    def setUp(self):
        self.lua = arena()

    def test_the_frame_holds_a_slot_for_every_enemy_found_or_not_and_no_row_moves(self):
        lua = self.lua
        self.assertTrue(lua.eval("AutoPVP_Enemies:IsShown()"))
        self.assertEqual(lua.eval("row(1).name.text"), "|cff8c8c8c?|r")
        self.assertEqual(lua.eval("AutoPVP_Enemies.title.text"), "Enemies 2/2")
        lua.execute("enemy('0x0000000000000B01', { name = 'Zed', class = 'WARRIOR' }); plate('0x0000000000000B01')")
        lua.execute("enemy('0x0000000000000B02', { name = 'Abe', class = 'MAGE' }); plate('0x0000000000000B02')")
        # In the order found, not by class: a row never moves under a click.
        self.assertEqual(lua.eval("row(1).name.text"), "Zed")
        self.assertEqual(lua.eval("row(2).name.text"), "Abe")
        lua.execute("units['0x0000000000000B02'].dead = true; fireGUID('UNIT_HEALTH', '0x0000000000000B02')")
        self.assertEqual(lua.eval("AutoPVP_Enemies.title.text"), "Enemies 1/2")
        self.assertEqual(lua.eval("row(2).status.text"), "DEAD")

    def test_a_slot_is_blank_again_in_a_new_match_and_a_bigger_team_adds_slots(self):
        lua = self.lua
        lua.execute(f"enemy('{FOE}', {{ name = 'Zed', class = 'ROGUE', race = 'NightElf' }}); plate('{FOE}');"
                    f" fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', 'c', 52317)")
        self.assertTrue(lua.eval("row(1).trinket:IsShown()"))
        lua.execute(f"units['{FOE}'].visible = false; enter('Blood Ring', true)")
        self.assertEqual(lua.eval("row(1).name.text"), "|cff8c8c8c?|r")  # no guess of who it may be
        for part in ("trinket", "racial", "power"):
            self.assertFalse(lua.eval(f"row(1).{part}:IsShown()"))
        self.assertIsNone(lua.eval("row(1).trinketAt"))
        lua.execute("partySize = 4; enter('Blood Ring', true)")
        self.assertEqual(lua.eval("AutoPVP_Enemies.title.text"), "Enemies 5/5")
        self.assertEqual(lua.eval("AutoPVP_Enemies:GetHeight()"), 18 + 5 * (32 + 9))

    def test_the_roster_from_sightings_power_drinking_and_no_callouts(self):
        lua = self.lua
        lua.execute(f"enemy('{FOE}', {{ name = 'Foe', class = 'MAGE', power = 40 }}); plate('{FOE}')")
        lua.execute(f"units['{FOE}'].power = 70; fireGUID('UNIT_POWER_UPDATE', '{FOE}')")
        self.assertAlmostEqual(lua.eval("row(1).power.value"), 0.7)
        lua.execute(f"auraEvent('{FOE}', {{ aura('{FOE}', 1137, 'Drink') }}); auraEvent('{FOE}', {{ aura('{FOE}', 1137, 'Drink') }})")
        self.assertEqual(lua.eval("count('error:Foe is drinking')"), 1)
        # Callouts were retired (the player, 2026-12-02): nothing goes to chat, and
        # a character's old switch is cleared at load.
        lua.execute(f"units['{FOE}'].hp = 20; fireGUID('UNIT_HEALTH', '{FOE}');"
                    f" units['{FOE}'].dead = true; fireGUID('UNIT_HEALTH', '{FOE}')")
        self.assertFalse(lua.eval("said('say:')"))
        self.assertIsNone(lua.eval("AutoPVPDB.callouts"))

    def test_a_hostile_player_or_a_teammate_is_never_mixed_up(self):
        lua = self.lua
        hold(lua)
        lua.execute(f"enemy('{FOE}', {{ name = 'Foe', class = 'MAGE' }}); units['{FOE}'].enemy = false; plate('{FOE}')")
        # Not hostile yet behind the gates: still the other team. Your own team never is.
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)
        lua.execute(f"plate('{MATE}'); fire('SPELL_GO_OTHER', 0, 133, '{MATE}', me.guid)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)

    def test_the_arena_scoreboard_names_the_other_team_before_the_gates_open(self):
        lua = self.lua
        self.assertTrue(lua.eval("said('RequestScores')"))
        self.assertTrue(lua.eval("said('ScoreFaction:nil')"))  # every faction's rows
        hold(lua)
        lua.execute("scores = { { 'Claude', 0, 'Orc', 'Rogue' }, { 'Mate', 0, 'Orc', 'Priest' },"
                    " { 'Hunt', 1, 'Human', 'Hunter' }, { 'Frost', 1, 'Gnome', 'Mage' } };"
                    " fire('UPDATE_BATTLEFIELD_SCORE'); step()")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 2)
        self.assertEqual(lua.eval("row(1).name.text"), "Hunt")
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].class"), "HUNTER")
        self.assertTrue(lua.eval("row(1).racial:IsShown()"))
        # No GUID yet: it asks no more, and finds him by name when he is in view.
        lua.execute("log = {}; step(10)")
        self.assertFalse(lua.eval("said('ArenaScore')"))
        lua.execute("enemy('0x0000000000000B01', { name = 'Hunt', class = 'HUNTER', race = 'Human' });"
                    " units['0x0000000000000B01'].enemy = false; step(1)")
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].guid"), "0x0000000000000B01")
        self.assertEqual(lua.eval("row(1).entry.guid"), "0x0000000000000B01")

    def test_a_name_with_and_without_its_realm_is_one_enemy(self):
        lua = self.lua
        lua.execute("scores = { { 'Foe-NZ', 1, 'Human', 'Mage' } }; fire('UPDATE_BATTLEFIELD_SCORE'); step();"
                    f" enemy('{FOE}', {{ name = 'Foe', class = 'MAGE' }}); plate('{FOE}')")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].guid"), FOE)

    def test_the_servers_team_list_names_the_other_team_never_yours(self):
        lua = self.lua
        lua.execute("step(1)")
        self.assertTrue(lua.eval("said('ArenaScore')"))
        lua.execute("fire('CHAT_MSG_ADDON', 'TW_ARENA', 'S2C_SCOREBOARD;0;2;Claude|1|0:Mate|1|0', 'GUILD', '')")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 0)
        lua.execute("fire('CHAT_MSG_ADDON', 'TW_ARENA', 'S2C_SCOREBOARD;0;4;Claude|1|0:Foe|2|0:Mate|1|0:Two|2|0', 'GUILD', ''); step()")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 2)
        self.assertEqual(lua.eval("row(1).name.text"), "Foe")

    def test_a_team_that_came_in_short_ends_the_search_once_the_scoreboard_names_it(self):
        """Audit 2026-12-02: a team may enter an arena short-handed. Its slot could
        never fill, so the sweep ran all match and moved your target every 3 s
        whenever you had none. The scoreboard names the whole other team when the
        gates open (servers/octowow.md, 2026-11-28); the server's list too."""
        lua = self.lua  # Claude and Mate: a team of two
        lua.execute(f"enemy('{FOE}', {{ name = 'Hunt', class = 'HUNTER' }}); plate('{FOE}')")
        lua.execute("scores = { { 'Claude', 0, 'Orc', 'Rogue' }, { 'Mate', 0, 'Orc', 'Priest' },"
                    " { 'Hunt', 1, 'Human', 'Hunter' } }; fire('UPDATE_BATTLEFIELD_SCORE'); step()")
        self.assertEqual(lua.eval("AutoPVP_Enemies.title.text"), "Enemies 1/1")
        self.assertFalse(lua.eval("row(2) and row(2):IsShown()"))
        lua.execute("log = {}; step(30)")
        self.assertEqual(lua.eval("count('ClearTarget')"), 0)
        self.assertFalse(lua.eval("said('RequestScores')"))
        self.assertIn("team 1", lua.eval("table.concat(AutoPVPDB.arenaLog[1].log, '|')"))
        other = arena()
        other.execute(f"enemy('{FOE}', {{ name = 'Hunt', class = 'HUNTER' }}); plate('{FOE}');"
                      " fire('CHAT_MSG_ADDON', 'TW_ARENA', 'S2C_SCOREBOARD;0;3;Claude|1|0:Hunt|2|0:Mate|1|0', 'GUILD', ''); step()")
        self.assertEqual(other.eval("AutoPVP_Enemies.title.text"), "Enemies 1/1")
        other.execute("log = {}; step(30)")
        self.assertEqual(other.eval("count('ClearTarget')"), 0)
        # A new match goes back to your team's size.
        other.execute(f"units['{FOE}'].visible = false; enter('Blood Ring', true)")
        self.assertEqual(other.eval("AutoPVP_Enemies.title.text"), "Enemies 2/2")

    def test_combat_and_aura_events_name_an_enemy_never_an_ally(self):
        lua = self.lua
        self.assertIsNone(lua.eval("cvars.NP_EnableSpellGoEvents"))  # registered is enabled (NamPower 4.5.0+)
        hold(lua)
        lua.execute(f"enemy('{FOE}', {{ name = 'Foe', class = 'MAGE', visible = false }});"
                    f" fire('SPELL_GO_OTHER', 0, 133, '{MATE}', '{FOE}')")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)
        lua.execute("enemy('0x0000000000000B03', { name = 'Dot', class = 'WARLOCK', visible = false });"
                    " fire('DEBUFF_ADDED_OTHER', '0x0000000000000B03', 1, 172, 1, 60, 33, 0)")
        lua.execute(f"enemy('0x0000000000000B04', {{ name = 'Hit', class = 'WARRIOR', visible = false }});"
                    f" fire('SPELL_DAMAGE_EVENT_OTHER', '{MATE}', '0x0000000000000B04', 12294, 900, '0,0,0', 0, 1, '2,0,0,0')")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 3)
        lua.execute("enemy('0x0000000000000B05', { name = 'Buff', class = 'PRIEST' }); enemy('0x0000000000000B06', { name = 'Pal', class = 'PALADIN' });"
                    " fire('AURA_CAST_ON_OTHER', 1243, '0x0000000000000B05', '0x0000000000000B06', 1, 1, 0, 0)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 5)
        lua.execute("enter(nil); enemy('0x0000000000000B07', { name = 'Far' }); fire('SPELL_DAMAGE_EVENT_OTHER', '0x0000000000000B07', me.guid)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 0)

    def test_the_plates_already_up_name_the_team(self):
        lua = self.lua
        hold(lua)
        lua.execute(f"enemy('{FOE}', {{ name = 'Foe', class = 'MAGE' }});"
                    " unit('0xF130000000000E01', { name = 'Earthbind Totem', enemy = true, owner = '0x0000000000000B09', creature = 'Totem' });"
                    f" plateGUIDs = {{ '{FOE}', '0xF130000000000E01' }}; step(1)")
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].name"), "Foe")
        lua.execute("enemy('0x0000000000000B09', { name = 'Sham', class = 'SHAMAN' }); step(1)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 2)

    def test_the_sweep_only_with_no_target_clears_it_rests_when_full_and_slows_down(self):
        lua = self.lua
        lua.execute(f"enemy('{FOE}', {{ name = 'Foe' }}); enemy('{TWO}', {{ name = 'Two' }}); step(1)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 2)
        self.assertTrue(lua.eval("said('ClearTarget')"))
        lua.execute("log = {}; step(3)")
        self.assertFalse(lua.eval("said('ClearTarget')"))
        other = arena()
        other.execute("log = {}; step(30)")
        self.assertEqual(other.eval("count('ClearTarget')"), 24)  # every second for 20 s, then every third

    def test_a_totem_pulse_names_its_shaman_even_when_he_is_not_in_view_yet(self):
        lua = self.lua
        hold(lua)
        lua.execute("unit('0xF130000000000E01', { name = 'Strength of Earth Totem', enemy = true, owner = '0x0000000000000B09', creature = 'Totem' });"
                    f" fire('AURA_CAST_ON_OTHER', 8075, '0xF130000000000E01', '{MATE}', 1, 1, 0, 0)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 0)  # he is no unit yet
        lua.execute("enemy('0x0000000000000B09', { name = 'Sham', class = 'SHAMAN' }); step(1)")
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].name"), "Sham")
        self.assertFalse(lua.eval("AutoPVP_Pets:IsShown()"))

    def test_a_pets_owner_out_of_view_gets_his_row_from_the_name_cache(self):
        """Seen in play 2026-11-29: before the gates the pet rows named Semersby and
        Qibby while every enemy row stayed a '?'."""
        lua = self.lua
        hold(lua)
        lua.execute(f"nameCache['{FOE}'] = {{ 'Qibby', 'WARLOCK', 'Scourge', 'NZ' }};"
                    f" unit('0xF140000000000D01', {{ name = 'DONOTREDEEM', enemy = true, owner = '{FOE}', creature = 'Demon' }});"
                    " plate('0xF140000000000D01')")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].name"), "Qibby")
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].class"), "WARLOCK")
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].race"), "Scourge")
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].guid"), FOE)
        self.assertIn("id Qibby via owner", lua.eval("table.concat(AutoPVPDB.arenaLog[1].log, '|')"))
        # In view later, and on the scoreboard with his realm: still one enemy.
        lua.execute(f"enemy('{FOE}', {{ name = 'Qibby', class = 'WARLOCK', race = 'Scourge' }}); step(1);"
                    " scores = { { 'Qibby-NZ', 0, 'Undead', 'Warlock' } }; fire('UPDATE_BATTLEFIELD_SCORE')")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)

    def test_an_owner_the_cache_does_not_know_waits_and_a_teammates_never_counts(self):
        lua = self.lua
        hold(lua)
        lua.execute(f"unit('0xF140000000000D01', {{ name = 'Spider', enemy = true, owner = '{FOE}', creature = 'Beast' }});"
                    " unit('0xF140000000000D02', { name = 'Cat', owner = '0x0000000000000051', creature = 'Beast' });"
                    " nameCache['0x0000000000000051'] = { 'Mate', 'HUNTER', 'Orc', 'NZ' };"
                    " plate('0xF140000000000D01'); plate('0xF140000000000D02')")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 0)
        # The name arrives (the client asked for it): the sweep puts him on a row.
        lua.execute(f"nameCache['{FOE}'] = {{ 'Semersby', 'HUNTER', 'Human', '' }}; step(1)")
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].name"), "Semersby")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)

    def test_the_nameplate_range_is_widest_while_the_team_is_looked_for_then_put_back(self):
        lua = load(SAVED, setup="partySize = 1; cvars.NameplateRange = '50'")
        lua.execute(f"unit('{MATE}', {{ name = 'Mate', player = true, inGroup = true }}); enter('Blood Ring', true)")
        self.assertEqual(lua.eval("cvars.NameplateRange"), "80")
        lua.execute(f"enemy('{FOE}', {{ name = 'Foe' }}); enemy('{TWO}', {{ name = 'Two' }}); step(2)")
        self.assertEqual(lua.eval("cvars.NameplateRange"), "50")  # the team is found
        self.assertIsNone(lua.eval("AutoPVPDB.plateRange"))
        lua.execute(f"units['{FOE}'].visible = false; units['{TWO}'].visible = false; enter('Blood Ring', true)")
        self.assertEqual(lua.eval("cvars.NameplateRange"), "80")
        lua.execute("enter(nil)")
        self.assertEqual(lua.eval("cvars.NameplateRange"), "50")  # you left
        # A range of 80 or more is left alone, and nothing is set with no SuperWoW range.
        wide = load(SAVED, setup="partySize = 1; cvars.NameplateRange = '80'")
        wide.execute("enter('Blood Ring', true)")
        self.assertIsNone(wide.eval("AutoPVPDB.plateRange"))
        bare = load(SAVED, setup="partySize = 1")
        bare.execute("enter('Blood Ring', true)")
        self.assertIsNone(bare.eval("cvars.NameplateRange"))

    def test_a_range_left_raised_when_the_game_closed_is_put_back_at_login(self):
        lua = load("AutoPVPDB = { plateRange = '50' }", setup="cvars.NameplateRange = '80'")
        self.assertEqual(lua.eval("cvars.NameplateRange"), "50")
        self.assertIsNone(lua.eval("AutoPVPDB.plateRange"))

    def test_an_enemy_named_at_the_gates_is_followed_by_his_guid_from_the_name_memory(self):
        """The match log, 2026-11-29: named at the gates, followed 15 to 31 s later."""
        lua = self.lua
        hold(lua)
        lua.execute(f"nameCache['{FOE}'] = {{ 'Leuka', 'PALADIN', 'Human', 'NZ' }};"
                    " scores = { { 'Claude', 0, 'Orc', 'Rogue' }, { 'Mate', 0, 'Orc', 'Priest' }, { 'Leuka-NZ', 1, 'Human', 'Paladin' } };"
                    " fire('UPDATE_BATTLEFIELD_SCORE'); step()")
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].guid"), FOE)
        self.assertIn("id Leuka-NZ via name memory", lua.eval("table.concat(AutoPVPDB.arenaLog[1].log, '|')"))
        self.assertEqual(lua.eval("row(1).status.text"), "")  # never in view: no made-up 100%
        lua.execute(f"enemy('{FOE}', {{ name = 'Leuka', class = 'PALADIN', hp = 40 }}); fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', true); step()")
        self.assertTrue(lua.eval("__addon_ns.Track.list[1].visible"))
        self.assertEqual(lua.eval("row(1).status.text"), "40%")

    def test_the_team_is_as_big_as_your_group_got_and_its_growth_restarts_the_search(self):
        """Seen in play 2026-11-30: "Enemies 1/1" in a 5v5; the search had stopped
        at the first enemy, found before the group filled."""
        lua = load(SAVED, setup="partySize = 0")
        lua.execute(f"enter('Blood Ring', true); enemy('{FOE}', {{ name = 'Foe' }}); step(2)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)
        lua.execute("log = {}; partySize = 4; fire('GROUP_ROSTER_UPDATE'); step()")
        self.assertEqual(lua.eval("AutoPVP_Enemies.title.text"), "Enemies 5/5")
        lua.execute(f"enemy('{TWO}', {{ name = 'Two' }}); step(1)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 2)  # searching again
        lua.execute("partySize = 2; fire('GROUP_ROSTER_UPDATE'); step()")
        self.assertEqual(lua.eval("AutoPVP_Enemies.title.text"), "Enemies 5/5")  # one left: still five
        self.assertIn("group 5", lua.eval("table.concat(AutoPVPDB.arenaLog[1].log, '|')"))

    def test_a_smaller_team_in_the_next_match_shows_fewer_slots(self):
        """AutoArena 1.2.8 reset `most` above its `local most`: a global, so a 2v2
        after a 5v5 kept five slots and searched for enemies that were not there."""
        lua = load(SAVED, setup="partySize = 4")
        lua.execute("enter('Blood Ring', true); enter(nil); partySize = 1; enter('Blood Ring', true); step()")
        self.assertEqual(lua.eval("AutoPVP_Enemies.title.text"), "Enemies 2/2")

    def test_tab_finds_an_enemy_behind_the_gates_with_its_reach_widened_for_that_look_only(self):
        """Seen in play 2026-11-30: a teammate tabbed to an enemy AutoArena had not found."""
        lua = load(SAVED, setup="partySize = 1; cvars.targetNearestDistance = '41'")
        lua.execute(f"unit('{MATE}', {{ name = 'Mate', player = true, inGroup = true }}); enter('Blood Ring', true);"
                    f" enemy('{FOE}', {{ name = 'Hunt', gated = true, yards = 60 }}); step(1)")
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].name"), "Hunt")
        self.assertIn("id Hunt via tab", lua.eval("table.concat(AutoPVPDB.arenaLog[1].log, '|')"))
        self.assertEqual(lua.eval("reaches[1]"), 80)
        self.assertEqual(lua.eval("cvars.targetNearestDistance"), "41")  # your own Tab is unchanged
        self.assertIsNone(lua.eval("targetGUID"))

    def test_the_unitxp_cycle_looks_as_far_as_the_plates_and_tab(self):
        """UnitXP 94 gave its cycle a range; without one it stops at 41 yards and an
        enemy in sight at 60 waited for the Tab look."""
        lua = load(SAVED, setup="partySize = 1; cvars.targetNearestDistance = '41'")
        lua.execute(f"unit('{MATE}', {{ name = 'Mate', player = true, inGroup = true }}); enter('Blood Ring', true);"
                    f" enemy('{FOE}', {{ name = 'Hunt', yards = 60 }}); step(1)")
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].name"), "Hunt")
        self.assertIn("id Hunt via cycle", lua.eval("table.concat(AutoPVPDB.arenaLog[1].log, '|')"))
        self.assertEqual(lua.eval("cycleRanges[1]"), 80)

    def test_a_player_whose_name_has_not_arrived_is_looked_at_again(self):
        """2026-11-30: a teammate saw a paladin AutoArena never listed. A plate or an
        event can name a player before the client has his name ("Unknown"); he
        was marked done then and never looked at again."""
        lua = self.lua
        hold(lua)
        lua.execute(f"enemy('{FOE}', {{ name = UNKNOWNOBJECT }}); plateGUIDs = {{ '{FOE}' }};"
                    f" fire('SPELL_DAMAGE_EVENT_OTHER', '{FOE}', '{MATE}'); step(1)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 0)
        lua.execute(f"units['{FOE}'].name = 'Leuka'; step(1)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].name"), "Leuka")

    def test_the_last_team_is_watched_and_shown_only_when_one_comes_into_view(self):
        """2026-11-30: a teammate said "same team" while AutoArena showed nothing;
        the match logs show the same teams meeting again and again. The player:
        "I dont want ANY guessing to happen": nothing of them shows before."""
        lua = self.lua
        hold(lua)
        lua.execute(f"enemy('{FOE}', {{ name = 'Wtfer', class = 'WARRIOR' }}); enemy('{TWO}', {{ name = 'Elferina', class = 'HUNTER' }});"
                    f" plate('{FOE}'); plate('{TWO}'); enter(nil); units['{FOE}'].visible = false;"
                    f" units['{TWO}'].visible = false; enter('Blood Ring', true); step()")
        self.assertEqual(lua.eval("#AutoPVPDB.lastFoes"), 2)
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 0)
        self.assertEqual(lua.eval("row(1).name.text"), "|cff8c8c8c?|r")
        self.assertEqual(lua.eval("row(2).name.text"), "|cff8c8c8c?|r")
        # He comes into view: no plate, no event, found by his GUID.
        lua.execute(f"units['{TWO}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{TWO}', false);"
                    f" units['{TWO}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{TWO}', true); step()")
        self.assertEqual(lua.eval("__addon_ns.Track.list[1].name"), "Elferina")
        self.assertIn("id Elferina via last match", lua.eval("table.concat(AutoPVPDB.arenaLog[1].log, '|')"))
        self.assertEqual(lua.eval("row(2).name.text"), "|cff8c8c8c?|r")

    def test_a_buff_cast_by_nobody_here_names_nobody(self):
        """A hunter's pet can carry buffs cast outside the arena."""
        lua = self.lua
        hold(lua)
        lua.execute("unit('0xF140000000000D01', { name = 'Wolf', enemy = true, owner = '0x0000000000000B01' });"
                    " fire('AURA_CAST_ON_OTHER', 1126, '0x0000000000000EEE', '0xF140000000000D01', 1, 1, 0, 0)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 0)

    def test_pets_with_their_owner_dim_out_of_view_and_a_teammates_pet_is_no_enemy(self):
        lua = self.lua
        lua.execute(f"enemy('{FOE}', {{ name = 'Hunt', class = 'HUNTER' }}); unit('0xF140000000000D01', {{ name = 'Wolf', enemy = false, owner = '{FOE}' }});"
                    f" unit('0xF140000000000D02', {{ name = 'MyCat', owner = '{MATE}' }}); plate('0xF140000000000D02'); plate('0xF140000000000D01')")
        self.assertTrue(lua.eval("AutoPVP_Pets:IsShown()"))
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)  # the owner seen through his pet
        lua.execute("units['0xF140000000000D01'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '0xF140000000000D01', false)")
        self.assertTrue(lua.eval("(function() for _, w in ipairs(widgets) do if w.parent == AutoPVP_Pets and w:IsShown() then return w:GetAlpha() < 1 end end end)()"))

    def test_the_pets_list_switched_off_follows_no_pet_and_still_finds_his_owner(self):
        lua = self.lua
        lua.execute("AutoPVPDB.places.arena.pets = false; __addon_ns.Apply()")
        lua.execute(f"enemy('{FOE}', {{ name = 'Hunt', class = 'HUNTER' }}); unit('0xF140000000000D01', {{ name = 'Wolf', enemy = false, owner = '{FOE}' }});"
                    " plate('0xF140000000000D01')")
        self.assertFalse(lua.eval("AutoPVP_Pets:IsShown()"))
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)
        followed = "(function() for _, w in ipairs(widgets) do if w:IsGUIDEventRegistered('UNIT_NAME_UPDATE') then return true end end return false end)()"
        self.assertFalse(lua.eval(followed))
        lua.execute("AutoPVPDB.places.arena.pets = true; __addon_ns.Apply()")
        self.assertTrue(lua.eval("AutoPVP_Pets:IsShown()"))
        self.assertTrue(lua.eval(followed))

    def test_the_loading_screen_out_asks_no_scores_and_names_nobody(self):
        """The match log, read 2026-11-29: the loading screen out still reads the
        arena's name, alone, the match over. Its score request opened the game's
        score window, empty, in the open world; it named the teammate an enemy."""
        lua = load(SAVED, setup="partySize = 0; winner = 1")
        lua.execute("log = {}; unit('%s', { name = 'Mate', player = true }); enter('Blood Ring', true)" % MATE)
        self.assertFalse(lua.eval("said('RequestScores')"))
        lua.execute("scores = { { 'Claude', 0, 'Orc', 'Rogue' }, { 'Mate', 0, 'Orc', 'Priest' }, { 'Hunt', 1, 'Human', 'Hunter' } };"
                    " fire('UPDATE_BATTLEFIELD_SCORE'); step()")
        lua.execute(f"plate('{MATE}'); step(6)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 0)
        self.assertFalse(lua.eval("said('ClearTarget')"))
        self.assertFalse(lua.eval("said('LeaveBattlefield')"))
        self.assertFalse(lua.eval("said('RequestScores')"))
        self.assertEqual(lua.eval("#AutoPVPDB.arenaLog"), 0)

    def test_a_pets_health_tick_writes_its_bar_and_no_text(self):
        lua = self.lua
        lua.execute(f"enemy('{FOE}', {{ name = 'Hunt', class = 'HUNTER' }});"
                    f" unit('0xF140000000000D01', {{ name = 'Wolf', enemy = true, owner = '{FOE}' }}); plate('0xF140000000000D01')")
        lua.execute("pet = (function() for _, w in ipairs(widgets) do if w.parent == AutoPVP_Pets and w:IsShown() then return w end end end)();"
                    " writes = 0; local set = pet.text.SetText; pet.text.SetText = function(s, t) writes = writes + 1; set(s, t) end;"
                    " looks = 0; local seen = UnitIsVisible; UnitIsVisible = function(u) looks = looks + 1; return seen(u) end")
        lua.execute("units['0xF140000000000D01'].hp = 30; fireGUID('UNIT_HEALTH', '0xF140000000000D01'); fireGUID('UNIT_HEALTH', '0xF140000000000D01')")
        self.assertEqual(lua.eval("writes"), 0)
        self.assertEqual(lua.eval("looks"), 0)  # its view comes with its own event
        self.assertAlmostEqual(lua.eval("pet.health.value"), 0.3)
        self.assertEqual(lua.eval("pet.text.text"), "Wolf  |cffaaaaaaHunt|r")

    def test_the_match_log_keeps_what_each_source_said_for_the_last_eight_matches(self):
        lua = self.lua
        lua.execute("fire('CHAT_MSG_ADDON', 'TW_ARENA', 'S2C_SCOREBOARD;0;2;Claude|1|0:Foe|2|0', 'GUILD', ''); step();"
                    f" enemy('{FOE}', {{ name = 'Foe', class = 'MAGE' }}); plate('{FOE}')")
        text = lua.eval("table.concat(AutoPVPDB.arenaLog[1].log, '|')")
        self.assertIn("server S2C_SCOREBOARD;0;2;Claude|1|0:Foe|2|0", text)
        self.assertIn("named Foe", text)
        self.assertIn("id Foe via nameplate1, attackable yes", text)
        for _ in range(9):
            lua.execute("enter('Blood Ring', true)")
        self.assertEqual(lua.eval("#AutoPVPDB.arenaLog"), 8)
        lua.execute("enter(nil); __addon_ns.Log('late', 'x')")
        self.assertNotIn("late", lua.eval("table.concat(AutoPVPDB.arenaLog[1].log, '|')"))


class Zone(unittest.TestCase):
    def test_sunstrider_court_is_an_arena_though_the_client_calls_it_no_instance(self):
        lua = load(SAVED, setup="partySize = 1")
        lua.execute("zone = { name = 'Sunstrider Court', kind = 'none', map = 0, inside = false };"
                    " fire('PLAYER_ENTERING_WORLD'); fire('ZONE_CHANGED_NEW_AREA'); step()")
        self.assertTrue(lua.eval("AutoPVP_Enemies:IsShown()"))
        lua.execute("enter(nil)")
        self.assertFalse(lua.eval("AutoPVP_Enemies:IsShown()"))

    def test_an_arena_read_late_is_watched_all_the_same_and_a_second_read_resets_nothing(self):
        lua = load(SAVED, setup="partySize = 1")
        lua.execute("zone = { name = 'Orgrimmar', kind = 'none', map = 0, inside = false }; fire('PLAYER_ENTERING_WORLD'); step()")
        self.assertFalse(lua.eval("AutoPVP_Enemies:IsShown()"))
        # The zone text catches up half a second after the loading screen: the timers read it again.
        lua.execute("zone = { name = 'Blood Ring', kind = 'pvp', map = 0, inside = true, arena = true }; step(0.7)")
        self.assertTrue(lua.eval("AutoPVP_Enemies:IsShown()"))
        lua.execute(f"enemy('{FOE}', {{ name = 'Foe', class = 'MAGE', visible = false }});"
                    f" fire('DEBUFF_ADDED_OTHER', '{FOE}', 1, 172, 1, 60, 33, 0); fire('ZONE_CHANGED_NEW_AREA'); step(5)")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)


class Stealth(unittest.TestCase):
    def setUp(self):
        self.lua = arena()

    def test_a_detected_hider_warns_at_any_distance(self):
        """2026-11-27, the player: the card pops when we detect an enemy ourselves,
        the same in AutoBG and AutoArena; a wall or the distance does not matter."""
        lua = self.lua
        lua.execute(f"enemy('{FOE}', {{ name = 'Elf', class = 'HUNTER', yards = 120, blocked = true }}); plate('{FOE}');"
                    f" fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', 'c', 20580); step(0.6)")
        self.assertTrue(lua.eval("AutoPVP_StealthCard:IsShown()"))
        self.assertTrue(lua.eval("said('sound:RaidWarning')"))
        lua.execute("AutoPVP_StealthCard:Click('LeftButton')")
        self.assertTrue(lua.eval("said('^target:Elf$')"))

    def test_any_stealth_or_invisibility_the_spell_data_names_pops_the_card(self):
        """2026-11-30, the player: "when I find stealthers or invis or prowl targets,
        nothing happens". A spell missing from the ID list (a rank, a server's own
        spell such as OctoWoW's Spiritwalk) never hid anyone; the spell data says it."""
        lua = self.lua
        lua.execute("spells[52926] = { auras = { 18, 0, 0 }, ms = 12000 }; spells[99001] = { auras = { 0, 16, 0 } };"
                    " spells[99002] = { auras = { 16, 0, 0 }, passive = true }")
        lua.execute(f"enemy('{FOE}', {{ name = 'Tauren', class = 'WARRIOR' }}); plate('{FOE}');"
                    f" local id = aura('{FOE}', 52926, 'Spiritwalk'); auraEvent('{FOE}', {{ id }}); step(0.6)")
        self.assertTrue(lua.eval("AutoPVP_StealthCard:IsShown()"))
        self.assertEqual(lua.eval("AutoPVP_StealthCard.icon.texture"), "Icon52926")
        self.assertEqual(lua.eval("row(1).status.text"), "|cff00ffffINVIS|r")
        text = lua.eval("table.concat(AutoPVPDB.arenaLog[1].log, '|')")
        self.assertIn("stealth Tauren INVIS 52926, in view", text)
        self.assertIn("card Tauren INVIS", text)
        lua.execute(f"units['{FOE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', false); step(12.1)")
        self.assertIsNone(lua.eval("__addon_ns.Track.list[1].stealth"))  # its own 12 s ran out
        lua.execute(f"enemy('{TWO}', {{ name = 'Rog', class = 'ROGUE' }}); plate('{TWO}');"
                    f" fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{TWO}', 'c', 99002); step()")
        self.assertIsNone(lua.eval("__addon_ns.Track.list[2].stealth"))  # a passive hides nobody
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{TWO}', 'c', 99001); step()")
        self.assertEqual(lua.eval("__addon_ns.Track.list[2].stealth"), "STEALTH")

    def test_each_sighting_of_a_hider_rings_in_an_arena(self):
        """Outside arenas one hider rings once a minute; in one, every sighting counts."""
        lua = self.lua
        lua.execute(f"enemy('{FOE}', {{ name = 'Elf', class = 'ROGUE' }}); aura('{FOE}', 1787); plate('{FOE}')")
        lua.execute(f"units['{FOE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', false); step(5);"
                    f" units['{FOE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', true)")
        self.assertTrue(lua.eval("AutoPVP_StealthCard:IsShown()"))
        self.assertEqual(lua.eval("count('sound:RaidWarning')"), 2)

    def test_stealth_from_an_aura_ended_by_its_removal_or_by_coming_into_view_without_it(self):
        lua = self.lua
        r = "row(1)"
        lua.execute(f"enemy('{FOE}', {{ name = 'Elf', class = 'ROGUE' }}); plate('{FOE}'); stealthID = aura('{FOE}', 1787); auraEvent('{FOE}', {{ stealthID }})")
        self.assertEqual(lua.eval(f"{r}.status.text"), "|cffc7b5ffSTEALTH|r")
        self.assertTrue(lua.eval(f"{r}.stealthIcon:IsShown()"))
        self.assertEqual(lua.eval(f"{r}:GetAlpha()"), 1)
        lua.execute(f"removeAura('{FOE}', stealthID); auraEvent('{FOE}', nil, {{ stealthID }})")
        self.assertEqual(lua.eval(f"{r}.status.text"), "100%")
        lua.execute(f"auraEvent('{FOE}', {{ aura('{FOE}', 11327) }})")
        self.assertEqual(lua.eval(f"{r}.status.text"), "|cffd2c2ffVANISH|r")
        lua.execute(f"units['{FOE}'].auras = {{}}; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', true)")
        self.assertEqual(lua.eval(f"{r}.status.text"), "100%")

    def test_sap_on_click_is_a_rogues_switch_off_by_default(self):
        """2026-11-27, the player: "the Sap on click should be the toggle that is off as
        default and can be enabled (only Rogues can use it)"."""
        lua = self.lua
        card = "AutoPVP_StealthCard"
        row = "settingsWindow.row(settingsWindow.find('Arenas'), 'Sap on click')"
        lua.execute(f"enemy('{FOE}', {{ name = 'Elf', class = 'ROGUE' }}); plate('{FOE}');"
                    f" fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', 'c', 1787); step(1); {card}:Click('LeftButton')")
        self.assertTrue(lua.eval("said('^target:Elf$')"))
        self.assertTrue(lua.eval(f"settingsWindow.visible({row})"))
        lua.execute(f"settingsWindow.use('AutoPVP_arena_sapClick', true); log = {{}}; {card}:Click('LeftButton')")
        self.assertTrue(lua.eval("said('^spell:Sap:Elf$')"))
        self.assertFalse(lua.eval("said('^target:')"))
        lua.execute(f"me.class = 'MAGE'; __addon_ns.Apply(); log = {{}}; {card}:Click('LeftButton')")
        self.assertTrue(lua.eval("said('^target:Elf$')"))

    def test_aa_sap_saps_the_enemy_on_the_card_for_a_macro(self):
        """2026-11-27, the player: the card's Sap "on a Keybind"; with /abg sap one macro."""
        lua = self.lua
        lua.execute("SlashCmdList.AUTOPVP('sap')")
        self.assertFalse(lua.eval("said('^cast:')"))
        self.assertIsNone(lua.eval("settingsWindow.opened"))  # the word does not open the page
        lua.execute(f"enemy('{FOE}', {{ name = 'Elf', class = 'ROGUE' }}); plate('{FOE}');"
                    f" fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', 'c', 1787); step(1); SlashCmdList.AUTOPVP('sap')")
        self.assertTrue(lua.eval("said('^cast:Sap:Elf$')"))

    def test_a_hide_heard_out_of_view_marks_the_row_and_a_detection_warns_once(self):
        lua = self.lua
        lua.execute(f"enemy('{FOE}', {{ name = 'Elf', class = 'ROGUE' }}); plate('{FOE}');"
                    f" units['{FOE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', false);"
                    f" fire('SPELL_GO_OTHER', 0, 1784, '{FOE}', '{FOE}')")
        self.assertEqual(lua.eval("clock(row(1).status)"), "|cffc7b5ffSTEALTH|r 0s")
        lua.execute("step(2)")
        self.assertFalse(lua.eval("AutoPVP_StealthCard:IsShown()"))  # not detected: no card
        # He comes into your view stealthed: you detect him.
        lua.execute(f"aura('{FOE}', 1784); units['{FOE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', true); step(1)")
        self.assertTrue(lua.eval("AutoPVP_StealthCard:IsShown()"))
        self.assertIn("Elf", lua.eval("AutoPVP_StealthCard.line.text"))
        lua.execute(f"fire('BUFF_ADDED_OTHER', '{FOE}', 1, 1784, 1, 60, 3, 0); fire('SPELL_GO_OTHER', 0, 1784, '{FOE}', '{FOE}'); step(5)")
        self.assertEqual(lua.eval("count('sound:RaidWarning')"), 1)

    def test_stealth_and_vanish_from_their_casts_when_no_aura_reaches_us(self):
        lua = self.lua
        lua.execute(f"enemy('{FOE}', {{ name = 'Elf', class = 'ROGUE' }}); plate('{FOE}');"
                    f" fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', 'c', 5215)")
        self.assertEqual(lua.eval("row(1).status.text"), "|cffd2c2ffPROWL|r")
        self.assertEqual(lua.eval("row(1).stealthIcon.texture"), lua.eval("select(3, GetSpellInfo(5215))"))
        lua.execute(f"id = aura('{FOE}', 1, 'Thorns'); removeAura('{FOE}', id); auraEvent('{FOE}', nil, {{ id }})")
        self.assertEqual(lua.eval("row(1).status.text"), "100%")  # an aura going in view ends a cast-only stealth
        lua.execute(f"step(9); fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', 'c', 1856)")
        self.assertEqual(lua.eval("row(1).status.text"), "|cffd2c2ffVANISH|r")

    def test_a_hider_seen_while_an_ambush_card_shows_takes_the_card_at_once(self):
        """2026-12-02, the player: "if the user sees an enemy in stealth/prowl/meld etc,
        they get the card immediately and can click it to target". It waited up to
        4.5 s behind an ambush card. Fails on 33cea81 (1.2.7)."""
        lua = self.lua
        lua.execute(f"enemy('{FOE}', {{ name = 'Elf', class = 'ROGUE', visible = false }}); aura('{FOE}', 1787);"
                    f" fire('BUFF_ADDED_OTHER', '{FOE}', 1, 1787, 1, 60, 3, 0); fire('SPELL_GO_OTHER', 0, 11297, '{FOE}', '{MATE}')")
        self.assertIn("on Mate", lua.eval("AutoPVP_StealthCard.line.text"))
        lua.execute(f"enemy('{TWO}', {{ name = 'Two', class = 'ROGUE' }}); aura('{TWO}', 1787);"
                    f" fire('BUFF_ADDED_OTHER', '{TWO}', 1, 1787, 1, 60, 3, 0)")
        self.assertIn("Two", lua.eval("AutoPVP_StealthCard.line.text"))
        lua.execute("AutoPVP_StealthCard:Click('LeftButton')")
        self.assertTrue(lua.eval("said('^target:Two$')"))
        lua.execute("step(5)")  # it stands while you see him: the ambush card's end does not take it
        self.assertTrue(lua.eval("AutoPVP_StealthCard:IsShown()"))
        self.assertIn("Two", lua.eval("AutoPVP_StealthCard.line.text"))

    def test_two_rogues_detected_together_are_two_cards_and_a_sap_is_not_held_back(self):
        lua = self.lua
        lua.execute(f"me.pos = {{ 0, 0 }}; units['{MATE}'].pos = {{ 5, 0 }}")
        for guid, name in ((FOE, "Elf"), (TWO, "Two")):
            lua.execute(f"enemy('{guid}', {{ name = '{name}', class = 'ROGUE' }}); aura('{guid}', 1787);"
                        f" fire('BUFF_ADDED_OTHER', '{guid}', 1, 1787, 1, 60, 3, 0)")
        lua.execute("step(1)")
        self.assertEqual(lua.eval("count('sound:RaidWarning')"), 2)
        lua.execute(f"fire('SPELL_GO_OTHER', 0, 11297, '{FOE}', '{MATE}')")
        self.assertEqual(lua.eval("count('sound:RaidWarning')"), 3)
        self.assertIn("on Mate", lua.eval("AutoPVP_StealthCard.line.text"))
        # The ambush card goes after 4.5 s; you still see a hider, so his card is back.
        lua.execute("step(5)")
        self.assertTrue(lua.eval("AutoPVP_StealthCard:IsShown()"))
        self.assertIn("Two", lua.eval("AutoPVP_StealthCard.line.text"))
        lua.execute(f"units['{TWO}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{TWO}', false)")
        self.assertIn("Elf", lua.eval("AutoPVP_StealthCard.line.text"))
        lua.execute(f"units['{FOE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', false)")
        self.assertFalse(lua.eval("AutoPVP_StealthCard:IsShown()"))

    def test_a_hide_names_an_enemy_nobody_has_seen_yet_and_a_dead_one_hides_nothing(self):
        lua = self.lua
        lua.execute(f"enemy('{FOE}', {{ name = 'Elf', class = 'ROGUE' }}); fire('SPELL_GO_OTHER', 0, 1856, '{FOE}', '{FOE}'); step()")
        self.assertEqual(lua.eval("row(1).status.text"), "|cffd2c2ffVANISH|r")
        lua.execute(f"units['{FOE}'].dead = true; fireGUID('UNIT_HEALTH', '{FOE}'); log = {{}}; step(5);"
                    f" fire('SPELL_GO_OTHER', 0, 1784, '{FOE}', '{FOE}')")
        self.assertEqual(lua.eval("row(1).status.text"), "DEAD")
        self.assertFalse(lua.eval("said('sound:RaidWarning')"))

    def test_a_hidden_stealther_shows_how_long_ago_and_how_far_his_last_spot_is(self):
        lua = self.lua
        lua.execute("eventLag = 0")  # exact times: GetTime() reads no later during events (wowkit)
        r = "row(1)"
        lua.execute(f"me.pos = {{ 0, 0 }}; enemy('{FOE}', {{ name = 'Foe', class = 'ROGUE', yards = 30, pos = {{ 30, 0 }} }}); plate('{FOE}')")
        lua.execute(f"auraEvent('{FOE}', {{ aura('{FOE}', 1787) }})")
        lua.execute(f"units['{FOE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', false); step(5)")
        self.assertEqual(lua.eval(f"clock({r}.status)"), "|cffc7b5ffSTEALTH|r 5s")
        self.assertEqual(lua.eval(f"{r}.yards.text"), "|cffb59cff~30 yd|r")
        lua.execute("me.pos = { 10, 0 }; step(0.2)")
        self.assertEqual(lua.eval(f"{r}.yards.text"), "|cffb59cff~20 yd|r")
        lua.execute("step(60)")
        self.assertEqual(lua.eval(f"{r}.yards.text"), "")
        lua.execute(f"units['{FOE}'].visible = true; units['{FOE}'].auras = {{}}; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', true)")
        self.assertEqual(lua.eval(f"clock({r}.status)"), "100%")

    def test_an_enemy_out_of_view_shows_his_last_health_and_how_long_ago(self):
        lua = self.lua
        lua.execute("eventLag = 0")  # exact times: GetTime() reads no later during events (wowkit)
        lua.execute(f"enemy('{FOE}', {{ name = 'Foe', class = 'MAGE' }}); plate('{FOE}');"
                    f" units['{FOE}'].hp = 40; fireGUID('UNIT_HEALTH', '{FOE}');"
                    f" units['{FOE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', false); step(7)")
        self.assertEqual(lua.eval("clock(row(1).status)"), "40%  |cff9a9a9a7s|r")
        lua.execute(f"units['{FOE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', true)")
        self.assertEqual(lua.eval("clock(row(1).status)"), "40%")

    def test_nobody_is_called_drinking_before_he_can_be_attacked(self):
        lua = self.lua
        lua.execute(f"enemy('{FOE}', {{ name = 'Foe', class = 'MAGE' }}); plate('{FOE}'); units['{FOE}'].enemy = false;"
                    f" auraEvent('{FOE}', {{ aura('{FOE}', 1137, 'Drink') }})")
        self.assertFalse(lua.eval("said('is drinking')"))
        lua.execute(f"units['{FOE}'].enemy = true; auraEvent('{FOE}', {{ aura('{FOE}', 1137, 'Drink') }})")
        self.assertTrue(lua.eval("said('Foe is drinking')"))


class Rows(unittest.TestCase):
    def setUp(self):
        self.lua = arena()
        self.lua.execute(f"enemy('{FOE}', {{ name = 'Foe-NZ', class = 'MAGE', race = 'Gnome', yards = 25 }}); plate('{FOE}')")

    def test_casts_start_stop_and_channel_and_one_with_no_stop_leaves_at_its_end(self):
        lua = self.lua
        lua.execute(f"units['{FOE}'].cast = {{ name = 'Fireball', icon = 'i', from = now, to = now + 3 }}; fireGUID('UNIT_SPELLCAST_START', '{FOE}')")
        self.assertTrue(lua.eval("row(1).cast:IsShown()"))
        lua.execute("step(3.2)")
        self.assertFalse(lua.eval("row(1).cast:IsShown()"))

    def test_the_trinket_the_racial_and_their_numbers(self):
        lua = self.lua
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', 'c', 52317); fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', 'c', 20589)")
        self.assertEqual(lua.eval("row(1).trinket.cd.cdDuration"), 180)
        self.assertEqual(lua.eval("row(1).racial.cd.cdDuration"), 90)
        lua.execute("AutoPVPDB.places.arena.racials.Gnome = false; __addon_ns.Apply()")
        self.assertFalse(lua.eval("row(1).racial:IsShown()"))
        # Used while switched off: no sweep, and no error (AutoBG, 2026-11-27).
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', 'c', 20589)")
        self.assertIsNone(lua.eval("row(1).racial.cd.cdDuration"))

    def test_a_health_tick_writes_the_bar_and_the_percent_only(self):
        lua = self.lua
        lua.execute("writes = 0; for _, fs in ipairs({ row(1).name, row(1).yards, row(1).count }) do"
                    " local set = fs.SetText; fs.SetText = function(s, t) writes = writes + 1; set(s, t) end end")
        lua.execute(f"for hp = 90, 50, -10 do units['{FOE}'].hp = hp; fireGUID('UNIT_HEALTH', '{FOE}') end")
        self.assertEqual(lua.eval("writes"), 0)
        self.assertEqual(lua.eval("row(1).status.text"), "50%")
        self.assertAlmostEqual(lua.eval("row(1).health.value"), 0.5)
        lua.execute(f"units['{FOE}'].dead = true; fireGUID('UNIT_HEALTH', '{FOE}')")
        self.assertEqual(lua.eval("row(1).status.text"), "DEAD")
        self.assertEqual(lua.eval("row(1).health.value"), 0)

    def test_the_trinket_is_of_his_side_by_his_race(self):
        lua = self.lua
        self.assertEqual(lua.eval("row(1).trinket.tex.texture"), r"Interface\Icons\INV_Jewelry_TrinketPVP_01")
        lua.execute(f"enemy('{TWO}', {{ name = 'Grunt', class = 'WARRIOR', race = 'Orc' }}); plate('{TWO}')")
        self.assertEqual(lua.eval("row(2).trinket.tex.texture"), r"Interface\Icons\INV_Jewelry_TrinketPVP_02")

    def test_the_realm_is_left_off_unless_asked_and_a_click_binds_the_guid(self):
        lua = self.lua
        self.assertEqual(lua.eval("row(1).name.text"), "Foe-NZ")
        lua.execute("AutoPVPDB.places.arena.realm = false; __addon_ns.Apply()")
        self.assertEqual(lua.eval("row(1).name.text"), "Foe")
        self.assertEqual(lua.eval("row(1):GetAttribute('unit')"), FOE)
        lua.execute("row(1):Click('RightButton')")
        self.assertTrue(lua.eval("said('^focus:Foe')"))

    def test_the_yards_follow_the_look_and_a_wall_greys_them(self):
        lua = self.lua
        lua.execute("step(0.2)")
        self.assertEqual(lua.eval("row(1).yards.text"), "|cff59ff72" .replace("|cff59ff72", "|cff59ff72") + "25 yd|r")
        lua.execute(f"units['{FOE}'].blocked = true; step(0.6)")
        self.assertEqual(lua.eval("row(1).yards.text"), "|cff80808025 yd|r")

    def test_a_zero_distance_is_a_distance_only_for_an_enemy_in_view(self):
        """### UnitDistanceSquared(unit): for a unit not of your group the second
        answer is true only in view, so an enemy at your feet is 0 yards and one out
        of view has none, with no visibility call in the 0.1 s look (audit
        2026-12-02; only enemies are measured)."""
        lua = self.lua
        yards = lambda u: lua.eval(f"__addon_ns.Yards('{u}', UnitIsVisible('{u}') == 1)")
        lua.execute(f"units['{FOE}'].yards = 0")
        self.assertEqual(yards(FOE), 0)
        lua.execute(f"units['{FOE}'].visible = false")
        self.assertIsNone(yards(FOE))

    def test_borders_marks_and_who_is_on_him(self):
        lua = self.lua
        lua.execute(f"units['{FOE}'].mark = 8; fire('RAID_TARGET_UPDATE'); setTarget('{FOE}')")
        self.assertEqual(lua.eval("row(1).mark.markIndex"), 8)
        self.assertTrue(lua.eval("row(1).edge:IsShown()"))
        lua.execute("setTarget(nil)")
        self.assertFalse(lua.eval("row(1).edge:IsShown()"))
        lua.execute(f"setTarget('{FOE}')")
        lua.execute(f"units['{MATE}'].target = '{FOE}'; tokens.party1target = '{FOE}'; fire('UNIT_TARGET', 'party1'); step()")
        self.assertEqual(lua.eval("row(1).count.text"), "2")


class Preview(unittest.TestCase):
    def test_the_preview_shows_samples_outside_an_arena_and_ends_with_the_window(self):
        lua = load(SAVED, setup="partySize = 2")
        lua.execute("__addon_ns.Preview('arena'); step()")
        self.assertTrue(lua.eval("AutoPVP_Enemies:IsShown()"))
        self.assertEqual(lua.eval("row(1).name.text"), "Brightblade")
        lua.execute("__addon_ns.Preview(nil); step()")
        self.assertFalse(lua.eval("AutoPVP_Enemies:IsShown()"))


    def test_a_preview_in_a_match_leaves_the_enemies_alone_and_a_loading_screen_ends_it(self):
        """Seen in play 2026-11-29: Preview in an arena showed nine rows."""
        lua = arena()
        lua.execute(f"enemy('{FOE}', {{ name = 'Foe' }}); plate('{FOE}'); __addon_ns.Preview('arena'); step()")
        self.assertEqual(lua.eval("#__addon_ns.Track.list"), 1)
        self.assertEqual(lua.eval("row(1).name.text"), "Brightblade")
        self.assertFalse(lua.eval("row(4) and row(4):IsShown()"))
        lua.execute("__addon_ns.Preview(nil); step()")
        self.assertEqual(lua.eval("row(1).name.text"), "Foe")
        outside = load(SAVED, setup="partySize = 1")
        outside.execute("__addon_ns.Preview('arena'); step(); enter('Blood Ring', true); step()")
        self.assertIsNone(outside.eval("__addon_ns.previewing"))
        self.assertEqual(outside.eval("row(1).name.text"), "|cff8c8c8c?|r")

    def test_the_frame_drags_out_of_combat_only_and_no_lock_is_left_behind(self):
        """2026-11-29: "I couldnt move the enemyframes ingame"; a lock kept by
        events stayed shut after a match left in combat."""
        lua = arena()
        lua.execute("inCombat = true; row(1):GetScript('OnDragStart')()")
        self.assertFalse(lua.eval("AutoPVP_Enemies.moving == true"))
        lua.execute("enter(nil); inCombat = false; enter('Blood Ring', true); row(1):GetScript('OnDragStart')()")
        self.assertTrue(lua.eval("AutoPVP_Enemies.moving == true"))


class AtRest(unittest.TestCase):
    def test_nothing_runs_outside_an_arena_and_odd_data_is_fine(self):
        lua = load("AutoPVPDB = { stale = 1, places = { arena = { show = 'junk' }, old = {} } }")
        lua.execute("step(5)")  # the zone is read again after the loading screen
        self.assertEqual(lua.eval("liveTimers()"), 0)
        self.assertEqual(lua.eval("onUpdates()"), 0)
        self.assertTrue(lua.eval("AutoPVPDB.places.arena.show"))
        self.assertIsNone(lua.eval("AutoPVPDB.stale or AutoPVPDB.places.old"))
        lua.execute("enter('Orgrimmar'); enter(nil); step(10)")
        self.assertEqual(lua.eval("liveTimers()"), 0)

    def test_in_an_arena_with_nobody_in_view_only_the_sweep_runs(self):
        lua = arena()
        self.assertEqual(lua.eval("onUpdates()"), 0)
        lua.execute(f"enemy('{FOE}', {{ name = 'Foe' }}); enemy('{TWO}', {{ name = 'Two' }}); step(2)")
        lua.execute("enter(nil); step(10)")
        self.assertEqual(lua.eval("liveTimers()"), 0)


if __name__ == "__main__":
    unittest.main()
