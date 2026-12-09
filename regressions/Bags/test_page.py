"""Bags 1.1.0: a page of its own (the user's choice, 2026-11-29: "there are no
settings"): columns for the bags and the bank windows, the size of both, the
quality borders and the new-item glow, /bags. Today's look is the default.
"""
import unittest
from bags_env import load, frame

PAGE = "settingsWindow.find('Bags')"


def opened(saved=None, setup=""):
    lua = load(saved, setup=setup)
    lua.execute("ToggleBackpack()")
    frame(lua)
    return lua


class Page(unittest.TestCase):
    def test_the_rows_and_todays_look_as_the_defaults(self):
        lua = load()
        rows = lua.eval(f"(function() local t = {{}} for _, r in ipairs({PAGE}.layout.rows) do "
                        "t[#t + 1] = r.data.name end return table.concat(t, '|') end)()")
        self.assertEqual(rows, "Windows|Bag columns|Bank columns|Size|Your bags|Items|Quality borders|New-item glow"
                         "|Minimap|Minimap button")
        for key, value in {"columns": 12, "bankColumns": 12, "scale": 1, "quality": True, "glow": True}.items():
            self.assertEqual(lua.eval(f"BagsDB.{key}"), value, key)

    def test_bags_opens_the_page(self):
        lua = load()
        lua.execute("SlashCmdList.BAGS('')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Bags")

    def test_the_new_keys_survive_the_sweep(self):
        lua = load("BagsDB = { columns = 16, glow = false, cols = 10 }")
        self.assertEqual(lua.eval("BagsDB.columns"), 16)
        self.assertFalse(lua.eval("BagsDB.glow"))
        self.assertIsNone(lua.eval("BagsDB.cols"))


class Windows(unittest.TestCase):
    def test_bag_columns_lay_the_open_window_out_again(self):
        lua = opened()
        lua.execute("settingsWindow.use('Bags_columns', 16)")
        frame(lua)
        self.assertEqual(lua.eval("BagsInventory:GetWidth()"), 16 * 40 + 13)
        self.assertEqual(lua.eval("(select(4, button('inventory', 0, 16):GetPoint(1)))"), 8 + 15 * 40)
        self.assertEqual(lua.eval("(select(5, button('inventory', 1, 1):GetPoint(1)))"), -30 - 40,
                         "the 17th slot starts the second row")

    def test_ten_columns_and_the_title_makes_room(self):
        # 1.3.1 (players asked for 10): the bags window's top line has no room
        # for "'s Inventory" under 12 columns; the bank's keeps its words.
        lua = opened()
        self.assertEqual(lua.eval("BagsInventory.title:GetText()"), "Claude's Inventory")
        lua.execute("settingsWindow.use('Bags_columns', 10); settingsWindow.use('Bags_bankColumns', 10)")
        frame(lua)
        self.assertEqual(lua.eval("BagsInventory:GetWidth()"), 10 * 40 + 13)
        self.assertEqual(lua.eval("BagsInventory.title:GetText()"), "Claude")
        lua.execute("BagsBank:Open()")
        frame(lua)
        self.assertEqual(lua.eval("BagsBank:GetWidth()"), 10 * 40 + 13)
        self.assertEqual(lua.eval("BagsBank.title:GetText()"), "Claude's Bank")

    def test_bank_columns_leave_the_bags_window_alone(self):
        lua = opened("BagsDB = { bankColumns = 20 }")
        self.assertEqual(lua.eval("BagsInventory:GetWidth()"), 12 * 40 + 13)

    def test_size_scales_both_and_keeps_the_top_left(self):
        lua = opened()
        left, top = lua.eval("BagsInventory:GetLeft()"), lua.eval("BagsInventory:GetTop()")
        lua.execute("settingsWindow.use('Bags_scale', 0.8)")
        self.assertEqual(lua.eval("BagsInventory:GetScale()"), 0.8)
        self.assertEqual(lua.eval("BagsBank:GetScale()"), 0.8)
        point = list(lua.eval("{ BagsInventory:GetPoint(1) }").values())
        self.assertEqual(point[0], "TOPLEFT")
        self.assertAlmostEqual(point[3], left / 0.8)
        self.assertAlmostEqual(point[4], top / 0.8)
        self.assertEqual(load("BagsDB = { scale = 1.2 }").eval("BagsBank:GetScale()"), 1.2, "from the first frame")


class Items(unittest.TestCase):
    def test_quality_borders_off_and_on(self):
        lua = opened()
        legendary = "button('inventory', 1, 2)"
        self.assertTrue(lua.eval(f"bordered({legendary})"))
        lua.execute("settingsWindow.use('Bags_quality', false)")
        frame(lua)
        self.assertFalse(lua.eval(f"bordered({legendary})"))
        lua.execute("settingsWindow.use('Bags_quality', true)")
        frame(lua)
        self.assertTrue(lua.eval(f"bordered({legendary})"))

    def test_no_glow_with_the_switch_off(self):
        lua = load("BagsDB = { glow = false }", setup="newItems['0:16'] = true")
        lua.execute("ToggleBackpack()")
        frame(lua)
        b = "button('inventory', 0, 16)"
        self.assertFalse(lua.eval(f"{b}.glow ~= nil and {b}.glow:IsShown()"))


if __name__ == "__main__":
    unittest.main()
