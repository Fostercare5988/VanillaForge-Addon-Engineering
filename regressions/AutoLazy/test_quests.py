"""Shift quests and gossip (spec K5-K7; tests 5-8; accepting and gossip since
1.1.0). Quest IDs and items are the OctoWoW database's (spec 3, evidence):
8243 Zanza's Potent Potables (19858 x1; Spirit 20079, Sheen 20080, Swiftness
20081), 5402 Minion's Scourgestones (12840 x20), 7223 Armor Scraps (17422
x20).
"""
import unittest
from al_env import load

ZANZA = "quest(8243, { 'item', 19858, 1 }) choices = { 20080, 20079, 20081 }"


def picks(lua):
    return lua.eval("(function() local l = calls.pick or {} return table.concat(l, ',') end)()")


class Complete(unittest.TestCase):
    def test_shift_turns_in_the_biggest_complete_quest_first(self):
        lua = load(setup="quest(1, { 'item', 50203, 1 }) quest(2, { 'item', 50203, 10 }) quest(3, { 'monster', 5, 8 })")
        lua.execute("shift = true; gossip({ { 1, true }, { 3, false }, { 2, true } })")
        self.assertEqual(picks(lua), "active:2")
        lua.execute("gossip({ { 1, true }, { 3, false } })")
        self.assertEqual(picks(lua), "active:2,active:1")
        lua.execute("gossip({ { 3, false } })")
        self.assertEqual(picks(lua), "active:2,active:1")

    def test_scourgestones_the_biggest_first(self):
        lua = load(setup="quest(5402, { 'item', 12840, 20 }) quest(5403, { 'item', 12841, 10 }) quest(5404, { 'item', 12843, 1 })")
        lua.execute("shift = true; gossip({ { 5404, true }, { 5403, true }, { 5402, true } })")
        self.assertEqual(picks(lua), "active:5402")

    def test_no_data_or_a_tie_keeps_the_list_order(self):
        lua = load()
        lua.execute("shift = true; gossip({ { 11, true }, { 12, true } })")
        self.assertEqual(picks(lua), "active:11")

    def test_a_greeting_window_picks_by_place(self):
        lua = load(setup="quest(1, { 'item', 50203, 1 }) quest(2, { 'item', 50203, 10 })")
        lua.execute("shift = true; greeting({ { 1, true }, { 2, true } })")
        self.assertEqual(picks(lua), "active#2")

    def test_no_shift_or_the_switch_off_does_nothing(self):
        lua = load()
        lua.execute("gossip({ { 1, true } })")
        self.assertEqual(picks(lua), "")
        lua = load("AutoLazyDB = { shiftQuests = false }")
        lua.execute("shift = true; gossip({ { 1, true } }) page('QUEST_PROGRESS', 1) page('QUEST_COMPLETE', 1)")
        self.assertEqual(picks(lua) + str(lua.eval("count('CompleteQuest') + count('GetQuestReward')")), "0")

    def test_progress_is_completed_and_one_reward_taken(self):
        lua = load()
        lua.execute("shift = true; page('QUEST_PROGRESS', 1) choices = {} page('QUEST_COMPLETE', 1)")
        self.assertEqual(lua.eval("count('CompleteQuest')"), 1)
        self.assertEqual(lua.eval("last('GetQuestReward')"), 0)
        lua.execute("choices = { 20079 } page('QUEST_COMPLETE', 1)")
        self.assertEqual(lua.eval("last('GetQuestReward')"), 1)

    def test_an_incomplete_progress_page_stops(self):
        lua = load()
        lua.execute("shift = true; completable = false; page('QUEST_PROGRESS', 1)")
        self.assertEqual(lua.eval("count('CompleteQuest')"), 0)


class Offered(unittest.TestCase):
    def test_a_turn_in_you_carry_the_items_for_is_picked(self):
        lua = load(setup="quest(7223, { 'item', 17422, 20 }) bags[17422] = 20")
        lua.execute("shift = true; gossip({}, { { 7223 } })")
        self.assertEqual(picks(lua), "offered:7223")

    def test_carried_turn_ins_come_before_other_offers(self):
        lua = load(setup="quest(7223, { 'item', 17422, 20 }) bags[17422] = 20 quest(9, { 'monster', 5, 8 })")
        lua.execute("shift = true; gossip({}, { { 9 }, { 7223 } })")
        self.assertEqual(picks(lua), "offered:7223")

    def test_other_offers_are_taken_in_list_order_and_uncached_ones_asked_for(self):
        lua = load(setup="quest(7223, { 'item', 17422, 20 }) bags[17422] = 19")
        lua.execute("shift = true; gossip({}, { { 11 }, { 7223 } })")
        self.assertEqual(picks(lua), "offered:11")
        self.assertEqual(lua.eval("last('load')"), 11)

    def test_complete_quests_come_before_offers(self):
        lua = load(setup="quest(7223, { 'item', 17422, 20 }) bags[17422] = 20")
        lua.execute("shift = true; gossip({ { 1, true } }, { { 7223 } })")
        self.assertEqual(picks(lua), "active:1")

    def test_an_accept_page_is_accepted(self):
        lua = load()
        lua.execute("shift = true; gossip({}, { { 9 } }) page('QUEST_DETAIL', 9)")
        self.assertEqual(lua.eval("last('AcceptQuest')"), 9)

    def test_an_accept_page_without_shift_or_with_the_switch_off_waits(self):
        lua = load()
        lua.execute("page('QUEST_DETAIL', 9)")
        lua = load("AutoLazyDB = { shiftQuests = false }")
        lua.execute("shift = true; page('QUEST_DETAIL', 9)")
        self.assertEqual(lua.eval("count('AcceptQuest')"), 0)

    def test_a_failed_accept_is_not_tried_again(self):
        lua = load()
        lua.execute("shift = true; gossip({}, { { 9 }, { 10 } }) page('QUEST_DETAIL', 9) closeAll()")  # a full log
        lua.execute("gossip({}, { { 9 }, { 10 } }) page('QUEST_DETAIL', 10) fire('QUEST_ACCEPTED', 1, 10)")
        self.assertEqual(picks(lua), "offered:9,offered:10")
        lua.execute("fire('QUEST_ACCEPTED', 1, 9) gossip({}, { { 9 } })")  # it went after all
        self.assertEqual(picks(lua), "offered:9,offered:10,offered:9")

    def test_a_turn_in_without_its_items_is_opened_once(self):
        lua = load(setup="quest(7223, { 'item', 17422, 20 }) bags[17422] = 19")
        lua.execute("shift = true; gossip({}, { { 7223 } }) completable = false; page('QUEST_PROGRESS', 7223) closeAll()")
        lua.execute("gossip({}, { { 7223 } })")
        self.assertEqual(picks(lua) + str(lua.eval("count('CompleteQuest')")), "offered:72230")
        lua.execute("fire('QUEST_TURNED_IN', 7223, 0, 0) gossip({}, { { 7223 } })")  # by hand, later
        self.assertEqual(picks(lua), "offered:7223,offered:7223")

    def test_a_follow_up_is_accepted_in_the_chain_only(self):
        lua = load(setup="quest(7223, { 'item', 17422, 20 }) bags[17422] = 20")
        lua.execute("shift = true; gossip({}, { { 7223 } }) shift = false; page('QUEST_PROGRESS', 7223) page('QUEST_COMPLETE', 7223)")
        lua.execute("fire('QUEST_TURNED_IN', 7223, 0, 0) page('QUEST_DETAIL', 7224)")
        self.assertEqual(lua.eval("last('AcceptQuest')"), 7224)
        lua.execute("step(3) page('QUEST_DETAIL', 7225)")
        self.assertEqual(lua.eval("count('AcceptQuest')"), 1)

    def test_a_follow_ups_accept_page_does_not_hold_the_turn_in_back(self):
        lua = load(setup="quest(7223, { 'item', 17422, 20 }) bags[17422] = 40")
        lua.execute("shift = true; gossip({}, { { 7223 } }) page('QUEST_PROGRESS', 7223) page('QUEST_COMPLETE', 7223)")
        lua.execute("fire('QUEST_TURNED_IN', 7223, 0, 0) page('QUEST_DETAIL', 7224) closeAll()")
        lua.execute("gossip({}, { { 7223 } })")
        self.assertEqual(picks(lua), "offered:7223,offered:7223")


class Gossip(unittest.TestCase):
    def test_an_npcs_only_option_is_chosen(self):
        lua = load()
        lua.execute("shift = true; gossip({}, {}, { 'Show me where I can fly.' })")
        self.assertEqual(picks(lua), "option#1")

    def test_of_several_options_none(self):
        lua = load()
        lua.execute("shift = true; gossip({}, {}, { 'I want to browse your goods.', 'Make this inn your home.' })")
        self.assertEqual(picks(lua), "")

    def test_a_quest_comes_first_and_an_unfinished_one_does_not_hold_it_back(self):
        lua = load()
        lua.execute("shift = true; gossip({ { 1, true } }, {}, { 'Train me.' })")
        lua.execute("gossip({ { 1, false } }, {}, { 'Train me.' })")
        self.assertEqual(picks(lua), "active:1,option#1")

    def test_no_shift_or_the_switch_off_chooses_nothing(self):
        lua = load()
        lua.execute("gossip({}, {}, { 'Show me where I can fly.' })")
        self.assertEqual(picks(lua), "")
        lua = load("AutoLazyDB = { shiftQuests = false }")
        lua.execute("shift = true; gossip({}, {}, { 'Show me where I can fly.' })")
        self.assertEqual(picks(lua), "")

    def test_a_banker_opens_the_bank_without_shift(self):
        # 1.2.0, the user's wish (2026-12-09): no click on "I would like to check my deposit box."
        lua = load()
        lua.execute("gossip({}, {}, { { 'I would like to check my deposit box.', 6 } })")
        self.assertEqual(picks(lua), "option#1")

    def test_a_banker_with_more_to_say_or_the_switch_off_waits(self):
        bank = "{ 'I would like to check my deposit box.', 6 }"
        lua = load()
        lua.execute(f"gossip({{}}, {{ {{ 9 }} }}, {{ {bank} }})")  # a quest on offer
        lua.execute(f"gossip({{}}, {{}}, {{ {bank}, 'Tell me about the city.' }})")
        lua.execute("gossip({}, {}, { 'Tell me about the city.' })")  # one option, not the bank
        self.assertEqual(picks(lua), "")
        lua = load("AutoLazyDB = { shiftQuests = false }")
        lua.execute(f"gossip({{}}, {{}}, {{ {bank} }})")
        self.assertEqual(picks(lua), "")


class Rewards(unittest.TestCase):
    def test_several_wait_the_first_time(self):
        lua = load(setup=ZANZA)
        lua.execute("shift = true; page('QUEST_COMPLETE', 8243)")
        self.assertEqual(lua.eval("count('GetQuestReward')"), 0)
        self.assertEqual(lua.eval("#chat"), 0)

    def test_the_hand_chosen_zanza_potion_is_taken_again(self):
        lua = load(setup=ZANZA)
        lua.execute("page('QUEST_COMPLETE', 8243) GetQuestReward(2) forget()")  # Spirit, by hand
        lua.execute("shift = true; page('QUEST_COMPLETE', 8243)")
        self.assertEqual(lua.eval("last('GetQuestReward')"), 2)
        lua.execute("choices = { 20079, 20081, 20080 } forget() page('QUEST_COMPLETE', 8243)")  # Spirit in another place
        self.assertEqual(lua.eval("last('GetQuestReward')"), 1)

    def test_another_quests_choice_is_not_used(self):
        lua = load(setup=ZANZA)
        lua.execute("page('QUEST_COMPLETE', 8243) GetQuestReward(2) forget()")
        lua.execute("shift = true; page('QUEST_COMPLETE', 1)")  # the same choices, another quest
        self.assertEqual(lua.eval("count('GetQuestReward')"), 0)


class Repeat(unittest.TestCase):
    SETUP = "quest(5402, { 'item', 12840, 20 }) quest(7223, { 'item', 17422, 40 }) bags[12840] = 40 bags[17422] = 40"

    def test_the_last_turn_in_here_is_picked_again_first(self):
        lua = load(setup=self.SETUP)
        lua.execute("page('QUEST_COMPLETE', 5402) fire('QUEST_TURNED_IN', 5402, 0, 0)")  # by hand
        lua.execute("shift = true; gossip({}, { { 7223 }, { 5402 } })")
        self.assertEqual(picks(lua), "offered:5402")

    def test_it_stops_when_the_items_run_out(self):
        lua = load(setup=self.SETUP)
        lua.execute("page('QUEST_COMPLETE', 5402) fire('QUEST_TURNED_IN', 5402, 0, 0) bags[12840] = 0 bags[17422] = 0")
        lua.execute("shift = true; gossip({}, { { 5402 } }) completable = false; page('QUEST_PROGRESS', 5402) gossip({}, { { 5402 } })")
        self.assertEqual(picks(lua) + str(lua.eval("count('CompleteQuest')")), "offered:54020")  # opened once, then left

    def test_another_npc_gets_no_repeat_first(self):
        lua = load(setup=self.SETUP)
        lua.execute("page('QUEST_COMPLETE', 5402) fire('QUEST_TURNED_IN', 5402, 0, 0) guids.npc = 'Creature-2'")
        lua.execute("shift = true; gossip({}, { { 7223 }, { 5402 } })")
        self.assertEqual(picks(lua), "offered:7223")

    def test_the_repeat_follows_an_object_not_the_target(self):
        lua = load(setup=self.SETUP)
        lua.execute("guids.npc = nil; guids.target = 'Creature-9'; source = 'GameObject-7'")
        lua.execute("page('QUEST_COMPLETE', 5402) fire('QUEST_TURNED_IN', 5402, 0, 0) closeAll() guids.target = nil")
        lua.execute("shift = true; greeting({}, { { 7223 }, { 5402 } })")
        self.assertEqual(picks(lua), "offered#2")

    def test_a_chain_step_without_shift_is_ours_only_here_and_soon(self):
        lua = load()
        lua.execute("shift = true; gossip({ { 1, true } }) shift = false")
        lua.execute("page('QUEST_PROGRESS', 1)")
        self.assertEqual(lua.eval("count('CompleteQuest')"), 1)       # same NPC, at once
        lua.execute("step(3) page('QUEST_PROGRESS', 1)")
        self.assertEqual(lua.eval("count('CompleteQuest')"), 1)       # 3 s later
        lua.execute("shift = true; gossip({ { 1, true } }) shift = false; guids.npc = 'Creature-2' page('QUEST_PROGRESS', 1)")
        self.assertEqual(lua.eval("count('CompleteQuest')"), 1)       # another NPC
        lua.execute("guids.npc = 'Creature-1' gossip({ { 1, true } })")
        self.assertEqual(picks(lua), "active:1,active:1")              # a new window needs Shift


if __name__ == "__main__":
    unittest.main()
