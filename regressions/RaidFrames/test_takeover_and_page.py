"""The grid in place of the game's own (spec R1, 4.2 "The client's grid stays
out"), the pages (4.1, 4.7 "Every addon"; 1.5.0: a page per place, each with
its Layout page, Copy from), the previews (R7; 1.5.0: each place's own, ending
with the window), each place's defaults and 1.4's settings moving into them,
and the globals.
"""
import unittest
from fr_env import load, in_party, GLOBALS

MEMBER = "GroupClusterFrame3MemberFrame2"


class ClientGrid(unittest.TestCase):
    def test_quiet_while_ours_shows_and_its_choice_left_alone(self):
        lua = in_party()
        self.assertEqual(lua.eval("listening(GroupFrame)"), "PLAYER_ENTERING_WORLD", "its setup still runs")
        self.assertEqual(lua.eval("count('GroupFrame:PLAYER_ENTERING_WORLD')"), 1)
        self.assertFalse(lua.eval("GroupFrame:IsShown()"))
        self.assertFalse(lua.eval("GroupClusterFrame1:IsShown()"))
        self.assertEqual(lua.eval(f"listening({MEMBER})"), "")
        self.assertIsNone(lua.eval(f"{MEMBER}.scripts.OnUpdate"))
        self.assertEqual(lua.eval("listening(GroupPetsClusterFramePet1)"), "")
        self.assertEqual(lua.eval("GROUP_ENABLED"), "1")
        lua.execute("GroupFrame_Toggle(); GroupFrame_Update(); GroupFrame_UpdateLayout()")
        self.assertEqual(lua.eval("count('GroupFrame_Toggle') + count('GroupFrame_Update')"), 0,
                         "its options panel calls them by name; they do nothing")

    def test_back_when_ours_goes(self):
        lua = in_party()
        lua.execute("settingsWindow.use('RaidFrames_enabled', false)")
        self.assertEqual(lua.eval("count('GroupFrame_Toggle')"), 1)
        self.assertTrue(lua.eval("GroupFrame:IsShown()"))
        self.assertIn("RAID_ROSTER_UPDATE", lua.eval("listening(GroupFrame)"))
        self.assertIn("UNIT_HEALTH", lua.eval(f"listening({MEMBER})"))
        self.assertEqual(lua.eval("listening(GroupPetsClusterFramePet1)"), "UNIT_HEALTH")
        self.assertFalse(lua.eval("grid():IsShown()"))
        self.assertEqual(lua.eval("listening(grid())"), "")

    def test_its_option_off_brings_the_party_frames_back(self):
        lua = in_party(setup="GROUP_ENABLED = '0'")
        self.assertFalse(lua.eval("PartyMemberFrame1:IsShown()"))
        lua.execute("PartyMemberFrame1:Show()")
        self.assertFalse(lua.eval("PartyMemberFrame1:IsShown()"), "the game shows them again; they hide")
        lua.execute("settingsWindow.use('RaidFrames_enabled', false)")
        self.assertTrue(lua.eval("PartyMemberFrame1:IsShown()"))
        self.assertTrue(lua.eval("PartyMemberFrame2:IsShown()"))

    def test_the_hidden_party_frames_stop_listening_and_come_back(self):
        # Audit 2026-12-05: hidden, the stock party frames, their bars and pet
        # frames still ran every unit event of the group (PartyFrameTemplates.xml
        # OnLoad, UnitFrame.lua UnitFrame_Initialize), as the client's grid did.
        lua = in_party()
        for part in ("", "HealthBar", "ManaBar", "PetFrame", "PetFrameHealthBar"):
            self.assertEqual(lua.eval(f"listening(PartyMemberFrame2{part})"), "", part)
        lua.execute("settingsWindow.use('RaidFrames_enabled', false)")
        self.assertEqual(lua.eval("listening(PartyMemberFrame2)"), "PARTY_MEMBERS_CHANGED,UNIT_AURA,UNIT_NAME_UPDATE")
        self.assertEqual(lua.eval("listening(PartyMemberFrame2ManaBar)"), "UNIT_DISPLAYPOWER,UNIT_MANA")
        self.assertEqual(lua.eval("listening(PartyMemberFrame2PetFrameHealthBar)"), "UNIT_HEALTH,UNIT_MAXHEALTH")
        self.assertEqual(lua.eval("PartyMemberFrame2PetFrame.unit"), "partypet2")
        self.assertEqual(lua.eval("count('PartyMemberFrame_OnLoad')"), 4)

    def test_on_again_takes_over_again(self):
        lua = in_party()
        lua.execute("settingsWindow.use('RaidFrames_enabled', false)")
        lua.execute("settingsWindow.use('RaidFrames_enabled', true)")
        self.assertEqual(lua.eval("listening(GroupFrame)"), "PLAYER_ENTERING_WORLD")
        self.assertEqual(lua.eval(f"listening({MEMBER})"), "")
        self.assertEqual(lua.eval("shown(1, 2)"), "Ann")


class Page(unittest.TestCase):
    # 1.5.0 (the player, 2026-12-06): a page per place, its sizes on a Layout page under it.
    PLACES = ("party", "raid", "bg", "av", "arena")
    SHARED = {"width": 58, "height": 35, "scale": 1.05, "gap": 3, "textSize": 10, "buffIcon": 9,
              "debuffSize": 12, "healthText": "MISSING", "powerBar": "MANA", "aggro": "STRIP",
              "buffSpot": "TOPLEFT", "debuffSpot": "BOTTOMRIGHT", "long": False, "cc": True,
              "defensives": True, "buffs": True, "debuffs": True}

    def test_each_place_starts_from_its_defaults(self):
        lua = load()
        self.assertTrue(lua.eval("RaidFramesDB.enabled"))
        for place in self.PLACES:
            for key, value in self.SHARED.items():
                if place == "av" and key in ("width", "height"):
                    continue
                self.assertEqual(lua.eval(f"RaidFramesDB.places.{place}.{key}"), value, f"{place}.{key}")
        for place, key, value in (("party", "missing", True), ("raid", "missing", True), ("bg", "missing", False),
                                  ("arena", "missing", False), ("bg", "buffMax", 2), ("bg", "debuffMax", 2),
                                  ("bg", "debuffKind", "ANYONE"), ("raid", "debuffKind", "ALL"),
                                  ("av", "width", 50), ("av", "height", 30), ("av", "columns", 4),
                                  ("raid", "columns", 8)):
            self.assertEqual(lua.eval(f"RaidFramesDB.places.{place}.{key}"), value, f"{place}.{key}")

    def test_14s_settings_start_every_place_and_go(self):
        # Claude's saved 1.4 table (2026-12-06): every place starts from it, so
        # nothing moves; the aggro switch becomes a choice, the two gaps one gap.
        lua = load("""RaidFramesDB = { debuffs = true, gapX = 5, scale = 1.2, healthText = 'MISSING', minimap = true,
            hots = true, debuffMax = 3, powerBar = 'MANA', enabled = true, buffIcon = 10, aggro = false, width = 46,
            textSize = 10, dispel = true, gapY = 5, minimapAngle = 23, height = 35, buffs = true, buffMax = 3,
            debuffSize = 12 }""")
        for place in self.PLACES:
            for key, value in {"width": 46, "height": 35, "scale": 1.2, "gap": 5, "buffIcon": 10,
                               "aggro": "OFF", "long": False}.items():
                self.assertEqual(lua.eval(f"RaidFramesDB.places.{place}.{key}"), value, f"{place}.{key}")
        self.assertEqual(lua.eval("RaidFramesDB.places.av.columns"), 4, "new keys take the place's default")
        self.assertEqual(lua.eval("RaidFramesDB.places.bg.debuffMax"), 2, "the counts are each place's own")
        for key in ("width", "gapX", "gapY", "aggro", "buffs", "healthText"):
            self.assertIsNone(lua.eval(f"RaidFramesDB.{key}"), key)
        self.assertEqual(lua.eval("RaidFramesDB.minimapAngle"), 23)

    def test_a_10_table_moves_over_too(self):
        # Schwabb's table is still 1.0's (buffCount, buffSize): its sizes move, the rest goes.
        lua = load("""RaidFramesDB = { enabled = true, aggro = true, width = 63, height = 36, scale = 1.15,
            buffCount = 8, buffSize = 14, debuffCount = 8, debuffSize = 12, gapX = 2, gapY = 3 }""")
        for key, value in {"width": 63, "height": 36, "gap": 3, "aggro": "STRIP", "buffMax": 3}.items():
            self.assertEqual(lua.eval(f"RaidFramesDB.places.raid.{key}"), value, key)
        for key in ("buffCount", "debuffCount", "buffSize"):
            self.assertIsNone(lua.eval(f"RaidFramesDB.{key}"), key)

    def test_a_place_nothing_owns_and_a_bad_value_go(self):
        lua = load("RaidFramesDB = { places = { party = { width = 'x', gapX = 4 }, old = {} } }")
        self.assertEqual(lua.eval("RaidFramesDB.places.party.width"), 58)
        self.assertIsNone(lua.eval("RaidFramesDB.places.party.gapX"))
        self.assertIsNone(lua.eval("RaidFramesDB.places.old"))

    def test_defaults_puts_them_back(self):
        lua = in_party()
        lua.execute("settingsWindow.use('RaidFrames_party_width', 90); settingsWindow.use('RaidFrames_party_buffs', false)")
        self.assertEqual(lua.eval("btn(1, 1):GetWidth()"), 90)
        lua.execute("settingsWindow.defaults(settingsWindow.find('Party'))")
        self.assertEqual(lua.eval("RaidFramesDB.places.party.buffs"), True)
        lua.execute("settingsWindow.defaults(settingsWindow.find('Layout'))")
        self.assertEqual(lua.eval("RaidFramesDB.places.party.width"), 58)
        self.assertEqual(lua.eval("btn(1, 1):GetWidth()"), 58)

    def test_sizes_and_gaps_lay_out_again(self):
        lua = in_party()
        lua.execute("settingsWindow.use('RaidFrames_party_height', 40); settingsWindow.use('RaidFrames_party_gap', 5)")
        self.assertEqual(lua.eval("btn(1, 2):GetHeight()"), 40)
        self.assertEqual(lua.eval("(select(5, btn(1, 3):GetPoint()))"), -90)
        lua.execute("settingsWindow.use('RaidFrames_party_scale', 1.5)")
        self.assertEqual(lua.eval("grid():GetScale()"), 1.5)

    def test_another_places_row_leaves_this_grid_alone(self):
        lua = in_party()
        lua.execute("settingsWindow.use('RaidFrames_raid_width', 90)")
        self.assertEqual(lua.eval("btn(1, 1):GetWidth()"), 58)
        self.assertEqual(lua.eval("RaidFramesDB.places.raid.width"), 90)

    def names(self, lua, find):
        return lua.eval(f"(function() local t = {{}} for _, r in ipairs({find}.layout.rows) "
                        "do t[#t + 1] = r.data.name end return table.concat(t, '|') end)()")

    def test_the_rows_in_play_order_and_the_sizes_on_layout(self):
        lua = load()
        self.assertEqual(self.names(lua, "settingsWindow.find('RaidFrames')"), "Use the grid|Minimap button")
        pages = lua.eval("(function() local t = {} for _, c in ipairs(settingsWindow.find('RaidFrames').subcategories) "
                         "do t[#t + 1] = c.name end return table.concat(t, '|') end)()")
        self.assertEqual(pages, "Party|Raid|Battlegrounds|Alterac Valley|Arenas")
        for place in ("Party", "Alterac Valley"):
            self.assertEqual(self.names(lua, f"settingsWindow.find({place!r})"),
                             "Use the grid here|Preview frames|Copy from|On each member|Show|Health text|Power bar|"
                             "Attackers|Auras|Your heals over time|Debuffs|Which debuffs|Also show")
            self.assertEqual(self.names(lua, f"settingsWindow.find({place!r}).subcategories[1]"),
                             "Size|Width|Height|Scale|Gap|Groups per row|Text and icons|Text size|"
                             "Heals over time size|Their corner|Debuff size|Their corner|Preview frames")
        choices = lua.eval("(function() local t = {} for _, c in ipairs(settingsWindow.choices(settingsWindow.row("
                           "settingsWindow.find('Party'), 'Attackers'))) do t[#t + 1] = c.label end "
                           "return table.concat(t, '|') end)()")
        self.assertEqual(choices, "Strip|Count|None")
        copy = lua.eval("(function() local t = {} for _, c in ipairs(settingsWindow.choices(settingsWindow.row("
                        "settingsWindow.find('Raid'), 'Copy from'))) do t[#t + 1] = c.label end "
                        "return table.concat(t, '|') end)()")
        self.assertEqual(copy, "Party|Battlegrounds|Alterac Valley|Arenas", "every place but this one")

    def test_no_page_scrolls(self):
        # The player (AutoPVP, 2026-12-04): "we don't want to scroll around to find
        # things". A heading is 45 high and a row 26, with 9 between them and 10 above
        # and below (ClassicAPI Settings/Blizzard_SettingsList.lua:54,
        # Blizzard_SettingControls.xml:18); the list shows about 552.
        lua = load()
        for find in ("settingsWindow.find('Party')", "settingsWindow.find('Party').subcategories[1]"):
            height = lua.eval(f"""(function()
                local h = 20 - 9
                for _, r in ipairs({find}.layout.rows) do
                    h = h + (r.template == 'SettingsListSectionHeaderTemplate' and 45 or 26) + 9
                end
                return h
            end)()""")
            self.assertLessEqual(height, 552, find)

    def test_the_tick_dropdowns_keep_plain_switches(self):
        lua = load()
        self.assertEqual(lua.eval("settingsWindow.ticked('RaidFrames_party_also')"),
                         "Crowd control|Big defensives|Missing buffs")
        lua.execute("settingsWindow.tick('RaidFrames_party_show', 'Range fade', false)")
        self.assertIs(lua.eval("RaidFramesDB.places.party.range"), False)
        self.assertIs(lua.eval("RaidFramesDB.places.party.outline"), True)
        self.assertEqual(lua.eval("settingsWindow.row(settingsWindow.find('Party'), 'Show').getSelectionTextFunc()"),
                         "All but Range fade")

    def test_which_debuffs_greys_with_the_debuffs_switch(self):
        lua = load()
        row = "settingsWindow.row(settingsWindow.find('Party'), 'Which debuffs')"
        self.assertTrue(lua.eval(f"settingsWindow.enabled({row})"))
        lua.execute("settingsWindow.use('RaidFrames_party_debuffs', false)")
        self.assertFalse(lua.eval(f"settingsWindow.enabled({row})"))

    def test_copy_from_takes_another_places_settings_but_not_its_spot(self):
        lua = in_party()
        lua.execute("RaidFramesDB.places.party.at = { 10, 500 }; RaidFramesDB.places.bg.at = { 600, 300 }")
        lua.execute("settingsWindow.use('RaidFrames_bg_width', 70); settingsWindow.use('RaidFrames_bg_grid', false)")
        lua.execute("calls.Refresh = 0; local refresh = __addon_ns.Refresh "
                    "__addon_ns.Refresh = function(...) calls.Refresh = calls.Refresh + 1; return refresh(...) end")
        lua.execute("settingsWindow.use('RaidFrames_party_copy', 'bg')")
        for key, value in {"width": 70, "buffMax": 2, "debuffKind": "ANYONE", "missing": False}.items():
            self.assertEqual(lua.eval(f"RaidFramesDB.places.party.{key}"), value, key)
        self.assertEqual(lua.eval("RaidFramesDB.places.party.at[1]"), 10, "its own spot stays")
        self.assertIs(lua.eval("RaidFramesDB.places.party.grid"), True, "and its own switch")
        self.assertEqual(lua.eval("btn(1, 1):GetWidth()"), 70, "the grid in use is drawn again")
        self.assertEqual(lua.eval("count('Refresh')"), 3, "once: one pass for the three members")
        self.assertEqual(lua.eval("Settings.GetSetting('RaidFrames_party_debuffMax'):GetValue()"), 2,
                         "the rows show the new values")
        self.assertFalse(lua.eval("RaidFramesDB.places.bg.width == nil"))

    def test_the_slash_commands_open_the_page_of_the_place_you_are_in(self):
        lua = load()
        lua.execute("SlashCmdList.RAIDFRAMES('')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Party")
        self.assertEqual(lua.eval("SLASH_RAIDFRAMES2"), "/raidframes")
        lua.execute("raid = { { group = 1 } }; member('raid1', 'Claude', 'ROGUE'); where('Warsong Gulch', 'pvp')")
        lua.execute("SlashCmdList.RAIDFRAMES('')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Battlegrounds")


def preview(lua, page, name="Preview frames"):
    lua.execute(f"settingsWindow.click(settingsWindow.row({page}, {name!r}))")


PARTY, RAID, BG, AV = ("settingsWindow.find('Party')", "settingsWindow.find('Raid')",
                       "settingsWindow.find('Battlegrounds')", "settingsWindow.find('Alterac Valley')")


def shown_count(lua):
    return lua.eval("(function() local n = 0; for g = 1, 8 do for k = 1, 5 do "
                    "if btn(g, k) and btn(g, k):IsShown() then n = n + 1 end end end; return n end)()")


class Previews(unittest.TestCase):
    def test_forty_samples_then_back_to_the_group(self):
        lua = in_party()
        lua.execute("SettingsPanel:Show()")
        preview(lua, RAID)
        self.assertEqual(shown_count(lua), 40)
        self.assertEqual(lua.eval("__addon_ns.place"), "raid", "the raid's settings while it shows")
        self.assertIn("Dead", lua.eval("btn(2, 4).hp.text"))
        self.assertIn("Off", lua.eval("btn(8, 5).hp.text"))
        self.assertIsNone(lua.eval("btn(1, 2):GetAttribute('unit')"), "a sample is no one")
        self.assertIsNone(lua.eval("unitsOf('UNIT_HEALTH')"))
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "Interface\\Icons\\Spell_Holy_Renew@9 "
                         "Interface\\Icons\\Spell_Holy_PowerWordShield@9 Interface\\Icons\\Spell_Holy_Renew@12",
                         "your two heals and a Magic debuff you can remove")
        self.assertTrue(lua.eval("btn(1, 2).ccIcon:IsShown()"), "a sheep in the centre")
        self.assertTrue(lua.eval("btn(1, 1).defIcon:IsShown()"), "a defensive on the first")
        self.assertTrue(lua.eval("btn(1, 5).missIcon:IsShown()"), "a missing buff on the fifth")
        self.assertTrue(lua.eval("btn(1, 2).border:IsShown()"))
        lua.execute("settingsWindow.use('RaidFrames_raid_width', 100)")
        self.assertEqual(lua.eval("btn(5, 5):GetWidth()"), 100)
        lua.execute("settingsWindow.use('RaidFrames_party_width', 80)")
        self.assertEqual(lua.eval("btn(5, 5):GetWidth()"), 100, "the party's row leaves the raid's preview alone")
        preview(lua, f"{RAID}.subcategories[1]")
        self.assertEqual(lua.eval("shown(1, 2)"), "Ann")
        self.assertEqual(lua.eval("btn(1, 2):GetWidth()"), 80, "back to the party's settings")
        self.assertFalse(lua.eval("btn(5, 5):IsShown()"))
        self.assertEqual(lua.eval("unitsOf('UNIT_HEALTH')"), "player,party1,party2")

    def test_each_place_shows_its_own_size_of_group(self):
        lua = load()
        lua.execute("SettingsPanel:Show()")
        preview(lua, BG)
        self.assertEqual(shown_count(lua), 10)
        preview(lua, AV)
        self.assertEqual(shown_count(lua), 40)
        self.assertEqual(lua.eval("(select(4, btn(5, 1):GetPoint()))"), 0, "four groups to a row")
        self.assertEqual(lua.eval("(select(5, btn(5, 1):GetPoint()))"), -5 * (30 + 3))
        self.assertEqual(lua.eval("grid():GetWidth()"), 4 * 53 - 3)
        self.assertEqual(lua.eval("grid():GetHeight()"), 10 * 33 - 3)

    def test_a_party_of_five_and_the_handle_to_drag_it_to_this_places_spot(self):
        lua = load()
        lua.execute("SettingsPanel:Show()")
        preview(lua, PARTY)
        self.assertEqual(shown_count(lua), 5)
        self.assertTrue(lua.eval("grid():IsShown()"), "solo too: there is something to place")
        H = "(function() for _, w in ipairs(widgets) do if w.parent == grid() and w.scripts.OnMouseDown then return w end end end)()"
        lua.execute(f"H = {H}")
        self.assertTrue(lua.eval("H:IsShown()"), "no keys to hold while it shows")
        lua.execute("run(H, 'OnMouseDown')")
        self.assertTrue(lua.eval("grid().moving"))
        lua.execute("grid().left, grid().top = 400, 500; run(H, 'OnMouseUp')")
        self.assertFalse(lua.eval("grid():IsUserPlaced()"))
        self.assertEqual(lua.eval("RaidFramesDB.places.party.at[1]"), 400 * 1.05)
        self.assertIsNone(lua.eval("RaidFramesDB.places.raid.at"))
        preview(lua, RAID)
        self.assertEqual(shown_count(lua), 40, "the other preview takes over")
        self.assertEqual(lua.eval("(select(5, grid():GetPoint()))"), -180, "the raid's first spot")
        preview(lua, PARTY)
        self.assertEqual(lua.eval("(select(4, grid():GetPoint()))"), 400, "the party's own spot")

    def test_a_preview_with_the_grid_off_ends_with_nothing_left(self):
        # Audit 2026-12-05: the Layout page's previews work with the grid off
        # (no switch on that page greys them). Ending one left the empty grid
        # up, so Ctrl+Shift drew the blue handle where it had been.
        lua = in_party("RaidFramesDB = { enabled = false }")
        lua.execute("SettingsPanel:Show()")
        preview(lua, f"{PARTY}.subcategories[1]")
        self.assertEqual(shown_count(lua), 5)
        preview(lua, f"{PARTY}.subcategories[1]")
        self.assertEqual(shown_count(lua), 0)
        self.assertFalse(lua.eval("grid():IsShown()"))
        lua.execute("press(1, 1)")
        self.assertEqual(lua.eval("listening(grid())"), "")
        self.assertIsNone(lua.eval("(function() for _, w in ipairs(widgets) do if w.events.MODIFIER_STATE_CHANGED then return true end end end)()"))

    def test_closing_the_window_ends_it(self):
        lua = in_party()
        lua.execute("SettingsPanel:Show()")
        preview(lua, PARTY)
        lua.execute("SettingsPanel:Hide()")
        self.assertEqual(lua.eval("shown(1, 2)"), "Ann")
        self.assertFalse(lua.eval("btn(1, 4):IsShown()"))
        self.assertEqual(lua.eval("unitsOf('UNIT_HEALTH')"), "player,party1,party2")
        lua = load()
        lua.execute("SettingsPanel:Show()")
        preview(lua, PARTY)
        lua.execute("SettingsPanel:Hide()")
        self.assertFalse(lua.eval("grid():IsShown()"), "solo: nothing left on screen")


class Globals(unittest.TestCase):
    def test_only_the_listed_globals(self):
        import wowkit
        bare = wowkit.runtime()
        from fr_env import MOCK
        bare.execute(MOCK)
        before = set(bare.eval("(function() local t = {} for k in pairs(_G) do t[#t + 1] = k end return t end)()").values())
        lua = load()
        after = set(lua.eval("(function() local t = {} for k in pairs(_G) do t[#t + 1] = k end return t end)()").values())
        made = {n for n in after - before if not n.startswith("RaidFramesG") and n not in ("R", "__addon_ns", "this", "event")
                and not n.startswith("arg")}
        self.assertEqual(made, set(GLOBALS) - {"GroupFrame_Toggle", "GroupFrame_Update", "GroupFrame_UpdateLayout"})


if __name__ == "__main__":
    unittest.main()
