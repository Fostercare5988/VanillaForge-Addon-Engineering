"""Heals on their way and the ready check (1.4.0, asked for on 2026-12-05).

Heals: NamPower's cast events (EVENTS.md ### SPELL_START_*, SPELL_GO_*,
SPELL_FAILED_*) put a lighter stretch past the health of the member a heal is
cast at; the amount is what that healer's spell healed last (### SPELL_HEAL_BY_*),
until then the spell's own numbers. Ready check: the client's popup sends each
answer to the raid as TW_RF "Name;Ready" or "Name;NotReady" (Blizzard_RaidUI.xml
722-743); a mark on each member until 5 s after the check ends.
"""
import unittest
from fr_env import load, in_party, in_raid

FLASH = 2061  # healFx: 1000 + 1 + 199 / 2 = 1100.5 from its own numbers
PATH = "Interface\\FrameXML\\LFT\\images\\readycheck-"


def hurt(saved=""):
    """Ann (party1) at half health, Bob (party2) a healer."""
    lua = in_party(saved, "healFx[2061] = { 1000, 1, 199 }")
    lua.execute("members.party1.hp = 1500; fire('UNIT_HEALTH', 'party1')")
    return lua


def stretch(lua, k=2):
    """(x, width) of member k's stretch, or None while it hides."""
    if not lua.eval(f"btn(1, {k}).predict:IsShown()"):
        return None
    return lua.eval(f"(select(4, btn(1, {k}).predict:GetPoint()))"), lua.eval(f"btn(1, {k}).predict:GetWidth()")


class Heals(unittest.TestCase):
    def test_a_heal_cast_shows_past_the_health_until_it_lands(self):
        lua = hurt()
        self.assertIsNone(stretch(lua))
        lua.execute(f"startHeal('party2', 'party1', {FLASH})")
        self.assertEqual(stretch(lua), (28, 21), "56 px of bar: half is 28, 1100 of 3000 is 21")
        lua.execute(f"goHeal('party2', {FLASH})")
        self.assertIsNone(stretch(lua))

    def test_the_healers_own_amount_is_learned_from_what_it_healed(self):
        lua = hurt()
        lua.execute(f"healed('party2', 'party1', {FLASH}, 1500, 1)")
        lua.execute(f"startHeal('party2', 'party1', {FLASH})")
        self.assertEqual(stretch(lua), (28, 21), "a crit teaches nothing")
        lua.execute(f"goHeal('party2', {FLASH}); healed('party2', 'party1', {FLASH}, 1500)")
        lua.execute(f"startHeal('party2', 'party1', {FLASH})")
        self.assertEqual(stretch(lua), (28, 28))

    def test_only_a_heal_on_a_member_teaches(self):
        # Review 2026-12-08: every heal in view was learned, an enemy healer's too.
        lua = hurt()
        lua.execute(f"member('target', 'Ogre', 'WARRIOR', {{ enemy = true }}); healed('party2', 'target', {FLASH}, 1500)")
        lua.execute(f"startHeal('party2', 'party1', {FLASH})")
        self.assertEqual(stretch(lua), (28, 21), "still the spell's own numbers")

    def test_two_heals_add_up_and_stop_at_full_health(self):
        lua = hurt()
        lua.execute(f"startHeal('party2', 'party1', {FLASH}); startHeal('player', 'party1', {FLASH})")
        self.assertEqual(stretch(lua), (28, 28), "2201 heals 1500: the bar is full")
        lua.execute(f"goHeal('player', {FLASH})")
        self.assertEqual(stretch(lua), (28, 21))

    def test_health_moving_moves_the_stretch(self):
        lua = hurt()
        lua.execute(f"startHeal('party2', 'party1', {FLASH})")
        lua.execute("members.party1.hp = 750; fire('UNIT_HEALTH', 'party1')")
        self.assertEqual(stretch(lua), (14, 21))

    def test_a_failed_cast_ends_it_and_another_spells_failure_does_not(self):
        lua = hurt()
        lua.execute(f"startHeal('party2', 'party1', {FLASH})")
        lua.execute("fire('SPELL_FAILED_OTHER', UnitGUID('party2'), 133)")
        self.assertIsNotNone(stretch(lua))
        lua.execute(f"fire('SPELL_FAILED_OTHER', UnitGUID('party2'), {FLASH})")
        self.assertIsNone(stretch(lua))

    def test_a_new_cast_replaces_the_casters_last(self):
        lua = hurt()
        lua.execute(f"startHeal('party2', 'party1', {FLASH}); startHeal('party2', 'player', {FLASH})")
        self.assertIsNone(stretch(lua))
        self.assertIsNone(stretch(lua, 1), "Claude is at full health")

    def test_a_cast_whose_end_never_comes_goes_after_its_time(self):
        lua = hurt()
        lua.execute(f"startHeal('party2', 'party1', {FLASH}, 2500)")
        lua.execute("step(4.4)")
        self.assertIsNotNone(stretch(lua), "pushback may still hold it")
        lua.execute("step(0.2)")
        self.assertIsNone(stretch(lua), "cast time and 2 s")
        self.assertEqual(lua.eval("#timers"), 0, "the sweep sleeps: nothing left to drop")

    def test_no_heal_and_no_member_draw_nothing(self):
        lua = hurt()
        lua.execute("startHeal('party2', 'party1', 133)")
        self.assertIsNone(stretch(lua), "a spell with no heal")
        lua.execute(f"member('target', 'Ogre', 'WARRIOR', {{ enemy = true }}); startHeal('party2', 'target', {FLASH})")
        self.assertIsNone(stretch(lua))

    def test_solo_nothing_listens(self):
        lua = load()
        listening = ("(function() for _, w in ipairs(widgets) do "
                     "if w.events.SPELL_START_OTHER then return true end end end)()")
        self.assertIsNone(lua.eval(listening))
        lua.execute("inRange.party1 = true; joinParty('Ann')")
        self.assertTrue(lua.eval(listening))

    def test_the_grid_off_stops_listening(self):
        # Review 2026-12-08: off, the grid let go of its own events only; the heals
        # and the ready check went on hearing every cast in view.
        lua = in_party()
        lua.execute("settingsWindow.use('RaidFrames_enabled', false)")
        listening = ("(function() for _, w in ipairs(widgets) do "
                     "if w.events.SPELL_START_OTHER or w.events.READY_CHECK then return true end end end)()")
        self.assertIsNone(lua.eval(listening))
        lua.execute("settingsWindow.use('RaidFrames_enabled', true)")
        self.assertTrue(lua.eval(listening))


def raid_of_three():
    lua = load()
    in_raid(lua, [("Claude", "ROGUE", 1), ("Ann", "PRIEST", 1), ("Bob", "MAGE", 1)])
    return lua


def mark(lua, k):
    t = lua.eval(f"btn(1, {k}).ready:IsShown() and btn(1, {k}).ready.texture")
    return t[len(PATH):] if t else None


class ReadyCheck(unittest.TestCase):
    def test_you_ask_and_the_answers_come_in(self):
        lua = raid_of_three()
        lua.execute("DoReadyCheck()")
        self.assertEqual([mark(lua, k) for k in (1, 2, 3)], ["ready", "waiting", "waiting"])
        lua.execute("fire('CHAT_MSG_ADDON', 'TW_RF', 'Ann;Ready', 'RAID', 'Ann')")
        self.assertEqual(mark(lua, 2), "ready")
        lua.execute("fire('CHAT_MSG_ADDON', 'TW_RF', 'Bob;NotReady', 'RAID', 'Bob')")
        self.assertEqual(mark(lua, 3), "notready")
        lua.execute("step(4.9)")
        self.assertEqual(mark(lua, 2), "ready", "everyone answered: shown 5 s more")
        lua.execute("step(0.2)")
        self.assertEqual([mark(lua, k) for k in (1, 2, 3)], [None, None, None])

    def test_the_leaders_check_and_no_answer_is_not_ready(self):
        lua = raid_of_three()
        lua.execute("leader = false; raid[2].rank = 2; fire('GROUP_ROSTER_UPDATE'); runTimers()")
        lua.execute("fire('READY_CHECK', 'Ann')")
        self.assertEqual([mark(lua, k) for k in (1, 2, 3)], ["waiting", "ready", "waiting"])
        lua.execute("ConfirmReadyCheck(1)")
        self.assertEqual(mark(lua, 1), "ready", "your click")
        lua.execute("step(30.1)")
        self.assertEqual(mark(lua, 3), "notready", "Bob never answered")
        lua.execute("fire('CHAT_MSG_ADDON', 'TW_RF', 'Bob;Ready', 'RAID', 'Bob')")
        self.assertEqual(mark(lua, 3), "notready", "too late")
        lua.execute("step(5.1)")
        self.assertIsNone(mark(lua, 3))

    def test_an_earlier_checks_timers_leave_the_next_alone(self):
        lua = raid_of_three()
        lua.execute("DoReadyCheck(); fire('CHAT_MSG_ADDON', 'TW_RF', 'Ann;Ready', 'RAID', 'Ann'); "
                    "fire('CHAT_MSG_ADDON', 'TW_RF', 'Bob;Ready', 'RAID', 'Bob')")
        lua.execute("step(1); DoReadyCheck()")
        lua.execute("step(4.5)")
        self.assertEqual(mark(lua, 2), "waiting", "the first check's 5 s did not clear the second")
        lua.execute("step(24.7)")
        self.assertEqual(mark(lua, 2), "waiting", "nor did its 30 s end it")
        lua.execute("step(1)")
        self.assertEqual(mark(lua, 2), "notready", "the second gives up at its own 30 s")

    def test_only_a_leader_or_assistant_starts_one(self):
        lua = raid_of_three()
        lua.execute("leader = false; DoReadyCheck()")
        self.assertIsNone(mark(lua, 2))

    def test_other_messages_and_strangers_change_nothing(self):
        lua = raid_of_three()
        lua.execute("DoReadyCheck(); fire('CHAT_MSG_ADDON', 'OTHER', 'Ann;Ready', 'RAID', 'Ann')")
        lua.execute("fire('CHAT_MSG_ADDON', 'TW_RF', 'Zed;Ready', 'RAID', 'Zed')")
        self.assertEqual(mark(lua, 2), "waiting")

    def test_a_member_who_joins_during_it_and_the_preview(self):
        lua = raid_of_three()
        lua.execute("DoReadyCheck(); fire('CHAT_MSG_ADDON', 'TW_RF', 'Ann;Ready', 'RAID', 'Ann')")
        lua.execute("raid[2].group = 2; fire('GROUP_ROSTER_UPDATE'); runTimers()")
        self.assertEqual(lua.eval("btn(2, 1).nameText.text"), "Ann")
        self.assertEqual(lua.eval("btn(2, 1).ready.texture"), PATH + "ready", "her mark goes with her")
        self.assertEqual(mark(lua, 2), "waiting", "Bob, moved up")


if __name__ == "__main__":
    unittest.main()
