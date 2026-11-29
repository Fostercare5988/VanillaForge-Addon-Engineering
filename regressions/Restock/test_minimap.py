"""Restock 1.1.0: the minimap button (the user's choice, 2026-11-29), for rogues only.
Pointing at it lists what you carry against each target (a poison the Poisons
window has not shown yet says so); a click opens the page; a drag moves it round
the minimap and saves the angle; the page's switch hides it.
"""
import unittest
from rs_env import load, CLAUDE


def tip(lua):
    """The lines, a right text in gold (a target reached) marked " done"."""
    lua.execute("run(Restock_Minimap, 'OnEnter')")
    return lua.eval("(function() local out = {} for i, l in ipairs(GameTooltip.lines) do "
                    "local c = GameTooltip.rightColors[i] out[i] = l .. (c and c[2] == 0.82 and ' done' or '') end "
                    "return table.concat(out, '|') end)()")


class Button(unittest.TestCase):
    def test_the_tooltip_counts_against_the_targets(self):
        # Claude's targets: Instant 20, Crippling 10, Deadly 20, Flash Powder 20.
        lua = load(CLAUDE, "MAXSTACK[8928], MAXSTACK[8985] = 20, 20 addItem(8928, 20) addItem(8985, 7)")
        self.assertEqual(tip(lua), "Restock|Instant Poison=20 / 20 done|Crippling Poison=0 / 10|"
                                   "Deadly Poison=7 / 20|Flash Powder=0 / 20|Click: settings. Drag: move.")

    def test_a_poison_not_learned_says_where_to_learn_it(self):
        lua = load("RestockDB = { keepInstant = 5, keepCrippling = 0, keepDeadly = 0, keepFlashPowder = 0 }")
        self.assertEqual(tip(lua), "Restock|Instant Poison=open your Poisons window|Click: settings. Drag: move.")
        lua = load("RestockDB = { keepInstant = 0, keepCrippling = 0, keepDeadly = 0, keepFlashPowder = 0 }")
        self.assertEqual(tip(lua), "Restock|Nothing to carry yet.|Click: settings. Drag: move.")

    def test_a_click_opens_the_page(self):
        lua = load()
        self.assertTrue(lua.eval("Restock_Minimap:IsShown()"), "shown from the first login")
        lua.execute("Restock_Minimap:Click()")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "Restock")

    def test_no_button_for_another_class(self):
        lua = load("", "playerClass = 'WARRIOR'")
        self.assertFalse(lua.eval("Restock_Minimap:IsShown()"))

    def test_a_drag_saves_the_angle_and_the_switch_hides_it(self):
        lua = load()
        lua.execute("b = Restock_Minimap run(b, 'OnDragStart') "
                    "cx, cy = Minimap:GetCenter() cursorX, cursorY = cx, cy + 50 step(0.02)")
        self.assertEqual(lua.eval("RestockDB.minimapAngle"), 90)
        lua.execute("run(b, 'OnDragStop')")
        self.assertIsNone(lua.eval("b.scripts.OnUpdate"), "no OnUpdate once let go")
        lua.execute("settingsWindow.use('Restock_minimap', false)")
        self.assertFalse(lua.eval("Restock_Minimap:IsShown()"))
        again = load("RestockDB = { minimap = false, minimapAngle = 90 }")
        self.assertFalse(again.eval("Restock_Minimap:IsShown()"))
        self.assertEqual(again.eval("(select(5, Restock_Minimap:GetPoint(1)))"), 80)


if __name__ == "__main__":
    unittest.main()
