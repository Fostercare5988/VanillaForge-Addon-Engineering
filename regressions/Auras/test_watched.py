"""The watched auras: icons, the time left, Only mine, a buff's cooldown after it
ends, the list window; and the rows and top right (UnitFrames) leaving out
what shows here."""
import unittest
from auras_env import load, target

ROGUE_WATCH = """AurasDB = { watched = {
    { name = 'Slice and Dice', spellID = 5171, unit = 'player', icon = true, topRight = false, inRow = false, mine = false, cooldown = true },
    { name = 'Evasion', unit = 'player', icon = true, topRight = true, inRow = false, mine = false, cooldown = true },
    { name = 'Thorns', unit = 'player', icon = false, topRight = true, inRow = false, mine = false, cooldown = true },
    { name = 'Rupture', spellID = 8640, unit = 'target', icon = true, topRight = false, inRow = true, mine = true, cooldown = false },
    { name = 'Expose Armor', unit = 'target', icon = true, topRight = false, inRow = false, mine = false, cooldown = false },
} }"""


class Watched(unittest.TestCase):
    def test_a_watched_aura_gets_its_icon_and_leaves_the_row_and_the_top_right(self):
        lua = load(saved=ROGUE_WATCH, setup="""
            aura('player', 'HELPFUL', { name = 'Slice and Dice', icon = 'snd', id = 6774, duration = 21, expires = now + 21 })
            aura('player', 'HELPFUL', { name = 'Fort', icon = 'fort' })
            playerBuffs.HELPFUL = { { id = 6774, icon = 'snd', ends = now + 21 }, { id = 1243, icon = 'fort', ends = now + 1000 } }
            spell(6774, 'Slice and Dice', 'snd'); spell(1243, 'Fort', 'fort')""")
        lua.execute("playerAuras()")
        icon = "watchIcon('player', 'Slice and Dice')"
        self.assertTrue(lua.eval(f"{icon}:IsShown()"), "matched by name: another rank")
        self.assertEqual(lua.eval(f"{icon}.cd.cooldown[2]"), 21)
        self.assertEqual(lua.eval("shownIcons('PlayerBuffs')"), "fort")
        self.assertEqual(lua.eval("topShown('HELPFUL')"), "fort")

    def test_top_right_and_no_icon_keep_it_up_there(self):
        lua = load(saved=ROGUE_WATCH, setup="""
            aura('player', 'HELPFUL', { name = 'Thorns', icon = 'thorns' })
            playerBuffs.HELPFUL = { { id = 467, icon = 'thorns', ends = now + 600 } }; spell(467, 'Thorns', 'thorns')""")
        lua.execute("playerAuras()")
        self.assertIsNone(lua.eval("watchIcon('player', 'Thorns')"))
        self.assertEqual(lua.eval("topShown('HELPFUL')"), "thorns")
        self.assertEqual(lua.eval("shownIcons('PlayerBuffs')"), "")

    def test_only_mine_keeps_another_players_debuff_in_the_row(self):
        lua = load(saved=ROGUE_WATCH, setup="""
            unit('party1', 'Bob', 'ROGUE')
            aura('target', 'HARMFUL', { name = 'Rupture', icon = 'rup', id = 8640, source = 'party1' })""")
        target(lua)
        self.assertFalse(lua.eval("watchIcon('target', 'Rupture'):IsShown()"))
        self.assertEqual(lua.eval("shownIcons('TargetDebuffs')"), "rup")
        lua.execute("auras.target.HARMFUL[1].source = 'player'; delta('target', { isFullUpdate = true })")
        self.assertTrue(lua.eval("watchIcon('target', 'Rupture'):IsShown()"))
        self.assertEqual(lua.eval("shownIcons('TargetDebuffs')"), "rup", "In the row: yes")
        lua.execute("auras.target.HARMFUL[2] = { name = 'Expose Armor', icon = 'ea', instance = 50 }; delta('target', { isFullUpdate = true })")
        self.assertEqual(lua.eval("shownIcons('TargetDebuffs')"), "rup")
        self.assertTrue(lua.eval("watchIcon('target', 'Expose Armor'):IsShown()"))

    def test_grey_keeps_a_missing_aura_on_screen_greyed_with_its_last_picture(self):
        lua = load(saved="""AurasDB = { watched = {
            { name = 'Juju Power', unit = 'player', icon = true, grey = true, cooldown = false, topRight = false, inRow = false, mine = false } } }""",
                   setup="a = aura('player', 'HELPFUL', { name = 'Juju Power', icon = 'juju', duration = 1800, expires = now + 1800 })")
        icon = "watchIcon('player', 'Juju Power')"
        self.assertFalse(lua.eval(f"{icon}.icon.grey"))
        lua.execute("auras.player.HELPFUL = {}; delta('player', { removedAuraInstanceIDs = { a.instance } })")
        self.assertTrue(lua.eval(f"{icon}:IsShown()"))
        self.assertTrue(lua.eval(f"{icon}.icon.grey"))
        self.assertEqual(lua.eval("AurasDB.watched[1].texture"), "juju")

    def test_a_moved_icon_saves_its_spot_in_the_addons_own_settings(self):
        lua = load(saved=ROGUE_WATCH)
        lua.execute("local i = watchIcon('target', 'Rupture'); i:ClearAllPoints(); i:SetPoint('CENTER', UIParent, 'CENTER', 120, -40)"
                    "; i.handle:GetScript('OnMouseDown')(); i.handle:GetScript('OnMouseUp')()")
        # the kit's centre maths differs from the game's: only that it is saved
        self.assertIsNotNone(lua.eval("AurasDB.watched[4].x"))
        self.assertIsNotNone(lua.eval("AurasDB.watched[4].y"))

    def test_glow_bar_size_and_the_warning_follow_the_aura(self):
        lua = load(saved="""AurasDB = { watched = {
            { name = 'Juju Power', unit = 'player', icon = true, glow = 'red', warn = 5, size = 48, bar = true,
              cooldown = false, topRight = false, inRow = false, mine = false } } }""",
                   setup="a = aura('player', 'HELPFUL', { name = 'Juju Power', icon = 'juju', duration = 30, expires = now + 30 })")
        icon = "watchIcon('player', 'Juju Power')"
        self.assertEqual(lua.eval(f"{icon}:GetWidth()"), 48)
        self.assertTrue(lua.eval(f"{icon}.glow:IsShown()"))
        self.assertTrue(lua.eval(f"{icon}.glowPulse.playing"))
        self.assertTrue(lua.eval(f"{icon}.bar:IsShown()"))
        self.assertEqual(lua.eval(f"{icon}.span.length"), 30)
        self.assertFalse(lua.eval(f"{icon}.pulsing"), "30 s left: no warning yet")
        lua.execute("now = now + 26; runTimers()")
        self.assertTrue(lua.eval(f"{icon}.pulse.playing"), "4 s left: the warning")
        lua.execute("auras.player.HELPFUL = {}; delta('player', { removedAuraInstanceIDs = { a.instance } })")
        self.assertFalse(lua.eval(f"{icon}.glow:IsShown()"))
        self.assertFalse(lua.eval(f"{icon}.bar:IsShown()"))
        self.assertFalse(lua.eval(f"{icon}.pulse.playing"))

    def test_the_details_of_a_picked_line_set_glow_pulse_and_size(self):
        lua = load(saved=ROGUE_WATCH)
        lua.execute("A.List()")
        self.assertEqual(lua.eval("selected(A.menus.glow)"), "Off", "the first line is picked")
        lua.execute("pick(A.menus.glow, 'Green'); pick(A.menus.warn, '10'); pick(A.menus.size, 'Large')")
        self.assertEqual(lua.eval("AurasDB.watched[1].glow"), "green")
        self.assertEqual(lua.eval("AurasDB.watched[1].warn"), 10)
        self.assertEqual(lua.eval("AurasDB.watched[1].size"), 48)
        self.assertEqual(lua.eval("watchIcon('player', 'Slice and Dice'):GetWidth()"), 48)
        lua.execute("pick(A.menus.glow, 'Off')")
        self.assertIsNone(lua.eval("AurasDB.watched[1].glow"))

    def test_a_buff_that_ends_shows_its_spells_cooldown_greyed_until_ready(self):
        lua = load(saved=ROGUE_WATCH, setup="spell(5277, 'Evasion', 'eva'); book[5277] = 12; base[5277] = 300000"
                                             "; a = aura('player', 'HELPFUL', { name = 'Evasion', icon = 'eva', duration = 15, expires = now + 15 })")
        icon = "watchIcon('player', 'Evasion')"
        self.assertTrue(lua.eval(f"{icon}:IsShown()"))
        lua.execute("auras.player.HELPFUL = {}; cooldowns[12] = { now, 300 }; delta('player', { removedAuraInstanceIDs = { a.instance } })")
        self.assertTrue(lua.eval(f"{icon}:IsShown()"))
        self.assertTrue(lua.eval(f"{icon}.icon.grey"))
        self.assertEqual(lua.eval(f"{icon}.cd.cooldown[2]"), 300)
        lua.execute(f"cooldowns[12] = nil; {icon}.cd:GetScript('OnCooldownDone')()")
        self.assertFalse(lua.eval(f"{icon}:IsShown()"))

    def test_the_global_cooldown_is_not_shown(self):
        lua = load(saved=ROGUE_WATCH, setup="spell(5277, 'Evasion', 'eva'); book[5277] = 12; base[5277] = 300000")
        lua.execute("cooldowns[12] = { now, 1.5, true }; fire('SPELL_UPDATE_COOLDOWN')")
        self.assertFalse(lua.eval("watchIcon('player', 'Evasion'):IsShown()"))

    def test_a_spell_with_no_cooldown_of_its_own_is_not_read_at_each_cast(self):
        # Review 2026-11-18: every cast read Slice and Dice's cooldown, which it has not.
        lua = load(saved=ROGUE_WATCH, setup="spell(5171, 'Slice and Dice', 'snd'); book[5171] = 30")
        reads = lua.eval("count('GetSpellCooldown')")
        for _ in range(3):
            lua.execute("fire('SPELL_UPDATE_COOLDOWN')")
        self.assertEqual(lua.eval("count('GetSpellCooldown')"), reads)
        self.assertFalse(lua.eval("watchIcon('player', 'Slice and Dice'):IsShown()"))

    def test_a_spell_you_do_not_know_has_no_cooldown_to_show(self):
        # A name finds only a spell in your book (### GetSpellInfo): one with a
        # cooldown that is not yours (another class's Evasion) shows none.
        lua = load(saved=ROGUE_WATCH, setup="spell(5277, 'Evasion', 'eva'); base[5277] = 300000")
        self.assertFalse(lua.eval("A.HasCooldown('Evasion')"))
        lua.execute("book[5277] = 12; fire('SPELLS_CHANGED')")
        self.assertTrue(lua.eval("A.HasCooldown('Evasion')"), "learned: read again")

    def test_an_aura_finds_its_entry_by_name_or_by_spell_id(self):
        lua = load(saved=ROGUE_WATCH, setup="aura('player', 'HELPFUL', { name = 'SnD', icon = 'snd', id = 5171 })"
                                             "; aura('player', 'HELPFUL', { name = 'Evasion', icon = 'eva', id = 26669 })")
        self.assertTrue(lua.eval("watchIcon('player', 'Slice and Dice'):IsShown()"), "by spell ID")
        self.assertTrue(lua.eval("watchIcon('player', 'Evasion'):IsShown()"), "by name, any rank")

    def test_ctrl_shift_shows_the_icons_to_be_moved(self):
        lua = load(saved=ROGUE_WATCH)
        lua.execute("press(true, true)")
        self.assertTrue(lua.eval("watchIcon('target', 'Rupture'):IsShown()"))
        lua.execute("press(false, false)")
        self.assertFalse(lua.eval("watchIcon('target', 'Rupture'):IsShown()"))


class WatchList(unittest.TestCase):
    def test_cd_is_dimmed_for_a_spell_with_no_cooldown_of_its_own(self):
        # 2026-11-18: Slice and Dice had CD ticked, a switch that can show nothing.
        lua = load(saved=ROGUE_WATCH, setup="spell(5171, 'Slice and Dice', 'snd'); book[5171] = 30"
                                             "; spell(5277, 'Evasion', 'eva'); book[5277] = 12; base[5277] = 300000")
        lua.execute("A.List()")
        snd, evasion = "A.lines[1].checks[5]", "A.lines[2].checks[5]"
        self.assertFalse(lua.eval(f"{snd}:IsEnabled()"))
        self.assertLess(lua.eval(f"{snd}:GetAlpha()"), 1)
        self.assertIn("no cooldown", lua.eval(f"{snd}.tip"))
        self.assertTrue(lua.eval(f"{evasion}:IsEnabled()"))
        self.assertEqual(lua.eval(f"{evasion}:GetAlpha()"), 1)

    def test_add_by_name_or_id_switch_and_remove(self):
        lua = load(setup="spell(5277, 'Evasion', 'eva')")
        lua.execute("AurasListName:SetText(' 5277 '); AurasList:Show()")
        lua.execute("A.List(); A.List()")  # closed, open again
        lua.execute("for _, w in ipairs(widgets) do if w.text == 'Your buff' then w:GetScript('OnClick')() end end")
        self.assertEqual(lua.eval("AurasDB.watched[1].name"), "Evasion")
        self.assertEqual(lua.eval("AurasDB.watched[1].spellID"), 5277)
        self.assertTrue(lua.eval("AurasDB.watched[1].cooldown"))
        self.assertIsNotNone(lua.eval("watchIcon('player', 'Evasion')"))
        lua.execute("AurasListName:SetText('Blind')")
        lua.execute("for _, w in ipairs(widgets) do if w.text == 'Target debuff' then w:GetScript('OnClick')() end end")
        self.assertEqual(lua.eval("AurasDB.watched[2].unit"), "target")
        self.assertTrue(lua.eval("AurasDB.watched[2].mine"))
        lua.execute("AurasListName:SetText('Blind')")
        lua.execute("for _, w in ipairs(widgets) do if w.text == 'Target debuff' then w:GetScript('OnClick')() end end")
        self.assertEqual(lua.eval("#AurasDB.watched"), 2, "no second Blind")
        lua.execute("aura('target', 'HARMFUL', { name = 'Blind', icon = 'blind', source = 'player' })")
        target(lua)
        self.assertEqual(lua.eval("shownIcons('TargetDebuffs')"), "")
        line = "A.lines[2]"
        lua.execute(f"local c = {line}.checks[3]; c:SetChecked(true); c:GetScript('OnClick')()")
        self.assertTrue(lua.eval("AurasDB.watched[2].inRow"))
        self.assertEqual(lua.eval("shownIcons('TargetDebuffs')"), "blind")
        self.assertFalse(lua.eval(f"{line}.checks[2]:IsShown()"), "Top is for your buffs")
        lua.execute(f"{line}.remove:GetScript('OnClick')()")
        self.assertEqual(lua.eval("#AurasDB.watched"), 1)
        self.assertFalse(lua.eval("watchIcon('target', 'Blind'):IsShown()"))

    def test_active_adds_a_buff_on_you_or_a_debuff_on_the_target_with_a_click(self):
        lua = load(saved=ROGUE_WATCH, setup="""
            aura('player', 'HELPFUL', { name = 'Evasion', icon = 'eva' })
            aura('player', 'HELPFUL', { name = 'Juju Power', icon = 'juju', id = 16323 })
            aura('player', 'HELPFUL', { name = 'Juju Power', icon = 'juju', id = 16323 })
            aura('target', 'HARMFUL', { name = 'Sunder Armor', icon = 'sun', id = 11597, source = 'party1' })
            aura('target', 'HARMFUL', { name = 'Garrote', icon = 'gar', id = 11290, source = 'player' })""")
        lua.execute("A.List()")
        self.assertEqual(lua.eval("A.menus.active.defaultText"), "Active")
        self.assertEqual(active(lua), ["|Tjuju:16:16|t Juju Power"], "Evasion is listed; one Juju; no target yet")
        target(lua)
        self.assertEqual(active(lua), ["|Tjuju:16:16|t Juju Power", "|Tsun:16:16|t Sunder Armor",
                                       "|Tgar:16:16|t Garrote"])
        lua.execute("pick(A.menus.active, '|Tjuju')")
        self.assertEqual(lua.eval("AurasDB.watched[6].name"), "Juju Power")
        self.assertEqual(lua.eval("AurasDB.watched[6].spellID"), 16323)
        self.assertEqual(lua.eval("AurasDB.watched[6].unit"), "player")
        self.assertTrue(lua.eval("AurasDB.watched[6].cooldown"))
        self.assertTrue(lua.eval("watchIcon('player', 'Juju Power'):IsShown()"), "watched at once")
        self.assertTrue(lua.eval("A.lines[6].hl:IsShown()"), "shown and picked")
        self.assertNotIn("Juju Power", "".join(active(lua)), "listed now")
        lua.execute("pick(A.menus.active, '|Tsun'); pick(A.menus.active, '|Tgar')")
        self.assertEqual(lua.eval("AurasDB.watched[7].unit"), "target")
        self.assertFalse(lua.eval("AurasDB.watched[7].mine"), "Sunder is another player's")
        self.assertTrue(lua.eval("AurasDB.watched[8].mine"), "Garrote is yours")
        self.assertTrue(lua.eval("A.lines[8].hl:IsShown()"))

    def test_a_buff_on_the_target_has_its_own_icon_and_leaves_its_row(self):
        # 2026-11-29: only the target's debuffs could be watched (the user: "we definitely need target's buffs").
        lua = load(saved="""AurasDB = { watched = {
            { name = 'Power Word: Shield', unit = 'target', buff = true, icon = true, topRight = false, inRow = false, mine = false },
        } }""", setup="""
            aura('target', 'HELPFUL', { name = 'Power Word: Shield', icon = 'pws', duration = 30, expires = now + 30 })
            aura('target', 'HELPFUL', { name = 'Fort', icon = 'fort' })""")
        icon = "watchIcon('targetBuff', 'Power Word: Shield')"
        self.assertFalse(lua.eval(f"{icon}:IsShown()"), "no target yet")
        target(lua)
        self.assertTrue(lua.eval(f"{icon}:IsShown()"))
        self.assertEqual(lua.eval(f"{icon}.icon.texture"), "pws")
        self.assertEqual(lua.eval("shownIcons('TargetBuffs')"), "fort")
        lua.execute("auras.target.HELPFUL = { auras.target.HELPFUL[2] }; "
                    "auras.target.HARMFUL = { { name = 'Power Word: Shield', icon = 'pws' } }; delta('target', { isFullUpdate = true })")
        self.assertFalse(lua.eval(f"{icon}:IsShown()"), "a debuff of that name is not the buff")

    def test_target_buff_is_added_typed_or_from_active(self):
        lua = load(setup="""
            spell(17, 'Power Word: Shield', 'pws')
            aura('target', 'HELPFUL', { name = 'Renew', icon = 'ren', id = 139, source = 'player' })
            aura('target', 'HELPFUL', { name = 'Blessing of Freedom', icon = 'bof', id = 1044, source = 'party1' })""")
        target(lua)
        lua.execute("A.List(); AurasListName:SetText('17')")
        click(lua, "Target buff")
        self.assertEqual(lua.eval("AurasDB.watched[1].name"), "Power Word: Shield")
        self.assertEqual(lua.eval("AurasDB.watched[1].unit"), "target")
        self.assertTrue(lua.eval("AurasDB.watched[1].buff"))
        self.assertFalse(lua.eval("AurasDB.watched[1].mine"))
        self.assertFalse(lua.eval("AurasDB.watched[1].cooldown"))
        self.assertIn("target buff", lua.eval("A.lines[1].name.text"))
        self.assertFalse(lua.eval("A.lines[1].checks[2]:IsShown()"), "Top is for your buffs")
        self.assertEqual(active(lua), ["|Tren:16:16|t Renew", "|Tbof:16:16|t Blessing of Freedom"])
        lua.execute("pick(A.menus.active, '|Tren'); pick(A.menus.active, '|Tbof')")
        self.assertTrue(lua.eval("AurasDB.watched[2].buff and AurasDB.watched[2].mine"), "your Renew")
        self.assertFalse(lua.eval("AurasDB.watched[3].mine"), "another player's Freedom")
        self.assertTrue(lua.eval("watchIcon('targetBuff', 'Blessing of Freedom'):IsShown()"))
        self.assertIsNone(lua.eval("AurasDB.watched[3].spellID and watchIcon('target', 'Blessing of Freedom')"))

    def test_the_sound_plays_as_the_pulse_starts_and_not_for_an_aura_seen_late(self):
        saved = """AurasDB = { watched = {
            { name = 'Juju Power', unit = 'player', icon = true, warn = 5, sound = true, topRight = false, inRow = false, mine = false },
            { name = 'Mongoose', unit = 'player', icon = true, warn = 60, sound = true, topRight = false, inRow = false, mine = false },
        } }"""
        lua = load(saved=saved, setup="""
            aura('player', 'HELPFUL', { name = 'Juju Power', icon = 'juju', duration = 30, expires = now + 30 })
            aura('player', 'HELPFUL', { name = 'Mongoose', icon = 'mong', duration = 3600, expires = now + 40 })""")
        self.assertTrue(lua.eval("watchIcon('player', 'Mongoose').pulsing"), "40 s left at login: pulsing")
        self.assertEqual(lua.eval("#sounds"), 0, "but no sound at login")
        lua.execute("now = now + 26; runTimers()")
        self.assertEqual(lua.eval("table.concat(sounds, ' ')"), "RaidWarning")
        lua.execute("AurasDB.watched[1].sound = false; A.Rebuild()")
        lua.execute("auras.player.HELPFUL[1].expires = now + 30; delta('player', { isFullUpdate = true }); now = now + 26; runTimers()")
        self.assertEqual(lua.eval("#sounds"), 1, "Sound off: the pulse alone")

    def test_the_sound_switch_dims_without_a_pulse(self):
        lua = load(saved="""AurasDB = { watched = {
            { name = 'Juju Power', unit = 'player', icon = true, topRight = false, inRow = false, mine = false } } }""")
        lua.execute("A.List()")
        self.assertFalse(lua.eval("A.soundCheck:IsEnabled()"))
        lua.execute("pick(A.menus.warn, '1 min')")
        self.assertTrue(lua.eval("A.soundCheck:IsEnabled()"))
        lua.execute("A.soundCheck:SetChecked(true); A.soundCheck:GetScript('OnClick')()")
        self.assertTrue(lua.eval("AurasDB.watched[1].sound"))

    def test_active_with_nothing_new_offers_nothing(self):
        lua = load(saved=ROGUE_WATCH, setup="aura('player', 'HELPFUL', { name = 'Evasion', icon = 'eva' })")
        lua.execute("A.List()")
        self.assertEqual(active(lua), [])

    def test_an_added_aura_past_the_last_line_is_scrolled_to(self):
        many = "AurasDB = { watched = { " + ", ".join(
            f"{{ name = 'Aura{i}', unit = 'player', icon = false, topRight = false, inRow = false, mine = false }}"
            for i in range(12)) + " } }"
        lua = load(saved=many)
        lua.execute("A.List(); AurasListName:SetText('Thorns')")
        click(lua, "Your buff")
        self.assertEqual(lua.eval("A.lines[10].entry.name"), "Thorns")
        self.assertTrue(lua.eval("A.lines[10].hl:IsShown()"))

    def test_a_long_group_says_which_lines_show_and_its_arrows_page(self):
        # 2026-11-29: Claude's group of 16 showed 10 lines and nothing said more were below.
        many = "AurasDB = { watched = { " + ", ".join(
            f"{{ name = 'Aura{i}', unit = 'player', icon = false, topRight = false, inRow = false, mine = false }}"
            for i in range(1, 17)) + " } }"
        lua = load(saved=many)
        lua.execute("A.List()")
        self.assertEqual(lua.eval("A.scroll.where.text"), "1-10 of 16")
        self.assertFalse(lua.eval("A.scroll.up:IsEnabled()"))
        self.assertTrue(lua.eval("A.scroll.down:IsEnabled()"))
        lua.execute("A.scroll.down:GetScript('OnClick')()")
        self.assertEqual(lua.eval("A.scroll.where.text"), "7-16 of 16")
        self.assertEqual(lua.eval("A.lines[10].entry.name"), "Aura16")
        self.assertFalse(lua.eval("A.scroll.down:IsEnabled()"))
        lua.execute("AurasList:GetScript('OnMouseWheel')(AurasList, 1)")
        self.assertEqual(lua.eval("A.scroll.where.text"), "6-15 of 16", "the wheel moves one line")
        lua.execute("A.scroll.up:GetScript('OnClick')()")
        self.assertEqual(lua.eval("A.scroll.where.text"), "1-10 of 16")
        lua.execute("for _ = 1, 7 do A.lines[1].remove:GetScript('OnClick')() end")
        self.assertFalse(lua.eval("A.scroll.where:IsShown()"), "9 fit")
        self.assertFalse(lua.eval("A.scroll.up:IsShown() or A.scroll.down:IsShown()"))


def active(lua):
    """The texts of the Active menu as it opens now."""
    items = lua.eval("menu(A.menus.active)")
    return [items[i]["text"] for i in sorted(items.keys())] if items else []


GROUPED = """AurasDB = {
  groups = { { name = 'General', where = 'all' }, { name = 'Consumes', where = 'raid' } },
  watched = {
    { name = 'Evasion', unit = 'player', group = 'General', icon = true, topRight = false, inRow = false, mine = false, cooldown = false },
    { name = 'Mongoose', unit = 'player', group = 'Consumes', icon = true, topRight = false, inRow = false, mine = false, cooldown = false },
} }"""
MONGOOSE = ("aura('player', 'HELPFUL', { name = 'Mongoose', icon = 'mong', duration = 3600, expires = now + 3600 })"
            "; playerBuffs.HELPFUL = { { id = 17538, icon = 'mong', ends = now + 3600 } }; spell(17538, 'Mongoose', 'mong')")


def click(lua, text):
    lua.execute(f"for _, w in ipairs(widgets) do if w.text == '{text}' then w:GetScript('OnClick')() end end")


def name(lua, button, text):
    """The player clicks New or Rename, types `text` and presses Enter."""
    click(lua, button)
    lua.execute(f"AurasListGroupName:SetText('{text}'); AurasListGroupName:GetScript('OnEnterPressed')()")


class Groups(unittest.TestCase):
    def test_rename_a_group_general_too_and_its_auras_follow(self):
        lua = load(saved=GROUPED, setup=MONGOOSE)
        lua.execute("A.List()")
        click(lua, "Rename")
        self.assertEqual(lua.eval("AurasListGroupName:GetText()"), "General", "the old name to edit")
        self.assertFalse(lua.eval("A.menus.group:IsShown()"), "typed over the dropdown")
        lua.execute("AurasListGroupName:SetText('Rogue'); AurasListGroupName:GetScript('OnEnterPressed')()")
        self.assertEqual(lua.eval("AurasDB.groups[1].name"), "Rogue")
        self.assertEqual(lua.eval("AurasDB.watched[1].group"), "Rogue")
        self.assertEqual(lua.eval("AurasDB.watched[2].group"), "Consumes", "another group's aura stays")
        self.assertEqual(lua.eval("selected(A.menus.group)"), "Rogue")
        self.assertEqual(lua.eval("A.lines[1].entry.name"), "Evasion")
        name(lua, "Rename", "Consumes")
        self.assertEqual(lua.eval("AurasDB.groups[1].name"), "Rogue", "a name already used")
        lua.execute("AurasListGroupName:GetScript('OnEditFocusLost')()")
        self.assertFalse(lua.eval("AurasListGroupName:IsShown()"), "a click elsewhere lets it go")
        name(lua, "Rename", "Rogue")
        self.assertFalse(lua.eval("AurasListGroupName:IsShown()"), "its own name: nothing changes")

    def test_a_list_from_before_groups_is_all_in_general(self):
        lua = load(saved=ROGUE_WATCH, setup="aura('player', 'HELPFUL', { name = 'Evasion', icon = 'eva' })")
        self.assertEqual(lua.eval("#AurasDB.groups"), 1)
        self.assertEqual(lua.eval("AurasDB.groups[1].name"), "General")
        self.assertEqual(lua.eval("AurasDB.watched[4].group"), "General")
        self.assertTrue(lua.eval("watchIcon('player', 'Evasion'):IsShown()"))

    def test_place_icons_shows_an_icon_of_a_group_that_is_off_here_and_hides_it_after(self):
        lua = load(saved=GROUPED, setup=MONGOOSE)
        lua.execute("playerAuras()")
        icon = "watchIcon('player', 'Mongoose')"
        lua.execute(f"A.Place()")
        self.assertTrue(lua.eval(f"{icon}.handle:IsShown()"))
        self.assertTrue(lua.eval(f"{icon}:IsShown()"))
        lua.execute(f"A.Place()")
        self.assertFalse(lua.eval(f"{icon}:IsShown()"))

    def test_a_group_shows_only_where_it_is_set_to(self):
        lua = load(saved=GROUPED, setup=MONGOOSE)
        lua.execute("playerAuras()")
        icon = "watchIcon('player', 'Mongoose')"
        self.assertFalse(lua.eval(f"{icon}:IsShown()"), "out in the world: not watched (the icon waits for Place icons)")
        self.assertEqual(lua.eval("topShown('HELPFUL')"), "mong", "the game's own buffs keep it")
        lua.execute("instanceType = 'raid'; fire('PLAYER_ENTERING_WORLD'); playerAuras()")
        self.assertTrue(lua.eval(f"{icon}:IsShown()"))
        self.assertEqual(lua.eval("topShown('HELPFUL')"), "")
        lua.execute("instanceType = 'pvp'; fire('PLAYER_ENTERING_WORLD'); playerAuras()")
        self.assertFalse(lua.eval(f"{icon}:IsShown()"))
        self.assertEqual(lua.eval("topShown('HELPFUL')"), "mong")

    def test_a_loading_screen_to_the_same_kind_of_place_rebuilds_nothing(self):
        lua = load(saved=GROUPED)
        lua.execute("rebuilds = 0; local r = A.Rebuild; A.Rebuild = function() rebuilds = rebuilds + 1; r() end")
        lua.execute("fire('PLAYER_ENTERING_WORLD')")
        self.assertEqual(lua.eval("rebuilds"), 0)

    def test_the_list_shows_one_group_and_adds_to_it(self):
        lua = load(saved=GROUPED, setup="spell(5277, 'Evasion', 'eva')")
        lua.execute("A.List()")
        self.assertEqual(lua.eval("selected(A.menus.group)"), "General")
        self.assertEqual(lua.eval("selected(A.menus.place)"), "Everywhere")
        self.assertTrue(lua.eval("A.lines[1]:IsShown()"))
        self.assertFalse(lua.eval("A.lines[2]:IsShown()"), "Mongoose is in Consumes")
        self.assertIn("not here", lua.eval("menu(A.menus.group)[2].text"))
        lua.execute("pick(A.menus.group, 'Consumes')")
        self.assertEqual(lua.eval("A.lines[1].entry.name"), "Mongoose")
        lua.execute("AurasListName:SetText('Flask of the Titans')")
        click(lua, "Your buff")
        self.assertEqual(lua.eval("AurasDB.watched[3].group"), "Consumes")
        self.assertTrue(lua.eval("A.lines[2]:IsShown()"))

    def test_new_group_show_in_move_and_delete(self):
        lua = load(saved=GROUPED, setup=MONGOOSE)
        lua.execute("A.List()")
        name(lua, "New", " PvP ")
        self.assertEqual(lua.eval("AurasDB.groups[3].name"), "PvP")
        self.assertEqual(lua.eval("AurasDB.groups[3].where"), "all")
        self.assertEqual(lua.eval("selected(A.menus.group)"), "PvP")
        self.assertTrue(lua.eval("A.menus.group:IsShown()"))
        self.assertFalse(lua.eval("AurasListGroupName:IsShown()"))
        self.assertFalse(lua.eval("A.lines[1]:IsShown()"), "a new group is empty")
        for taken in ("", "PvP", "General"):
            name(lua, "New", taken)
            self.assertTrue(lua.eval("AurasListGroupName:IsShown()"), f"{taken!r} is not taken")
            lua.execute("AurasListGroupName:GetScript('OnEscapePressed')()")
        self.assertEqual(lua.eval("#AurasDB.groups"), 3)
        name(lua, "New", "Raid")
        lua.execute("pick(A.menus.group, 'Consumes'); pick(A.lines[1].move, 'PvP')")
        self.assertEqual(lua.eval("AurasDB.watched[2].group"), "PvP")
        self.assertTrue(lua.eval("watchIcon('player', 'Mongoose'):IsShown()"), "PvP shows everywhere")
        lua.execute("pick(A.menus.group, 'PvP'); pick(A.menus.place, 'Off')")
        self.assertEqual(lua.eval("AurasDB.groups[3].where"), "off")
        self.assertFalse(lua.eval("watchIcon('player', 'Mongoose'):IsShown()"))
        click(lua, "Delete")
        self.assertEqual(lua.eval("AurasDB.watched[2].group"), "General", "its auras join the first group")
        self.assertEqual(lua.eval("#AurasDB.groups"), 3)
        self.assertTrue(lua.eval("watchIcon('player', 'Mongoose'):IsShown()"))
        for _ in range(2):
            click(lua, "Delete")
        self.assertEqual(lua.eval("#AurasDB.groups"), 1)
        lua.execute("A.List(); A.List()")
        delete = "(function() for _, w in ipairs(widgets) do if w.text == 'Delete' then return w end end end)()"
        self.assertFalse(lua.eval(f"{delete}:IsEnabled()"), "the last group stays")
        self.assertFalse(lua.eval("A.lines[1].move:IsShown()"), "nowhere to move to")


class WithoutFrames(unittest.TestCase):
    def test_top_and_row_dim_without_unitframes(self):
        lua = load(saved=ROGUE_WATCH, frames=False)
        lua.execute("A.List()")
        evasion = "A.lines[2].checks"
        self.assertFalse(lua.eval(f"{evasion}[2]:IsEnabled()"), "Top")
        self.assertFalse(lua.eval(f"{evasion}[3]:IsEnabled()"), "Row")
        self.assertIn("UnitFrames", lua.eval(f"{evasion}[3].tip"))
        self.assertTrue(lua.eval(f"{evasion}[1]:IsEnabled()"), "Icon")

    def test_the_icons_work_alone(self):
        lua = load(saved=ROGUE_WATCH, frames=False,
                   setup="aura('player', 'HELPFUL', { name = 'Evasion', icon = 'eva', duration = 15, expires = now + 15 })")
        self.assertTrue(lua.eval("watchIcon('player', 'Evasion'):IsShown()"))


if __name__ == "__main__":
    unittest.main()
