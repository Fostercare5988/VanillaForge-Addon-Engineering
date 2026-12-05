"""The grid in place of the game's own (spec R1, 4.2 "The client's grid stays
out"), the pages (4.1, 4.7 "Every addon"; 1.1.0: what each member shows, then
Layout), the previews (R7; 1.1.0: party and raid, ending with the window), the
clean grid's numbers for every character, and the globals.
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
    SWITCHES = ("enabled", "aggro", "hots", "dispel", "buffs", "debuffs")
    VALUES = {"width": 58, "height": 35, "scale": 1.05, "gapX": 2, "gapY": 3, "textSize": 10,
              "buffMax": 3, "buffIcon": 9, "debuffMax": 3, "debuffSize": 12,
              "healthText": "MISSING", "powerBar": "MANA"}

    def test_each_switch_on_by_default_and_each_value_the_clean_grids(self):
        lua = load()
        for key in self.SWITCHES:
            self.assertEqual(lua.eval(f"Settings.GetSetting('RaidFrames_{key}'):GetDefaultValue()"), True, key)
            self.assertEqual(lua.eval(f"RaidFramesDB.{key}"), True, key)
        for key, value in self.VALUES.items():
            self.assertEqual(lua.eval(f"RaidFramesDB.{key}"), value, key)

    def test_the_clean_grid_replaces_the_old_counts_and_keeps_the_players_sizes(self):
        # 1.1.0 (the user's choice, 2026-11-29): Claude's saved 1.0 page had eight
        # buffs and eight debuffs; one sweep clears the keys nothing owns (KP-64).
        lua = load("""RaidFramesDB = { enabled = true, aggro = false, width = 63, height = 36, scale = 1.15,
            buffCount = 8, buffSize = 8, debuffCount = 8, debuffSize = 12, gapX = 3 }""")
        for key, value in {"buffMax": 3, "debuffMax": 3, "buffIcon": 9, "width": 63, "height": 36,
                           "gapX": 3, "aggro": False}.items():
            self.assertEqual(lua.eval(f"RaidFramesDB.{key}"), value, key)
        for key in ("buffCount", "debuffCount", "buffSize"):
            self.assertIsNone(lua.eval(f"RaidFramesDB.{key}"), key)

    def test_defaults_puts_them_back(self):
        lua = in_party()
        lua.execute("settingsWindow.use('RaidFrames_width', 90); settingsWindow.use('RaidFrames_buffs', false)")
        self.assertEqual(lua.eval("btn(1, 1):GetWidth()"), 90)
        lua.execute("settingsWindow.defaults(settingsWindow.find('RaidFrames'))")
        self.assertEqual(lua.eval("RaidFramesDB.buffs"), True)
        lua.execute("settingsWindow.defaults(settingsWindow.find('Layout'))")
        self.assertEqual(lua.eval("RaidFramesDB.width"), 58)
        self.assertEqual(lua.eval("btn(1, 1):GetWidth()"), 58)

    def test_sizes_and_gaps_lay_out_again(self):
        lua = in_party()
        lua.execute("settingsWindow.use('RaidFrames_height', 40); settingsWindow.use('RaidFrames_gapY', 5)")
        self.assertEqual(lua.eval("btn(1, 2):GetHeight()"), 40)
        self.assertEqual(lua.eval("(select(5, btn(1, 3):GetPoint()))"), -90)
        lua.execute("settingsWindow.use('RaidFrames_scale', 1.5)")
        self.assertEqual(lua.eval("grid():GetScale()"), 1.5)

    def test_the_rows_in_play_order_and_the_sizes_on_layout(self):
        lua = load()
        names = lua.eval("(function() local t = {} for _, r in ipairs(settingsWindow.find('RaidFrames').layout.rows) "
                         "do t[#t + 1] = r.data.name end return table.concat(t, '|') end)()")
        self.assertEqual(names, "Use the grid|Party preview|Raid preview|On each member|Health text|Power bar|"
                                "Dispel border|Aggro strip|Others' heals over time|Your buffs|Debuffs|"
                                "Minimap|Minimap button")
        layout = lua.eval("(function() local t = {} for _, r in ipairs(settingsWindow.find('Layout').layout.rows) "
                          "do t[#t + 1] = r.data.name end return table.concat(t, '|') end)()")
        self.assertEqual(layout, "Party preview|Raid preview|Size|Width|Height|Scale|Gap across|Gap down|"
                                 "Text and icons|Text size|Buff size|Debuff size")
        choices = lua.eval("(function() local t = {} for _, c in ipairs(settingsWindow.choices(settingsWindow.row("
                           "settingsWindow.find('RaidFrames'), 'Power bar'))) do t[#t + 1] = c.label end "
                           "return table.concat(t, '|') end)()")
        self.assertEqual(choices, "Mana users|Everyone|None")

    def test_rows_grey_with_the_grid_switch_on_their_page(self):
        lua = load()
        row = "settingsWindow.row(settingsWindow.find('RaidFrames'), %r)"
        self.assertTrue(lua.eval(f"settingsWindow.enabled({row % 'Your buffs'})"))
        lua.execute("settingsWindow.use('RaidFrames_enabled', false)")
        for name in ("Party preview", "Health text", "Aggro strip", "Your buffs", "Debuffs"):
            self.assertFalse(lua.eval(f"settingsWindow.enabled({row % name})"), name)
        layout = "settingsWindow.row(settingsWindow.find('Layout'), 'Width')"
        self.assertTrue(lua.eval(f"settingsWindow.enabled({layout})"), "a row greys only with a switch on its own page")

    def test_the_slash_commands_open_the_page(self):
        lua = load()
        lua.execute("SlashCmdList.RAIDFRAMES('')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "RaidFrames")
        self.assertEqual(lua.eval("SLASH_RAIDFRAMES2"), "/raidframes")


def preview(lua, page, name):
    lua.execute(f"settingsWindow.click(settingsWindow.row(settingsWindow.find({page!r}), {name!r}))")


def shown_count(lua):
    return lua.eval("(function() local n = 0; for g = 1, 8 do for k = 1, 5 do "
                    "if btn(g, k) and btn(g, k):IsShown() then n = n + 1 end end end; return n end)()")


class Previews(unittest.TestCase):
    def test_forty_samples_then_back_to_the_group(self):
        lua = in_party()
        lua.execute("SettingsPanel:Show()")
        preview(lua, "RaidFrames", "Raid preview")
        self.assertEqual(shown_count(lua), 40)
        self.assertIn("Dead", lua.eval("btn(2, 4).hp.text"))
        self.assertIn("Off", lua.eval("btn(8, 5).hp.text"))
        self.assertIsNone(lua.eval("btn(1, 2):GetAttribute('unit')"), "a sample is no one")
        self.assertIsNone(lua.eval("unitsOf('UNIT_HEALTH')"))
        self.assertEqual(lua.eval("iconsOf(btn(1, 2))"), "Interface\\Icons\\Spell_Holy_Renew@9 "
                         "Interface\\Icons\\Spell_Holy_PowerWordShield@9 Interface\\Icons\\Spell_Holy_Renew@12",
                         "your two heals and a Magic debuff you can remove")
        self.assertTrue(lua.eval("btn(1, 2).border:IsShown()"))
        lua.execute("settingsWindow.use('RaidFrames_width', 100)")
        self.assertEqual(lua.eval("btn(5, 5):GetWidth()"), 100)
        preview(lua, "Layout", "Raid preview")
        self.assertEqual(lua.eval("shown(1, 2)"), "Ann")
        self.assertFalse(lua.eval("btn(5, 5):IsShown()"))
        self.assertEqual(lua.eval("unitsOf('UNIT_HEALTH')"), "player,party1,party2")

    def test_a_party_of_five_and_the_handle_to_drag_it(self):
        lua = load()
        lua.execute("SettingsPanel:Show()")
        preview(lua, "RaidFrames", "Party preview")
        self.assertEqual(shown_count(lua), 5)
        self.assertTrue(lua.eval("grid():IsShown()"), "solo too: there is something to place")
        H = "(function() for _, w in ipairs(widgets) do if w.parent == grid() and w.scripts.OnMouseDown then return w end end end)()"
        lua.execute(f"H = {H}")
        self.assertTrue(lua.eval("H:IsShown()"), "no keys to hold while it shows")
        lua.execute("run(H, 'OnMouseDown')")
        self.assertTrue(lua.eval("grid().moving"))
        lua.execute("run(H, 'OnMouseUp')")
        self.assertTrue(lua.eval("grid():IsUserPlaced()"))
        preview(lua, "RaidFrames", "Raid preview")
        self.assertEqual(shown_count(lua), 40, "the other preview takes over")

    def test_a_preview_with_the_grid_off_ends_with_nothing_left(self):
        # Audit 2026-12-05: the Layout page's previews work with the grid off
        # (no switch on that page greys them). Ending one left the empty grid
        # up, so Ctrl+Shift drew the blue handle where it had been.
        lua = in_party("RaidFramesDB = { enabled = false }")
        lua.execute("SettingsPanel:Show()")
        preview(lua, "Layout", "Party preview")
        self.assertEqual(shown_count(lua), 5)
        preview(lua, "Layout", "Party preview")
        self.assertEqual(shown_count(lua), 0)
        self.assertFalse(lua.eval("grid():IsShown()"))
        lua.execute("press(1, 1)")
        self.assertEqual(lua.eval("listening(grid())"), "")
        self.assertIsNone(lua.eval("(function() for _, w in ipairs(widgets) do if w.events.MODIFIER_STATE_CHANGED then return true end end end)()"))

    def test_closing_the_window_ends_it(self):
        lua = in_party()
        lua.execute("SettingsPanel:Show()")
        preview(lua, "RaidFrames", "Party preview")
        lua.execute("SettingsPanel:Hide()")
        self.assertEqual(lua.eval("shown(1, 2)"), "Ann")
        self.assertFalse(lua.eval("btn(1, 4):IsShown()"))
        self.assertEqual(lua.eval("unitsOf('UNIT_HEALTH')"), "player,party1,party2")
        lua = load()
        lua.execute("SettingsPanel:Show()")
        preview(lua, "RaidFrames", "Party preview")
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
