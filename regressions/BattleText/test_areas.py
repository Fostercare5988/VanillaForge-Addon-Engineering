"""Areas the player makes (stage 2 of the deep addon, 2026-12-05): the window's Areas
tab, each area's path, side, height, speed, font, size, outline, transparency and
crits (Core.lua keeps only what differs, beside its place), a new area the Lines tab
can send lines to, and deleting one. Every test logs in fresh.
"""
import unittest
from bt_env import load

HIT = "cleu('SWING_DAMAGE', you, mob, 100, 0, 1)"
CRIT = "cleu('SWING_DAMAGE', you, mob, 250, 0, 1, nil, nil, nil, 1)"


def says(lua, code):
    lua.execute("forget() " + code + " step(0.3)")
    return lua.eval("texts()")


def pick_area(lua, label):
    lua.execute(f"for _, l in ipairs(__addon_ns.areaLines) do if l:IsShown() and l.label:GetText() == '{label}' then "
                "run(l, 'OnClick') end end")


class Look(unittest.TestCase):
    def setUp(self):
        self.lua = load()
        self.lua.execute("__addon_ns.Window('areas')")

    def test_the_list_and_the_defaults(self):
        lua = self.lua
        self.assertEqual(lua.eval("(function() local t = {} for _, l in ipairs(__addon_ns.areaLines) do "
                                  "if l:IsShown() then t[#t + 1] = l.label:GetText() end end return table.concat(t, ',') end)()"),
                         "Hits on you,Notices,Your hits")
        pick_area(lua, "Your hits")
        menus = "__addon_ns.menus.look"
        self.assertEqual(lua.eval(f"selected({menus}.dir)"), "Straight up")
        self.assertEqual(lua.eval(f"selected({menus}.align)"), "Left")
        self.assertEqual(lua.eval(f"selected({menus}.height)"), None, "212 is not a step: no radio is checked")
        self.assertEqual(lua.eval(f"selected({menus}.speed)"), "Like the page")
        self.assertEqual(lua.eval(f"selected({menus}.crits)"), "Pop in the middle")
        self.assertFalse(lua.eval("__addon_ns.areaPanel.delete:IsEnabled()"), "the three stay")

    def test_down_arc_and_in_place(self):
        lua = self.lua
        pick_area(lua, "Your hits")
        lua.execute("pick(__addon_ns.menus.look.dir, 'Straight down')")
        self.assertEqual(lua.eval("BattleTextDB.areas.Outgoing.dir"), "down")
        says(lua, HIT)
        line = "lineOf(last())"
        self.assertEqual((lua.eval(f"{line}.p2.x"), lua.eval(f"{line}.p2.y")), (0, -212))
        lua.execute("pick(__addon_ns.menus.look.dir, 'Arc to the right')")
        says(lua, HIT)
        self.assertEqual((lua.eval(f"{line}.p1.x"), lua.eval(f"{line}.p1.y")), (212 / 3, 106))
        self.assertEqual(lua.eval(f"{line}.move.curve"), "SMOOTH")
        lua.execute("pick(__addon_ns.menus.look.dir, 'In place')")
        says(lua, HIT)
        self.assertEqual(lua.eval(f"{line}.p2.y"), 0)
        self.assertEqual(lua.eval(f"{line}.move.curve"), "NONE")

    def test_height_speed_size_font_outline_alpha_side(self):
        lua = self.lua
        pick_area(lua, "Your hits")
        m = "__addon_ns.menus.look"
        lua.execute(f"pick({m}.height, '300') pick({m}.speed, '150') pick({m}.size, '30') pick({m}.font, 'Morpheus') "
                    f"pick({m}.outline, 'Thick') pick({m}.alpha, '60%') pick({m}.align, 'Right')")
        says(lua, HIT)
        self.assertAlmostEqual(lua.eval("lineOf(last()).move.duration"), 300 / 150)
        self.assertEqual(lua.eval("last().fontSize"), 30)
        self.assertEqual(lua.eval("last().font"), "Fonts\\MORPHEUS.TTF")
        self.assertEqual(lua.eval("last().outline"), "THICKOUTLINE")
        self.assertEqual(lua.eval("__addon_ns.areas.Outgoing.frame:GetAlpha()"), 0.6)
        self.assertEqual(lua.eval("(last():GetPoint(1))"), "BOTTOMRIGHT")
        lua.execute(f"pick({m}.speed, 'Like the page')")
        self.assertIsNone(lua.eval("BattleTextDB.areas.Outgoing.speed"))

    def test_crits_can_scroll(self):
        lua = self.lua
        pick_area(lua, "Your hits")
        lua.execute("pick(__addon_ns.menus.look.crits, 'Scroll')")
        says(lua, CRIT)
        self.assertTrue(lua.eval("lineOf(last()) == __addon_ns.areas.Outgoing.lines[1]"))
        self.assertEqual(lua.eval("last().fontSize"), 26, "still crit size")

    def test_a_dragged_place_keeps_the_look_and_right_click_keeps_it_too(self):
        lua = self.lua
        pick_area(lua, "Your hits")
        lua.execute("pick(__addon_ns.menus.look.dir, 'Straight down') __addon_ns.Move()")
        lua.execute('''for _, w in ipairs(widgets) do
            if w.kind == "Button" and w.parent == BattleTextMover and w.scripts.OnDragStart and w.label:GetText() == "Your hits" then h = w end
        end
        run(h, "OnDragStart") h.left, h.top = 512 + 100 - 60, 384 + 20 + 12 run(h, "OnDragStop")''')
        self.assertEqual((lua.eval("BattleTextDB.areas.Outgoing.x"), lua.eval("BattleTextDB.areas.Outgoing.dir")), (100, "down"))
        lua.execute('run(h, "OnClick", "RightButton")')
        self.assertIsNone(lua.eval("BattleTextDB.areas.Outgoing.x"))
        self.assertEqual(lua.eval("BattleTextDB.areas.Outgoing.dir"), "down")


class Own(unittest.TestCase):
    def test_a_new_area_named_takes_lines_and_goes(self):
        lua = load()
        lua.execute("__addon_ns.Window('areas') run(__addon_ns.areaPanel.delete.parent, 'Show') "
                    "for _, w in ipairs(widgets) do if w.kind == 'Button' and w.text == 'New area' then run(w, 'OnClick') end end")
        self.assertTrue(lua.eval("BattleTextDB.areas.Custom1.custom"))
        self.assertEqual(lua.eval("BattleTextAreaName:GetText()"), "Area 1")
        lua.execute("BattleTextAreaName:SetText('Crits') BattleTextAreaName:GetScript('OnEnterPressed')()")
        self.assertEqual(lua.eval("BattleTextDB.areas.Custom1.label"), "Crits")
        self.assertTrue(lua.eval("__addon_ns.areaPanel.delete:IsEnabled()"))
        # The Lines tab sends your melee hits there.
        lua.execute("__addon_ns.Window('lines') for _, l in ipairs(__addon_ns.kindLines) do "
                    "if l.kind and l.kind.id == 'OUT_HIT' then run(l, 'OnClick') end end "
                    "pick(__addon_ns.menus.area, 'Crits')")
        self.assertEqual(lua.eval("BattleTextDB.kinds.OUT_HIT.area"), "Custom1")
        says(lua, HIT)
        self.assertTrue(lua.eval("lineOf(last()) == __addon_ns.areas.Custom1.lines[1]"))
        # Deleted: the kind goes home and nothing of it is saved.
        lua.execute("__addon_ns.Window('areas')")
        pick_area(lua, "Crits")
        lua.execute("run(__addon_ns.areaPanel.delete, 'OnClick')")
        self.assertIsNone(lua.eval("BattleTextDB.areas.Custom1"))
        self.assertIsNone(lua.eval("__addon_ns.areas.Custom1"))
        self.assertIsNone(lua.eval("BattleTextDB.kinds.OUT_HIT"))
        says(lua, HIT)
        self.assertTrue(lua.eval("lineOf(last()) == __addon_ns.areas.Outgoing.lines[1]"))

    def test_a_saved_area_comes_back_and_a_bad_one_goes(self):
        lua = load("BattleTextDB = { areas = { Custom2 = { custom = true, label = 'Heals', x = 10, y = 20, dir = 'left',"
                   " height = 9999, font = 'NOPE' }, Foo = { custom = true }, Custom3 = { label = 'x' } },"
                   " kinds = { IN_HEAL = { area = 'Custom2' }, IN_HOT = { area = 'Custom3' } } }")
        self.assertEqual(lua.eval("__addon_ns.areas.Custom2.label"), "Heals")
        self.assertEqual(lua.eval("__addon_ns.areas.Custom2.dir"), "left")
        self.assertIsNone(lua.eval("BattleTextDB.areas.Custom2.height"))
        self.assertIsNone(lua.eval("BattleTextDB.areas.Custom2.font"))
        self.assertIsNone(lua.eval("BattleTextDB.areas.Foo"))
        self.assertIsNone(lua.eval("BattleTextDB.areas.Custom3"))
        self.assertEqual(lua.eval("BattleTextDB.kinds.IN_HEAL.area"), "Custom2")
        self.assertIsNone(lua.eval("BattleTextDB.kinds.IN_HOT"))
        self.assertEqual(list(lua.eval("{__addon_ns.areas.Custom2.frame:GetPoint(1)}").values())[3:], [10, 20])


if __name__ == "__main__":
    unittest.main()
