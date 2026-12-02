"""The page in ClassicAPI's Settings window and /ab (spec "The page";
tests 13 and 14; 1.2.0: the list opens on the profile in use, the slash
words). Used through the kit's settingsWindow, as a player does.
"""
import unittest
from fb_env import load, profiles

SAVED = '''ActionBarsDB = { profiles = {
    PVP = { actions = { [1] = { kind = 'spell', id = 10 } } },
    PVE = { actions = { [1] = { kind = 'spell', id = 20 } } },
} }'''

PAGE = "settingsWindow.find('ActionBars')"


def row(name):
    return f"settingsWindow.row({PAGE}, '{name}')"


def choices(lua):
    return lua.eval(f'''(function()
        local out = {{}}
        for _, c in ipairs(settingsWindow.choices({row('Profile')})) do out[#out + 1] = c.value .. '=' .. c.label end
        return table.concat(out, '|')
    end)()''')


class Page(unittest.TestCase):
    def test_the_rows_in_play_order(self):
        lua = load(SAVED)
        names = lua.eval(f'''(function()
            local out = {{}}
            for _, r in ipairs({PAGE}.layout.rows) do out[#out + 1] = r:GetName() end
            return table.concat(out, '|')
        end)()''')
        self.assertEqual(names, "Profile|Load|Save over it|Delete|New profile|Minimap button|Bars|Extra bars|Move bars|"
                         "Hide Gryphons|Floating Actionbar|Reduced Actionbar Size|"
                         "Hide Stealth / Stance Bar|Red Out Of Range")
        self.assertTrue(lua.eval(f"{PAGE}.addon"), "listed on the AddOns tab")

    def test_the_list_holds_the_profiles_and_the_first_is_chosen(self):
        lua = load(SAVED)
        self.assertEqual(choices(lua), "PVE=PVE|PVP=PVP")
        self.assertEqual(lua.eval("Settings.GetValue('ActionBars_Profile')"), "PVE")

    def test_without_profiles_the_three_buttons_are_greyed(self):
        lua = load()
        self.assertEqual(choices(lua), "=No profiles yet")
        for name in ("Load", "Save over it", "Delete"):
            self.assertFalse(lua.eval(f"settingsWindow.enabled({row(name)})"), name)
        self.assertTrue(lua.eval(f"settingsWindow.enabled({row('New profile')})"))

    def test_choosing_a_profile_and_load_loads_it(self):
        lua = load(SAVED, "learn(10) learn(20)")
        lua.execute(f"settingsWindow.use('ActionBars_Profile', 'PVP') settingsWindow.click({row('Load')})")
        self.assertEqual(lua.eval("bars[1].id"), 10)

    def test_save_over_it_saves_the_bars_now(self):
        lua = load(SAVED)
        lua.execute(f"bars[1] = {{ kind = 'spell', id = 99 }} settingsWindow.click({row('Save over it')})")
        self.assertEqual(lua.eval("ActionBarsDB.profiles.PVE.actions[1].id"), 99)

    def test_delete_asks_then_removes(self):
        lua = load(SAVED)
        lua.execute(f"settingsWindow.click({row('Delete')})")
        self.assertEqual(lua.eval("popupShown()"), "ACTIONBARS_DELETE")
        self.assertEqual(lua.eval("popup.text"), 'Delete the profile "PVE"?')
        self.assertEqual(profiles(lua), ["PVE", "PVP"], "nothing goes before Yes")
        lua.execute("accept()")
        self.assertEqual(profiles(lua), ["PVP"])
        self.assertEqual(lua.eval("Settings.GetValue('ActionBars_Profile')"), "PVP")
        self.assertIn('Deleted "PVE".', lua.eval("chatText()"))
        lua.execute(f"settingsWindow.click({row('Delete')}) accept()")
        self.assertEqual(lua.eval("Settings.GetValue('ActionBars_Profile')"), "")
        self.assertFalse(lua.eval(f"settingsWindow.enabled({row('Load')})"))

    def test_new_profile_saves_under_the_typed_name_and_chooses_it(self):
        lua = load()
        lua.execute(f"settingsWindow.click({row('New profile')})")
        self.assertEqual(lua.eval("popupShown()"), "ACTIONBARS_NEW")
        lua.execute("accept('')")
        self.assertEqual(lua.eval("popupShown()"), "ACTIONBARS_NEW", "an empty name is refused")
        lua.execute("accept('Arena')")
        self.assertFalse(lua.eval("popupShown()"))
        self.assertEqual(profiles(lua), ["Arena"])
        self.assertEqual(lua.eval("Settings.GetValue('ActionBars_Profile')"), "Arena")
        self.assertTrue(lua.eval(f"settingsWindow.enabled({row('Load')})"))

    def test_the_buttons_are_heard_when_the_choice_changes(self):
        # The window re-greys a row when its parent's setting reports a change.
        lua = load()
        lua.execute('''heard = 0
            Settings.SetOnValueChangedCallback('ActionBars_Profile', function() heard = heard + 1 end)
            StaticPopup_Show('ACTIONBARS_NEW') accept('Arena')''')
        self.assertEqual(lua.eval("heard"), 1)

    def test_defaults_leaves_the_choice(self):
        lua = load(SAVED)
        lua.execute(f"settingsWindow.use('ActionBars_Profile', 'PVP') settingsWindow.defaults({PAGE})")
        self.assertEqual(lua.eval("Settings.GetValue('ActionBars_Profile')"), "PVP")
        self.assertEqual(profiles(lua), ["PVE", "PVP"])

    def test_the_choice_is_not_saved(self):
        lua = load(SAVED)
        lua.execute("settingsWindow.use('ActionBars_Profile', 'PVP')")
        self.assertEqual(lua.eval("ActionBarsDB.profiles.PVP ~= nil"), True)
        self.assertIsNone(lua.eval("ActionBarsDB.Profile"))
        self.assertIsNone(lua.eval("ActionBarsDB.profile"))

    def test_ab_opens_the_page_on_the_profile_in_use(self):
        lua = load(SAVED, "learn(10) learn(20)")
        lua.execute("ActionBars.LoadProfile('PVP') settingsWindow.use('ActionBars_Profile', 'PVE')")
        lua.execute("SlashCmdList.ACTIONBARS('')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "ActionBars")
        self.assertEqual(lua.eval("Settings.GetValue('ActionBars_Profile')"), "PVP")
        self.assertEqual([lua.eval(f"SLASH_ACTIONBARS{i}") for i in (1, 2, 3)], ["/ab", "/actionbars", "/fbars"])

    def test_ab_load_and_save_by_name(self):
        lua = load(SAVED, "learn(10) learn(20)")
        lua.execute("SlashCmdList.ACTIONBARS('load PVP')")
        self.assertEqual(lua.eval("bars[1].id"), 10)
        lua.execute("bars[2] = { kind = 'spell', id = 20 } SlashCmdList.ACTIONBARS('  SAVE  Arena 2v2 ')")
        self.assertEqual(lua.eval("ActionBarsDB.profiles['Arena 2v2'].actions[2].id"), 20)
        self.assertEqual(lua.eval("ActionBarsDB.current"), "Arena 2v2")
        lua.execute("SlashCmdList.ACTIONBARS('help')")
        self.assertIn("/ab load <name>", lua.eval("chatText()"))
        self.assertIsNone(lua.eval("settingsWindow.opened"), "an unknown word opens nothing")


class InUse(unittest.TestCase):
    """The list opens on the profile in use: the last one loaded or saved, here,
    by /ab or by Brainwasher (ActionBars.LoadProfile)."""

    def test_a_load_by_another_addon_moves_the_list_and_marks_it(self):
        lua = load(SAVED, "learn(10) learn(20)")
        lua.execute("ActionBars.LoadProfile('PVP')")
        self.assertEqual(lua.eval("Settings.GetValue('ActionBars_Profile')"), "PVP")
        self.assertEqual(choices(lua), "PVE=PVE|PVP=PVP (in use)")
        self.assertEqual(lua.eval("ActionBarsDB.current"), "PVP", "kept for the next login")

    def test_a_save_puts_the_profile_in_use(self):
        lua = load(SAVED)
        lua.execute("StaticPopup_Show('ACTIONBARS_NEW') accept('Arena')")
        self.assertEqual(choices(lua), "Arena=Arena (in use)|PVE=PVE|PVP=PVP")

    def test_closing_the_window_forgets_a_pick_that_was_not_loaded(self):
        lua = load(SAVED, "learn(10) learn(20)")
        lua.execute("ActionBars.LoadProfile('PVP') SettingsPanel:Show() "
                    "settingsWindow.use('ActionBars_Profile', 'PVE')")
        self.assertEqual(lua.eval("Settings.GetValue('ActionBars_Profile')"), "PVE")
        lua.execute("SettingsPanel:Hide()")
        self.assertEqual(lua.eval("Settings.GetValue('ActionBars_Profile')"), "PVP")

    def test_before_any_load_the_profile_the_bars_match(self):
        lua = load('''ActionBarsDB = { profiles = {
            PVE = { actions = { [1] = { kind = 'spell', id = 20 } } },
            PVP = { actions = { [1] = { kind = 'spell', id = 10 }, [2] = { kind = 'macro', name = 'Kick' } } },
        } }''', "macros[3] = { name = 'Kick', body = '/cast Kick' }")
        lua.execute("bars[1] = { kind = 'spell', id = 10 } bars[2] = { kind = 'macro', id = 3 }")
        self.assertEqual(lua.eval("Settings.GetValue('ActionBars_Profile')"), "PVP")
        self.assertEqual(lua.eval("ActionBarsDB.current"), "PVP")

    def test_deleting_the_profile_in_use_leaves_none_in_use(self):
        lua = load(SAVED, "learn(10) learn(20)")
        lua.execute("ActionBars.LoadProfile('PVP') StaticPopup_Show('ACTIONBARS_DELETE', 'PVP', nil, 'PVP') accept()")
        self.assertIsNone(lua.eval("ActionBarsDB.current"))
        self.assertEqual(lua.eval("Settings.GetValue('ActionBars_Profile')"), "PVE")
        self.assertEqual(choices(lua), "PVE=PVE")


if __name__ == "__main__":
    unittest.main()
