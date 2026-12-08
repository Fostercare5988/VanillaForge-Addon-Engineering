"""Icons inside each member, the heal-over-time corner and the dispel border
(1.1.0, the clean grid the user chose on 2026-11-29; 1.5.0, by kind as Cell
does, the player's choice of 2026-12-06): your heals over time and shields
along the top, your long buffs only when the place's Your long buffs is on; up to
three debuffs along the bottom, the ones you can remove first (as Grid2 and
VuhDo), "+N" for the rest, which ones by the place's Which debuffs; crowd
control large in the centre, slows left among the debuffs; a big defensive in
a free corner; a heal over time someone else cast in the corner; your missing
buffs out of combat; the border in the colour of a debuff you can remove; each
row in the corner the Layout page names. One delta rewrites its own record
without reading the member again.
"""
import unittest
from fr_env import in_party

RENEW, FORT, REJUV, MARK, AGONY, POLY = 139, 1243, 774, 1126, 980, 3034


def with_auras(saved="", setup=""):
    """Ann (party1) with Fortitude and Renew from Bob, then your Rejuvenation
    (a heal over time) and your Mark of the Wild (a long buff); then two debuffs:
    a plain one, then a Magic one that you can remove."""
    return in_party(saved, setup + """
        spellFx[139] = { 8 }; spellFx[774] = { 8 }; spellFx[1243] = { 29 }; spellFx[1126] = { 22 }
        aura('party1', 'HELPFUL', { id = 1243, icon = 'fort', source = 'party2' })
        aura('party1', 'HELPFUL', { id = 139, icon = 'renew', duration = 15, expires = 110, source = 'party2' })
        aura('party1', 'HELPFUL', { id = 774, icon = 'rejuv', duration = 12, expires = 112, source = 'player' })
        aura('party1', 'HELPFUL', { id = 1126, icon = 'mark', source = 'player' })
        aura('party1', 'HARMFUL', { id = 980, icon = 'agony' })
        aura('party1', 'HARMFUL', { id = 3034, icon = 'poly', dispel = 'Magic', stacks = 3, yours = true })
    """)


class Icons(unittest.TestCase):
    def test_your_heals_then_debuffs_yours_to_remove_first(self):
        lua = with_auras()
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "rejuv@9 poly@12 agony@12",
                         "Fortitude and Renew are Bob's: no icon of their own; your Mark is a long buff")
        self.assertEqual(lua.eval("btn(1, 2).more.text"), "")

    def test_your_long_buffs_after_your_heals_when_switched_on(self):
        # The player, 2026-12-06: "Long buffs off, but there should be a switch to
        # enable so raiders can see."
        lua = with_auras()
        self.assertFalse(lua.eval("RaidFramesDB.places.party.long"), "off by default")
        lua.execute("settingsWindow.tick('RaidFrames_party_also', 'Long buffs', true)")
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "rejuv@9 mark@9 poly@12 agony@12")

    def test_your_buffs_along_the_top_and_debuffs_along_the_bottom(self):
        lua = with_auras()
        self.assertEqual(lua.eval("btn(1, 2).icons[1].point"), "TOPLEFT")
        self.assertEqual(lua.eval("btn(1, 2).icons[2].point"), "BOTTOMRIGHT")

    def test_up_to_three_debuffs_and_plus_n_for_the_rest(self):
        lua = with_auras()
        lua.execute("for i = 5, 7 do aura('party1', 'HARMFUL', { id = i, icon = 'd' .. i }) end")
        lua.execute("delta('party1', { isFullUpdate = true })")
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "rejuv@9 poly@12 agony@12 d5@12")
        self.assertEqual(lua.eval("btn(1, 2).more.text"), "+2", "five debuffs, three shown")
        self.assertEqual(lua.eval("(select(4, btn(1, 2).more:GetPoint()))"), -3 - 3 * 14, "left of the three")

    def test_a_debuff_you_cannot_remove_keeps_the_games_order(self):
        # The user, 2026-11-18: debuffs you can remove first, as Grid2 and
        # VuhDo; a dispel type alone is not enough (the RAID filter, ### Filter parsing).
        lua = with_auras()
        lua.execute("auras.party1.HARMFUL[2].yours = nil; delta('party1', { isFullUpdate = true })")
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "rejuv@9 agony@12 poly@12")

    def test_the_counts_and_sizes_from_the_page(self):
        lua = with_auras()
        lua.execute("aura('party1', 'HELPFUL', { id = 139, icon = 'renew2', source = 'player' })")
        lua.execute("delta('party1', { isFullUpdate = true })")
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "rejuv@9 renew2@9 poly@12 agony@12")
        lua.execute("settingsWindow.use('RaidFrames_party_buffMax', 1)")
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "rejuv@9 poly@12 agony@12")
        lua.execute("settingsWindow.use('RaidFrames_party_debuffMax', 1)")
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "rejuv@9 poly@12")
        self.assertEqual(lua.eval("btn(1, 2).more.text"), "+1")
        lua.execute("settingsWindow.use('RaidFrames_party_debuffSize', 9); settingsWindow.use('RaidFrames_party_buffIcon', 12)")
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "rejuv@12 poly@9")

    def test_switches_off_your_buffs_and_the_debuffs(self):
        lua = with_auras()
        lua.execute("settingsWindow.use('RaidFrames_party_buffs', false)")
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "poly@12 agony@12")
        self.assertTrue(lua.eval("btn(1, 2).hot:IsShown()"), "the corner has its own switch")
        lua.execute("settingsWindow.use('RaidFrames_party_debuffs', false)")
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "")

    def test_a_dispel_type_colours_the_icon_and_a_stack_shows(self):
        lua = with_auras()
        icon = "btn(1, 2).icons[2]"
        self.assertEqual(lua.eval(f"{icon}.path"), "poly")
        self.assertEqual(lua.eval(f"{icon}.c.b"), 1, "Magic is blue")
        self.assertEqual(lua.eval(f"{icon}.count.text"), 3)
        self.assertEqual(lua.eval(f"{icon}.cd.hideNumbers"), True, "a 12 px icon with stacks hides its numbers")
        self.assertEqual(lua.eval("btn(1, 2).icons[1].cd.cooldown[1]"), 100, "your Rejuvenation's sweep from its start")

    def test_icons_are_made_only_as_auras_need_them(self):
        lua = with_auras()
        self.assertEqual(lua.eval("#btn(1, 2).icons"), 3)
        self.assertEqual(lua.eval("#btn(1, 3).icons"), 0)


class HealCorner(unittest.TestCase):
    def test_a_heal_over_time_someone_else_cast(self):
        lua = with_auras()
        self.assertTrue(lua.eval("btn(1, 2).hot:IsShown()"))
        self.assertEqual(lua.eval("btn(1, 2).hot.texture"), "renew")
        self.assertFalse(lua.eval("btn(1, 3).hot:IsShown()"))

    def test_your_own_heal_is_with_your_buffs_not_in_the_corner(self):
        lua = with_auras()
        lua.execute("table.remove(auras.party1.HELPFUL, 2); delta('party1', { isFullUpdate = true })")
        self.assertFalse(lua.eval("btn(1, 2).hot:IsShown()"), "only your Rejuvenation is left")
        self.assertIn("rejuv@9", lua.eval("iconsOf(btn(1, 2))"))

    def test_each_spell_is_asked_once(self):
        lua = with_auras()
        before = lua.eval("count('GetSpellEffectInfo')")
        lua.execute("delta('party1', { isFullUpdate = true })")
        self.assertEqual(lua.eval("count('GetSpellEffectInfo')"), before)

    def test_off_hides_the_corner_but_keeps_your_buffs(self):
        lua = with_auras()
        lua.execute("settingsWindow.tick('RaidFrames_party_show', [[Other HoTs]], false)")
        self.assertFalse(lua.eval("btn(1, 2).hot:IsShown()"))
        self.assertIn("rejuv@9", lua.eval("iconsOf(btn(1, 2))"))


class DispelBorder(unittest.TestCase):
    def test_the_border_takes_the_colour_of_a_debuff_you_can_remove(self):
        lua = with_auras()
        self.assertTrue(lua.eval("btn(1, 2).border:IsShown()"))
        self.assertEqual(lua.eval("btn(1, 2).border.borderColor[3]"), 1, "Magic is blue")
        self.assertFalse(lua.eval("btn(1, 3).border:IsShown()"), "Bob has nothing to remove")

    def test_no_border_for_a_debuff_you_cannot_remove(self):
        lua = with_auras()
        lua.execute("auras.party1.HARMFUL[2].yours = nil; delta('party1', { isFullUpdate = true })")
        self.assertFalse(lua.eval("btn(1, 2).border:IsShown()"))

    def test_it_goes_with_the_debuff_and_with_its_switch(self):
        lua = with_auras()
        lua.execute("table.remove(auras.party1.HARMFUL, 2); delta('party1', { removedAuraInstanceIDs = { 102 } })")
        self.assertFalse(lua.eval("btn(1, 2).border:IsShown()"))
        lua = with_auras()
        lua.execute("settingsWindow.tick('RaidFrames_party_show', 'Dispel border', false)")
        self.assertFalse(lua.eval("btn(1, 2).border:IsShown()"))

    def test_it_shows_with_the_debuff_icons_off(self):
        lua = with_auras()
        lua.execute("settingsWindow.use('RaidFrames_party_debuffs', false)")
        self.assertTrue(lua.eval("btn(1, 2).border:IsShown()"))


class Deltas(unittest.TestCase):
    def test_a_refresh_rewrites_its_own_record_without_reading_again(self):
        lua = with_auras()
        lua.execute("calls.GetAuraSlots = 0; auras.party1.HELPFUL[3].expires = 124")
        lua.execute("delta('party1', { updatedAuraInstanceIDs = { 3 } })")
        self.assertEqual(lua.eval("count('GetAuraSlots')"), 0)
        self.assertEqual(lua.eval("btn(1, 2).icons[1].cd.cooldown[1]"), 112)

    def test_a_new_aura_reads_the_member_again(self):
        lua = with_auras()
        lua.execute("spellFx[1] = { 69 }; calls.GetAuraSlots = 0; aura('party1', 'HELPFUL', { id = 1, icon = 'new', source = 'player' })")
        lua.execute("delta('party1', { addedAuraInstanceIDs = { 5 } })")
        self.assertEqual(lua.eval("count('GetAuraSlots')"), 2)
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "rejuv@9 new@9 poly@12 agony@12")
        lua.execute("table.remove(auras.party1.HARMFUL, 2); delta('party1', { removedAuraInstanceIDs = { 102 } })")
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "rejuv@9 new@9 agony@12")

    def test_a_debuff_in_a_buff_slot_is_refreshed_too(self):
        # Review 2026-11-18: its AuraData says harmful (### AuraData table
        # shape, isHarmful), but it was read with the buffs.
        lua = with_auras()
        lua.execute("""
            local get = C_UnitAuras.GetAuraDataByAuraInstanceID
            C_UnitAuras.GetAuraDataByAuraInstanceID = function(u, id, buf)
                local d = get(u, id, buf); if d then d.isHelpful = false end; return d
            end
            auras.party1.HELPFUL[3].expires = 124
            delta('party1', { updatedAuraInstanceIDs = { 3 } })
        """)
        self.assertEqual(lua.eval("btn(1, 2).icons[1].cd.cooldown[1]"), 112)

    def test_two_copies_of_one_debuff_keep_their_own_time(self):
        # Audit 2026-12-05: a delta was matched by spell and caster, and two
        # copies whose caster was not seen (no source) shared the first record.
        # The auraInstanceID tells them apart (### C_UnitAuras.UnitAura, position 16).
        lua = with_auras()
        lua.execute("""
            aura('party1', 'HARMFUL', { id = 980, icon = 'agony2', duration = 20, expires = 120 })
            delta('party1', { isFullUpdate = true })
            auras.party1.HARMFUL[3].duration, auras.party1.HARMFUL[3].expires = 24, 130
            delta('party1', { updatedAuraInstanceIDs = { 103 } })
        """)
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "rejuv@9 poly@12 agony@12 agony2@12")
        self.assertEqual(lua.eval("btn(1, 2).icons[4].cd.cooldown[1]"), 106, "the second copy's new time")
        self.assertIsNone(lua.eval("btn(1, 2).icons[3].cd.cooldown"), "the first copy has none")

    def test_an_update_to_an_aura_not_shown_reads_the_member_again(self):
        # An aura the lists do not hold yet (its read gave no instance ID) is
        # read with the member; another caster's buff changes nothing here.
        lua = with_auras()
        lua.execute("calls.GetAuraSlots = 0; delta('party1', { updatedAuraInstanceIDs = { 1 } })")
        self.assertEqual(lua.eval("count('GetAuraSlots')"), 0, "Bob's Fortitude: not ours to show")
        lua.execute("btn(1, 2).debuffs[2].instance = nil; delta('party1', { updatedAuraInstanceIDs = { 101 } })")
        self.assertEqual(lua.eval("count('GetAuraSlots')"), 2)

    def test_a_refresh_of_your_long_buff_reads_nothing_while_long_buffs_hide(self):
        # Review 2026-12-08: any buff of yours read the member again; only a heal
        # over time, or with Long buffs a long one, can show.
        lua = with_auras()
        lua.execute("calls.GetAuraSlots = 0; delta('party1', { updatedAuraInstanceIDs = { 4 } })")
        self.assertEqual(lua.eval("count('GetAuraSlots')"), 0, "your Mark of the Wild, Long buffs off")
        lua.execute("settingsWindow.tick('RaidFrames_party_also', 'Long buffs', true)")
        lua.execute("btn(1, 2).buffs[2].instance = nil; calls.GetAuraSlots = 0")
        lua.execute("delta('party1', { updatedAuraInstanceIDs = { 4 } })")
        self.assertEqual(lua.eval("count('GetAuraSlots')"), 2, "shown now, so one with no record is read")

    def test_another_members_delta_is_not_ours(self):
        lua = with_auras()
        lua.execute("calls.GetAuraSlots = 0; delta('nameplate1', { isFullUpdate = true })")
        self.assertEqual(lua.eval("count('GetAuraSlots')"), 0)


if __name__ == "__main__":
    unittest.main()
