"""Tick boxes on the inbox rows and Return (the user's pick, 2026-12-06): while
anything is ticked, Open All reads "Return N" and sends the ticked mails back."""
import unittest
from mail_env import load

HELPERS = '''
function tickOf(i)
    for _, w in ipairs(widgets) do
        if w.kind == "CheckButton" and not w.called and w.parent == _G["MailItem" .. i] then return w end
    end
end
-- As the client does: an enabled check button flips, then runs OnClick.
function tick(i)
    local t = tickOf(i)
    if not t:IsEnabled() then return end
    t:SetChecked(not t:GetChecked())
    run(t, "OnClick", "LeftButton")
end
'''


def log(lua):
    return list(lua.eval("log").values())


def setup(mails):
    lua = load(setup=mails)
    lua.execute(HELPERS)
    lua.execute("InboxFrame_Update()")
    return lua


PLAYERS = '''
    mail({ sender = "Ann", subject = "Ore", item = { "Ore", 5 } })
    mail({ sender = "Orgrimmar Auction House", subject = "Auction won: Sword", item = { "Sword", 1 } })
    mail({ sender = "Bob", subject = "Back", returned = 1, item = { "Ore", 1 } })
    mail({ sender = "Joe", subject = "Cloth", item = { "Cloth", 2 } })
    mail({ sender = "Kim", subject = "Gold", money = 100 })
    mail({ sender = "Gamemaster", subject = "Hi", npc = 1 })'''


class Boxes(unittest.TestCase):
    def test_a_box_on_each_mail_dimmed_where_it_cannot_go_back(self):
        lua = setup(PLAYERS)
        enabled = [lua.eval(f"tickOf({i}):IsEnabled()") for i in range(1, 7)]
        self.assertEqual(enabled, [1, None, None, 1, 1, None], "auction, returned and NPC mail cannot go back")
        self.assertEqual(lua.eval("tickOf(2).alpha"), 0.35)
        self.assertEqual(lua.eval("tickOf(1).alpha"), 1)
        self.assertEqual(lua.eval("tickOf(7):IsShown()"), None, "no box on an empty row")

    def test_the_button_counts_the_ticks(self):
        lua = setup(PLAYERS)
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")
        lua.execute("tick(1); tick(4)")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Return 2")
        lua.execute("tick(2)")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Return 2", "a dimmed box does not tick")
        lua.execute("tick(1)")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Return 1")
        lua.execute("tick(4)")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")

    def test_the_names_move_right_for_the_box(self):
        lua = setup(PLAYERS)
        self.assertEqual(lua.eval("MailItem1Sender.points[1][4]"), 65)
        self.assertEqual(lua.eval("MailItem1Subject:GetWidth()"), 230)


class Returning(unittest.TestCase):
    def test_the_ticked_go_back_last_first_one_per_update(self):
        lua = setup(PLAYERS)
        lua.execute("chat = {}; tick(1); tick(4); click(MailOpenAllButton)")
        self.assertEqual(log(lua), ["return 4"])
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Stop")
        lua.execute("answer()")
        self.assertEqual(log(lua), ["return 4", "return 1"])
        lua.execute("answerAll()")
        self.assertEqual(list(lua.eval("sentBack").values()), ["Joe", "Ann"])
        self.assertEqual([m["sender"] for m in lua.eval("inbox").values()],
                         ["Orgrimmar Auction House", "Bob", "Kim", "Gamemaster"])
        self.assertEqual(list(lua.eval("chat").values()), ["|cffff9e38Mail:|r Returned 2 mails."])
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")

    def test_nothing_is_taken_on_the_way(self):
        lua = setup(PLAYERS)
        lua.execute("tick(5); click(MailOpenAllButton); answerAll()")
        self.assertEqual(log(lua), ["return 5"])
        self.assertEqual(lua.eval("money"), 1000000, "the gold went back with the mail")

    def test_two_alike_mails_both_go(self):
        lua = setup('''
            mail({ sender = "Ann", subject = "Ore", item = { "Ore", 5 } })
            mail({ sender = "Ann", subject = "Ore", item = { "Ore", 5 } })
            mail({ sender = "Ann", subject = "Ore", item = { "Ore", 5 } })''')
        lua.execute("tick(2); tick(3); click(MailOpenAllButton); answerAll()")
        self.assertEqual(log(lua), ["return 3", "return 2"])
        self.assertEqual(lua.eval("#inbox"), 1, "the unticked one stays")

    def test_a_mail_one_place_up_is_still_found(self):
        # A read letter is deleted when its window closes (MailFrame.lua:276): the mails below move up.
        lua = setup(PLAYERS)
        lua.execute("tick(4); drop(inbox, 1); click(MailOpenAllButton); answerAll()")
        self.assertEqual(list(lua.eval("sentBack").values()), ["Joe"])

    def test_a_mail_that_is_gone_is_left_with_a_word(self):
        lua = setup(PLAYERS)
        lua.execute("chat = {}; tick(1); tick(4); inbox[4].sender = 'Someone'; click(MailOpenAllButton); answerAll()")
        self.assertEqual(list(lua.eval("sentBack").values()), ["Ann"])
        self.assertIn("1 mail moved or can't be returned", lua.eval("chatText()"))

    def test_stop_ends_it(self):
        lua = setup(PLAYERS)
        # A return already asked is the server's; Stop keeps the next from being asked.
        lua.execute("tick(1); tick(4); click(MailOpenAllButton); click(MailOpenAllButton); answerAll()")
        self.assertEqual(list(lua.eval("sentBack").values()), ["Joe"])
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")

    def test_no_answer_asks_the_inbox_again(self):
        lua = setup(PLAYERS)
        lua.execute("tick(1); click(MailOpenAllButton); requests = {}; checks = 0; step(3)")
        self.assertEqual(lua.eval("checks"), 1)
        lua.execute("answerAll()")
        self.assertEqual(log(lua), ["return 1", "return 1"], "asked again once the inbox came")
        lua.execute("answerAll()")
        self.assertEqual(list(lua.eval("sentBack").values()), ["Ann"])


class Clearing(unittest.TestCase):
    def test_a_changed_inbox_clears_the_ticks(self):
        lua = setup(PLAYERS)
        lua.execute("tick(1); mail({ sender = 'New', subject = 'Hi', money = 1 }); InboxFrame_Update()")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")
        self.assertEqual(lua.eval("tickOf(1):GetChecked()"), None)

    def test_closing_the_mailbox_clears_the_ticks(self):
        lua = setup(PLAYERS)
        lua.execute("tick(1); fire('MAIL_CLOSED'); fire('MAIL_SHOW'); answerAll(); InboxFrame_Update()")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")
        self.assertEqual(lua.eval("tickOf(1):GetChecked()"), None)

    def test_ticks_follow_the_page(self):
        lua = setup("for i = 1, 10 do mail({ sender = 'S' .. i, subject = 'x', money = 1 }) end")
        lua.execute("tick(1); InboxFrame.pageNum = 2; InboxFrame_Update()")
        self.assertEqual(lua.eval("tickOf(1):GetChecked()"), None, "mail 8 is not ticked")
        lua.execute("InboxFrame.pageNum = 1; InboxFrame_Update()")
        self.assertEqual(lua.eval("tickOf(1):GetChecked()"), 1)


if __name__ == "__main__":
    unittest.main()
