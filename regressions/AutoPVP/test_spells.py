"""Arenas, from AutoArena's suite: what holds each enemy, diminishing returns, his
cooldowns and whom he targets, all from the client's spell data (spells[id] in
aa_env: mechanic, effect mechanics, cooldowns)."""
import unittest
from test_arena import arena, FOE, MATE, SAVED
from pvp_env import load

POLY, STUN, SCREAM, KICK, BLINK, BUFF = 118, 1833, 8122, 1766, 1953, 1243


def ready():
    lua = arena()
    lua.execute(f"spells[{POLY}] = {{ mechanic = 17 }}; spells[{STUN}] = {{ mechanic = 12 }};"
                f" spells[{SCREAM}] = {{ mechanic = 5, cd = 30000 }}; spells[{KICK}] = {{ effects = {{ 26, 0, 0 }}, cd = 10000 }};"
                f" spells[{BLINK}] = {{ cd = 15000 }}; spells[{BUFF}] = {{ cd = 0 }};"
                f" setTarget('{MATE}'); enemy('{FOE}', {{ name = 'Foe', class = 'MAGE' }}); plate('{FOE}')")
    return lua


def put(lua, spell, seconds, guid=FOE):
    """An aura cast on him that the client saw: its id."""
    return lua.eval(f"(function() local id = aura('{guid}', {spell}, nil, 'HARMFUL', {seconds});"
                    f" auraEvent('{guid}', {{ id }}); step(); return id end)()")


def take(lua, aid, after, guid=FOE):
    lua.execute(f"step({after}); removeAura('{guid}', {aid}); auraEvent('{guid}', nil, {{ {aid} }}); step()")


def shown(lua, path):
    return lua.eval(f"({path} and {path}:IsShown()) and true or false")


class Holds(unittest.TestCase):
    def test_the_strongest_hold_shows_with_its_time_and_goes_with_its_aura(self):
        lua = ready()
        put(lua, 339, 10)  # no mechanic in the data: nothing
        self.assertFalse(shown(lua, "row(1).hold"))
        lua.execute("spells[122] = { mechanic = 7 }")
        nova = put(lua, 122, 8)
        self.assertTrue(shown(lua, "row(1).hold"))
        self.assertEqual(lua.eval("row(1).hold.tex.texture"), "Icon122")
        poly = put(lua, POLY, 8)
        self.assertEqual(lua.eval("row(1).hold.tex.texture"), f"Icon{POLY}")  # polymorph over a root
        self.assertEqual(lua.eval("row(1).hold.cd.cdDuration"), 8)
        take(lua, poly, 2)
        self.assertEqual(lua.eval("row(1).hold.tex.texture"), "Icon122")
        take(lua, nova, 0)
        self.assertFalse(shown(lua, "row(1).hold"))

    def test_a_hold_already_on_him_when_he_comes_into_view_shows_and_counts_for_no_returns(self):
        lua = ready()
        lua.execute(f"units['{FOE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', false);"
                    f" aura('{FOE}', {STUN}, nil, 'HARMFUL', 4); units['{FOE}'].visible = true;"
                    f" fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', true); step()")
        self.assertTrue(shown(lua, "row(1).hold"))
        self.assertFalse(shown(lua, "row(1).drs[1]"))


class Returns(unittest.TestCase):
    def test_an_unproven_rule_shows_nothing_and_shortens_nothing(self):
        """The player, 2026-11-30: "I dont want ANY guessing to happen"."""
        lua = ready()
        one = put(lua, STUN, 4)
        take(lua, one, 4)
        two = put(lua, STUN, 4)
        self.assertFalse(shown(lua, "row(1).drs[1]"))
        self.assertEqual(lua.eval("row(1).hold.cd.cdDuration"), 4)  # the game's own time
        take(lua, two, 2)
        self.assertIn("dr Foe Spell1833 (1833) after Spell1833 (1833) 2: 2.0 of 4.0 s",
                      lua.eval("table.concat(AutoPVPDB.arenaLog[1].log, '|')"))

    def test_a_proven_rule_shortens_each_hold_and_its_window_closes_15_s_after_the_last(self):
        lua = load(f"AutoPVPDB = {{ shares = {{ ['Spell{STUN}|Spell{STUN}'] = {{ 2, 0 }} }} }}", setup="partySize = 1")
        lua.execute("eventLag = 0")  # exact times: GetTime() reads no later during events (wowkit)
        lua.execute(f"unit('{MATE}', {{ name = 'Mate', player = true, inGroup = true }}); enter('Blood Ring', true);"
                    f" spells[{STUN}] = {{ mechanic = 12 }}; setTarget('{MATE}'); enemy('{FOE}', {{ name = 'Foe' }}); plate('{FOE}')")
        one = put(lua, STUN, 4)
        self.assertEqual(lua.eval("row(1).drs[1].text.text"), "|cff59ff72½|r")
        take(lua, one, 4)
        two = put(lua, STUN, 4)
        self.assertEqual(lua.eval("row(1).hold.cd.cdDuration"), 2)
        self.assertEqual(lua.eval("row(1).drs[1].text.text"), "|cffffd100¼|r")
        take(lua, two, 2)
        lua.execute("step(14)")
        self.assertTrue(shown(lua, "row(1).drs[1]"))
        lua.execute("step(1.1)")
        self.assertFalse(shown(lua, "row(1).drs[1]"))
        put(lua, STUN, 4)
        self.assertEqual(lua.eval("row(1).hold.cd.cdDuration"), 4)  # a new window: full

    def test_the_play_settles_the_rule_both_ways(self):
        lua = ready()
        for _ in range(2):  # second stuns that ran half: the rule holds here
            a = put(lua, STUN, 4)
            take(lua, a, 4)
            b = put(lua, STUN, 4)
            take(lua, b, 2)
            lua.execute("step(16)")
        self.assertEqual(lua.eval(f"AutoPVPDB.shares['Spell{STUN}|Spell{STUN}'][1]"), 2)
        a = put(lua, STUN, 4)
        self.assertEqual(lua.eval("row(1).drs[1].text.text"), "|cff59ff72½|r")  # no "~" now
        take(lua, a, 4)
        lua.execute("step(16)")
        for _ in range(2):  # fears that ran full though they should have been halved
            a = put(lua, SCREAM, 8)
            take(lua, a, 8)
            b = put(lua, SCREAM, 8)
            take(lua, b, 8)
            lua.execute("step(16)")
        self.assertEqual(lua.eval(f"AutoPVPDB.shares['Spell{SCREAM}|Spell{SCREAM}'][2]"), 2)
        put(lua, SCREAM, 8)
        put(lua, SCREAM, 8)
        self.assertEqual(lua.eval("row(1).hold.cd.cdDuration"), 8)  # no returns for fear here
        self.assertFalse(shown(lua, "row(1).drs[1]"))
        again = load(f"AutoPVPDB = {{ shares = {{ ['Spell{STUN}|Spell{STUN}'] = {{ 2, 0 }} }} }}")
        self.assertEqual(again.eval(f"AutoPVPDB.shares['Spell{STUN}|Spell{STUN}'][1]"), 2)  # kept across logins

    def test_a_stun_run_whole_after_another_is_learned_apart_and_its_own_chain_shows(self):
        """The 2026-12 match logs: a stun after a stun ran its full 5 s, other stuns
        half, so one rule for every stun could never be proven. Each pair of spells
        is learned: Kidney Shot after Cheap Shot runs whole, after Kidney Shot half.
        Fails on 5fa4ea2, which learned one rule per kind."""
        lua = ready()
        cheap, kidney = STUN, 408
        lua.execute(f"spells[{kidney}] = {{ mechanic = 12 }}")
        for _ in range(2):
            a = put(lua, cheap, 4)
            take(lua, a, 4)
            b = put(lua, kidney, 6)
            take(lua, b, 6)  # whole: Cheap Shot shortens it not
            lua.execute("step(16)")
        self.assertEqual(lua.eval(f"AutoPVPDB.shares['Spell{cheap}|Spell{kidney}'][2]"), 2)
        for _ in range(2):
            a = put(lua, cheap, 4)
            take(lua, a, 4)
            b = put(lua, kidney, 6)
            take(lua, b, 6)
            c = put(lua, kidney, 6)
            take(lua, c, 3)  # half after Kidney Shot
            lua.execute("step(16)")
        self.assertEqual(lua.eval(f"AutoPVPDB.shares['Spell{kidney}|Spell{kidney}'][1]"), 2)
        put(lua, cheap, 4)
        put(lua, kidney, 6)
        self.assertEqual(lua.eval("row(1).hold.cd.cdDuration"), 6)  # the first of its own chain: whole
        self.assertEqual(lua.eval("row(1).drs[1].tex.texture"), f"Icon{kidney}")
        self.assertEqual(lua.eval("row(1).drs[1].text.text"), "|cff59ff72½|r")  # the next Kidney Shot
        self.assertFalse(shown(lua, "row(1).drs[2]"))  # Cheap Shot's own pair: unproven

    def test_a_hold_his_trinket_ended_votes_nothing(self):
        lua = ready()
        a = put(lua, STUN, 4)
        take(lua, a, 4)
        b = put(lua, STUN, 4)
        lua.execute(f"step(1); fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', nil, 52317)")
        take(lua, b, 0.5)  # 1.5 of 4 s: the trinket's time, not the server's rule
        self.assertIsNone(lua.eval(f"AutoPVPDB.shares['Spell{STUN}|Spell{STUN}']"))


class Cooldowns(unittest.TestCase):
    def cast(self, lua, spell):
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', nil, {spell}); step()")

    def test_big_cooldowns_and_interrupts_fill_the_lane_newest_first_and_leave_when_ready(self):
        lua = ready()
        lua.execute("eventLag = 0")  # exact times: GetTime() reads no later during events (wowkit)
        self.cast(lua, BUFF)
        self.cast(lua, 2139)
        self.assertFalse(shown(lua, "row(1).lane[1]"))
        self.cast(lua, BLINK)
        lua.execute("step(1)")
        self.cast(lua, KICK)
        self.assertEqual(lua.eval("row(1).lane[1].tex.texture"), f"Icon{KICK}")
        self.assertEqual(lua.eval("row(1).lane[1].cd.cdDuration"), 10)
        self.assertEqual(lua.eval("row(1).lane[2].tex.texture"), f"Icon{BLINK}")
        # A cast covers the lane while it runs.
        lua.execute(f"units['{FOE}'].cast = {{ name = 'Frostbolt', icon = 'x', from = now, to = now + 2 }};"
                    f" fireGUID('UNIT_SPELLCAST_START', '{FOE}'); step()")
        self.assertFalse(shown(lua, "row(1).lane[1]"))
        lua.execute(f"units['{FOE}'].cast = nil; fireGUID('UNIT_SPELLCAST_STOP', '{FOE}'); step()")
        self.assertTrue(shown(lua, "row(1).lane[1]"))
        lua.execute("step(10)")
        self.assertEqual(lua.eval("row(1).lane[1].tex.texture"), f"Icon{BLINK}")
        self.assertFalse(shown(lua, "row(1).lane[2]"))
        lua.execute("step(5)")
        self.assertFalse(shown(lua, "row(1).lane[1]"))

    def test_the_trinket_and_racial_keep_their_own_icons(self):
        lua = ready()
        lua.execute("spells[52317] = { cd = 180000 }; spells[20600] = { cd = 180000 }")
        self.cast(lua, 52317)
        self.cast(lua, 20600)
        self.assertFalse(shown(lua, "row(1).lane[1]"))


# The client's data as octowow.st/db gives it (2026-12-07): aura codes 39 school
# immunity (mask 1 physical, 126 all magic), 87 damage taken, 49 dodge, 47 parry, 12 stun.
ICE_BLOCK = "{ mechanic = 13, auras = { 12, 39, 39 }, misc = { 0, 1, 126 }, ms = 10000 }"
BOP = "{ mechanic = 25, auras = { 39, 25 }, misc = { 1, 0 }, ms = 10000 }"
EVASION = "{ auras = { 49 }, points = { 50 }, ms = 15000 }"
SHIELD_WALL = "{ auras = { 87 }, points = { -75 }, misc = { 127 }, ms = 10000 }"


def buff(lua, spell, seconds, guid=FOE):
    """A buff he cast that the client saw: its id."""
    return lua.eval(f"(function() local id = aura('{guid}', {spell}, nil, nil, {seconds});"
                    f" auraEvent('{guid}', {{ id }}); step(); return id end)()")


class Defensives(unittest.TestCase):
    def test_a_defensive_shows_after_his_health_beside_his_crowd_control(self):
        """The player's pick, 2026-12-07: "[Polymorph 4]  Skeng  82%  [Ice Block 7]".
        Ice Block is "frozen" in the data, a root here: it held him as one before."""
        lua = ready()
        lua.execute(f"spells[11958] = {ICE_BLOCK}")
        block = buff(lua, 11958, 10)
        self.assertFalse(shown(lua, "row(1).hold"))
        self.assertTrue(shown(lua, "row(1).guard"))
        self.assertEqual(lua.eval("row(1).guard.tex.texture"), "Icon11958")
        self.assertEqual(lua.eval("row(1).guard.cd.cdDuration"), 10)
        self.assertEqual(lua.eval("select(2, row(1).guard:GetPoint()) == row(1).status"), True)
        put(lua, POLY, 8)
        self.assertEqual(lua.eval("row(1).hold.tex.texture"), f"Icon{POLY}")
        self.assertTrue(shown(lua, "row(1).guard"))
        take(lua, block, 3)
        self.assertFalse(shown(lua, "row(1).guard"))
        self.assertTrue(shown(lua, "row(1).hold"))

    def test_only_a_big_timed_buff_counts_and_a_debuff_never(self):
        lua = ready()
        lua.execute(f"spells[5277] = {EVASION}; spells[2651] = {{ auras = {{ 113, 49 }}, points = {{ -21, 10 }}, ms = 15000 }};"
                    " spells[71] = { auras = { 87 }, points = { -10 }, misc = { 127 } };"  # a stance: no time
                    " spells[6346] = { auras = { 77 }, misc = { 5 }, ms = 600000 };"  # Fear Ward
                    " spells[710] = { mechanic = 18, auras = { 39 }, misc = { 127 }, ms = 20000 }")  # Banish: a debuff
        for spell in (2651, 71, 6346):
            buff(lua, spell, 15)
            self.assertFalse(shown(lua, "row(1).guard"), spell)
        put(lua, 710, 20)
        self.assertFalse(shown(lua, "row(1).guard"))
        self.assertEqual(lua.eval("row(1).hold.tex.texture"), "Icon710")
        buff(lua, 5277, 15)
        self.assertEqual(lua.eval("row(1).guard.tex.texture"), "Icon5277")

    def test_an_immunity_shows_over_a_cut_and_a_cut_over_dodging(self):
        lua = ready()
        lua.execute(f"spells[5277] = {EVASION}; spells[871] = {SHIELD_WALL}; spells[10278] = {BOP}")
        evasion = buff(lua, 5277, 15)
        self.assertEqual(lua.eval("row(1).guard.tex.texture"), "Icon5277")
        wall = buff(lua, 871, 10)
        self.assertEqual(lua.eval("row(1).guard.tex.texture"), "Icon871")
        bop = buff(lua, 10278, 10)
        self.assertEqual(lua.eval("row(1).guard.tex.texture"), "Icon10278")
        take(lua, bop, 1)
        self.assertEqual(lua.eval("row(1).guard.tex.texture"), "Icon871")
        take(lua, wall, 1)
        take(lua, evasion, 1)
        self.assertFalse(shown(lua, "row(1).guard"))

    def test_one_up_before_he_came_into_view_shows_no_time(self):
        """Its cast unseen (no caster), when it started is not known: no guessing."""
        lua = ready()
        lua.execute(f"spells[5277] = {EVASION}; units['{FOE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', false);"
                    f" local id = aura('{FOE}', 5277); local a = units['{FOE}'].auras[#units['{FOE}'].auras];"
                    " a.expirationTime, a.duration = now + 15, 15;"  # the client's own guess: now + its base time
                    f" units['{FOE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', true); step()")
        self.assertTrue(shown(lua, "row(1).guard"))
        self.assertIsNone(lua.eval("row(1).guard.cd.cdDuration"))

    def test_one_whose_time_runs_out_out_of_view_goes_at_its_end(self):
        lua = ready()
        lua.execute(f"spells[5277] = {EVASION}")
        buff(lua, 5277, 15)
        lua.execute(f"units['{FOE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', false); step(10)")
        self.assertTrue(shown(lua, "row(1).guard"))
        lua.execute("step(5.1)")
        self.assertFalse(shown(lua, "row(1).guard"))
        self.assertIsNone(lua.eval(f"__addon_ns.Track.byGUID['{FOE}'].guardWake"))

    def test_switched_off_no_defensive_is_followed(self):
        lua = ready()
        lua.execute(f"spells[5277] = {EVASION}; settingsWindow.tick('AutoPVP_arena_parts', 'Defensives', false)")
        buff(lua, 5277, 15)
        self.assertFalse(shown(lua, "row(1).guard"))
        self.assertIsNone(lua.eval(f"__addon_ns.Track.byGUID['{FOE}'].guards"))
        lua.execute("settingsWindow.tick('AutoPVP_arena_parts', 'Defensives', true)")
        buff(lua, 5277, 15)
        self.assertTrue(shown(lua, "row(1).guard"))


class Switches(unittest.TestCase):
    def test_the_power_bar_and_the_cooldown_lane_switched_off_follow_nothing(self):
        """Each switch stops its work too, not only its frame (CLAUDE.md)."""
        lua = ready()
        power = "(function() for _, w in ipairs(widgets) do if w:IsGUIDEventRegistered('UNIT_POWER_UPDATE') then return true end end return false end)()"
        self.assertTrue(lua.eval(power))
        lua.execute("AutoPVPDB.places.arena.power = false; AutoPVPDB.places.arena.cooldowns = false; __addon_ns.Apply(); step()")
        self.assertFalse(lua.eval(power))
        timers = lua.eval("liveTimers()")
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', nil, {KICK}); step()")
        self.assertFalse(shown(lua, "row(1).lane[1]"))
        self.assertEqual(lua.eval("liveTimers()"), timers)  # no cooldown to wake for


class Aim(unittest.TestCase):
    def test_whom_he_targets_shows_on_his_row_and_the_title_counts_those_on_you(self):
        lua = ready()
        lua.execute(f"units['{FOE}'].target = me.guid; fireGUID('UNIT_TARGET', '{FOE}'); step()")
        self.assertEqual(lua.eval("row(1).aim.text"), "|cffff3030> YOU|r")
        self.assertIn("1 on you", lua.eval("AutoPVP_Enemies.title.text"))
        lua.execute(f"units['{MATE}'].class = 'PRIEST'; units['{FOE}'].target = '{MATE}'; fireGUID('UNIT_TARGET', '{FOE}'); step()")
        self.assertEqual(lua.eval("row(1).aim.text"), "> |cff7f7f7fMate|r")
        self.assertNotIn("on you", lua.eval("AutoPVP_Enemies.title.text"))
        lua.execute(f"units['{FOE}'].target = nil; fireGUID('UNIT_TARGET', '{FOE}'); step()")
        self.assertEqual(lua.eval("row(1).aim.text"), "")

    def test_the_preview_shows_every_part_of_a_row(self):
        lua = load(SAVED, setup="partySize = 2")
        lua.execute("__addon_ns.Preview('arena'); step()")
        self.assertTrue(shown(lua, "row(1).hold"))
        self.assertEqual(lua.eval("row(1).guard.tex.texture"), "Icon871")  # Shield Wall's own icon
        self.assertTrue(shown(lua, "row(1).guard"))
        self.assertTrue(shown(lua, "row(1).lane[1]"))
        self.assertEqual(lua.eval("row(1).drs[1].text.text"), "|cff59ff72½|r")
        self.assertEqual(lua.eval("row(2).aim.text"), "|cffff3030> YOU|r")
        lua.execute("__addon_ns.Preview(nil); step()")
        self.assertFalse(lua.eval("AutoPVP_Enemies:IsShown()"))



class Keys(unittest.TestCase):
    def test_a_key_targets_or_focuses_enemy_n_and_a_blank_slot_does_nothing(self):
        lua = ready()
        lua.execute("log = {}; AutoPVP.Bind(1); AutoPVP.Bind(1, true); AutoPVP.Bind(2); AutoPVP.Bind(9)")
        self.assertTrue(lua.eval("said('target:Foe')"))
        self.assertTrue(lua.eval("said('focus:Foe')"))
        self.assertEqual(lua.eval("count('target:')"), 1)
        self.assertEqual(lua.eval("BINDING_NAME_AUTOPVP_FOCUS3"), "Focus enemy 3")


    def test_shift_click_tells_your_team_his_name_and_class_in_battleground_chat(self):
        """The player, 2026-11-30: "shift click my enemyframes to announce the name and class to BG chat"."""
        lua = ready()
        lua.execute(f"units['{FOE}'].name = 'Leuka-NZ'; __addon_ns.Track.list[1].name = 'Leuka-NZ';"
                    " __addon_ns.Track.list[1].class = 'PALADIN'; log = {}; shift = true; row(1):Click('LeftButton'); shift = false")
        self.assertTrue(lua.eval("said('say:BATTLEGROUND:Leuka %(Paladin%)')"))
        self.assertFalse(lua.eval("said('target:')"))  # the shift-click does not target
        lua.execute("log = {}; shift = true; row(2):Click('LeftButton'); shift = false")
        self.assertFalse(lua.eval("said('say:')"))  # a slot nobody has filled says nothing
        preview = load(SAVED, setup="partySize = 1")
        preview.execute("__addon_ns.Preview('arena'); step(); log = {}; shift = true; row(1):Click('LeftButton')")
        self.assertFalse(preview.eval("said('say:')"))  # a sample is no enemy to call out
        self.assertTrue(preview.eval("heard('Brightblade %(Warrior%)') ~= nil"))


if __name__ == "__main__":
    unittest.main()
