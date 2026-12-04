"""The settings: one page for what is the same everywhere and one for each place
(the player, 2026-12-04: "when we make settings for WSG, those settings should be saved
just for WSG", "we don't want to scroll around to find things"), the saved table, the
slash words and the minimap button."""
import unittest
from pvp_env import load

PAGES = {"wsg": "Warsong Gulch", "ab": "Arathi Basin", "av": "Alterac Valley", "arena": "Arenas", "world": "Open World"}
MATCH = "Queue for it|{release}Leave when it ends|Queue again after leaving|Enemy frame|Rows show|Width|Height|Text size|"
SAME = "Timer bar width|Timer bar height|Warning sounds|Sap on click|Preview frames"


def page(name):
    return f"settingsWindow.find('{name}')"


def rows(lua, name):
    return lua.eval(f'''(function()
        local out = {{}}
        for _, r in ipairs({page(name)}.layout.rows) do out[#out + 1] = r:GetName() end
        return table.concat(out, '|')
    end)()''')


def requests(lua):
    return [l for l in lua.eval("log").values() if l.startswith("request:") or l.startswith("arena:")]


class Pages(unittest.TestCase):
    def test_a_page_per_place_that_fits_without_scrolling(self):
        lua = load()
        self.assertEqual(rows(lua, "AutoPVP"), "Queue at login|Leave queues|Sound and flash when it pops|Minimap button")
        for key in ("wsg", "ab", "av"):
            self.assertEqual(rows(lua, PAGES[key]), MATCH.format(release="Release when you die|") + SAME)
        self.assertEqual(rows(lua, "Arenas"), MATCH.format(release="") + SAME)
        self.assertEqual(rows(lua, "Open World"), "Spy list|Rows shown|" + SAME)
        for name in ["AutoPVP", *PAGES.values()]:
            self.assertLessEqual(lua.eval(f"#{page(name)}.layout.rows"), 14, name)
        self.assertNotIn("Sap on click", rows(load(setup="me.class = 'MAGE'"), "Open World"))

    def test_a_setting_is_saved_for_its_place_only(self):
        lua = load()
        lua.execute("settingsWindow.use('AutoPVP_wsg_width', 260); settingsWindow.use('AutoPVP_wsg_sounds', false);"
                    " settingsWindow.use('AutoPVP_arena_barHeight', 30); settingsWindow.use('AutoPVP_ab_NightElf', false)")
        places = "AutoPVPDB.places"
        self.assertEqual([lua.eval(f"{places}.{k}.width") for k in ("wsg", "ab", "av", "arena")], [260, 145, 210, 200])
        self.assertEqual([lua.eval(f"{places}.{k}.sounds") for k in PAGES], [False, True, True, True, True])
        self.assertEqual([lua.eval(f"{places}.{k}.barHeight") for k in PAGES], [22, 22, 22, 30, 22])
        self.assertIsNone(lua.eval(f"{places}.wsg.racials.NightElf == false or nil"))
        self.assertFalse(lua.eval(f"{places}.ab.racials.NightElf"))

    def test_defaults_puts_one_page_back_the_menu_ticks_too(self):
        lua = load("AutoPVPDB = { places = { wsg = { width = 260, yards = false, racials = { Orc = false } }, ab = { width = 170 } } }")
        lua.execute(f"settingsWindow.defaults({page('Warsong Gulch')})")
        self.assertEqual(lua.eval("AutoPVPDB.places.wsg.width"), 195)
        self.assertTrue(lua.eval("AutoPVPDB.places.wsg.yards and AutoPVPDB.places.wsg.racials.Orc"))
        self.assertEqual(lua.eval("AutoPVPDB.places.ab.width"), 170)

    def test_rows_show_is_a_menu_of_ticks(self):
        lua = load()
        lua.execute(f"settingsWindow.click(settingsWindow.row({page('Arathi Basin')}, 'Rows show'))")
        self.assertEqual(lua.eval("menu:texts()"), "Realm names|Distance in yards|Racial cooldowns|Perception|Stoneform|Shadowmeld|"
                         "Escape Artist|Blood Fury|Will of the Forsaken|War Stomp|Berserking")
        self.assertFalse(lua.eval("menu:item('Realm names'):selected()"))
        lua.execute("menu:item('Realm names'):pick(); menu:item('Blood Fury'):pick()")
        self.assertTrue(lua.eval("AutoPVPDB.places.ab.realm and menu:item('Realm names'):selected()"))
        self.assertFalse(lua.eval("AutoPVPDB.places.ab.racials.Orc or AutoPVPDB.places.wsg.realm"))

    def test_the_preview_button_shows_that_places_frames_and_hides_them(self):
        lua = load()
        row = f"settingsWindow.row({page('Alterac Valley')}, 'Preview frames')"
        lua.execute(f"settingsWindow.click({row})")
        self.assertEqual(lua.eval("__addon_ns.previewing"), "av")
        lua.execute(f"settingsWindow.click(settingsWindow.row({page('Arenas')}, 'Preview frames'))")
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


class Saved(unittest.TestCase):
    def test_junk_is_swept_and_the_learned_numbers_and_places_kept(self):
        lua = load("AutoPVPDB = { AutoAccept = true, popAlert = 'x', ticks = { [3] = { gain = 10, every = 5, n = 1 } },"
                   " spots = { [529] = { Farm = { x = 1, y = 2, n = 3 } } }, dr = { stun = { 2, 0 } }, lastFoes = {},"
                   " places = { wsg = { width = 180, spy = true, frames = { AutoPVP_Queue = { 5, -6 } } } } }")
        self.assertIsNone(lua.eval("AutoPVPDB.AutoAccept"))
        self.assertTrue(lua.eval("AutoPVPDB.popAlert"))
        self.assertEqual(lua.eval("AutoPVPDB.ticks[3].every"), 5)
        self.assertEqual(lua.eval("AutoPVPDB.spots[529].Farm.n"), 3)
        self.assertEqual(lua.eval("AutoPVPDB.dr.stun[1]"), 2)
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
        self.assertEqual(self.open(lua), self.QUEUES + "Spy list|Warning sounds|Preview frames|Settings")
        lua.execute("menu:item('Arathi Basin'):pick(); menu:item('Warning sounds'):pick()")
        self.assertEqual(requests(lua), ["request:Arathi"])
        self.assertFalse(lua.eval("AutoPVPDB.places.world.sounds"))
        lua.execute("AutoPVPDB.places.wsg.queue = true; AutoPVPDB.places.arena.kind = '2v2'")
        self.assertIn("AutoPVP|Queue now|", self.open(lua))
        self.assertIn("Arena: Rated 2v2", lua.eval("menu:texts()"))

    def test_in_a_match_it_has_that_matchs_switches_and_no_queues(self):
        lua = load()
        lua.execute("enter('Warsong Gulch')")
        self.assertEqual(self.open(lua), "AutoPVP|Enemy frame|Warning sounds|Preview frames|Settings")
        lua.execute("menu:item('Enemy frame'):pick()")
        self.assertFalse(lua.eval("AutoPVPDB.places.wsg.show or Settings.GetSetting('AutoPVP_wsg_show'):GetValue()"))
        self.assertTrue(lua.eval("AutoPVPDB.places.ab.show"))
        lua.execute("menu:item('Preview frames'):pick()")
        self.assertEqual(lua.eval("__addon_ns.previewing"), "wsg")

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
