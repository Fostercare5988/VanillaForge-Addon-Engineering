"""The settings: a first page for what you queue for and what is the same everywhere,
then a page for each place with its frames' sizes on a page under it (the player,
2026-12-04: "when we make settings for WSG, those settings should be saved just for
WSG", "we don't want to scroll around to find things"; 2026-12-06: "the menu feels bad
and I feel like we lost a lot of the previous very nice AutoBG things to configure"),
what each switch turns off, the saved table, the slash words and the minimap button."""
import unittest
from pvp_env import load
from test_arena import arena, FOE, MATE
from test_enemies import match, seen, ROGUE
from test_objectives import CLAUDES_TICKS
from test_spells import ready, shown, KICK
from test_world import arathi, SPOTS

PAGES = {"wsg": "Warsong Gulch", "ab": "Arathi Basin", "av": "Alterac Valley", "arena": "Arenas", "world": "Open World"}
MATCH = "Match|Release when you die|Leave when it ends|Queue again after leaving|On screen|Enemy frame|Racial cooldowns|"
END = "Stealth card|Sap on click|Warning sounds|Preview frames"
ROWS = {
    "wsg": MATCH + "Flag carriers|Timers|" + END,
    "ab": MATCH + "Timers|Win estimate|Flag warnings|" + END,
    "av": MATCH.replace("Match|", "Match|Make everyone assistant|") + "Timers|" + END,
    "arena": MATCH.replace("Release when you die|", "") + "Enemy pets|Drinking alert|" + END,
    "world": "On screen|Spy list|Rows shown|" + END.replace("Preview frames", "Timer bars|Width|Height|Preview frames"),
}
SIZES = "Enemy frame|Width|Height|Text size|Timer bars|Width|Height|Preview frames"
BATTLEGROUND_PARTS = "Realm names|Distance|Cast bars|PvP trinket|Target count|Healers|In range"


def page(name):
    return f"settingsWindow.find('{name}')"


def sizes(name):
    return f"{page(name)}:GetSubcategories()[1]"


def rows(lua, category):
    return lua.eval(f'''(function()
        local out = {{}}
        for _, r in ipairs({category}.layout.rows) do out[#out + 1] = r:GetName() end
        return table.concat(out, '|')
    end)()''')


def height(lua, category):
    """A page's height in the window's list: a heading is 45 high and a row 26, with 9
    between them and 10 above and below (ClassicAPI Settings/Blizzard_SettingsList.lua:54,
    Blizzard_SettingControls.xml:18). The list shows about 552 without scrolling."""
    return lua.eval(f'''(function()
        local h = 20 - 9
        for _, r in ipairs({category}.layout.rows) do
            h = h + (r.template == 'SettingsListSectionHeaderTemplate' and 45 or 26) + 9
        end
        return h
    end)()''')


def by_setting(category, variable):
    """A row by its setting: two rows of a page can share a name (Width)."""
    return (f"(function() for _, r in ipairs({category}.layout.rows) do local s = r.data.setting or r.data.cbSetting"
            f" if s and s.variable == '{variable}' then return r end end end)()")


def choices(lua, row):
    return lua.eval(f"(function() local out = {{}} for _, o in ipairs(settingsWindow.choices({row})) do out[#out + 1] = o.label end"
                    " return table.concat(out, '|') end)()")


def requests(lua):
    return [l for l in lua.eval("log").values() if l.startswith("request:") or l.startswith("arena:")]


class Pages(unittest.TestCase):
    def test_the_first_page_queues_each_place_and_holds_what_is_the_same_everywhere(self):
        lua = load()
        main = page("AutoPVP")
        self.assertEqual(rows(lua, main), "Queues|Queue at login|Warsong Gulch|Arathi Basin|Alterac Valley|Arenas|"
                         "Leave queues|Sound and flash when it pops|Minimap|Minimap button")
        self.assertEqual(choices(lua, f"settingsWindow.row({main}, 'Warsong Gulch')"), "Mixed|Own faction|Any")
        self.assertEqual(choices(lua, f"settingsWindow.row({main}, 'Arenas')"), "Skirmish|Rated 2v2|Rated 3v3|Rated 5v5")
        # Each is still its place's own setting.
        lua.execute("settingsWindow.use('AutoPVP_ab_queue', true); settingsWindow.use('AutoPVP_ab_teams', 'xf');"
                    " settingsWindow.use('AutoPVP_arena_queue', true)")
        self.assertEqual(lua.eval("AutoPVPDB.places.ab.teams"), "xf")
        self.assertFalse(lua.eval("AutoPVPDB.places.wsg.queue"))
        lua.execute(f"settingsWindow.click(settingsWindow.row({main}, 'Queue at login')); step(2.2)")
        self.assertEqual(requests(lua), ["request:Arathi", "arena:0"])
        # Open in the window's list: every page and its sizes show under the first.
        self.assertTrue(lua.eval(f"{main}:IsExpanded()"))
        for key in ("wsg", "ab", "av", "arena"):
            self.assertTrue(lua.eval(f"{page(PAGES[key])}:IsExpanded()"), key)

    def test_a_page_per_place_its_sizes_under_it_and_none_scrolls(self):
        lua = load()
        self.assertLessEqual(height(lua, page("AutoPVP")), 552)
        for key, name in PAGES.items():
            self.assertEqual(rows(lua, page(name)), ROWS[key], key)
            self.assertLessEqual(height(lua, page(name)), 552, key)
        for key in ("wsg", "ab", "av", "arena"):
            self.assertEqual(lua.eval(f"{sizes(PAGES[key])}:GetName()"), "Sizes")
            self.assertEqual(rows(lua, sizes(PAGES[key])), SIZES, key)
        self.assertEqual(lua.eval(f"#{page('Open World')}:GetSubcategories()"), 0)
        mage = load(setup="me.class = 'MAGE'")
        for name in PAGES.values():
            self.assertNotIn("Sap on click", rows(mage, page(name)), name)

    def test_a_setting_is_saved_for_its_place_only(self):
        lua = load()
        lua.execute("settingsWindow.use('AutoPVP_wsg_width', 260); settingsWindow.use('AutoPVP_wsg_sounds', false);"
                    " settingsWindow.use('AutoPVP_arena_barHeight', 30); settingsWindow.tick('AutoPVP_ab_racials', 'Shadowmeld', false);"
                    " settingsWindow.tick('AutoPVP_av_parts', 'Realm names', true); settingsWindow.tick('AutoPVP_wsg_timers', 'Spirit healer', false)")
        places = "AutoPVPDB.places"
        self.assertEqual([lua.eval(f"{places}.{k}.width") for k in ("wsg", "ab", "av", "arena")], [260, 145, 210, 200])
        self.assertEqual([lua.eval(f"{places}.{k}.sounds") for k in PAGES], [False, True, True, True, True])
        self.assertEqual([lua.eval(f"{places}.{k}.barHeight") for k in PAGES], [22, 22, 22, 30, 22])
        self.assertEqual([lua.eval(f"{places}.{k}.racials.NightElf") for k in ("wsg", "ab", "av")], [None, False, None])
        self.assertEqual([lua.eval(f"{places}.{k}.realm") for k in ("wsg", "ab", "av")], [False, False, True])
        self.assertEqual([lua.eval(f"{places}.{k}.healer") for k in ("wsg", "ab", "av")], [False, True, True])

    def test_defaults_puts_one_page_back(self):
        lua = load("AutoPVPDB = { places = { wsg = { width = 260, yards = false, healer = false, stealth = false,"
                   " racials = { Orc = false } }, ab = { width = 170, yards = false } } }")
        wsg = "AutoPVPDB.places.wsg"
        lua.execute(f"settingsWindow.defaults({page('Warsong Gulch')})")
        self.assertTrue(lua.eval(f"{wsg}.yards and {wsg}.healer and {wsg}.stealth and {wsg}.racials.Orc"))
        self.assertEqual(lua.eval(f"{wsg}.width"), 260)  # on its Sizes page
        lua.execute(f"settingsWindow.defaults({sizes('Warsong Gulch')})")
        self.assertEqual(lua.eval(f"{wsg}.width"), 195)
        self.assertEqual(lua.eval("AutoPVPDB.places.ab.width"), 170)
        self.assertFalse(lua.eval("AutoPVPDB.places.ab.yards"))

    def test_what_the_rows_show_is_a_dropdown_of_ticks_beside_the_enemy_frame(self):
        lua = load()
        ab = f"settingsWindow.row({page('Arathi Basin')}, 'Enemy frame')"
        self.assertEqual(choices(lua, ab), BATTLEGROUND_PARTS)
        self.assertEqual(choices(lua, f"settingsWindow.row({page('Arenas')}, 'Enemy frame')"),
                         "Realm names|Distance|Cast bars|PvP trinket|Target count|Healers|Power bar|Cooldowns|Defensives")
        text = f"{ab}.getSelectionTextFunc()"
        self.assertEqual(lua.eval(text), "All but Realm names")
        lua.execute("settingsWindow.tick('AutoPVP_ab_parts', 'Realm names', true)")
        self.assertTrue(lua.eval("AutoPVPDB.places.ab.realm"))
        self.assertFalse(lua.eval("AutoPVPDB.places.wsg.realm"))
        self.assertEqual(lua.eval(text), "All")
        for label in ("Realm names", "Distance", "Cast bars", "PvP trinket", "Healers"):
            lua.execute(f"settingsWindow.tick('AutoPVP_ab_parts', '{label}', false)")
        self.assertEqual(lua.eval(text), "Target count, In range")
        self.assertEqual(lua.eval("settingsWindow.ticked('AutoPVP_ab_parts')"), "Target count|In range")
        for label in ("Target count", "In range"):
            lua.execute(f"settingsWindow.tick('AutoPVP_ab_parts', '{label}', false)")
        self.assertEqual(lua.eval(text), "None")

    def test_the_racials_and_the_timers_are_dropdowns_of_ticks(self):
        lua = load()
        racials = f"settingsWindow.row({page('Warsong Gulch')}, 'Racial cooldowns')"
        self.assertEqual(choices(lua, racials),
                         "Perception|Stoneform|Shadowmeld|Escape Artist|Blood Fury|Will of the Forsaken|War Stomp|Berserking")
        self.assertEqual(lua.eval(f"{racials}.getSelectionTextFunc()"), "All")
        lua.execute("settingsWindow.tick('AutoPVP_wsg_racials', 'Blood Fury', false); settingsWindow.tick('AutoPVP_wsg_racials', 'Berserking', false)")
        self.assertEqual(lua.eval(f"{racials}.getSelectionTextFunc()"), "All but Blood Fury, Berserking")
        self.assertFalse(lua.eval("AutoPVPDB.places.wsg.racials.Orc or AutoPVPDB.places.wsg.racials.Troll"))
        for name, objectives in (("Warsong Gulch", "Flag return"), ("Arathi Basin", "Bases"), ("Alterac Valley", "Towers and graveyards")):
            self.assertEqual(choices(lua, f"settingsWindow.row({page(name)}, 'Timers')"), "Game start|Spirit healer|" + objectives)

    def test_a_setting_under_a_switch_greys_while_it_is_off(self):
        lua = load()
        wsg, s = page("Warsong Gulch"), sizes("Warsong Gulch")
        under = [f"settingsWindow.row({wsg}, 'Racial cooldowns')", f"settingsWindow.row({wsg}, 'Sap on click')",
                 f"settingsWindow.row({page('Open World')}, 'Rows shown')",
                 *(by_setting(s, f"AutoPVP_wsg_{k}") for k in ("width", "height", "text"))]
        bars = [by_setting(s, f"AutoPVP_wsg_{k}") for k in ("barWidth", "barHeight")]
        self.assertTrue(all(lua.eval(f"settingsWindow.enabled({r})") for r in under + bars))
        lua.execute("settingsWindow.use('AutoPVP_wsg_show', false); settingsWindow.use('AutoPVP_wsg_stealth', false);"
                    " settingsWindow.use('AutoPVP_world_spy', false)")
        self.assertEqual([lua.eval(f"settingsWindow.enabled({r})") for r in under + bars], [False] * 6 + [True, True])

    def test_the_preview_button_shows_that_places_frames_and_hides_them(self):
        lua = load()
        lua.execute(f"settingsWindow.click(settingsWindow.row({page('Alterac Valley')}, 'Preview frames'))")
        self.assertEqual(lua.eval("__addon_ns.previewing"), "av")
        lua.execute(f"settingsWindow.click(settingsWindow.row({sizes('Arenas')}, 'Preview frames'))")
        self.assertEqual(lua.eval("__addon_ns.previewing"), "arena")
        lua.execute(f"settingsWindow.click(settingsWindow.row({page('Arenas')}, 'Preview frames'))")
        self.assertIsNone(lua.eval("__addon_ns.previewing"))

    def test_a_size_changes_the_frames_at_once_where_you_are(self):
        lua = load()
        lua.execute("enter('Arathi Basin'); line('Grom claims the Stables! If left unchallenged, the Horde will control it in 1 minute!')")
        lua.execute("settingsWindow.use('AutoPVP_ab_barHeight', 30); settingsWindow.use('AutoPVP_wsg_barHeight', 16)")
        self.assertEqual(lua.eval("AutoPVP_Bases.rows[1]:GetHeight()"), 30)

    def test_slash_opens_the_page_of_where_you_are(self):
        lua = load()
        self.assertEqual([lua.eval(f"SLASH_AUTOPVP{i}") for i in (1, 2, 3)], ["/autopvp", "/abg", "/aa"])
        for place, name in ((None, "AutoPVP"), ("Warsong Gulch", "Warsong Gulch"), ("Thorn Gorge", "Arathi Basin")):
            lua.execute(f"enter({repr(place) if place else 'nil'}); SlashCmdList.AUTOPVP('')")
            self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), name)
        lua.execute("enter('Blood Ring', true); SlashCmdList.AUTOPVP('')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Arenas")
        lua.execute("SlashCmdList.AUTOPVP('q xx')")
        self.assertIsNotNone(lua.eval("heard('Queue words')"))


class Switches(unittest.TestCase):
    """What each switch of a place's page turns off, there only."""

    def test_a_timer_switched_off_hides_its_bars_while_they_run_on(self):
        lua = load()
        lua.execute("eventLag = 0")  # exact times: GetTime() reads no later during events (wowkit)
        lua.execute("enter('Arathi Basin'); line('Grom claims the Stables! If left unchallenged, the Horde will control it in 1 minute!')")
        lua.execute("line('The battle for Arathi Basin begins in 1 minute.')")
        lua.execute("settingsWindow.tick('AutoPVP_ab_timers', 'Bases', false); settingsWindow.tick('AutoPVP_wsg_timers', 'Game start', false)")
        self.assertFalse(lua.eval("AutoPVP_Bases:IsShown()"))
        self.assertTrue(lua.eval("AutoPVP_Start:IsShown()"))  # Warsong Gulch's switch
        lua.execute("step(10); settingsWindow.tick('AutoPVP_ab_timers', 'Bases', true)")
        self.assertTrue(lua.eval("AutoPVP_Bases:IsShown()"))
        self.assertEqual(lua.eval("clock(AutoPVP_Bases.rows[1].clock)"), "50")

    def test_the_win_estimate_switch(self):
        lua = load(CLAUDES_TICKS)
        states = "worldStates = { 'Bases: 2  Resources: 1000/2000', 'Bases: 3  Resources: %d/2000' }; fire('UPDATE_WORLD_STATES'); step()"
        lua.execute("enter('Arathi Basin'); " + states % 1000)
        self.assertTrue(lua.eval("AutoPVP_Estimate:IsShown()"))
        lua.execute("settingsWindow.use('AutoPVP_ab_estimate', false); " + states % 1100)
        self.assertFalse(lua.eval("AutoPVP_Estimate:IsShown()"))
        lua.execute("settingsWindow.use('AutoPVP_ab_estimate', true)")
        self.assertTrue(lua.eval("AutoPVP_Estimate:IsShown()"))

    def test_the_carrier_cards_switched_off_and_efc_still_targets_him(self):
        lua = load()
        match(lua)
        seen(lua, ROGUE)
        lua.execute("settingsWindow.use('AutoPVP_wsg_carriers', false);"
                    " line('The Horde flag was picked up by Thandril-NZ!', 'CHAT_MSG_BG_SYSTEM_ALLIANCE')")
        self.assertFalse(lua.eval("AutoPVP_AllianceCarrier:IsShown()"))
        # No look at his yards for a card nobody sees.
        lua.execute(f"units['{ROGUE}'].yards = 43; step(0.5)")
        self.assertNotIn("43", lua.eval("AutoPVP_AllianceCarrier.yards.text or ''"))
        lua.execute("SlashCmdList.AUTOPVP('efc')")
        self.assertTrue(lua.eval("said('^target:Thandril%-NZ$')"))
        lua.execute("settingsWindow.use('AutoPVP_wsg_carriers', true); step(0.5)")
        self.assertTrue(lua.eval("AutoPVP_AllianceCarrier:IsShown()"))
        self.assertIn("43", lua.eval("AutoPVP_AllianceCarrier.yards.text"))

    def test_flag_warnings_switched_off_warn_of_nothing_and_watch_nobody(self):
        lua = load(SPOTS)
        arathi(lua, (1170, 1199))
        lua.execute("settingsWindow.use('AutoPVP_ab_flagWatch', false)")
        lua.execute(f"units['{FOE}'].cast = {{ name = 'Opening', from = now, to = now + 5 }}; fireGUID('UNIT_SPELLCAST_START', '{FOE}')")
        self.assertFalse(lua.eval("AutoPVP_FlagCard:IsShown()"))
        self.assertFalse(lua.eval("said('sound:igPVPUpdate')"))
        self.assertNotIn("OPENING", lua.eval("row(1).status.text"))
        lua.execute(f"fireGUID('UNIT_SPELLCAST_STOP', '{FOE}'); timersBefore = liveTimers();"
                    f" units['{FOE}'].visible = false; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', false);"
                    f" units['{FOE}'].visible = true; fireGUID('UNIT_VISIBILITY_CHANGED', '{FOE}', true)")
        self.assertEqual(lua.eval("liveTimers() - timersBefore"), 0)  # no look at who stands at a flag
        lua.execute("step(1)")
        self.assertFalse(lua.eval("AutoPVP_FlagCard:IsShown()"))

    def test_the_stealth_card_switched_off_shows_and_rings_nothing_and_on_again_shows_him(self):
        lua = load()
        match(lua)
        seen(lua, ROGUE)
        lua.execute(f"settingsWindow.use('AutoPVP_wsg_stealth', false); fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{ROGUE}', 'c', 1787); step(1)")
        self.assertFalse(lua.eval("AutoPVP_StealthCard:IsShown()"))
        self.assertEqual(lua.eval("count('sound:RaidWarning')"), 0)
        lua.execute("SlashCmdList.AUTOPVP('sap')")
        self.assertFalse(lua.eval("said('CastAtUnit')"))
        self.assertIn("STEALTH", lua.eval("row(2).status.text"))  # the row still says it
        lua.execute("settingsWindow.use('AutoPVP_wsg_stealth', true)")
        self.assertTrue(lua.eval("AutoPVP_StealthCard:IsShown()"))
        lua.execute("settingsWindow.use('AutoPVP_av_stealth', false)")
        self.assertTrue(lua.eval("AutoPVP_StealthCard:IsShown()"))  # Alterac Valley's

    def test_in_an_arena_the_ambush_card_goes_with_the_stealth_card(self):
        lua = arena()
        lua.execute(f"settingsWindow.use('AutoPVP_arena_stealth', false);"
                    f" enemy('{FOE}', {{ name = 'Elf', class = 'ROGUE', visible = false }}); aura('{FOE}', 1787);"
                    f" fire('BUFF_ADDED_OTHER', '{FOE}', 1, 1787, 1, 60, 3, 0); fire('SPELL_GO_OTHER', 0, 11297, '{FOE}', '{MATE}')")
        self.assertFalse(lua.eval("AutoPVP_StealthCard:IsShown()"))
        self.assertEqual(lua.eval("count('sound:RaidWarning')"), 0)

    def test_pets_and_the_drinking_alert_have_their_switches(self):
        lua = arena()
        lua.execute(f"enemy('{FOE}', {{ name = 'Hunt', class = 'HUNTER' }}); plate('{FOE}');"
                    f" unit('0xF140000000000D01', {{ name = 'Wolf', enemy = true, owner = '{FOE}' }}); plate('0xF140000000000D01')")
        self.assertTrue(lua.eval("AutoPVP_Pets:IsShown()"))
        lua.execute("settingsWindow.use('AutoPVP_arena_pets', false); settingsWindow.use('AutoPVP_arena_drink', false)")
        self.assertFalse(lua.eval("AutoPVP_Pets:IsShown()"))
        lua.execute(f"auraEvent('{FOE}', {{ aura('{FOE}', 1137, 'Drink') }})")
        self.assertEqual(lua.eval("count('error:Hunt is drinking')"), 0)
        lua.execute("settingsWindow.use('AutoPVP_arena_pets', true)")
        self.assertTrue(lua.eval("AutoPVP_Pets:IsShown()"))

    def test_what_a_battleground_row_shows(self):
        lua = load()
        match(lua)
        seen(lua, ROGUE)
        r = "row(2)"
        lua.execute(f"units['{ROGUE}'].yards = 60; step(0.5); setTarget('{ROGUE}'); step();"
                    f" units['{ROGUE}'].cast = {{ name = 'Frostbolt', icon = 'i', from = now, to = now + 2.5 }}; fireGUID('UNIT_SPELLCAST_START', '{ROGUE}')")
        self.assertEqual([lua.eval(f"{r}.{p}:IsShown() and true or false") for p in ("cast", "trinket", "stripe")], [True, True, True])
        self.assertEqual(lua.eval(f"{r}.count.text"), "1")
        self.assertIn("1 in range", lua.eval("AutoPVP_Enemies.title.text"))
        self.assertEqual(lua.eval(f"select(2, {r}.racial:GetPoint()) == {r}.trinket"), True)
        for label in ("Cast bars", "PvP trinket", "Target count", "In range"):
            lua.execute(f"settingsWindow.tick('AutoPVP_wsg_parts', '{label}', false)")
        self.assertEqual([lua.eval(f"{r}.{p}:IsShown() and true or false") for p in ("cast", "trinket", "stripe")], [False, False, False])
        self.assertEqual(lua.eval(f"{r}.count.text"), "")
        self.assertNotIn("in range", lua.eval("AutoPVP_Enemies.title.text"))
        # The racial takes the trinket's place.
        self.assertEqual(lua.eval(f"select(2, {r}.racial:GetPoint()) == {r}"), True)
        lua.execute(f"units['{ROGUE}'].cast = {{ name = 'Frostbolt', icon = 'i', from = now, to = now + 2.5 }}; fireGUID('UNIT_SPELLCAST_START', '{ROGUE}')")
        self.assertFalse(lua.eval(f"{r}.cast:IsShown()"))

    def test_what_an_arena_row_shows(self):
        lua = ready()
        lua.execute("eventLag = 0")  # exact times: GetTime() reads no later during events (wowkit)
        lua.execute(f"fireGUID('UNIT_SPELLCAST_SUCCEEDED', '{FOE}', nil, {KICK}); step()")
        self.assertTrue(shown(lua, "row(1).lane[1]"))
        self.assertTrue(lua.eval("row(1).power:IsShown()"))
        self.assertEqual(lua.eval("AutoPVP_Enemies:GetHeight()"), 18 + 2 * (32 + 9))
        lua.execute("settingsWindow.tick('AutoPVP_arena_parts', 'Cooldowns', false); settingsWindow.tick('AutoPVP_arena_parts', 'Power bar', false)")
        self.assertFalse(shown(lua, "row(1).lane[1]"))
        self.assertFalse(lua.eval("row(1).power:IsShown()"))
        self.assertEqual(lua.eval("AutoPVP_Enemies:GetHeight()"), 18 + 2 * (32 + 3))  # no room kept for the power bar

    def test_a_frame_switched_off_is_left_out_of_the_preview(self):
        lua = load()
        lua.execute("settingsWindow.use('AutoPVP_ab_estimate', false); settingsWindow.use('AutoPVP_ab_flagWatch', false);"
                    " settingsWindow.use('AutoPVP_ab_stealth', false); settingsWindow.tick('AutoPVP_ab_timers', 'Game start', false);"
                    " __addon_ns.Preview('ab')")
        for name in ("AutoPVP_Estimate", "AutoPVP_FlagCard", "AutoPVP_StealthCard", "AutoPVP_Start"):
            self.assertFalse(lua.eval(f"{name}:IsShown()"), name)
        for name in ("AutoPVP_Enemies", "AutoPVP_Bases", "AutoPVP_Wave"):
            self.assertTrue(lua.eval(f"{name}:IsShown()"), name)
        lua.execute("settingsWindow.use('AutoPVP_wsg_carriers', false); __addon_ns.Preview('wsg')")
        self.assertFalse(lua.eval("AutoPVP_HordeCarrier:IsShown() or AutoPVP_AllianceCarrier:IsShown()"))
        self.assertTrue(lua.eval("AutoPVP_StealthCard:IsShown()"))  # Warsong Gulch's is on


class Saved(unittest.TestCase):
    def test_junk_is_swept_and_the_learned_numbers_and_places_kept(self):
        lua = load("AutoPVPDB = { AutoAccept = true, popAlert = 'x', ticks = { [3] = { gain = 10, every = 5, n = 1 } },"
                   " spots = { [529] = { Farm = { x = 1, y = 2, n = 3 } } }, dr = { stun = { 2, 0 } }, lastFoes = {},"
                   " shares = { ['Kidney Shot|Kidney Shot'] = { 2, 0 } },"
                   " places = { wsg = { width = 180, spy = true, frames = { AutoPVP_Queue = { 5, -6 } } } } }")
        self.assertIsNone(lua.eval("AutoPVPDB.AutoAccept"))
        self.assertTrue(lua.eval("AutoPVPDB.popAlert"))
        self.assertEqual(lua.eval("AutoPVPDB.ticks[3].every"), 5)
        self.assertEqual(lua.eval("AutoPVPDB.spots[529].Farm.n"), 3)
        self.assertEqual(lua.eval("AutoPVPDB.shares['Kidney Shot|Kidney Shot'][1]"), 2)
        self.assertIsNone(lua.eval("AutoPVPDB.dr"))  # one rule per kind, retired 2026-12-07
        self.assertEqual(lua.eval("AutoPVPDB.places.wsg.width"), 180)
        self.assertEqual(lua.eval("AutoPVPDB.places.wsg.frames.AutoPVP_Queue[2]"), -6)
        self.assertEqual(lua.eval("AutoPVPDB.places.wsg.height"), 25)
        self.assertIsNone(lua.eval("AutoPVPDB.places.wsg.spy"))  # an Open World setting

    def test_nothing_is_queued_for_a_new_player(self):
        lua = load()
        lua.execute("step(5)")
        self.assertEqual(requests(lua), [])


class Minimap(unittest.TestCase):
    def open(self, lua):
        lua.execute("AutoPVP_Minimap:Click()")
        return lua.eval("menu:texts()")

    QUEUES = "AutoPVP|Warsong Gulch|Arathi Basin|Alterac Valley|Arena: Skirmish|Leave queues|-|"

    def test_the_menu_queues_and_switches_this_places_frames(self):
        lua = load()
        self.assertEqual(self.open(lua), self.QUEUES + "Spy list|Stealth card|Warning sounds|Preview frames|Settings")
        lua.execute("menu:item('Arathi Basin'):pick(); menu:item('Warning sounds'):pick()")
        self.assertEqual(requests(lua), ["request:Arathi"])
        self.assertFalse(lua.eval("AutoPVPDB.places.world.sounds"))
        lua.execute("AutoPVPDB.places.wsg.queue = true; AutoPVPDB.places.arena.kind = '2v2'")
        self.assertIn("AutoPVP|Queue now|", self.open(lua))
        self.assertIn("Arena: Rated 2v2", lua.eval("menu:texts()"))

    def test_in_a_match_it_has_that_matchs_switches_and_no_queues(self):
        lua = load()
        lua.execute("enter('Alterac Valley')")
        self.assertEqual(self.open(lua), "AutoPVP|Enemy frame|Stealth card|Warning sounds|Preview frames|Settings")
        lua.execute("menu:item('Enemy frame'):pick(); menu:item('Stealth card'):pick()")
        self.assertFalse(lua.eval("AutoPVPDB.places.av.show or Settings.GetSetting('AutoPVP_av_show'):GetValue()"))
        self.assertFalse(lua.eval("AutoPVPDB.places.av.stealth"))
        self.assertTrue(lua.eval("AutoPVPDB.places.ab.show and AutoPVPDB.places.ab.stealth"))
        lua.execute("menu:item('Preview frames'):pick()")
        self.assertEqual(lua.eval("__addon_ns.previewing"), "av")

    def test_a_queue_you_are_in_says_so_and_leave_leaves_it(self):
        lua = load()
        lua.execute("queues[1] = { status = 'queued', map = 'Warsong Gulch', waited = 135000 }")
        self.assertIn("Warsong Gulch (in queue)", self.open(lua))
        lua.execute("menu:item('Leave queues'):pick()")
        self.assertIn("port:1:nil", list(lua.eval("log").values()))

    def test_settings_and_a_right_click_open_the_page(self):
        lua = load()
        self.open(lua)
        lua.execute("menu:item('Settings'):pick()")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "AutoPVP")
        lua.execute("settingsWindow.opened = nil AutoPVP_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "AutoPVP")

    def test_the_tooltip_names_each_queue_and_the_time_waited(self):
        lua = load()
        tip = ("lines = {} function GameTooltip:SetText(t) lines = { t } end function GameTooltip:AddLine(t) lines[#lines + 1] = t end ")
        lua.execute(tip + "queues[1] = { status = 'queued', map = 'Warsong Gulch', waited = 135000 } "
                    "queues[2] = { status = 'confirm', map = 'ARENA' } run(AutoPVP_Minimap, 'OnEnter')")
        self.assertEqual(list(lua.eval("lines").values())[:3], ["AutoPVP", "Warsong Gulch: in queue 2:15", "Arena: ready to enter"])
        lua.execute(tip + "queues[1], queues[2] = {}, {} run(AutoPVP_Minimap, 'OnEnter')")
        self.assertEqual(list(lua.eval("lines").values())[1], "In no queue")

    def test_a_drag_saves_the_angle_and_the_switch_hides_it(self):
        lua = load()
        lua.execute("b = AutoPVP_Minimap run(b, 'OnDragStart') cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("AutoPVPDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"), "no OnUpdate once let go")
        lua.execute("settingsWindow.use('AutoPVP_minimap', false)")
        self.assertFalse(lua.eval("AutoPVP_Minimap:IsShown()"))
        again = load("AutoPVPDB = { minimap = false, minimapAngle = 90 }")
        self.assertFalse(again.eval("AutoPVP_Minimap:IsShown()"))
        self.assertEqual(again.eval("AutoPVPDB.minimapAngle"), 90, "the sweep keeps it")


if __name__ == "__main__":
    unittest.main()
