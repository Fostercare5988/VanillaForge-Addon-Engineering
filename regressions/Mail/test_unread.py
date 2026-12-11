"""The minimap's "You have unread mail". Seen in play 2026-12-11: Mail took a
sold auction's money and the notice stayed. The client asks the server whether
any mail is unread at login and, as the mailbox closes, only if a mail was read
there (mail_env: WoW.exe 1.12.1, read 2026-12-11). So Mail reads each mail just
before the request that empties, returns or deletes it, as opening it would,
and the mail it leaves stays unread."""
import unittest
from mail_env import load
from test_return import HELPERS


def trace(lua):
    return list(lua.eval("trace").values())


def shown(lua):
    return bool(lua.eval("MiniMapMailFrame:IsShown()"))


class TheNotice(unittest.TestCase):
    def test_it_goes_as_the_mailbox_closes_after_open_all(self):
        # The player's case: one sold auction, its money taken by Open All.
        lua = load(setup='mail({ sender = "Orgrimmar Auction House", subject = "Auction successful: Copper Ore", money = 4500 })')
        self.assertTrue(shown(lua), "one mail unread")
        lua.execute("click(MailOpenAllButton); answerAll(); closeMailbox()")
        self.assertFalse(shown(lua), "the client asked again as the mailbox closed: nothing unread")
        self.assertEqual(list(lua.eval("trace").values()), ["read 1", "money 1", "auto 1"],
                         "read before the money, its last thing: the client deletes it after")
        self.assertEqual(list(lua.eval("dropped").values()), [], "the read and its text disturb no request")

    def test_a_right_click_reads_the_mail_before_its_last_thing(self):
        lua = load(setup='mail({ sender = "Bob", subject = "Ore", money = 50, item = { "Copper Ore", 20 } })')
        lua.execute("rightClickRow(1); answerAll(); closeMailbox()")
        self.assertEqual(trace(lua), ["money 1", "read 1", "item 1", "delete 1"])
        self.assertFalse(shown(lua))

    def test_take_return_and_delete_read_each_mail_first(self):
        lua = load(setup='''
            mail({ sender = "Ann", subject = "Ore", item = { "Ore", 5 } })
            mail({ sender = "Kim", subject = "Gold", money = 100 })
            mail({ sender = "Gamemaster", subject = "Hi", npc = 1 })''')
        lua.execute(HELPERS)
        lua.execute("InboxFrame_Update(); tick(1); click(MailTakeButton); answerAll()")
        lua.execute("InboxFrame_Update(); tick(1); click(MailReturnButton); answerAll()")
        lua.execute("InboxFrame_Update(); tick(1); click(MailDeleteButton); answerAll(); closeMailbox()")
        self.assertEqual(trace(lua), ["read 1", "item 1", "delete 1", "read 1", "return 1", "read 1", "delete 1"])
        self.assertEqual(list(lua.eval("unreadGone").values()), [])
        self.assertFalse(shown(lua))

    def test_mail_left_unread_keeps_the_notice(self):
        lua = load(setup='''
            mail({ sender = "Seller", subject = "Pay me", cod = 100, item = { "Sword", 1 } })
            mail({ sender = "Bob", subject = "Just words" })
            mail({ sender = "Ann", subject = "Gold", money = 300 })''')
        lua.execute("click(MailOpenAllButton); answerAll(); closeMailbox()")
        self.assertEqual(trace(lua), ["read 3", "money 3", "delete 3"])
        self.assertEqual([lua.eval("inbox[%d].read" % i) for i in (1, 2)], [None, None])
        self.assertTrue(shown(lua), "two mails are still unread")

    def test_a_mail_read_before_is_not_read_again(self):
        lua = load(setup='mail({ sender = "Ann", subject = "Gold", money = 300, read = 1 })')
        self.assertFalse(shown(lua), "nothing unread at login")
        lua.execute("click(MailOpenAllButton); answerAll(); closeMailbox()")
        self.assertEqual(trace(lua), ["money 1", "delete 1"])
        self.assertFalse(shown(lua))

    def test_a_take_stopped_by_full_bags_leaves_the_next_mail_unread(self):
        lua = load(setup='''bagsFull = true
            mail({ sender = "A", subject = "Cloth", item = { "Linen Cloth", 1 } })
            mail({ sender = "B", subject = "Ore", item = { "Copper Ore", 1 } })''')
        lua.execute("click(MailOpenAllButton); answerAll()")
        self.assertEqual(trace(lua), ["read 1", "item 1"], "read as opening it would; then the bags were full")
        self.assertIsNone(lua.eval("inbox[2].read"))

    def test_new_mail_while_the_mailbox_is_open_shows_as_it_closes(self):
        # The client fires nothing for it until then (SMSG_RECEIVED_MAIL with the mailbox open).
        lua = load()
        lua.execute("arrive({ sender = 'Bob', subject = 'Hi', money = 5 }); step(120); answerAll()")
        self.assertFalse(shown(lua))
        self.assertEqual(lua.eval("fetches"), 1, "nothing tells Mail of it")
        lua.execute("closeMailbox()")
        self.assertTrue(shown(lua))


if __name__ == "__main__":
    unittest.main()
