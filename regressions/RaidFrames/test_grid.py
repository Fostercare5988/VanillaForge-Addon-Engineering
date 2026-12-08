"""The grid (spec R1-R4, R6, 4.7 "Raid"; 1.1.0 the clean grid): a roster change
rebuilds only changed buttons; range from UNIT_IN_RANGE_UPDATE; the health text
under the name only when its number changes, as missing, percent or none; a
power bar for mana users unless the page says otherwise; aggro from every enemy
in view (your target and the nameplates); unit events only for the shown members.
"""
import unittest
from fr_env import load, in_party, in_raid


class Roster(unittest.TestCase):
    def test_solo_shows_nothing(self):
        lua = load()
        self.assertFalse(lua.eval("grid():IsShown()"))
        self.assertIsNone(lua.eval("btn(1, 1)"), "no button is made before a member needs it")

    def test_a_party_is_one_column_with_you_first(self):
        lua = in_party()
        self.assertEqual([lua.eval(f"shown(1, {k})") for k in (1, 2, 3, 4)], ["Claude", "Ann", "Bob", None])
        self.assertTrue(lua.eval("grid():IsShown()"))
        self.assertEqual(lua.eval("btn(1, 2):GetAttribute('unit')"), "party1")
        self.assertEqual(lua.eval("btn(1, 2):GetAttribute('type1')"), "target")
        self.assertEqual(lua.eval("btn(1, 2):GetAttribute('type2')"), "menu")
        self.assertEqual(lua.eval("grid():GetWidth()"), 58)
        self.assertEqual(lua.eval("grid():GetHeight()"), 3 * 35 + 2 * 3)

    def test_raid_groups_are_columns(self):
        lua = in_raid(load(), [("Claude", "ROGUE", 1), ("Ann", "PRIEST", 3), ("Bob", "MAGE", 1)])
        self.assertEqual(lua.eval("shown(1, 1)"), "Claude")
        self.assertEqual(lua.eval("shown(1, 2)"), "Bob")
        self.assertEqual(lua.eval("shown(3, 1)"), "Ann")
        self.assertEqual(lua.eval("(select(4, btn(3, 1):GetPoint()))"), 2 * (58 + 3))
        self.assertEqual(lua.eval("(select(5, btn(1, 2):GetPoint()))"), -(35 + 3))
        self.assertEqual(lua.eval("grid():GetWidth()"), 3 * 61 - 3,
                         "as wide as the last group in use (review 2026-11-18): the handle covers no empty columns")

    def test_a_pass_with_nothing_changed_registers_and_lays_out_nothing(self):
        # Review 2026-11-18: /lag in Arathi Basin named the roster pass the
        # largest maker of garbage and CPU of all addons (1.40 KB/s, 1.37 ms/s).
        lua = in_raid(load(), [("Claude", "ROGUE", 1), ("Ann", "PRIEST", 2), ("Bob", "MAGE", 1)])
        lua.execute("""
            local rue, scale, point = Widget.RegisterUnitEvent, Widget.SetScale, Widget.SetPoint
            function Widget:RegisterUnitEvent(...) calls.RUE = (calls.RUE or 0) + 1; return rue(self, ...) end
            function Widget:SetScale(s) calls.Scale = (calls.Scale or 0) + 1; return scale(self, s) end
            function Widget:SetPoint(...) calls.Point = (calls.Point or 0) + 1; return point(self, ...) end
            fire('GROUP_ROSTER_UPDATE'); runTimers()
        """)
        self.assertEqual(lua.eval("count('RUE')"), 0)
        self.assertEqual(lua.eval("count('Scale') + count('Point')"), 0)
        lua.execute("member('raid4', 'Cid', 'DRUID'); raid[4] = { group = 2 }; fire('GROUP_ROSTER_UPDATE'); runTimers()")
        self.assertEqual(lua.eval("unitsOf('UNIT_HEALTH')"), "raid1,raid2,raid3,raid4", "a new member is listened to")
        lua.execute("settingsWindow.use('RaidFrames_raid_aggro', 'OFF')")
        self.assertIsNone(lua.eval("grid().events.UNIT_TARGET"), "a page row registers again")

    def test_a_roster_change_rebuilds_only_the_changed_buttons(self):
        lua = in_party()
        lua.execute("calls.UnitInRange = 0; joinParty('Ann', 'Bob', 'Cid')")
        self.assertEqual(lua.eval("count('UnitInRange')"), 1, "only Cid's button was drawn again")
        self.assertEqual(lua.eval("shown(1, 4)"), "Cid")
        lua.execute("joinParty('Ann')")
        self.assertEqual([lua.eval(f"shown(1, {k})") for k in (1, 2, 3, 4)], ["Claude", "Ann", None, None])
        self.assertIsNone(lua.eval("btn(1, 3):GetAttribute('unit')"))

    def test_one_roster_event_is_one_pass_at_once(self):
        # GROUP_ROSTER_UPDATE comes once per frame (ClassicAPI): no timer in between.
        lua = in_party()
        lua.execute("calls.UnitInRange = 0; party = { 'Ann', 'Bob', 'Cid' }; member('party3', 'Cid', 'MAGE')")
        lua.execute("fire('GROUP_ROSTER_UPDATE')")
        self.assertEqual(lua.eval("shown(1, 4)"), "Cid")
        self.assertEqual(lua.eval("count('UnitInRange')"), 1)
        self.assertEqual(lua.eval("#timers"), 0, "no timer left for the roster")

    def test_the_old_roster_events_are_not_listened_to(self):
        lua = in_party()
        lua.execute("party = { 'Ann' }; fire('PARTY_MEMBERS_CHANGED'); fire('RAID_ROSTER_UPDATE'); runTimers()")
        self.assertEqual(lua.eval("shown(1, 3)"), "Bob", "only GROUP_ROSTER_UPDATE draws the roster")

    def test_a_burst_of_leader_and_loading_events_is_one_pass(self):
        lua = in_party()
        lua.execute("calls.UnitInRange = 0; members.player.leader = true")
        lua.execute("for i = 1, 5 do fire('PARTY_LEADER_CHANGED'); fire('PLAYER_ENTERING_WORLD') end")
        self.assertFalse(lua.eval("btn(1, 1).crown:IsShown()"), "the pass waits for the next frame")
        lua.execute("runTimers()")
        self.assertTrue(lua.eval("btn(1, 1).crown:IsShown()"))

    def test_class_colour_from_the_roster_or_the_player_cache(self):
        lua = in_raid(load(), [("Claude", "ROGUE", 1), ("Ann", "PRIEST", 1)])
        self.assertEqual(lua.eval("btn(1, 2).health.c.name"), "PRIEST")
        lua = load()
        lua.execute("known.Ann = 'DRUID'; party = { 'Ann' }; members.party1 = { name = 'Ann', online = true, hp = 1, max = 1 }")
        lua.execute("fire('GROUP_ROSTER_UPDATE'); runTimers()")
        self.assertEqual(lua.eval("btn(1, 2).health.c.name"), "DRUID")

    def test_the_crown_on_the_leader(self):
        lua = load()
        lua.execute("members.player.leader = true")
        lua.execute("joinParty('Ann')")
        self.assertTrue(lua.eval("btn(1, 1).crown:IsShown()"))
        self.assertFalse(lua.eval("btn(1, 2).crown:IsShown()"))
        lua.execute("members.player.leader = nil; members.party1.leader = true; fire('PARTY_LEADER_CHANGED'); runTimers()")
        self.assertFalse(lua.eval("btn(1, 1).crown:IsShown()"))
        self.assertTrue(lua.eval("btn(1, 2).crown:IsShown()"))


def forty(zone="Alterac Valley", kind="pvp"):
    """Forty in a raid, a long buff of yours on each, then into `zone`; the kit's
    own garbage made quiet (fr_env quietKit)."""
    lua = load()
    lua.execute("""
        quietKit()
        raid = {}
        for i = 1, 40 do
            member('raid' .. i, 'P' .. i, i % 2 == 0 and 'PRIEST' or 'WARRIOR', { power = i % 2 == 0 and 0 or 1 })
            raid[i] = { group = math.floor((i - 1) / 5) + 1 }; inRange['raid' .. i] = true
            if i % 4 > 0 then aura('raid' .. i, 'HELPFUL', { icon = 'fort', id = 1244, source = 'player', duration = 1800 }) end
        end
        spellFx[1244] = { { 29, 54, 2 } }
        members.raid1 = members.player; members.player.name = 'Claude'
        fire('GROUP_ROSTER_UPDATE'); runTimers()
    """)
    lua.execute(f"where({zone!r}, {kind!r})")
    return lua


class Garbage(unittest.TestCase):
    """/lag, 2026-12-08: the roster pass made 0.74 KB/s, 85% of all our addons'
    garbage. Lua 5.0 collects in one full pass, so every byte brings a stutter
    nearer. Each of these makes none once warm (the first run may make a string
    or a record that is then kept)."""

    def test_a_roster_pass_with_nothing_changed(self):
        lua = forty()
        self.assertEqual(lua.eval("garbage(function() fire('GROUP_ROSTER_UPDATE') end)"), 0)
        self.assertEqual(lua.eval("garbage(function() fire('PARTY_LEADER_CHANGED'); runTimers() end)"), 0,
                         "the next-frame pass (Grid.lua Soon)")

    def test_members_leaving_coming_back_and_moving(self):
        lua = forty()
        self.assertEqual(lua.eval("""garbage(function()
            local row = raid[40]
            raid[40] = nil; fire('GROUP_ROSTER_UPDATE')
            raid[40] = row; fire('GROUP_ROSTER_UPDATE')
        end)"""), 0, "the lookups keep their entries: no table built again")
        self.assertEqual(lua.eval("""garbage(function()
            raid[12].group = 8; raid[40].group = 3; fire('GROUP_ROSTER_UPDATE')
            raid[12].group = 3; raid[40].group = 8; fire('GROUP_ROSTER_UPDATE')
        end)"""), 0)

    def test_a_new_place_and_a_page_row(self):
        lua = forty()
        self.assertEqual(lua.eval("""garbage(function()
            place.name, place.kind, place.text = 'Kalimdor', 'none', 'Orgrimmar'
            fire('ZONE_CHANGED_NEW_AREA'); runTimers()
            place.name, place.kind, place.text = 'Alterac Valley', 'pvp', 'Alterac Valley'
            fire('ZONE_CHANGED_NEW_AREA'); runTimers()
        end)"""), 0, "every member drawn again, nothing hidden and rebuilt")
        self.assertEqual(lua.eval("btn(8, 5):GetAttribute('unit')"), "raid40")
        self.assertEqual(lua.eval("""garbage(function()
            settingsWindow.use('RaidFrames_av_width', 51); settingsWindow.use('RaidFrames_av_width', 50)
        end)"""), 0)

    def test_combat_health_marks_and_attackers(self):
        lua = forty("Kalimdor", "none")
        self.assertTrue(lua.eval("btn(1, 4).missIcon:IsShown()"), "the raid page shows missing buffs")
        self.assertEqual(lua.eval("garbage(function() combat(true); combat(false) end)"), 0)
        self.assertTrue(lua.eval("btn(1, 4).missIcon:IsShown()"))
        # A collection between runs, as in play: a text made anew each change would be
        # about 16 KB over these 300; the test VM's own stack costs stay under 1 KB a run.
        for mode in ("MISSING", "PERCENT"):
            lua.execute(f"settingsWindow.use('RaidFrames_raid_healthText', '{mode}')")
            self.assertLess(lua.eval("""strictGarbage(function()
                for hp = 10, 3000, 10 do members.raid5.hp = hp; fire('UNIT_HEALTH', 'raid5') end
            end, 3)"""), 1024, mode + ": each health text made once and kept")
        self.assertEqual(lua.eval("btn(1, 5).hp.text"), "", "full health")
        lua.execute("members.raid5.hp = 1500; fire('UNIT_HEALTH', 'raid5')")
        self.assertEqual(lua.eval("btn(1, 5).hp.text"), "50%")
        self.assertEqual(lua.eval("""garbage(function()
            marks.raid3 = 4; fire('RAID_TARGET_UPDATE'); marks.raid3 = nil; fire('RAID_TARGET_UPDATE')
        end)"""), 0)
        lua.execute("plate(1, 'Ogre', 'raid2')")
        self.assertEqual(lua.eval("garbage(function() retarget(1, 'raid3'); retarget(1, 'raid2') end)"), 0)


class Events(unittest.TestCase):
    def test_unit_events_only_for_the_shown_members(self):
        lua = in_party()
        for e in ("UNIT_HEALTH", "UNIT_AURA_DELTA", "UNIT_IN_RANGE_UPDATE", "UNIT_POWER_UPDATE"):
            self.assertEqual(lua.eval(f"unitsOf({e!r})"), "player,party1,party2", e)
        lua.execute("joinParty()")
        self.assertIsNone(lua.eval("unitsOf('UNIT_HEALTH')"), "solo: no unit events")

    def test_at_rest_solo_only_the_roster_events(self):
        lua = load()
        self.assertEqual(lua.eval("listening(grid())"), "GROUP_ROSTER_UPDATE,PLAYER_ENTERING_WORLD,ZONE_CHANGED_NEW_AREA")
        self.assertEqual(lua.eval("liveTimers and liveTimers() or #timers"), 0)
        self.assertIsNone(lua.eval("(function() for _, w in ipairs(widgets) do "
                                   "if w.scripts.OnUpdate then return tostring(w.name) end end end)()"),
                          "no frame of ours runs a script every frame")

    def test_an_event_of_one_member_draws_only_that_member(self):
        lua = in_party()
        lua.execute("calls.SetText = 0; members.party1.hp = 2000; fire('UNIT_HEALTH', 'party1')")
        self.assertEqual(lua.eval("btn(1, 2).hp.text"), "-1.0K")
        self.assertEqual(lua.eval("count('SetText')"), 1)


class Health(unittest.TestCase):
    def test_missing_health_and_full(self):
        lua = in_party()
        self.assertEqual(lua.eval("btn(1, 2).hp.text"), "")
        lua.execute("members.party1.hp = 2950; fire('UNIT_HEALTH', 'party1')")
        self.assertEqual(lua.eval("btn(1, 2).hp.text"), "-50")
        self.assertEqual(lua.eval("btn(1, 2).health:GetValue()"), 2950)

    def test_the_text_is_built_only_when_the_number_changes(self):
        lua = in_party()
        lua.execute("members.party1.hp = 1000; fire('UNIT_HEALTH', 'party1'); calls.AbbreviateNumbers = 0")
        lua.execute("fire('UNIT_HEALTH', 'party1'); fire('UNIT_MAXHEALTH', 'party1')")
        self.assertEqual(lua.eval("count('AbbreviateNumbers')"), 0)

    def test_the_name_centred_and_the_health_under_it(self):
        lua = in_party()
        self.assertEqual(lua.eval("(select(1, btn(1, 2).nameText:GetPoint()))"), "BOTTOM")
        self.assertEqual(lua.eval("(select(3, btn(1, 2).nameText:GetPoint()))"), "CENTER")
        self.assertEqual(lua.eval("(select(1, btn(1, 2).hp:GetPoint()))"), "TOP")
        self.assertEqual(lua.eval("btn(1, 2).nameText.fontSize"), 10)
        lua.execute("settingsWindow.use('RaidFrames_party_textSize', 12)")
        self.assertEqual(lua.eval("btn(1, 2).nameText.fontSize"), 12)
        self.assertEqual(lua.eval("btn(1, 2).hp.fontSize"), 11)

    def test_health_as_percent_or_none(self):
        lua = in_party()
        lua.execute("members.party1.hp = 2550; fire('UNIT_HEALTH', 'party1')")
        self.assertEqual(lua.eval("btn(1, 2).hp.text"), "-450")
        lua.execute("settingsWindow.use('RaidFrames_party_healthText', 'PERCENT')")
        self.assertEqual(lua.eval("btn(1, 2).hp.text"), "85%")
        lua.execute("members.party1.hp = 3000; fire('UNIT_HEALTH', 'party1')")
        self.assertEqual(lua.eval("btn(1, 2).hp.text"), "", "nothing at full health")
        lua.execute("settingsWindow.use('RaidFrames_party_healthText', 'NONE')")
        lua.execute("members.party1.hp = 10; fire('UNIT_HEALTH', 'party1')")
        self.assertEqual(lua.eval("btn(1, 2).hp.text"), "")
        lua.execute("members.party1.dead = true; fire('UNIT_HEALTH', 'party1')")
        self.assertIn("Dead", lua.eval("btn(1, 2).hp.text"), "a state shows with None too")

    def test_dead_ghost_and_offline(self):
        lua = in_party()
        lua.execute("members.party1.dead = true; fire('UNIT_HEALTH', 'party1')")
        self.assertIn("Dead", lua.eval("btn(1, 2).hp.text"))
        lua.execute("members.party1.dead = nil; members.party1.ghost = true; fire('UNIT_HEALTH', 'party1')")
        self.assertIn("Ghost", lua.eval("btn(1, 2).hp.text"))
        lua.execute("members.party2.online = false; fire('UNIT_CONNECTION', 'party2')")
        self.assertIn("Off", lua.eval("btn(1, 3).hp.text"))
        self.assertEqual(lua.eval("btn(1, 3):GetAlpha()"), 0.4)

    def test_a_resurrection_on_its_way(self):
        # Grid2 and VuhDo show it (### UnitHasIncomingResurrection, INCOMING_RESURRECT_CHANGED).
        lua = in_party()
        self.assertIn("player,party1,party2", lua.eval("unitsOf('INCOMING_RESURRECT_CHANGED')"))
        lua.execute("members.party1.dead = true; fire('UNIT_HEALTH', 'party1')")
        lua.execute("members.party1.res = true; fire('INCOMING_RESURRECT_CHANGED', 'party1')")
        self.assertIn("Res", lua.eval("btn(1, 2).hp.text"))
        lua.execute("members.party1.res = nil; fire('INCOMING_RESURRECT_CHANGED', 'party1')")
        self.assertIn("Dead", lua.eval("btn(1, 2).hp.text"), "the cast stopped")

    def test_power_and_its_colour(self):
        lua = in_party("RaidFramesDB = { places = { party = { powerBar = 'ALL' } } }")
        lua.execute("members.party1.power, members.party1.mana, members.party1.maxMana = 3, 40, 100")
        lua.execute("fire('UNIT_DISPLAYPOWER', 'party1')")
        self.assertEqual(lua.eval("btn(1, 2).power:GetValue()"), 40)
        self.assertEqual(lua.eval("btn(1, 2).power.c.g"), 1, "energy's colour")

    def test_a_power_bar_only_on_mana_users_by_default(self):
        # The clean grid (2026-11-29): rage and energy bars go, health takes the room.
        lua = in_party()
        lua.execute("members.player.power = 3; fire('UNIT_DISPLAYPOWER', 'player')")
        self.assertTrue(lua.eval("btn(1, 2).power:IsShown()"), "Ann is a priest")
        self.assertFalse(lua.eval("btn(1, 1).power:IsShown()"), "Claude is a rogue: energy")
        self.assertEqual(lua.eval("btn(1, 1).health:GetHeight()"), 35 - 2)
        self.assertEqual(lua.eval("btn(1, 2).health:GetHeight()"), 35 - 2 - 4)
        lua.execute("members.party1.power = 3; fire('UNIT_DISPLAYPOWER', 'party1')")
        self.assertFalse(lua.eval("btn(1, 2).power:IsShown()"), "a druid in cat form loses the bar")
        lua.execute("members.party1.power = 0; settingsWindow.use('RaidFrames_party_powerBar', 'NONE')")
        self.assertFalse(lua.eval("btn(1, 2).power:IsShown()"))
        lua.execute("settingsWindow.use('RaidFrames_party_powerBar', 'ALL')")
        self.assertTrue(lua.eval("btn(1, 1).power:IsShown()"))

    def test_another_power_than_the_bars_changes_nothing(self):
        # ClassicAPI 1.23.1: the player's combo points fire UNIT_POWER_UPDATE with "COMBO_POINTS".
        lua = in_party("RaidFramesDB = { places = { party = { powerBar = 'ALL' } } }")
        lua.execute("members.player.power = 3; fire('UNIT_DISPLAYPOWER', 'player')")
        lua.execute("members.player.mana = 10; fire('UNIT_POWER_UPDATE', 'player', 'COMBO_POINTS')")
        self.assertNotEqual(lua.eval("btn(1, 1).power:GetValue()"), 10, "no redraw for combo points")
        lua.execute("fire('UNIT_POWER_UPDATE', 'player', 'ENERGY')")
        self.assertEqual(lua.eval("btn(1, 1).power:GetValue()"), 10)

    def test_a_bar_is_written_only_when_its_number_changes(self):
        lua = in_party()
        lua.execute("calls.SetValue = 0; local sv = Widget.SetValue; "
                    "function Widget:SetValue(v) calls.SetValue = calls.SetValue + 1; return sv(self, v) end")
        lua.execute("fire('UNIT_POWER_UPDATE', 'party1', 'MANA'); fire('UNIT_MAXPOWER', 'party1', 'MANA')")
        self.assertEqual(lua.eval("count('SetValue')"), 0)
        lua.execute("members.party1.mana = 5; fire('UNIT_POWER_UPDATE', 'party1', 'MANA')")
        self.assertEqual(lua.eval("count('SetValue')"), 1)


class Range(unittest.TestCase):
    def test_range_from_the_event_and_at_first_show(self):
        lua = load()
        lua.execute("inRange.party1 = false; joinParty('Ann')")
        self.assertEqual(lua.eval("btn(1, 2):GetAlpha()"), 0.45)
        self.assertEqual(lua.eval("btn(1, 1):GetAlpha()"), 1, "you are always in range")
        lua.execute("fire('UNIT_IN_RANGE_UPDATE', 'party1', true)")
        self.assertEqual(lua.eval("btn(1, 2):GetAlpha()"), 1)
        lua.execute("calls.UnitInRange = 0; fire('UNIT_IN_RANGE_UPDATE', 'party1', false)")
        self.assertEqual(lua.eval("btn(1, 2):GetAlpha()"), 0.45)
        self.assertEqual(lua.eval("count('UnitInRange')"), 0, "the event says it; nothing asks again")


class Aggro(unittest.TestCase):
    def test_the_strip_on_the_member_your_enemy_target_attacks(self):
        lua = in_party()
        lua.execute("member('target', 'Ogre', 'WARRIOR', { enemy = true }); members.targettarget = members.party2")
        lua.execute("fire('PLAYER_TARGET_CHANGED')")
        self.assertTrue(lua.eval("btn(1, 3).aggro:IsShown()"))
        self.assertFalse(lua.eval("btn(1, 2).aggro:IsShown()"))
        lua.execute("members.targettarget = members.party1; fire('UNIT_TARGET', 'target')")
        self.assertTrue(lua.eval("btn(1, 2).aggro:IsShown()"))
        self.assertFalse(lua.eval("btn(1, 3).aggro:IsShown()"))

    def test_every_enemy_nameplate_counts_not_only_your_target(self):
        # 1.1.0 (the user's choice): who an enemy in view attacks, from the
        # nameplates' targets (### Unit tokens (nameplateN), ### UNIT_TARGET event).
        lua = in_party()
        lua.execute("plate(1, 'Ogre', 'party2'); plate(2, 'Orc', 'party2')")
        self.assertTrue(lua.eval("btn(1, 3).aggro:IsShown()"))
        lua.execute("retarget(1, 'player')")
        self.assertTrue(lua.eval("btn(1, 1).aggro:IsShown()"))
        self.assertTrue(lua.eval("btn(1, 3).aggro:IsShown()"), "the Orc still attacks Bob")
        lua.execute("unplate(2)")
        self.assertFalse(lua.eval("btn(1, 3).aggro:IsShown()"), "a plate that leaves stops counting")
        lua.execute("retarget(1, nil)")
        self.assertFalse(lua.eval("btn(1, 1).aggro:IsShown()"))

    def test_a_plate_already_up_when_the_group_forms_counts(self):
        lua = load(setup="member('nameplate3', 'Ogre', 'WARRIOR', { enemy = true })")
        lua.execute("members.nameplate3target = member('party1', 'Ann', 'PRIEST'); joinParty('Ann', 'Bob')")
        self.assertTrue(lua.eval("btn(1, 2).aggro:IsShown()"))

    def test_a_member_who_joins_while_attacked_counts(self):
        # Attackers are counted by GUID, member or not: one who joins brings his count.
        lua = in_party()
        lua.execute("member('party3', 'Cid', 'MAGE'); plate(5, 'Ogre', 'party3'); joinParty('Ann', 'Bob', 'Cid')")
        self.assertTrue(lua.eval("btn(1, 4).aggro:IsShown()"))

    def test_a_member_joining_asks_no_enemy_again(self):
        # Review 2026-12-08: each change of the member count asked every enemy token
        # (151 since plates go to 150) what it attacks; the count by GUID already knows.
        lua = in_party()
        lua.execute("local can = UnitCanAttack; function UnitCanAttack(a, b) calls.can = (calls.can or 0) + 1; return can(a, b) end")
        lua.execute("joinParty('Ann', 'Bob', 'Cid')")
        self.assertEqual(lua.eval("count('can')"), 0)
        lua.execute("settingsWindow.use('RaidFrames_party_aggro', 'COUNT')")
        self.assertEqual(lua.eval("count('can')"), 151, "a page row asks them all once")

    def test_a_friend_gives_no_strip(self):
        lua = in_party()
        lua.execute("member('target', 'Ann', 'PRIEST'); members.targettarget = members.party2; fire('PLAYER_TARGET_CHANGED')")
        self.assertFalse(lua.eval("btn(1, 3).aggro:IsShown()"))
        lua.execute("member('nameplate1', 'Guard', 'WARRIOR'); members.nameplate1target = members.party2")
        lua.execute("fire('NAME_PLATE_UNIT_ADDED', 'nameplate1')")
        self.assertFalse(lua.eval("btn(1, 3).aggro:IsShown()"))

    def test_only_the_enemies_tokens_are_listened_to(self):
        lua = in_party()
        self.assertEqual(lua.eval("unitsOf('UNIT_TARGET')"),
                         "target," + ",".join(f"nameplate{i}" for i in range(1, 151)),
                         "every plate slot (### frame:RegisterUnitEvent: nameplate1 to 150)")

    def test_off_stops_listening_and_hides_the_strip(self):
        lua = in_party()
        lua.execute("plate(1, 'Ogre', 'party2')")
        lua.execute("settingsWindow.use('RaidFrames_party_aggro', 'OFF')")
        self.assertFalse(lua.eval("btn(1, 3).aggro:IsShown()"))
        for e in ("UNIT_TARGET", "NAME_PLATE_UNIT_ADDED", "NAME_PLATE_UNIT_REMOVED"):
            self.assertIsNone(lua.eval(f"grid().events.{e}"), e)
        lua.execute("unplate(1); member('target', 'Ogre', 'WARRIOR', { enemy = true })")
        lua.execute("members.targettarget = members.party2; fire('PLAYER_TARGET_CHANGED')")
        self.assertFalse(lua.eval("btn(1, 3).aggro:IsShown()"), "your target's target is not read either")
        lua.execute("settingsWindow.use('RaidFrames_party_aggro', 'STRIP')")
        self.assertTrue(lua.eval("btn(1, 3).aggro:IsShown()"), "on again: the plates up now are read")

    def test_or_as_a_count(self):
        # 1.5.0 (the design of 2026-12-06, after Cell's target counter): how many
        # enemies in view attack the member, in red on the left.
        lua = in_party("RaidFramesDB = { places = { party = { aggro = 'COUNT' } } }")
        lua.execute("plate(1, 'Ogre', 'party2'); plate(2, 'Troll', 'party2')")
        self.assertEqual(lua.eval("btn(1, 3).attackers.text"), "2")
        self.assertFalse(lua.eval("btn(1, 3).aggro:IsShown()"), "no strip beside the count")
        lua.execute("unplate(1)")
        self.assertEqual(lua.eval("btn(1, 3).attackers.text"), "1")
        lua.execute("unplate(2)")
        self.assertEqual(lua.eval("btn(1, 3).attackers.text"), "")


class Target(unittest.TestCase):
    # Grid2, VuhDo and the modern client's own frames outline your target.
    def border(self, lua, k):
        return lua.eval(f"btn(1, {k}).borderColor[1]")

    def test_your_target_has_a_white_outline(self):
        lua = in_party()
        self.assertEqual(self.border(lua, 2), 0)
        lua.execute("members.target = members.party1; fire('PLAYER_TARGET_CHANGED')")
        self.assertEqual(self.border(lua, 2), 1)
        lua.execute("members.target = members.party2; fire('PLAYER_TARGET_CHANGED')")
        self.assertEqual((self.border(lua, 2), self.border(lua, 3)), (0, 1))
        lua.execute("members.target = nil; fire('PLAYER_TARGET_CHANGED')")
        self.assertEqual(self.border(lua, 3), 0)

    def test_with_the_aggro_strip_off_too_and_through_a_roster_change(self):
        lua = in_party("RaidFramesDB = { places = { party = { aggro = 'OFF' } } }")
        lua.execute("members.target = members.party2; fire('PLAYER_TARGET_CHANGED')")
        self.assertEqual(self.border(lua, 3), 1)
        lua.execute("party = { 'Bob' }; members.party1 = members.party2; members.party2 = nil")
        lua.execute("fire('GROUP_ROSTER_UPDATE'); runTimers()")
        self.assertEqual((self.border(lua, 2), lua.eval("shown(1, 2)")), (1, "Bob"), "Bob moved up; the outline with him")
        self.assertFalse(lua.eval("btn(1, 3):IsShown()"))
        lua.execute("joinParty('Bob', 'Cid')")
        self.assertEqual(self.border(lua, 3), 0, "Cid is not your target")


class Marks(unittest.TestCase):
    def test_raid_marks_follow_their_event(self):
        lua = in_party()
        lua.execute("marks.party1 = 8; fire('RAID_TARGET_UPDATE')")
        self.assertTrue(lua.eval("btn(1, 2).mark:IsShown()"))
        self.assertEqual(lua.eval("btn(1, 2).mark.markIndex"), 8)
        lua.execute("marks.party1 = nil; fire('RAID_TARGET_UPDATE')")
        self.assertFalse(lua.eval("btn(1, 2).mark:IsShown()"))


class Moving(unittest.TestCase):
    def test_ctrl_shift_shows_the_handle_and_a_drag_is_the_places_spot(self):
        lua = in_party()
        handle = "(function() for _, w in ipairs(widgets) do if w.parent == grid() and w.strata == nil and w.scripts.OnMouseDown then return w end end end)()"
        lua.execute(f"H = {handle}")
        lua.execute("press(1, 1)")
        self.assertTrue(lua.eval("H:IsShown()"))
        lua.execute("run(H, 'OnMouseDown')")
        self.assertTrue(lua.eval("grid().moving"))
        lua.execute("press(nil, 1)")
        self.assertFalse(lua.eval("H:IsShown()"))
        self.assertIsNone(lua.eval("grid().moving"))
        self.assertFalse(lua.eval("grid():IsUserPlaced()"), "the place keeps the spot, not the client")
        self.assertEqual(lua.eval("RaidFramesDB.places.party.at[1]"), 100 * 1.05)
        self.assertIsNone(lua.eval("RaidFramesDB.places.raid.at"), "only the place in use")

    def test_solo_nothing_listens_for_the_keys(self):
        lua = load()
        self.assertIsNone(lua.eval("(function() for _, w in ipairs(widgets) do if w.events.MODIFIER_STATE_CHANGED then return true end end end)()"))


class FirstLogin(unittest.TestCase):
    def test_the_grid_placed_by_hand_waits_for_the_client(self):
        # The client puts the grid back after PLAYER_ENTERING_WORLD at a first
        # login (ActionBars, 2026-11-17). Until then the spot is the client's.
        lua = in_party(setup="layoutCache.RaidFramesMain = { 300, -200 }")
        self.assertEqual(lua.eval("shown(1, 2)"), "Ann")
        self.assertIsNone(lua.eval("grid():GetLeft()"), "not anchored by us before the client")
        self.assertIsNone(lua.eval("RaidFramesDB.places.party.at"))
        lua.execute("settingsWindow.use('RaidFrames_party_scale', 1.3)")
        lua.execute("step(0)")
        self.assertEqual(lua.eval("grid():GetLeft()"), 300)

    def test_its_spot_from_14_becomes_every_places_spot(self):
        # 1.5.0: the spot is each place's; 1.4's, in layout-cache.txt, starts them all.
        lua = in_party(setup="layoutCache.RaidFramesMain = { 300, -200 }")
        lua.execute("step(0); fire('GROUP_ROSTER_UPDATE'); runTimers()")
        for place in ("party", "raid", "bg", "av", "arena"):
            self.assertEqual(lua.eval(f"RaidFramesDB.places.{place}.at[1]"), 300 * 1.05, place)
            self.assertEqual(lua.eval(f"RaidFramesDB.places.{place}.at[2]"), 568 * 1.05, place)
        self.assertFalse(lua.eval("grid():IsUserPlaced()"), "the client keeps it no more")
        self.assertEqual(lua.eval("(select(4, grid():GetPoint()))"), 300)

    def test_a_drag_before_any_pass_keeps_14s_spot_for_the_other_places(self):
        lua = in_party(setup="layoutCache.RaidFramesMain = { 300, -200 }")
        lua.execute("step(0); press(1, 1)")
        lua.execute("H = (function() for _, w in ipairs(widgets) do if w.parent == grid() and w.scripts.OnMouseDown then return w end end end)()")
        lua.execute("run(H, 'OnMouseDown'); grid().left = 400; run(H, 'OnMouseUp')")
        self.assertEqual(lua.eval("RaidFramesDB.places.party.at[1]"), 400 * 1.05, "the dragged place: the new spot")
        self.assertEqual(lua.eval("RaidFramesDB.places.raid.at[1]"), 300 * 1.05, "the others: 1.4's")


if __name__ == "__main__":
    unittest.main()
