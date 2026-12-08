"""RaidFrames 1.5.0 (the design the player approved on 2026-12-06): settings per
place, picked as you enter it (a party, a raid, Warsong Gulch, Arathi Basin and
Thorn Gorge, Alterac Valley, an arena), and each member's auras by kind as Cell
shows them (enderneko/Cell, Defaults): crowd control large in the centre with
slows left small, a big defensive in a free corner, which debuffs by the place,
the rows in the corners the Layout page names, and your missing buffs out of
combat.
"""
import unittest
from fr_env import load, in_party, in_raid


def raid_of(lua, n=3):
    return in_raid(lua, [("Claude", "ROGUE", 1), ("Ann", "PRIEST", 1), ("Bob", "MAGE", 2)][:n])


class Places(unittest.TestCase):
    def test_a_party_then_a_raid(self):
        lua = in_party()
        self.assertEqual(lua.eval("__addon_ns.place"), "party")
        raid_of(lua)
        self.assertEqual(lua.eval("__addon_ns.place"), "raid")

    def test_the_battlegrounds_by_the_instance(self):
        lua = raid_of(load())
        for name, text, place in (("Warsong Gulch", "Warsong Gulch", "bg"), ("Arathi Basin", "Arathi Basin", "bg"),
                                  ("Thorn Gorge", "Thorn Gorge", "bg"), ("Alterac Valley", "Alterac Valley", "av")):
            lua.execute(f"where({name!r}, 'pvp', nil, {text!r})")
            self.assertEqual(lua.eval("__addon_ns.place"), place, name)
        lua.execute("where('Kalimdor', 'none', nil, 'Orgrimmar')")
        self.assertEqual(lua.eval("__addon_ns.place"), "raid", "out again: the group decides")

    def test_an_arena_by_its_flag_or_its_name(self):
        # OctoWoW's arenas are no instance (AutoPVP, 2026-11-24): the name tells.
        lua = in_party()
        lua.execute("where('Sunstrider Court', 'none', nil, 'Sunstrider Court')")
        self.assertEqual(lua.eval("__addon_ns.place"), "arena")
        lua.execute("where('Kalimdor', 'none', nil, 'Orgrimmar')")
        self.assertEqual(lua.eval("__addon_ns.place"), "party")
        lua.execute("where('Ring', 'arena', true, 'Ring')")
        self.assertEqual(lua.eval("__addon_ns.place"), "arena")

    def test_each_place_draws_with_its_own_settings(self):
        lua = in_party()
        lua.execute("settingsWindow.use('RaidFrames_bg_width', 70); settingsWindow.use('RaidFrames_bg_aggro', 'COUNT')")
        self.assertEqual(lua.eval("btn(1, 1):GetWidth()"), 58)
        raid_of(lua)
        lua.execute("where('Warsong Gulch', 'pvp')")
        self.assertEqual(lua.eval("btn(1, 1):GetWidth()"), 70)
        self.assertEqual(lua.eval("shown(1, 2)"), "Ann", "every member drawn again")
        lua.execute("plate(1, 'Orc', 'raid2')")
        self.assertEqual(lua.eval("btn(1, 2).attackers.text"), "1")
        lua.execute("where('Kalimdor', 'none')")
        self.assertEqual(lua.eval("btn(1, 1):GetWidth()"), 58)
        self.assertEqual(lua.eval("btn(1, 2).attackers.text"), "", "the raid shows a strip")
        self.assertTrue(lua.eval("btn(1, 2).aggro:IsShown()"))

    def test_each_place_has_its_own_spot(self):
        lua = in_party()
        lua.execute("RaidFramesDB.places.raid.at = { 500, 400 }; RaidFramesDB.places.party.at = { 50, 600 }")
        raid_of(lua)
        self.assertEqual(lua.eval("(select(4, grid():GetPoint()))"), 500 / 1.05)
        lua.execute("raid = {}; fire('GROUP_ROSTER_UPDATE'); runTimers()")
        self.assertEqual(lua.eval("__addon_ns.place"), "party")

    def test_groups_per_row(self):
        lua = load()
        lua.execute("RaidFramesDB.places.raid.columns = 2")
        in_raid(lua, [("Claude", "ROGUE", 1), ("Ann", "PRIEST", 2), ("Bob", "MAGE", 3)])
        self.assertEqual(lua.eval("(select(4, btn(3, 1):GetPoint()))"), 0, "the third group under the first")
        self.assertEqual(lua.eval("(select(5, btn(3, 1):GetPoint()))"), -5 * 38)
        self.assertEqual(lua.eval("grid():GetWidth()"), 2 * 61 - 3)
        self.assertEqual(lua.eval("grid():GetHeight()"), 6 * 38 - 3)

    def test_use_the_grid_here_off_in_alterac_valley_alone(self):
        # The player (2026-12-06): "a single toggle for AV to turn off the raid frames".
        lua = raid_of(load())
        lua.execute("settingsWindow.use('RaidFrames_av_grid', false)")
        self.assertTrue(lua.eval("grid():IsShown()"), "the raid keeps its grid")
        lua.execute("where('Alterac Valley', 'pvp')")
        self.assertFalse(lua.eval("grid():IsShown()"))
        self.assertFalse(lua.eval("btn(1, 1):IsShown()"))
        self.assertIsNone(lua.eval("unitsOf('UNIT_HEALTH')"), "nothing listened to")
        self.assertIsNone(lua.eval("grid().events.UNIT_TARGET"))
        self.assertFalse(lua.eval("GroupFrame:IsShown()"), "the game's frames stay out")
        lua.execute("fire('GROUP_ROSTER_UPDATE'); runTimers()")
        self.assertFalse(lua.eval("grid():IsShown()"))
        lua.execute("SettingsPanel:Show(); settingsWindow.click(settingsWindow.row(settingsWindow.find('Alterac Valley'), 'Preview'))")
        self.assertTrue(lua.eval("grid():IsShown()"), "its preview still shows, to set it up")
        lua.execute("SettingsPanel:Hide()")
        self.assertFalse(lua.eval("grid():IsShown()"))
        lua.execute("where('Warsong Gulch', 'pvp')")
        self.assertEqual(lua.eval("shown(1, 2)"), "Ann", "another battleground: the grid again")
        lua.execute("where('Alterac Valley', 'pvp'); settingsWindow.use('RaidFrames_av_grid', true)")
        self.assertEqual(lua.eval("shown(1, 2)"), "Ann", "back on at once")

    def test_a_place_switch_alone_draws_the_shown_members_again_once(self):
        lua = raid_of(load())
        lua.execute("calls.Refresh = 0; local refresh = __addon_ns.Refresh "
                    "__addon_ns.Refresh = function(...) calls.Refresh = calls.Refresh + 1; return refresh(...) end")
        lua.execute("where('Warsong Gulch', 'pvp')")
        self.assertEqual(lua.eval("count('Refresh')"), 3)
        lua.execute("fire('ZONE_CHANGED_NEW_AREA'); runTimers()")
        self.assertEqual(lua.eval("count('Refresh')"), 3, "the same place: nothing drawn again")


def party_with(setup):
    return in_party(setup="""
        spellFx[118] = { 7 }; spellFx[1715] = { 33 }; spellFx[871] = { { 87, -76 } }; spellFx[71] = { { 87, -11 } }
        spellFx[642] = { 39 }; spellFx[774] = { 8 }; passive[71] = true
    """ + setup)


class Kinds(unittest.TestCase):
    def test_crowd_control_large_in_the_centre_and_not_twice(self):
        lua = party_with("")
        lua.execute("""
            aura('party1', 'HARMFUL', { id = 118, icon = 'fear', cc = true, duration = 8, expires = 108 })
            aura('party1', 'HARMFUL', { id = 980, icon = 'agony' })
            delta('party1', { isFullUpdate = true })
        """)
        self.assertTrue(lua.eval("btn(1, 2).ccIcon:IsShown()"))
        self.assertEqual(lua.eval("btn(1, 2).ccIcon.path"), "fear")
        self.assertEqual(lua.eval("btn(1, 2).ccIcon.point"), "CENTER")
        self.assertGreater(lua.eval("btn(1, 2).ccIcon.size"), 12)
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "agony@12", "the fear is not in the row too")
        lua.execute("settingsWindow.tick('RaidFrames_party_also', 'Crowd control', false)")
        self.assertFalse(lua.eval("btn(1, 2).ccIcon:IsShown()"))
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "fear@12 agony@12", "off: a debuff like any other")

    def test_a_slow_stays_small(self):
        # The CROWD_CONTROL filter counts slows (### Filter parsing).
        lua = party_with("")
        lua.execute("aura('party1', 'HARMFUL', { id = 1715, icon = 'hamstring', cc = true }); "
                    "delta('party1', { isFullUpdate = true })")
        self.assertFalse(lua.eval("btn(1, 2).ccIcon:IsShown()"))
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "hamstring@12")

    def test_a_big_defensive_in_the_free_corner(self):
        lua = party_with("")
        lua.execute("""
            aura('party1', 'HELPFUL', { id = 71, icon = 'stance', source = 'party1' })
            aura('party1', 'HELPFUL', { id = 871, icon = 'wall', source = 'party1', duration = 10, expires = 110 })
            delta('party1', { isFullUpdate = true })
        """)
        self.assertTrue(lua.eval("btn(1, 2).defIcon:IsShown()"))
        self.assertEqual(lua.eval("btn(1, 2).defIcon.path"), "wall", "a stance is passive: not one")
        self.assertEqual(lua.eval("btn(1, 2).defIcon.point"), "TOPRIGHT")
        lua.execute("settingsWindow.use('RaidFrames_party_buffSpot', 'TOPRIGHT')")
        self.assertEqual(lua.eval("btn(1, 2).defIcon.point"), "TOPLEFT", "the rows' corners are taken first")
        lua.execute("settingsWindow.tick('RaidFrames_party_also', 'Defensives', false)")
        self.assertFalse(lua.eval("btn(1, 2).defIcon:IsShown()"))

    def test_which_debuffs(self):
        lua = party_with("")
        lua.execute("""
            aura('party1', 'HARMFUL', { id = 980, icon = 'agony' })
            aura('party1', 'HARMFUL', { id = 702, icon = 'weakness', dispel = 'Curse' })
            aura('party1', 'HARMFUL', { id = 3034, icon = 'poly', dispel = 'Magic', yours = true })
            delta('party1', { isFullUpdate = true })
        """)
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "poly@12 agony@12 weakness@12")
        lua.execute("settingsWindow.use('RaidFrames_party_debuffKind', 'ANYONE')")
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "poly@12 weakness@12")
        lua.execute("settingsWindow.use('RaidFrames_party_debuffKind', 'YOURS')")
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "poly@12")

    def test_the_rows_in_the_corners_the_page_names(self):
        lua = party_with("")
        lua.execute("""
            aura('party1', 'HELPFUL', { id = 774, icon = 'rejuv', source = 'player' })
            aura('party1', 'HELPFUL', { id = 774, icon = 'theirs', source = 'party2' })
            aura('party1', 'HARMFUL', { id = 980, icon = 'agony' })
            delta('party1', { isFullUpdate = true })
            settingsWindow.use('RaidFrames_party_buffSpot', 'BOTTOMLEFT')
            settingsWindow.use('RaidFrames_party_debuffSpot', 'TOPRIGHT')
        """)
        self.assertEqual(lua.eval("btn(1, 2).icons[1].point"), "BOTTOMLEFT")
        self.assertEqual(lua.eval("btn(1, 2).icons[1].x"), 3 + 8, "after the corner of the others' heal")
        self.assertEqual(lua.eval("btn(1, 2).icons[2].point"), "TOPRIGHT")
        self.assertEqual(lua.eval("btn(1, 2).icons[2].y"), -3)
        lua.execute("settingsWindow.use('RaidFrames_party_debuffSpot', 'BOTTOMLEFT')")
        self.assertEqual(lua.eval("btn(1, 2).icons[2].x"), 3 + 8 + 11, "one corner: the debuffs after your heals")


class MissingBuffs(unittest.TestCase):
    """Your Fortitude on you and Ann; Bob has none."""

    def setUp(self):
        self.lua = in_party(setup="""
            spellFx[1243] = { { 29, 0, 2 } }; spellFx[21562] = { { 29, 0, 2 } }; spellFx[588] = { 34 }
            selfBuff[588] = true
        """)
        self.lua.execute("""
            aura('player', 'HELPFUL', { id = 1243, icon = 'fort', source = 'player', duration = 1800, expires = 1900 })
            aura('party1', 'HELPFUL', { id = 1243, icon = 'fort', source = 'player', duration = 1800, expires = 1900 })
            aura('player', 'HELPFUL', { id = 588, icon = 'innerfire', source = 'player', duration = 600, expires = 700 })
            delta('player', { isFullUpdate = true }); delta('party1', { isFullUpdate = true }); runTimers()
        """)

    def test_a_member_without_your_buff_shows_it_faded(self):
        lua = self.lua
        self.assertTrue(lua.eval("btn(1, 3).missIcon:IsShown()"))
        self.assertEqual(lua.eval("btn(1, 3).missIcon.path"), "fort", "not Inner Fire: you cast it on yourself only")
        self.assertFalse(lua.eval("btn(1, 2).missIcon:IsShown()"))
        self.assertLess(lua.eval("btn(1, 3).missIcon:GetAlpha()"), 1)

    def test_another_rank_or_the_group_form_counts(self):
        lua = self.lua
        lua.execute("aura('party2', 'HELPFUL', { id = 21562, icon = 'prayer', source = 'player', duration = 3600 }); "
                    "delta('party2', { isFullUpdate = true }); runTimers()")
        self.assertFalse(lua.eval("btn(1, 3).missIcon:IsShown()"))

    def test_only_out_of_combat(self):
        lua = self.lua
        lua.execute("combat(true)")
        self.assertFalse(lua.eval("btn(1, 3).missIcon:IsShown()"), "at the event, no frame later")
        lua.execute("combat(false)")
        self.assertTrue(lua.eval("btn(1, 3).missIcon:IsShown()"))
        self.assertEqual(lua.eval("#timers"), 0, "no timer for combat")
        self.assertIsNone(lua.eval("grid().events.PLAYER_REGEN_DISABLED"), "one event follows combat (Events.md)")
        self.assertIsNone(lua.eval("grid().events.PLAYER_REGEN_ENABLED"))

    def test_not_on_the_dead_and_not_below_half_the_group(self):
        lua = self.lua
        lua.execute("members.party2.dead = true; fire('GROUP_ROSTER_UPDATE'); runTimers()")
        self.assertFalse(lua.eval("btn(1, 3).missIcon:IsShown()"))
        lua.execute("members.party2.dead = nil; table.remove(auras.player.HELPFUL, 1); "
                    "delta('player', { isFullUpdate = true }); runTimers()")
        self.assertFalse(lua.eval("btn(1, 3).missIcon:IsShown()"), "one of three has it: not the group's buff")

    def test_its_switch(self):
        lua = self.lua
        lua.execute("settingsWindow.tick('RaidFrames_party_also', 'Missing buffs', false)")
        self.assertFalse(lua.eval("btn(1, 3).missIcon:IsShown()"))
        self.assertIsNone(lua.eval("grid().events.PLAYER_IN_COMBAT_CHANGED"), "combat is not listened to")
        lua.execute("settingsWindow.tick('RaidFrames_party_also', 'Missing buffs', true)")
        self.assertTrue(lua.eval("btn(1, 3).missIcon:IsShown()"))

    def test_a_battleground_shows_none_by_default(self):
        lua = self.lua
        self.assertFalse(lua.eval("RaidFramesDB.places.bg.missing"))


if __name__ == "__main__":
    unittest.main()
