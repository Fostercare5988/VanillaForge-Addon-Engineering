"""The send loop and the Send button (spec tests 6 and 7), Mail 1.0.0."""
import unittest
from mail_env import load, slots

ITEMS = '''
cloth = give(0, 1, "Linen Cloth", 20)
ore = give(0, 2, "Copper Ore", 5)
gem = give(0, 3, "Jade", 1)
'''


def letters(lua):
    return [dict(v) for v in lua.eval("sent").values()]


def form(lua, to="Bagholder", subject="", money=0, cod=False):
    lua.execute(f'''MailFrameTab_OnClick(2)
        SendMailNameEditBox:SetText("{to}"); SendMailSubjectEditBox:SetText("{subject}")
        SendMailMoney.copper = {money}
        {"SendMailRadioButton_OnClick(2)" if cod else ""}''')


class Sending(unittest.TestCase):
    def setUp(self):
        self.lua = load(setup=ITEMS, saved='MailDB = {}')

    def attach(self, *slots_):
        for s in slots_:
            self.lua.execute(f"rightClickBag(0, {s})")

    def test_items_right_clicked_on_the_send_tab_all_go(self):
        """Seen in play 2026-11-17: sending several items did not work. 1.0.0: the
        client's own right-click; then (MailTrace) "This item could not be
        attached." because Mail relocked the item it had just unlocked."""
        form(self.lua)
        self.attach(1, 2, 3)
        self.lua.execute("click(SendMailMailButton); deliverAll()")
        self.assertEqual([l["item"] for l in letters(self.lua)], ["Linen Cloth", "Copper Ore", "Jade"])

    def test_one_letter_per_item_with_the_item_as_subject(self):
        self.attach(1, 2)
        form(self.lua)
        self.lua.execute("click(SendMailMailButton)")
        self.assertEqual(len(letters(self.lua)), 1, "the next letter waits for the first to go")
        self.lua.execute("deliverAll()")
        got = letters(self.lua)
        self.assertEqual([(l["to"], l["subject"], l["item"]) for l in got],
                         [("Bagholder", "Linen Cloth (20)", "Linen Cloth"), ("Bagholder", "Copper Ore (5)", "Copper Ore")])
        self.assertFalse(slots(self.lua).startswith("icon:"))

    def test_a_typed_subject_is_numbered(self):
        self.attach(1, 2, 3)
        form(self.lua, subject="Mats")
        self.lua.execute("click(SendMailMailButton); deliverAll()")
        self.assertEqual([l["subject"] for l in letters(self.lua)], ["Mats [1/3]", "Mats [2/3]", "Mats [3/3]"])

    def test_money_goes_with_the_first_letter_after_the_question(self):
        self.attach(1, 2)
        form(self.lua, money=5000)
        self.lua.execute("click(SendMailMailButton)")
        self.assertEqual(self.lua.eval("#sent"), 0)
        self.assertEqual(self.lua.eval("shownPopup"), "MAIL_SEND_MONEY")
        self.lua.execute("acceptPopup(); deliverAll()")
        self.assertEqual([l.get("money") for l in letters(self.lua)], [5000, None])

    def test_cod_goes_on_each_letter(self):
        self.attach(1, 2)
        form(self.lua, money=700, cod=True)
        self.assertEqual(self.lua.eval("SendMailMoneyText:GetText()"), "C.O.D. each mail:")
        self.lua.execute("click(SendMailMailButton); deliverAll()")
        self.assertEqual(self.lua.eval("shownPopup"), None)
        self.assertEqual([l.get("cod") for l in letters(self.lua)], [700, 700])

    def test_a_letter_without_items(self):
        form(self.lua, subject="Hello")
        self.lua.execute("SendMailBodyEditBox:SetText('Hi there'); click(SendMailMailButton); deliverAll()")
        self.assertEqual([(l["subject"], l["body"]) for l in letters(self.lua)], [("Hello", "Hi there")])

    def test_each_mail_error_stops_and_keeps_the_rest_attached(self):
        for err in ("ERR_MAIL_TO_SELF", "ERR_PLAYER_WRONG_FACTION", "ERR_MAIL_TARGET_NOT_FOUND", "ERR_MAIL_REACHED_CAP"):
            lua = load(setup=ITEMS)
            for s in (1, 2):
                lua.execute(f"rightClickBag(0, {s})")
            form(lua, to="Nobody")
            lua.execute(f"click(SendMailMailButton); refuse({err}); deliverAll()")
            self.assertEqual(lua.eval("#sent"), 1, err)
            self.assertEqual(lua.eval("attached"), None, err + ": the item went back to its bag")
            self.assertEqual(lua.eval("locked(cloth) and locked(ore)"), True, err)
            self.assertTrue(slots(lua).startswith("icon:Linen Cloth,icon:Copper Ore,"), err)

    def test_the_next_letter_goes_the_pace_after_the_last(self):
        """Inside MAIL_SEND_SUCCESS the client still waits and drops a letter sent
        then; it is free at the MAIL_FAILED that ends every answer (WoW.exe 1.12.1,
        read 2026-12-10). The next letter goes the pace after the last one
        (2026-12-11), or at the next frame when its answer took longer."""
        self.attach(1, 2, 3)
        form(self.lua)
        self.lua.execute("click(SendMailMailButton); deliver(); step(0.45)")
        self.assertEqual(self.lua.eval("#sent"), 1, "answered at once: the next waits for the pace")
        self.lua.execute("nextMessage()")
        self.assertEqual(self.lua.eval("#sent"), 2)
        self.lua.execute("step(1); deliver()")
        self.assertEqual(self.lua.eval("#sent"), 3, "answered after the pace: the next frame")
        self.assertEqual(self.lua.eval("droppedLetters"), 0)

    def test_a_failure_with_no_message_stops_too(self):
        self.attach(1, 2)
        form(self.lua)
        self.lua.execute("click(SendMailMailButton); refuse(); deliverAll()")
        self.assertEqual(self.lua.eval("#sent"), 1)
        self.assertTrue(slots(self.lua).startswith("icon:Linen Cloth,icon:Copper Ore,"))

    def test_a_letter_with_no_answer_stops_the_send_and_keeps_the_items(self):
        """Seen in play 2026-11-17: after Send, right-click did nothing; a send
        waiting for an answer that never came refused every change silently."""
        self.attach(1, 2)
        form(self.lua)
        self.lua.execute("chat = {}; click(SendMailMailButton); step(9.9)")
        self.assertEqual(self.lua.eval("#chat"), 0)
        self.lua.execute("step(0.2)")
        self.assertIn("server did not answer", self.lua.eval("chatText()"))
        self.assertEqual(self.lua.eval("attached"), None, "the item went back to its bag")
        self.assertTrue(slots(self.lua).startswith("icon:Linen Cloth,icon:Copper Ore,"))
        self.assertEqual(self.lua.eval("locked(cloth) and locked(ore)"), True)
        self.lua.execute("rightClickBag(0, 1)")
        self.assertTrue(slots(self.lua).startswith("icon:Copper Ore,,"), "right-click works again")
        # The answer comes after all: the letter failed, and the client is free again.
        self.lua.execute("refuse(); click(SendMailMailButton); deliverAll(); step(30)")
        self.assertEqual([l["item"] for l in letters(self.lua)], ["Linen Cloth", "Copper Ore"])
        self.assertEqual(self.lua.eval("chatText()").count("did not answer"), 1, "an answered send never times out")
        self.assertEqual(self.lua.eval("droppedLetters"), 0)

    def test_an_item_left_in_the_clients_hidden_slot_does_not_spoil_the_send(self):
        """Seen in play 2026-11-17: sends stalled. An item left in the client's
        one (hidden) slot was swapped onto the cursor by the first letter."""
        self.lua.execute("attached = give(2, 1, 'Leftover', 1); locks[attached] = true")  # left there before Mail could see it
        self.attach(1, 2)
        form(self.lua)
        self.lua.execute("click(SendMailMailButton); deliverAll()")
        self.assertEqual([l["item"] for l in letters(self.lua)], ["Linen Cloth", "Copper Ore"])
        self.assertEqual(self.lua.eval("cursor"), None)
        self.assertEqual(self.lua.eval("bags[2][1] ~= nil and not locks[bags[2][1].guid]"), True, "the leftover is back, free")

    def test_attaching_while_letters_go_says_so(self):
        self.attach(1)
        form(self.lua)
        self.lua.execute("chat = {}; click(SendMailMailButton); rightClickBag(0, 2)")
        self.assertIn("Wait until the letters on their way have gone.", self.lua.eval("chatText()"))

    def test_a_failure_while_nothing_is_sent_changes_nothing(self):
        self.attach(1, 2)
        self.lua.execute("fire('MAIL_FAILED')")
        self.assertTrue(slots(self.lua).startswith("icon:Linen Cloth,icon:Copper Ore,"))

    def test_an_item_sold_before_its_turn_is_skipped(self):
        self.attach(1, 2, 3)
        form(self.lua)
        self.lua.execute("click(SendMailMailButton); sell(0, 2); deliverAll()")
        self.assertEqual([l["item"] for l in letters(self.lua)], ["Linen Cloth", "Jade"])

    def test_the_name_box_keeps_the_name_and_it_is_saved(self):
        self.attach(1, 2)
        form(self.lua, to="Bagholder")
        self.lua.execute("click(SendMailMailButton); deliver()")
        self.assertEqual(self.lua.eval("SendMailNameEditBox:GetText()"), "Bagholder")
        self.lua.execute("deliverAll()")
        self.assertEqual(self.lua.eval("MailDB[\"Y'Shaarj|Horde\"].last.Claude"), "Bagholder")
        self.assertEqual(self.lua.eval("MailDB[\"Y'Shaarj|Horde\"].recent[1]"), "Bagholder")


class TakingTurns(unittest.TestCase):
    """The client takes one request at a time: the inbox and Send wait for each other."""

    def test_the_inbox_waits_while_letters_go(self):
        lua = load(setup=ITEMS + "mail({ sender = 'Ann', money = 5 })")
        lua.execute("rightClickBag(0, 1); rightClickBag(0, 2)")
        form(lua)
        lua.execute("chat = {}; click(SendMailMailButton); rightClickRow(1)")
        self.assertIn("Wait until the letters on their way have gone.", lua.eval("chatText()"))
        self.assertEqual(list(lua.eval("log").values()), [])
        lua.execute("deliverAll(); rightClickRow(1); answerAll()")
        self.assertEqual(list(lua.eval("log").values()), ["money 1", "delete 1"])
        self.assertEqual(lua.eval("#sent"), 2)
        self.assertEqual(lua.eval("droppedLetters"), 0)
        self.assertEqual(list(lua.eval("dropped").values()), [])

    def test_send_waits_while_the_inbox_works(self):
        lua = load(setup=ITEMS + "mail({ sender = 'Ann', money = 5 }); mail({ sender = 'Bob', money = 7 })")
        lua.execute("click(MailOpenAllButton)")
        form(lua, subject="Hi")
        self.assertIsNone(lua.eval("SendMailMailButton:IsEnabled()"))
        lua.execute("answer()")  # the client turns Send on at every MAIL_FAILED (MailFrame.lua:56)
        self.assertIsNone(lua.eval("SendMailMailButton:IsEnabled()"), "and Mail off again")
        lua.execute("answerAll()")
        self.assertEqual(lua.eval("SendMailMailButton:IsEnabled()"), 1)
        lua.execute("click(SendMailMailButton); deliverAll()")
        self.assertEqual([l["subject"] for l in letters(lua)], ["Hi"])
        self.assertEqual(lua.eval("droppedLetters"), 0)

    def test_a_send_confirmed_while_the_inbox_works_waits(self):
        lua = load(setup=ITEMS + "mail({ sender = 'Ann', money = 5 })")
        form(lua, subject="Hi", money=500)
        lua.execute("chat = {}; click(SendMailMailButton); rightClickRow(1); acceptPopup()")
        self.assertIn("Wait until the inbox is done.", lua.eval("chatText()"))
        self.assertEqual(lua.eval("#sent"), 0)


class SendButton(unittest.TestCase):
    def setUp(self):
        self.lua = load(setup=ITEMS)

    def enabled(self):
        self.lua.execute("SendMailFrame_CanSend()")
        return self.lua.eval("SendMailMailButton:IsEnabled()")

    def test_it_needs_a_name_and_a_subject_or_an_item(self):
        form(self.lua, to="")
        self.lua.execute("rightClickBag(0, 1)")
        self.assertIsNone(self.enabled())
        form(self.lua, to="Bagholder")
        self.assertEqual(self.enabled(), 1)
        self.lua.execute("rightClickBag(0, 1)")
        self.assertIsNone(self.enabled(), "no item and no subject")
        form(self.lua, subject="Hi")
        self.assertEqual(self.enabled(), 1)

    def test_it_needs_the_money_for_every_letter(self):
        self.lua.execute("rightClickBag(0, 1); rightClickBag(0, 2); money = 59")
        form(self.lua)
        self.assertIsNone(self.enabled())
        self.lua.execute("money = 60")
        self.assertEqual(self.enabled(), 1)
        self.assertEqual(self.lua.eval("postage"), 60)

    def test_the_postage_is_red_when_every_letter_costs_more_than_you_have(self):
        # As the client colours one letter's postage (MailFrame.lua:553).
        self.lua.execute("money = 59; rightClickBag(0, 1)")
        form(self.lua)
        self.assertFalse(self.lua.eval("postageRed"))
        self.lua.execute("rightClickBag(0, 2)")
        self.assertEqual(self.lua.eval("postage"), 60)
        self.assertTrue(self.lua.eval("postageRed"))

    def test_the_postage_is_one_letters_again_after_the_mailbox_closes(self):
        # The client writes it only at load: 2026-12-11, the next visit showed every
        # letter's postage with nothing attached.
        self.lua.execute("rightClickBag(0, 1); rightClickBag(0, 2); rightClickBag(0, 3)")
        form(self.lua)
        self.assertEqual(self.lua.eval("postage"), 90)
        self.lua.execute("fire('MAIL_CLOSED'); fire('MAIL_SHOW')")
        self.assertEqual(self.lua.eval("postage"), 30)

    def test_it_is_off_while_letters_go(self):
        self.lua.execute("rightClickBag(0, 1); rightClickBag(0, 2)")
        form(self.lua)
        self.lua.execute("click(SendMailMailButton)")
        self.assertIsNone(self.enabled())
        self.lua.execute("deliverAll()")
        self.assertIsNone(self.enabled(), "the name stays; a subject or an item is still needed")
        form(self.lua, subject="More")
        self.assertEqual(self.enabled(), 1)


if __name__ == "__main__":
    unittest.main()
