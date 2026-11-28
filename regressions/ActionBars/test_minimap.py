"""The minimap button (1.2.0): a click opens the profiles menu (load, save,
save over the one in use, delete after a question), a right-click the page; a
drag moves it round the minimap and the angle is saved; the page's switch
hides it. The menu goes through the mock MenuUtil (fb_env), nothing is drawn."""
import unittest
from fb_env import load, profiles

SAVED = '''ActionBarsDB = { profiles = {
    PVP = { actions = { [1] = { kind = 'spell', id = 10 } } },
    PVE = { actions = { [1] = { kind = 'spell', id = 20 } } },
}, current = 'PVP' }'''
SETUP = "learn(10) learn(20) bars[1] = { kind = 'spell', id = 10 }"


def open_menu(lua):
    lua.execute("ActionBars_Minimap:Click()")
    return lua.eval("menu:texts()")


class Menu(unittest.TestCase):
    def test_the_profiles_the_one_in_use_ticked_then_save_and_delete(self):
        lua = load(SAVED, SETUP)
        self.assertEqual(open_menu(lua), 'Action bar profiles|PVE|PVP|-|Save bars as new...|Save over "PVP"|'
                                         'Delete|-|Settings')
        self.assertEqual([lua.eval(f"menu:item('{n}'):selected()") for n in ("PVE", "PVP")], [False, True])
        self.assertEqual(lua.eval("menu:item('Delete'):texts()"), "PVE|PVP")

    def test_a_profile_click_loads_it_and_moves_the_tick(self):
        lua = load(SAVED, SETUP)
        open_menu(lua)
        lua.execute("menu:item('PVE'):pick()")
        self.assertEqual(lua.eval("bars[1].id"), 20)
        self.assertTrue(lua.eval("menu:item('PVE'):selected()"))
        self.assertIn('Loaded "PVE"', lua.eval("chatText()"))

    def test_save_over_and_save_as_new(self):
        lua = load(SAVED, SETUP)
        open_menu(lua)
        lua.execute("bars[1] = { kind = 'spell', id = 99 } menu:item('Save over \"PVP\"'):pick()")
        self.assertEqual(lua.eval("ActionBarsDB.profiles.PVP.actions[1].id"), 99)
        lua.execute("menu:item('Save bars as new...'):pick()")
        self.assertEqual(lua.eval("popupShown()"), "ACTIONBARS_NEW")
        lua.execute("accept('Arena')")
        self.assertEqual(profiles(lua), ["Arena", "PVE", "PVP"])
        self.assertEqual(lua.eval("ActionBarsDB.current"), "Arena")

    def test_delete_asks_first(self):
        lua = load(SAVED, SETUP)
        open_menu(lua)
        lua.execute("menu:item('Delete'):item('PVE'):pick()")
        self.assertEqual(lua.eval("popup.text"), 'Delete the profile "PVE"?')
        self.assertEqual(profiles(lua), ["PVE", "PVP"], "nothing goes before Yes")
        lua.execute("accept()")
        self.assertEqual(profiles(lua), ["PVP"])

    def test_without_profiles_only_save_as_new_and_settings(self):
        lua = load()
        self.assertEqual(open_menu(lua), "Action bar profiles|No profiles yet|-|Save bars as new...|-|Settings")

    def test_settings_and_right_click_open_the_page(self):
        lua = load(SAVED, SETUP)
        open_menu(lua)
        lua.execute("menu:item('Settings'):pick()")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "ActionBars")
        lua.execute("settingsWindow.opened = nil ActionBars_Minimap:Click('RightButton')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "ActionBars")

    def test_the_tooltip_names_the_profile_in_use(self):
        lua = load(SAVED, SETUP)
        lua.execute("run(ActionBars_Minimap, 'OnEnter')")
        self.assertIn("In use: PVP", lua.eval("tooltipText()"))


class Button(unittest.TestCase):
    def test_a_drag_moves_it_round_the_minimap_and_saves_the_angle(self):
        lua = load()
        lua.execute("b = ActionBars_Minimap run(b, 'OnDragStart')")
        self.assertIsNotNone(lua.eval("b.scripts.OnUpdate"))
        lua.execute("cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("ActionBarsDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"), "no OnUpdate once let go")
        lua2 = load("ActionBarsDB = { minimapAngle = 90 }")
        point = lua2.eval("{ ActionBars_Minimap:GetPoint(1) }")
        self.assertEqual((round(point[4]), round(point[5])), (0, 80))

    def test_the_page_switch_hides_and_shows_it(self):
        lua = load()
        self.assertTrue(lua.eval("ActionBars_Minimap:IsShown()"))
        lua.execute("settingsWindow.use('ActionBars_minimap', false)")
        self.assertFalse(lua.eval("ActionBars_Minimap:IsShown()"))
        self.assertFalse(load("ActionBarsDB = { minimap = false }").eval("ActionBars_Minimap:IsShown()"))
        lua.execute("settingsWindow.use('ActionBars_minimap', true)")
        self.assertTrue(lua.eval("ActionBars_Minimap:IsShown()"))


if __name__ == "__main__":
    unittest.main()
