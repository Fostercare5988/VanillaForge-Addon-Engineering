"""Pickpocket 1.0.0: one press picks every pocket in reach, one mob after the other, and
takes the loot; mobs already picked are left alone until they die or FORGET passes."""
import unittest
from pathlib import Path
from pp_env import load, press, ROOT

PACK = '''
mob("0xA") mob("0xB") mob("0xC")
plateOrder = { "0xA", "0xB", "0xC" }
'''


class Run(unittest.TestCase):
    def test_one_press_picks_the_whole_pack_and_loots_it(self):
        lua = load(PACK)
        press(lua)
        lua.execute("finish()")
        self.assertEqual(lua.eval("cast()"), "0xA,0xB,0xC")
        self.assertIsNone(lua.eval("loot"), "every window emptied")
        self.assertEqual(lua.eval("said()"), "")

    def test_the_target_and_the_mouseover_come_first(self):
        lua = load(PACK + 'target, mouseover = "0xC", "0xB"')
        press(lua)
        lua.execute("finish()")
        self.assertEqual(lua.eval("cast()"), "0xC,0xB,0xA")

    def test_only_humanoids_in_reach_that_can_be_picked(self):
        lua = load('''
            mob("0xBEAST", { humanoid = false }) mob("0xFAR", { near = false }) mob("0xMAN", { player = true })
            mob("0xDEAD", { dead = true }) mob("0xFIGHT", { combat = true }) mob("0xFRIEND", { hostile = false })
            mob("0xOK")
            plateOrder = { "0xBEAST", "0xFAR", "0xMAN", "0xDEAD", "0xFIGHT", "0xFRIEND", "0xOK" }
        ''')
        press(lua)
        lua.execute("finish()")
        self.assertEqual(lua.eval("cast()"), "0xOK")

    def test_a_mob_without_a_nameplate_is_found_as_the_target(self):
        lua = load('mob("0xA", { plate = false }) target = "0xA"')
        press(lua)
        lua.execute("finish()")
        self.assertEqual(lua.eval("cast()"), "0xA")


class Stops(unittest.TestCase):
    def test_out_of_stealth_it_says_so_and_casts_nothing(self):
        lua = load(PACK + "stealthed = false")
        press(lua)
        self.assertEqual(lua.eval("cast()"), "")
        self.assertEqual(lua.eval("said()"), "You must be in stealth mode")

    def test_nothing_in_reach_says_so(self):
        lua = load('mob("0xA", { near = false }) plateOrder = { "0xA" }')
        press(lua)
        self.assertEqual(lua.eval("cast()"), "")
        self.assertEqual(lua.eval("said()"), "No pockets in reach")

    def test_losing_stealth_ends_the_run(self):
        lua = load(PACK)
        press(lua)
        lua.execute("step(0.05) stealthed = false answer() finish()")
        self.assertEqual(lua.eval("cast()"), "0xA")

    def test_not_a_rogue_does_nothing(self):
        lua = load(PACK + "knowsPickPocket = false")
        press(lua)
        self.assertEqual(lua.eval("cast()"), "")
        self.assertEqual(lua.eval("said()"), "")


class Remembers(unittest.TestCase):
    def test_a_picked_mob_is_left_alone_on_the_next_press(self):
        lua = load(PACK)
        press(lua)
        lua.execute("finish()")
        lua.execute('mob("0xD") plateOrder[4] = "0xD" casts = {}')
        press(lua)
        lua.execute("finish()")
        self.assertEqual(lua.eval("cast()"), "0xD")

    def test_no_pockets_is_remembered_and_the_run_goes_on(self):
        lua = load('mob("0xA", { pockets = false }) mob("0xB") plateOrder = { "0xA", "0xB" }')
        press(lua)
        lua.execute("finish()")
        self.assertEqual(lua.eval("cast()"), "0xA,0xB")
        lua.execute("casts = {}")
        press(lua)
        self.assertEqual(lua.eval("cast()"), "", "nothing left to pick")
        self.assertEqual(lua.eval("said()"), "No pockets in reach")

    def test_a_failed_pick_is_skipped_this_run_and_tried_on_the_next_press(self):
        lua = load(PACK)
        press(lua)
        lua.execute('step(0.05) answer("fail") finish()')
        self.assertEqual(lua.eval("cast()"), "0xA,0xB,0xC")
        lua.execute("casts = {}")
        press(lua)
        lua.execute("finish()")
        self.assertEqual(lua.eval("cast()"), "0xA")

    def test_a_mob_that_died_is_picked_again(self):
        lua = load('mob("0xA") plateOrder = { "0xA" }')
        press(lua)
        lua.execute('finish() fire("UNIT_DIED", "0xA") mobs["0xA"].pockets = 1 casts = {}')
        press(lua)
        lua.execute("finish()")
        self.assertEqual(lua.eval("cast()"), "0xA")

    def test_pockets_are_tried_again_after_ten_minutes(self):
        lua = load('mob("0xA") plateOrder = { "0xA" }')
        press(lua)
        lua.execute("finish() casts = {} step(599)")
        press(lua)
        self.assertEqual(lua.eval("cast()"), "")
        lua.execute("step(2)")
        press(lua)
        self.assertEqual(lua.eval("cast()"), "0xA")


class Waits(unittest.TestCase):
    def test_a_pick_without_a_loot_window_moves_on(self):
        lua = load(PACK)
        press(lua)
        lua.execute('step(0.05) answer("nowindow") step(1.4)')
        self.assertEqual(lua.eval("cast()"), "0xA")
        lua.execute("step(0.2) step(0)")
        self.assertEqual(lua.eval("cast()"), "0xA,0xB")

    def test_it_waits_for_the_global_cooldown_and_not_longer(self):
        lua = load(PACK)
        press(lua)
        lua.execute("onCooldownUntil = GetTime() + 1 step(0.05) answer() step(0.5)")
        self.assertEqual(lua.eval("cast()"), "0xA", "not during the cooldown")
        lua.execute("step(0.5)")
        self.assertEqual(lua.eval("cast()"), "0xA,0xB")

    def test_full_bags_wait_for_the_window_to_close(self):
        lua = load(PACK)
        press(lua)
        lua.execute('step(0.05) LootSlot = function() end answer() step(5)')
        self.assertEqual(lua.eval("cast()"), "0xA", "the window stays open")
        lua.execute('loot = nil fire("LOOT_CLOSED") step(0.05)')
        self.assertEqual(lua.eval("cast()"), "0xA,0xB")

    def test_a_new_press_ends_the_old_run(self):
        lua = load(PACK)
        press(lua)
        lua.execute('step(0.05) answer("nowindow")')
        press(lua)
        lua.execute("step(2)")
        self.assertEqual(lua.eval("cast()"), "0xA,0xB", "the old run's timer does nothing")


class Idle(unittest.TestCase):
    def test_between_presses_only_deaths_are_heard(self):
        lua = load(PACK)
        self.assertEqual(lua.eval("listening()"), "UNIT_DIED")
        press(lua)
        lua.execute("finish() step(5)")
        self.assertEqual(lua.eval("listening()"), "UNIT_DIED")
        self.assertEqual(lua.eval("liveTimers()"), 0)

    def test_the_key_binding_runs_it(self):
        xml = (ROOT / "Bindings.xml").read_text()
        self.assertIn('name="PICKPOCKET_RUN"', xml)
        self.assertIn("Pickpocket.Run()", xml)
        lua = load(PACK)
        self.assertEqual(lua.eval("BINDING_NAME_PICKPOCKET_RUN"), "Pick every pocket in reach")
        lua.execute('SlashCmdList.PICKPOCKET("")')
        self.assertEqual(lua.eval("cast()"), "0xA")


if __name__ == "__main__":
    unittest.main()
