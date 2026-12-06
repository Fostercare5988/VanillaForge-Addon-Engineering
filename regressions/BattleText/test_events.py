"""Stage 3 of the deep addon (2026-12-06): dispels, extra attacks, resurrections,
durability lost and stacks lost, from the combat log (ClassicAPI docs/API.md,
### COMBAT_LOG_EVENT_UNFILTERED: the suffix values of each). Every test logs in fresh.
"""
import unittest
from bt_env import load


def says(lua, code):
    lua.execute("forget() " + code + " step(0.3)")
    return lua.eval("texts()")


class Dispels(unittest.TestCase):
    def test_yours_name_the_aura_removed_or_not(self):
        lua = load()
        self.assertEqual(says(lua, "cleu('SPELL_DISPEL', you, priest, 527, 'Dispel Magic', 2, 118, 'Polymorph', 64, 'DEBUFF')"),
                         "Dispel! [Polymorph]")
        self.assertTrue(lua.eval("lineOf(last()) == __addon_ns.areas.Outgoing.lines[1]"))
        self.assertEqual(says(lua, "cleu('SPELL_DISPEL_FAILED', you, mob, 527, 'Dispel Magic', 2, 6346, 'Fear Ward', 2)"),
                         "Dispel failed [Fear Ward]")

    def test_an_auras_dispel_has_no_spell_of_its_own(self):
        lua = load()
        self.assertEqual(says(lua, "cleu('SPELL_DISPEL', you, you, 0, nil, 0, 2818, 'Deadly Poison', 8, 'DEBUFF')"),
                         "Dispel! [Deadly Poison]")

    def test_others_dispels_and_the_misses_row_show_nothing(self):
        lua = load()
        self.assertEqual(says(lua, "cleu('SPELL_DISPEL', priest, you, 527, 'Dispel Magic', 2, 122, 'Frost Nova', 16, 'DEBUFF')"), "")
        lua = load("BattleTextDB = { outMisses = false }")
        self.assertEqual(says(lua, "cleu('SPELL_DISPEL', you, priest, 527, 'Dispel Magic', 2, 118, 'Polymorph', 64, 'DEBUFF')"), "")


class Notices(unittest.TestCase):
    def test_extra_attacks_name_their_spell(self):
        lua = load()
        self.assertEqual(says(lua, "cleu('SPELL_EXTRA_ATTACKS', you, mob, 8512, 'Windfury Attack', 8, 1)"),
                         "Windfury Attack!")
        self.assertEqual(lua.eval("lineOf(last()).icon.texture"), "Interface\Icons\Spell_Nature_Windfury")
        self.assertEqual(says(lua, "cleu('SPELL_EXTRA_ATTACKS', priest, mob, 8512, 'Windfury Attack', 8, 1)"), "")

    def test_a_resurrection_names_the_caster(self):
        lua = load()
        self.assertEqual(says(lua, "cleu('SPELL_RESURRECT', priest, you, 2006, 'Resurrection', 2)"),
                         "Resurrected (Halfwit)")

    def test_durability_lost_names_the_item(self):
        lua = load()
        self.assertEqual(says(lua, "cleu('SPELL_DURABILITY_DAMAGE', mob, you, 20564, 'Lava Burst', 4, 19019, 'Thunderfury')"),
                         "-Durability [Thunderfury]")
        self.assertEqual(lua.eval("lineOf(last()).icon.texture"), "Interface\Icons\INV_Sword_39")
        self.assertEqual(says(lua, "cleu('SPELL_DURABILITY_DAMAGE_ALL', mob, you, 20564, 'Lava Burst', 4)"),
                         "-Durability [All items]")

    def test_the_row_turns_them_all_off(self):
        lua = load("BattleTextDB = { extras = false }")
        self.assertEqual(says(lua, "cleu('SPELL_EXTRA_ATTACKS', you, mob, 8512, 'Windfury Attack', 8, 1) "
                                   "cleu('SPELL_RESURRECT', priest, you, 2006, 'Resurrection', 2)"), "")

    def test_a_lost_stack_shows_the_stacks_left(self):
        lua = load()
        self.assertEqual(says(lua, "cleu('SPELL_AURA_REMOVED_DOSE', mob, you, 11597, 'Sunder Armor', 1, 'DEBUFF', 3)"),
                         "[Sunder Armor 3]")

    def test_the_filter_asks_for_every_new_subevent(self):
        lua = load()
        events = lua.eval("filters[1].events")
        for sub in ("SPELL_DISPEL", "SPELL_DISPEL_FAILED", "SPELL_EXTRA_ATTACKS", "SPELL_RESURRECT",
                    "SPELL_DURABILITY_DAMAGE", "SPELL_DURABILITY_DAMAGE_ALL", "SPELL_AURA_REMOVED_DOSE"):
            self.assertIn(sub, events.split(","))


if __name__ == "__main__":
    unittest.main()
