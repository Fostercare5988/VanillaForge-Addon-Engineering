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
        self.assertIn("dr Foe stun 2: 2.0 of 4.0 s", lua.eval("table.concat(AutoPVPDB.arenaLog[1].log, '|')"))

    def test_a_proven_rule_shortens_each_hold_and_its_window_closes_15_s_after_the_last(self):
        lua = load("AutoPVPDB = { dr = { stun = { 2, 0 } } }", setup="partySize = 1")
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
        self.assertEqual(lua.eval("AutoPVPDB.dr.stun[1]"), 2)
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
        self.assertEqual(lua.eval("AutoPVPDB.dr.fear[2]"), 2)
        put(lua, SCREAM, 8)
        put(lua, SCREAM, 8)
        self.assertEqual(lua.eval("row(1).hold.cd.cdDuration"), 8)  # no returns for fear here
        self.assertFalse(shown(lua, "row(1).drs[1]"))
        again = load("AutoPVPDB = { dr = { stun = { 2, 0 } } }")
        self.assertEqual(again.eval("AutoPVPDB.dr.stun[1]"), 2)  # kept across logins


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
