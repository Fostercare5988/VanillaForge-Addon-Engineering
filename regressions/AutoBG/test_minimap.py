"""AutoBG 1.1.0: the minimap button (the user's choice, 2026-11-29). A click opens
the queue menu: Queue now for what the page picks, any battleground or the
arena on its own, Leave queues, Settings; the tooltip says what you are queued
for and how long you have waited; a right-click opens the page; a drag moves it
round the minimap and saves the angle; the page's switch hides it.
"""
import unittest
from abg_env import load


def requests(lua):
    return [l for l in lua.eval("log").values() if l.startswith("request:") or l.startswith("arena:")]


def open_menu(lua):
    lua.execute("AutoBG_Minimap:Click()")
    return lua.eval("menu:texts()")


class Menu(unittest.TestCase):
    def test_each_battleground_on_its_own_and_queue_now_for_the_picked_ones(self):
        lua = load("AutoBGDB = { queueOnLogin = false, queueAV = false }")
        self.assertEqual(open_menu(lua), "AutoBG|Warsong Gulch|Arathi Basin|Alterac Valley|Arena: Skirmish|-|"
                                         "Leave queues|Settings", "nothing picked: no Queue now")
        lua.execute("menu:item('Arathi Basin'):pick()")
        self.assertEqual(requests(lua), ["request:Arathi"])
        lua.execute("AutoBGDB.queueWSG, AutoBGDB.arenaType = true, '2v2'")
        self.assertEqual(open_menu(lua), "AutoBG|Queue now|Warsong Gulch|Arathi Basin|Alterac Valley|"
                                         "Arena: Rated 2v2|-|Leave queues|Settings")

    def test_a_queue_you_are_in_says_so_and_leave_leaves_it(self):
        lua = load("AutoBGDB = { queueOnLogin = false }")
        lua.execute("queues[1] = { status = 'queued', map = 'Warsong Gulch', waited = 135000 }")
        self.assertIn("Warsong Gulch (in queue)", open_menu(lua))
        lua.execute("menu:item('Leave queues'):pick()")
        self.assertIn("port:1:nil", list(lua.eval("log").values()))

    def test_settings_and_a_right_click_open_the_page(self):
        lua = load()
        open_menu(lua)
        lua.execute("menu:item('Settings'):pick()")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "AutoBG")
        lua.execute("settingsWindow.opened = nil AutoBG_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "AutoBG")


class Button(unittest.TestCase):
    TIP = ("lines = {} function GameTooltip:SetText(t) lines = { t } end "
           "function GameTooltip:AddLine(t) lines[#lines + 1] = t end")

    def test_the_tooltip_names_each_queue_and_the_time_waited(self):
        lua = load("AutoBGDB = { queueOnLogin = false }")
        lua.execute(self.TIP + " queues[1] = { status = 'queued', map = 'Warsong Gulch', waited = 135000 } "
                    "queues[2] = { status = 'confirm', map = 'ARENA' } run(AutoBG_Minimap, 'OnEnter')")
        lines = list(lua.eval("lines").values())
        self.assertEqual(lines[:3], ["AutoBG", "Warsong Gulch: in queue 2:15", "Arena: ready to enter"])
        lua.execute(self.TIP + " queues[1], queues[2] = {}, {} run(AutoBG_Minimap, 'OnEnter')")
        self.assertEqual(list(lua.eval("lines").values())[1], "In no queue")

    def test_a_drag_saves_the_angle_and_the_switch_hides_it(self):
        lua = load()
        lua.execute("b = AutoBG_Minimap run(b, 'OnDragStart') "
                    "cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("AutoBGDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"), "no OnUpdate once let go")
        lua.execute("settingsWindow.use('AutoBG_minimap', false)")
        self.assertFalse(lua.eval("AutoBG_Minimap:IsShown()"))
        again = load("AutoBGDB = { minimap = false, minimapAngle = 90 }")
        self.assertFalse(again.eval("AutoBG_Minimap:IsShown()"))
        self.assertEqual(again.eval("AutoBGDB.minimapAngle"), 90, "the sweep keeps it")


if __name__ == "__main__":
    unittest.main()
