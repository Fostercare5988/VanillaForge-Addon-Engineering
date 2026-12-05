"""Interrupts (stage 3 of the deep addon, 2026-12-05): SPELL_INTERRUPT names the
stopped spell, yours and on you; they follow the Misses rows and hidden spells.
Every test logs in fresh.
"""
import unittest
from bt_env import load

YOURS = "cleu('SPELL_INTERRUPT', you, mob, 2139, 'Counterspell', 64, 133, 'Fireball', 4)"
ON_YOU = "cleu('SPELL_INTERRUPT', mob, you, 2139, 'Counterspell', 64, 116, 'Frostbolt', 16)"


def says(lua, code):
    lua.execute("forget() " + code + " step(0.3)")
    return lua.eval("texts()")


class Interrupts(unittest.TestCase):
    def test_yours_and_on_you_name_the_stopped_spell(self):
        lua = load()
        self.assertEqual(says(lua, YOURS), "Interrupt! [Fireball]")
        self.assertEqual(says(lua, ON_YOU), "Interrupted [Frostbolt]")
        self.assertTrue(lua.eval("lineOf(last()) == __addon_ns.areas.Incoming.lines[1]"))

    def test_the_misses_rows_and_hidden_spells_turn_them_off(self):
        lua = load("BattleTextDB = { outMisses = false, filters = { { name = 'Frostbolt', where = 'in' } } }")
        self.assertEqual(says(lua, YOURS), "")
        self.assertEqual(says(lua, ON_YOU), "")

    def test_other_peoples_interrupts_show_nothing(self):
        lua = load()
        self.assertEqual(says(lua, "cleu('SPELL_INTERRUPT', mob, {'0xP', 'Halfwit', 0x512}, 2139, 'Counterspell', 64, "
                                   "133, 'Fireball', 4)"), "")


if __name__ == "__main__":
    unittest.main()
