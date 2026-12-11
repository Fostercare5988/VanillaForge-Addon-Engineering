"""Open All and the right-click take (spec tests 1 to 3), Mail 1.0.0. The client
waits for one answer at a time (mail_env): each request goes once the one before
is answered (2026-12-10), and none is ever dropped. Each read and request also
goes the pace (0.5 s) after the mail message before it (2026-12-11: the server
stopped answering when they came faster; test_pace)."""
import unittest
from mail_env import load


def log(lua):
    return list(lua.eval("log").values())


def dropped(lua):
    return list(lua.eval("dropped").values())


def trace(lua):
    return list(lua.eval("trace").values())


class Look(unittest.TestCase):
    def test_the_button_carries_mails_icon(self):
        # 1.0.2: the family's letter at the left of the text.
        lua = load()
        self.assertEqual(lua.eval("MailOpenAllButton.icon.texture"), r"Interface\AddOns\Mail\media\Mail-Icon")
        self.assertEqual(lua.eval("MailOpenAllButton.icon.points[1][1]"), "LEFT")


class OpenAll(unittest.TestCase):
    def test_money_then_item_then_delete_each_the_pace_after_the_last(self):
        lua = load(setup='mail({ sender = "Bob", subject = "Hi", money = 500, item = { "Linen Cloth", 5 } })')
        lua.execute("click(MailOpenAllButton)")
        self.assertEqual(log(lua), ["money 1"], "at once: the list came a second ago")
        lua.execute("answer(); step(0.45)")
        self.assertEqual(trace(lua), ["money 1"], "answered: the next waits for the pace")
        lua.execute("nextMessage()")
        self.assertEqual(trace(lua), ["money 1", "read 1"], "the item is its last thing: read first")
        lua.execute("nextMessage()")
        self.assertEqual(log(lua), ["money 1", "item 1"])
        lua.execute("answer(); nextMessage()")
        self.assertEqual(log(lua), ["money 1", "item 1", "delete 1"])
        lua.execute("answerAll()")
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(dropped(lua), [], "never a request the client drops")
        self.assertEqual(lua.eval("fetches"), 1, "no list asked for")

    def test_cod_gm_and_plain_letters_are_left(self):
        lua = load(setup='''
            mail({ sender = "Seller", subject = "Pay me", cod = 100, item = { "Sword", 1 } })
            mail({ sender = "GM", subject = "Hello", item = { "Gift", 1 }, gm = 1 })
            mail({ sender = "Bob", subject = "Just words" })
            mail({ sender = "Ann", subject = "Gold", money = 300 })''')
        lua.execute("click(MailOpenAllButton); answerAll()")
        self.assertEqual(log(lua), ["money 4", "delete 4"])
        self.assertEqual([m["sender"] for m in lua.eval("inbox").values()], ["Seller", "GM", "Bob"])
        self.assertEqual(lua.eval("reads"), 1, "the mail it emptied is read, as opening it would")
        self.assertEqual([lua.eval("inbox[%d].read" % i) for i in (1, 2, 3)], [None, None, None],
                         "the mail it leaves stays unread: a read one shows 3 days left")

    def test_one_chat_line_with_the_money(self):
        lua = load(setup='''
            mail({ sender = "Ann", money = 12345 })
            mail({ sender = "Warsong Gulch", item = { "Warsong Gulch Mark of Honor", 3 } })''')
        lua.execute("chat = {}; click(MailOpenAllButton); answerAll()")
        self.assertEqual(list(lua.eval("chat").values()),
                         ["|cffff9e38Mail:|r Collected " + lua.eval("GetCoinTextureString(12345)") + "."])

    def test_an_extra_update_does_not_count_twice(self):
        lua = load(setup='mail({ sender = "Ann", money = 100, item = { "Arathi Basin Mark of Honor", 1 } })')
        lua.execute("chat = {}; click(MailOpenAllButton); fire('MAIL_INBOX_UPDATE'); fire('MAIL_INBOX_UPDATE'); answerAll()")
        self.assertEqual(log(lua), ["money 1", "item 1", "delete 1"], "each request is asked once")
        line = lua.eval("chat[1]")
        self.assertEqual(lua.eval("GetCoinTextureString(100)") in line, True)
        self.assertNotIn(lua.eval("GetCoinTextureString(200)"), line)

    def test_full_bags_stop_with_a_reason(self):
        lua = load(setup='''bagsFull = true
            mail({ sender = "A", item = { "Cloth", 1 } }); mail({ sender = "B", item = { "Ore", 1 } })''')
        lua.execute("chat = {}; click(MailOpenAllButton); answerAll()")
        self.assertEqual(log(lua), ["item 1"])
        self.assertIn("bags are full", lua.eval("chatText()"))
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")

    def test_an_item_you_carry_the_most_of_is_passed_by(self):
        lua = load(setup='''
            local m = mail({ sender = "A", item = { "Unique", 1 } }); m.max = true
            mail({ sender = "B", item = { "Ore", 1 } })''')
        lua.execute("click(MailOpenAllButton); answerAll()")
        self.assertEqual(log(lua), ["item 1", "item 2", "delete 2"])
        self.assertEqual(lua.eval("#inbox"), 1)

    def test_mail_the_client_deletes_itself_is_not_asked_again(self):
        # An emptied auction mail is deleted by the client (CLOSE_INBOX_ITEM). Its
        # answer slower than the pace, the next mail goes while that delete is on
        # its way, and the places follow it.
        lua = load(setup='''
            mail({ sender = "Orgrimmar Auction House", subject = "Auction successful: Ore", money = 500 })
            mail({ sender = "Orgrimmar Auction House", subject = "Auction successful: Ore", money = 700 })
            mail({ sender = "Orgrimmar Auction House", subject = "Auction won: Sword", item = { "Sword", 1 } })''')
        lua.execute("chat = {}; click(MailOpenAllButton); nextMessage(); answer(); nextMessage(); nextMessage()")
        self.assertEqual(log(lua), ["money 1", "auto 1", "money 2"])
        lua.execute("answer(); answer(); nextMessage(); nextMessage(); answerAll()")
        self.assertEqual(log(lua), ["money 1", "auto 1", "money 2", "auto 1", "item 2", "auto 1"])
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(list(lua.eval("taken").values()), ["Sword"])
        self.assertEqual(list(lua.eval("chat").values()),
                         ["|cffff9e38Mail:|r Collected " + lua.eval("GetCoinTextureString(1200)") + "."])
        self.assertEqual(dropped(lua), [])
        self.assertEqual(lua.eval("#luaErrors"), 0)

    def test_expired_mail_the_client_deletes_as_the_list_comes_changes_nothing(self):
        # The client leaves expired mail out of a list and deletes it unannounced:
        # each answer is one more MAIL_FAILED, which is not Mail's.
        lua = load(setup='''
            mail({ sender = "A", money = 1 }); mail({ sender = "Old", money = 9, expired = true })
            mail({ sender = "B", money = 2 })''', show=False)
        lua.execute("fire('MAIL_SHOW'); click(MailOpenAllButton); answerAll()")
        self.assertEqual(log(lua), ["money 1", "delete 1", "money 1", "delete 1"])
        self.assertEqual(lua.eval("#server"), 0)
        self.assertEqual(dropped(lua), [])

    def test_the_mail_past_fifty_is_taken_once_the_minute_allows(self):
        # The client lists fifty mails and fetches the list once a minute. Read
        # auction mail the client deletes itself: one request each, so the fifty
        # are taken within the minute (fetchedAt: when the client asked for it).
        lua = load(setup="for i = 1, 60 do mail({ sender = 'Orgrimmar Auction House', subject = 'Auction successful: Ore', "
                         "money = 1, read = 1 }) end")
        lua.execute("chat = {}; click(MailOpenAllButton); answerAll()")
        self.assertEqual(lua.eval("#server"), 10)
        self.assertEqual(list(lua.eval("chat").values()),
                         ["|cffff9e38Mail:|r Asking for more mail: the mailbox allows that once a minute."])
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Stop")
        lua.execute("step(fetchedAt + 59 - now); answerAll()")
        self.assertEqual(lua.eval("fetches"), 1, "not before the minute is up")
        lua.execute("step(2); answerAll()")
        self.assertEqual(lua.eval("fetches"), 2)
        self.assertEqual(lua.eval("#server"), 0, "the ten past the first fifty are taken too")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")
        self.assertEqual(dropped(lua), [])

    def test_fifty_mails_with_nothing_more_are_not_asked_for_again(self):
        lua = load(setup="for i = 1, 50 do mail({ sender = 'S' .. i, subject = 'x' }) end")
        lua.execute("click(MailOpenAllButton); step(120); answerAll()")
        self.assertEqual(lua.eval("fetches"), 1, "nothing was taken: the list is the same")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")

    def test_stop_ends_the_take(self):
        lua = load(setup="mail({ sender = 'A', money = 1 }); mail({ sender = 'B', money = 1 })")
        lua.execute("click(MailOpenAllButton); nextMessage()")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Stop")
        lua.execute("click(MailOpenAllButton); answerAll(); step(5)")
        self.assertEqual(log(lua), ["money 1"], "the request out is answered; nothing more goes")
        # Stopped while it waits for the pace: nothing more goes either.
        lua = load(setup="mail({ sender = 'A', money = 1 }); mail({ sender = 'B', money = 1 })")
        lua.execute("click(MailOpenAllButton); click(MailOpenAllButton); answerAll(); step(5)")
        self.assertEqual(trace(lua), ["read 1"])
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")

    def test_closing_the_mailbox_ends_the_take(self):
        lua = load(setup="mail({ sender = 'A', money = 1 }); mail({ sender = 'B', money = 1 })")
        lua.execute("click(MailOpenAllButton); nextMessage(); fire('MAIL_CLOSED'); answerAll(); step(5)")
        self.assertEqual(log(lua), ["money 1"])
        # Closed while it waits for the pace: nothing more goes.
        lua = load(setup="mail({ sender = 'A', money = 1 }); mail({ sender = 'B', money = 1 })")
        lua.execute("click(MailOpenAllButton); fire('MAIL_CLOSED'); step(5)")
        self.assertEqual(trace(lua), ["read 1"])
        self.assertEqual(dropped(lua), [])

    def test_alike_mails_in_a_row_are_each_counted(self):
        lua = load(setup='''for i = 1, 3 do mail({ sender = "Warsong Gulch", subject = "Marks", money = 10,
            item = { "Warsong Gulch Mark of Honor", 1 } }) end''')
        lua.execute("chat = {}; click(MailOpenAllButton); answerAll()")
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertIn(lua.eval("GetCoinTextureString(30)"), lua.eval("chat[1]"))

    def test_nothing_to_take_ends_at_once(self):
        lua = load(setup='mail({ sender = "Bob", subject = "Just words" })')
        lua.execute("click(MailOpenAllButton)")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")
        self.assertEqual(log(lua), [])


class Waiting(unittest.TestCase):
    def test_a_slow_answer_is_waited_for_and_taken(self):
        # Lag: asking again does nothing while the client waits, and the answer counts once.
        lua = load(setup="mail({ sender = 'A', money = 1 }); mail({ sender = 'B', money = 2 })")
        lua.execute("chat = {}; click(MailOpenAllButton); step(3.1); step(3.1)")
        self.assertEqual(log(lua), ["money 1"])
        lua.execute("answerAll(); step(10)")
        self.assertEqual(log(lua), ["money 1", "delete 1", "money 1", "delete 1"])
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(list(lua.eval("chat").values()),
                         ["|cffff9e38Mail:|r Collected " + lua.eval("GetCoinTextureString(3)") + "."])

    def test_a_request_the_server_never_answers_stops_with_a_word(self):
        lua = load(setup="mail({ sender = 'A', money = 1 }); mail({ sender = 'B', money = 2 })")
        lua.execute("chat = {}; click(MailOpenAllButton); nextMessage(); requests = {}; step(3.1); step(3.1)")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Stop")
        lua.execute("step(3.1)")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")
        self.assertEqual(list(lua.eval("chat").values()),
                         ["|cffff9e38Mail:|r The server did not answer. A /reload may help."])
        self.assertEqual(log(lua), ["money 1"])

    def test_a_list_still_to_come_is_asked_for_once_the_client_is_free(self):
        # Seen in play 2026-11-23: after a login the inbox stayed empty. Here the
        # client still waited for an older answer when the mailbox opened.
        lua = load(setup="mail({ sender = 'A', money = 1 })", show=False)
        lua.execute("clientBusy = true; fire('MAIL_SHOW'); step(2.9)")
        self.assertEqual(lua.eval("fetches"), 0)
        lua.execute("clientBusy = false; fire('MAIL_FAILED'); step(0.2); answerAll()")
        self.assertEqual(lua.eval("fetches"), 1)
        self.assertEqual(lua.eval("InboxTitleText:GetText()"), "Inbox [1/1]")
        lua.execute("step(10); answerAll()")
        self.assertEqual(lua.eval("fetches"), 1, "no asking once the list came")

    def test_a_list_that_never_comes_is_given_up_with_a_word(self):
        lua = load(setup="mail({ sender = 'A', money = 1 })", show=False)
        lua.execute("chat = {}; fire('MAIL_SHOW'); requests = {}; click(MailOpenAllButton); step(6.1)")
        self.assertEqual(lua.eval("#chat"), 0)
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Stop", "Open All waits for the list")
        lua.execute("step(3.1)")
        self.assertEqual(list(lua.eval("chat").values()),
                         ["|cffff9e38Mail:|r The mailbox did not answer. A /reload may help."])
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")

    def test_a_reopened_mailbox_within_the_minute_takes_at_once(self):
        # The client gives the list it has: nothing waits for one.
        lua = load(setup="mail({ sender = 'A', money = 1 })")
        lua.execute("fire('MAIL_CLOSED'); step(10); fire('MAIL_SHOW'); rightClickRow(1)")
        self.assertEqual(trace(lua), ["read 1"])
        lua.execute("nextMessage()")
        self.assertEqual(log(lua), ["money 1"])

    def test_new_mail_comes_by_itself_once_the_minute_allows(self):
        # Opened again within the minute, the mailbox shows the list the client had.
        lua = load(setup="mail({ sender = 'A', money = 1 })")
        lua.execute("closeMailbox(); arrive({ sender = 'B', subject = 'New', money = 5 }); step(10); "
                    "fire('MAIL_SHOW'); step(40); answerAll()")
        self.assertEqual(lua.eval("#inbox"), 1)
        lua.execute("step(11); answerAll()")
        self.assertEqual(lua.eval("fetches"), 2)
        self.assertEqual(lua.eval("inbox[1].sender"), "B", "new mail on top")
        self.assertEqual(lua.eval("InboxTitleText:GetText()"), "Inbox [1/1]")
        lua.execute("step(120); answerAll()")
        self.assertEqual(lua.eval("fetches"), 2, "once: nothing new since")

    def test_new_mail_waits_until_the_open_mail_is_closed(self):
        # A new list would put other mail at the open mail's place.
        lua = load(setup="mail({ sender = 'A', money = 1 })")
        lua.execute("closeMailbox(); arrive({ sender = 'B', money = 5 }); step(10); fire('MAIL_SHOW'); "
                    "leftClickRow(1); step(61); answerAll()")
        self.assertEqual(lua.eval("fetches"), 1)
        lua.execute("HideUIPanel(OpenMailFrame); answerAll()")
        self.assertEqual(lua.eval("fetches"), 2)
        self.assertEqual(lua.eval("#inbox"), 2)

    def test_new_mail_waits_for_the_take(self):
        lua = load(setup="for i = 1, 3 do mail({ sender = 'S' .. i, money = 1, read = 1 }) end")
        # Read mail, no reads: the minute ends while the delete is out (the pace
        # after the money), before the run's own wait (3 s) would ask again.
        lua.execute("closeMailbox(); arrive({ sender = 'B', money = 5 }); step(fetchedAt + 59.5 - now); fire('MAIL_SHOW'); "
                    "click(MailOpenAllButton); answer(); step(1.1)")
        self.assertEqual(log(lua), ["money 1", "delete 1"], "the list would be taken for an answer")
        self.assertEqual(lua.eval("fetches"), 1, "the minute ended while the delete was out")
        lua.execute("answerAll()")
        self.assertEqual(lua.eval("fetches"), 2, "the list, once the take is done")
        self.assertEqual([m["sender"] for m in lua.eval("inbox").values()], ["B"])


class TheClientsButtons(unittest.TestCase):
    def test_a_request_of_the_clients_own_is_waited_for(self):
        # An open mail's Take button (FrameXML MailFrame.xml:1822) asks the client too.
        lua = load(setup="mail({ sender = 'A', money = 1 }); mail({ sender = 'B', money = 2 })")
        lua.execute("TakeInboxMoney(1); rightClickRow(2)")
        self.assertEqual(log(lua), ["money 1"], "the right-click waits for the client")
        lua.execute("answerAll()")
        self.assertEqual(log(lua), ["money 1", "money 2", "delete 2"])
        self.assertEqual(dropped(lua), [])

    def test_a_copied_letter_deleted_as_its_window_closes_is_followed(self):
        # Open All closes the open mail; a letter whose text was copied is deleted then (MailFrame.lua:276).
        lua = load(setup="mail({ sender = 'A', subject = 'Note', copied = 1 }); mail({ sender = 'B', money = 2 })")
        lua.execute("leftClickRow(1); click(MailOpenAllButton)")
        self.assertEqual(log(lua), ["delete 1"])
        lua.execute("answerAll()")
        self.assertEqual(log(lua), ["delete 1", "money 1", "delete 1"], "B moved up a place")
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(dropped(lua), [])

    def test_a_click_of_the_clients_while_mail_asks_is_dropped_and_changes_nothing(self):
        lua = load(setup="mail({ sender = 'A', money = 1 }); mail({ sender = 'B', item = { 'Ore', 1 } })")
        lua.execute("rightClickRow(1); nextMessage(); TakeInboxItem(2); answerAll()")
        self.assertEqual(dropped(lua), ["item 2"], "the client waits for Mail's answer")
        self.assertEqual(log(lua), ["money 1", "delete 1"])
        lua.execute("rightClickRow(1); answerAll()")
        self.assertEqual(log(lua)[2:], ["item 1", "delete 1"])


class RightClick(unittest.TestCase):
    def test_a_right_click_takes_that_mail_only(self):
        lua = load(setup='''mail({ sender = "A", money = 5 })
            mail({ sender = "B", money = 7, item = { "Ore", 2 } })''')
        lua.execute("rightClickRow(2); answerAll()")
        self.assertEqual(log(lua), ["money 2", "item 2", "delete 2"])
        self.assertEqual(lua.eval("inbox[1].money"), 5)
        self.assertEqual(lua.eval("opened"), None)

    def test_right_clicks_meanwhile_wait_their_turn(self):
        lua = load(setup='''
            mail({ sender = "Warsong Gulch", subject = "Marks", item = { "Warsong Gulch Mark of Honor", 3 } })
            mail({ sender = "Bob", subject = "Hi" })
            mail({ sender = "Warsong Gulch", subject = "Marks", item = { "Warsong Gulch Mark of Honor", 3 } })
            mail({ sender = "Ann", money = 9 })''')
        lua.execute("rightClickRow(1); rightClickRow(3); rightClickRow(4); rightClickRow(3); answerAll()")
        self.assertEqual(log(lua), ["item 1", "delete 1", "item 2", "delete 2", "money 2", "delete 2"])
        self.assertEqual([m["sender"] for m in lua.eval("inbox").values()], ["Bob"])
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")
        self.assertEqual(dropped(lua), [])

    def test_a_cod_row_is_left(self):
        lua = load(setup='''mail({ sender = "A", cod = 5, item = { "Ore", 1 } })''')
        lua.execute("rightClickRow(1); answerAll()")
        self.assertEqual(log(lua), [])

    def test_a_letter_that_carries_nothing_is_deleted(self):
        # The player's note 2026-12-06: a right-click deletes the leftover
        # letter, instead of opening it and pressing Delete.
        lua = load(setup='''mail({ sender = "A", subject = "Hi" })
            mail({ sender = "B", item = { "Ore", 1 } })
            mail({ sender = "C", subject = "Thanks", gm = 1 })''')
        lua.execute("rightClickRow(1); rightClickRow(2); rightClickRow(3); answerAll()")
        self.assertEqual(log(lua), ["delete 1", "item 1", "delete 1", "delete 1"])
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")

    def test_a_gms_mail_is_taken_by_a_right_click_and_left_by_open_all(self):
        lua = load(setup='''mail({ sender = "GM", subject = "Gift", item = { "Pet", 1 }, gm = 1 })
            mail({ sender = "Ann", money = 3 })''')
        lua.execute("click(MailOpenAllButton); answerAll()")
        self.assertEqual(log(lua), ["money 2", "delete 2"])
        lua.execute("rightClickRow(1); answerAll()")
        self.assertEqual(log(lua)[2:], ["item 1", "delete 1"], "as its tooltip says")
        self.assertEqual(lua.eval("#inbox"), 0)

    def test_a_right_click_while_open_all_waits_for_the_minute_goes_at_once(self):
        # Fifty listed: a GM's mail Open All leaves, and 49 it takes; ten more wait on
        # the server. Read auction mail: the 49 are taken within the minute.
        lua = load(setup="mail({ sender = 'GM', subject = 'Gift', money = 7, gm = 1 }); for i = 1, 59 do "
                         "mail({ sender = 'Orgrimmar Auction House', subject = 'Auction successful: Ore', money = 1, read = 1 }) end")
        lua.execute("click(MailOpenAllButton); answerAll()")
        self.assertEqual([m["sender"] for m in lua.eval("inbox").values()], ["GM"])
        lua.execute("rightClickRow(1); answerAll()")
        self.assertEqual(log(lua)[-2:], ["money 1", "delete 1"], "the pace after the click, not after the minute")
        self.assertEqual(lua.eval("fetches"), 1)
        lua.execute("step(fetchedAt + 61 - now); answerAll()")
        self.assertEqual(lua.eval("#server"), 0, "and Open All goes on with the ten")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")

    def test_a_gms_mail_right_clicked_while_the_list_comes_goes_after_open_all(self):
        lua = load(setup="mail({ sender = 'GM', subject = 'Gift', money = 7, gm = 1 }); for i = 1, 59 do mail({ sender = 'S' .. i, money = 1 }) end")
        lua.execute("click(MailOpenAllButton); answerAll(); step(61)")
        self.assertEqual(lua.eval("fetches"), 2, "the list is on its way")
        lua.execute("rightClickRow(1); answerAll()")
        self.assertEqual(log(lua)[-2:], ["money 1", "delete 1"])
        self.assertEqual(lua.eval("#server"), 0)
        self.assertEqual(lua.eval("#luaErrors"), 0)

    def test_a_left_click_opens_as_before(self):
        lua = load(setup='mail({ sender = "A", money = 5 })')
        lua.execute("leftClickRow(1)")
        self.assertEqual(lua.eval("opened"), 1)
        self.assertEqual(log(lua), [])

    def test_the_tooltip_says_right_click_to_take(self):
        lua = load(setup='mail({ sender = "A", item = { "Ore", 1 } }); mail({ sender = "B", cod = 5, item = { "Ore", 1 } })')
        lua.execute("run(MailItem1Button, 'OnEnter')")
        self.assertIn("Right-click to take", list(lua.eval("GameTooltip.lines").values()))
        lua.execute("run(MailItem2Button, 'OnEnter')")
        lines = list(lua.eval("GameTooltip.lines").values())
        self.assertNotIn("Right-click to take", lines)
        self.assertNotIn("Right-click to delete", lines)
        lua = load(setup='mail({ sender = "A", subject = "Hi" })')
        lua.execute("run(MailItem1Button, 'OnEnter')")
        self.assertIn("Right-click to delete", list(lua.eval("GameTooltip.lines").values()))


if __name__ == "__main__":
    unittest.main()
