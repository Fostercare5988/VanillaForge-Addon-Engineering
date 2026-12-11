"""Tick boxes on the inbox rows (the user's pick, 2026-12-06), Return, Take and
Delete (2026-12-09): while anything is ticked, the three stand in for Open All.
Select all, centred over the list, ticks every mail (2026-12-09; centred 2026-12-10).
Take empties each mail before deleting it; Delete destroys what they carry,
after asking. Each request goes once the one before is answered (2026-12-10): the
client waits for one answer at a time, and deletes a player's mail only once it
carries nothing (InboxItemCanDelete). Each read and request also goes the pace
after the mail message before it (2026-12-11, test_pace)."""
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
function shiftTick(i) shift = 1; tick(i); shift = nil end
'''


def log(lua):
    return list(lua.eval("log").values())


def dropped(lua):
    return list(lua.eval("dropped").values())


def trace(lua):
    return list(lua.eval("trace").values())


def setup(mails):
    lua = load(setup=mails)
    lua.execute(HELPERS)
    lua.execute("InboxFrame_Update()")
    return lua


BUTTONS = ["MailReturnButton", "MailTakeButton", "MailDeleteButton"]


def counts(lua):
    return [lua.eval(f"{b}.n") for b in BUTTONS]


def checked(lua, rows=6):
    return [lua.eval(f"tickOf({i}):GetChecked()") for i in range(1, rows + 1)]


PLAYERS = '''
    mail({ sender = "Ann", subject = "Ore", item = { "Ore", 5 } })
    mail({ sender = "Orgrimmar Auction House", subject = "Auction won: Sword", item = { "Sword", 1 } })
    mail({ sender = "Bob", subject = "Back", returned = 1, item = { "Ore", 1 } })
    mail({ sender = "Joe", subject = "Cloth", item = { "Cloth", 2 } })
    mail({ sender = "Kim", subject = "Gold", money = 100 })
    mail({ sender = "Gamemaster", subject = "Hi", npc = 1 })'''
COD = '\n    mail({ sender = "Seller", subject = "Pay", cod = 100, item = { "Sword", 1 } })'
LETTER = '\n    mail({ sender = "Ann", subject = "Just words" })'


class Boxes(unittest.TestCase):
    def test_a_box_on_each_mail_every_one_tickable(self):
        lua = setup(PLAYERS)
        enabled = [lua.eval(f"tickOf({i}):IsEnabled()") for i in range(1, 7)]
        self.assertEqual(enabled, [1] * 6, "auction, returned and NPC mail can be ticked to delete")
        self.assertEqual(lua.eval("tickOf(7):IsShown()"), None, "no box on an empty row")

    def test_return_take_and_delete_stand_in_for_open_all(self):
        lua = setup(PLAYERS)
        self.assertEqual(lua.eval("MailOpenAllButton:IsShown()"), 1)
        self.assertEqual(lua.eval("MailReturnButton:IsShown()"), None)
        lua.execute("tick(1); tick(4)")
        self.assertEqual(lua.eval("MailOpenAllButton:IsShown()"), None)
        self.assertEqual([lua.eval(f"{b}:GetText()") for b in BUTTONS], ["Return", "Take", "Delete"])
        self.assertEqual(counts(lua), [2, 2, 0], "a player's mail that carries items can't be deleted")
        lua.execute("tick(2)")
        self.assertEqual(counts(lua), [2, 3, 1], "auction mail cannot go back")
        lua.execute("tick(1); tick(4); tick(2)")
        self.assertEqual(lua.eval("MailOpenAllButton:IsShown()"), 1)
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")
        self.assertEqual([lua.eval(f"{b}:IsShown()") for b in BUTTONS], [None, None, None])

    def test_the_tooltips_count_the_mails(self):
        lua = setup(PLAYERS)
        lua.execute("tick(1); tick(2); tick(3); run(MailDeleteButton, 'OnEnter')")
        self.assertEqual(lua.eval("GameTooltip.text"), "Delete 2 mails and all they carry.")
        lua.execute("run(MailReturnButton, 'OnEnter')")
        self.assertEqual(lua.eval("GameTooltip.text"), "Send 1 mail back to the senders.")

    def test_a_boxs_tooltip_says_what_its_mail_cannot_have(self):
        lua = setup(PLAYERS + COD)
        why = {}
        for i in range(1, 8):
            lua.execute(f"run(tickOf({i}), 'OnEnter')")
            why[i] = lua.eval("GameTooltip.lines[2]")
        self.assertEqual(why, {
            1: "A player's mail can't be deleted while it carries money or items.",
            2: "Auction house, vendor and C.O.D. payment mail can't go back.",
            3: "Returned mail can't go back again.",
            4: "A player's mail can't be deleted while it carries money or items.",
            5: "A player's mail can't be deleted while it carries money or items.",
            6: "A mail that carries nothing can't go back.",
            7: "C.O.D. mail can only go back.",
        })

    def test_a_button_with_nothing_to_do_is_dimmed(self):
        lua = setup(PLAYERS + COD)
        lua.execute("tick(2)")
        self.assertEqual([lua.eval(f"{b}:IsEnabled()") for b in BUTTONS], [None, 1, 1])
        lua.execute("tick(2); tick(7)")
        self.assertEqual([lua.eval(f"{b}:IsEnabled()") for b in BUTTONS], [1, None, None],
                         "C.O.D. mail can only go back")
        lua.execute("tick(7); tick(1); tick(5)")
        self.assertEqual([lua.eval(f"{b}:IsEnabled()") for b in BUTTONS], [1, 1, None],
                         "the client deletes a player's mail only once it carries nothing")

    def test_the_three_fit_between_prev_and_next(self):
        lua = setup(PLAYERS)
        # Left to right: Take, Return, Delete (the player's order, 2026-12-10).
        order = ["MailTakeButton", "MailReturnButton", "MailDeleteButton"]
        spans = [(lua.eval(f"{b}.points[1][4]") - lua.eval(f"{b}.width") / 2,
                  lua.eval(f"{b}.points[1][4]") + lua.eval(f"{b}.width") / 2) for b in order]
        self.assertGreaterEqual(spans[0][0], -96, "Prev's label ends 96 left of the middle")
        self.assertLessEqual(spans[2][1], 76, "Next's label starts 76 right of it")
        self.assertLess(spans[0][1], spans[1][0])
        self.assertLess(spans[1][1], spans[2][0])
        self.assertEqual(lua.eval("MailReturnButton.points[1][4]"), lua.eval("MailOpenAllButton.points[1][4]"),
                         "the middle one sits where Open All was")

    def test_the_names_move_right_for_the_box(self):
        lua = setup(PLAYERS)
        # The box stands 6 off the icon, the names 8 past the box: space on both sides.
        self.assertEqual(lua.eval("tickOf(1).points[1][4]"), 6)
        self.assertEqual(lua.eval("MailItem1Sender.points[1][4]"), 41 + 6 + 22 + 5)
        self.assertEqual(lua.eval("MailItem1Sender.points[1][4] + MailItem1Subject:GetWidth()"), 295,
                         "the subject still ends where the client's does")


class ShiftClick(unittest.TestCase):
    def test_shift_click_ticks_the_range(self):
        lua = setup(PLAYERS)
        lua.execute("tick(2); shiftTick(5)")
        self.assertEqual(checked(lua), [None, 1, 1, 1, 1, None])
        self.assertEqual(lua.eval("MailTakeButton.n"), 4)
        lua.execute("shiftTick(3)")
        self.assertEqual(checked(lua), [None, 1, None, None, None, None], "a Shift-click that unticks unticks the range")

    def test_it_reaches_across_pages(self):
        lua = setup("for i = 1, 10 do mail({ sender = 'S' .. i, subject = 'x', money = 1 }) end")
        lua.execute("tick(2); InboxFrame.pageNum = 2; InboxFrame_Update(); shiftTick(2)")
        self.assertEqual(lua.eval("MailTakeButton.n"), 8)

    def test_with_nothing_clicked_before_it_ticks_one(self):
        lua = setup(PLAYERS)
        lua.execute("shiftTick(3)")
        self.assertEqual(lua.eval("MailTakeButton.n"), 1)

    def test_cleared_ticks_forget_the_last_one(self):
        lua = setup(PLAYERS)
        lua.execute("tick(1); tick(1); shiftTick(4)")
        self.assertEqual(lua.eval("MailTakeButton.n"), 4, "the last click still counts")
        lua.execute("fire('MAIL_CLOSED'); fire('MAIL_SHOW'); answerAll(); InboxFrame_Update(); shiftTick(5)")
        self.assertEqual(lua.eval("MailTakeButton.n"), 1)


class Returning(unittest.TestCase):
    def test_the_ticked_go_back_one_each_answer_last_first(self):
        # The player, 2026-12-10: five returns took far too long. Each goes once the
        # one before is answered (the client takes one request at a time) and the
        # pace allows (2026-12-11), each mail read first, as opening it would.
        lua = setup(PLAYERS)
        lua.execute("chat = {}; tick(1); tick(4); click(MailReturnButton); nextMessage()")
        self.assertEqual(trace(lua), ["read 4", "return 4"])
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Stop")
        self.assertEqual(lua.eval("MailReturnButton:IsShown()"), None)
        lua.execute("answer(); nextMessage(); nextMessage()")
        self.assertEqual(log(lua), ["return 4", "return 1"], "the pace after the answer, not seconds")
        lua.execute("answerAll()")
        self.assertEqual(list(lua.eval("sentBack").values()), ["Joe", "Ann"])
        self.assertEqual([m["sender"] for m in lua.eval("inbox").values()],
                         ["Orgrimmar Auction House", "Bob", "Kim", "Gamemaster"])
        self.assertEqual(list(lua.eval("chat").values()), ["|cffff9e38Mail:|r Returned 2 mails."])
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")
        self.assertEqual(dropped(lua), [], "never a request the client drops")
        self.assertEqual(lua.eval("fetches"), 1, "no list asked for")

    def test_nothing_is_taken_on_the_way(self):
        lua = setup(PLAYERS)
        lua.execute("tick(5); click(MailReturnButton); answerAll()")
        self.assertEqual(log(lua), ["return 5"])
        self.assertEqual(lua.eval("money"), 1000000, "the gold went back with the mail")

    def test_ticked_mail_that_cannot_go_back_stays(self):
        lua = setup(PLAYERS)
        lua.execute("chat = {}; tick(1); tick(2); click(MailReturnButton); answerAll()")
        self.assertEqual(list(lua.eval("sentBack").values()), ["Ann"])
        self.assertEqual(list(lua.eval("chat").values()), ["|cffff9e38Mail:|r Returned 1 mail."])
        self.assertEqual(lua.eval("inbox[1].sender"), "Orgrimmar Auction House")

    def test_two_alike_mails_both_go(self):
        lua = setup('''
            mail({ sender = "Ann", subject = "Ore", item = { "Ore", 5 } })
            mail({ sender = "Ann", subject = "Ore", item = { "Ore", 5 } })
            mail({ sender = "Ann", subject = "Ore", item = { "Ore", 5 } })''')
        lua.execute("tick(2); tick(3); click(MailReturnButton); answerAll()")
        self.assertEqual(log(lua), ["return 3", "return 2"])
        self.assertEqual(lua.eval("#inbox"), 1, "the unticked one stays")

    def test_a_mail_one_place_up_is_still_found(self):
        # A mail above it went unannounced: the mails below move up.
        lua = setup(PLAYERS)
        lua.execute("tick(4); drop(inbox, 1); click(MailReturnButton); answerAll()")
        self.assertEqual(list(lua.eval("sentBack").values()), ["Joe"])

    def test_a_mail_that_is_gone_is_left_with_a_word(self):
        lua = setup(PLAYERS)
        lua.execute("chat = {}; tick(1); tick(4); inbox[4].sender = 'Someone'; click(MailReturnButton); answerAll()")
        self.assertEqual(list(lua.eval("sentBack").values()), ["Ann"])
        self.assertIn("1 mail moved or can't be returned", lua.eval("chatText()"))

    def test_stop_ends_it_and_the_return_asked_still_goes(self):
        lua = setup(PLAYERS)
        lua.execute("tick(1); tick(4); click(MailReturnButton); nextMessage(); click(MailOpenAllButton)")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")
        lua.execute("answerAll(); step(10)")
        self.assertEqual(log(lua), ["return 4"], "nothing more asked")
        self.assertEqual(list(lua.eval("sentBack").values()), ["Joe"])

    def test_a_run_started_while_a_stopped_ones_answer_is_due_is_not_confused(self):
        # The stopped run's answer is the client's to give first: the new run waits for it.
        lua = setup(PLAYERS)
        lua.execute("tick(1); tick(4); click(MailReturnButton); nextMessage(); click(MailOpenAllButton); tick(5); "
                    "click(MailTakeButton)")
        self.assertEqual(log(lua), ["return 4"])
        lua.execute("answerAll()")
        self.assertEqual(log(lua), ["return 4", "money 4", "delete 4"], "Kim's mail, one place up after Joe's went")
        self.assertEqual(list(lua.eval("sentBack").values()), ["Joe"])
        self.assertEqual(lua.eval("money"), 1000100)
        self.assertEqual(dropped(lua), [])
        self.assertEqual(lua.eval("#luaErrors"), 0)


class Taking(unittest.TestCase):
    def test_each_ticked_mail_is_emptied_then_deleted_last_first(self):
        lua = setup(PLAYERS)
        lua.execute("chat = {}; tick(1); tick(2); tick(5); click(MailTakeButton); nextMessage()")
        self.assertEqual(trace(lua), ["read 5", "money 5"], "the money is its last thing: read first")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Stop")
        self.assertEqual(lua.eval("MailTakeButton:IsShown()"), None)
        lua.execute("answerAll()")
        # The emptied auction mail is the client's to delete (auto).
        self.assertEqual(log(lua), ["money 5", "delete 5", "item 2", "auto 2", "item 1", "delete 1"])
        self.assertEqual(list(lua.eval("taken").values()), ["Sword", "Ore"], "nothing a mail carries is lost")
        self.assertEqual(lua.eval("money"), 1000100)
        self.assertEqual([m["sender"] for m in lua.eval("inbox").values()], ["Bob", "Joe", "Gamemaster"])
        self.assertEqual(list(lua.eval("chat").values()),
                         ["|cffff9e38Mail:|r Collected " + lua.eval("GetCoinTextureString(100)") + ".",
                          "|cffff9e38Mail:|r Emptied and deleted 3 mails."])
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")
        self.assertEqual(dropped(lua), [])

    def test_letters_and_npc_mail_go_too(self):
        lua = setup(PLAYERS + LETTER)
        lua.execute("tick(6); tick(7); click(MailTakeButton); answerAll()")
        self.assertEqual(log(lua), ["delete 7", "delete 6"])
        self.assertEqual(lua.eval("#inbox"), 5)

    def test_cod_mail_is_left(self):
        lua = setup(COD + LETTER)
        lua.execute("tick(1); tick(2); click(MailTakeButton); answerAll()")
        self.assertEqual(log(lua), ["delete 2"])
        self.assertEqual(lua.eval("inbox[1].sender"), "Seller")

    def test_a_mail_that_moved_is_found_and_one_gone_is_left_with_a_word(self):
        lua = setup(PLAYERS)
        lua.execute("chat = {}; tick(4); tick(5); inbox[5].sender = 'Someone'; drop(inbox, 1)")
        lua.execute("click(MailTakeButton); answerAll()")
        self.assertEqual(log(lua), ["item 3", "delete 3"], "Joe's mail, one place up")
        self.assertIn("1 mail moved or can't be emptied", lua.eval("chatText()"))

    def test_an_item_you_carry_the_most_of_leaves_that_mail_only(self):
        lua = setup('''
            mail({ sender = "A", subject = "x", item = { "Ore", 1 } })
            local m = mail({ sender = "B", subject = "y", item = { "Unique", 1 } }); m.max = true
            mail({ sender = "C", subject = "z", item = { "Cloth", 1 } })''')
        lua.execute("chat = {}; tick(2); tick(3); click(MailTakeButton); answerAll()")
        self.assertEqual(log(lua), ["item 3", "delete 3", "item 2"])
        self.assertEqual([m["sender"] for m in lua.eval("inbox").values()], ["A", "B"], "mail 1 was not ticked")
        self.assertIn("1 mail moved or can't be emptied", lua.eval("chatText()"))

    def test_full_bags_stop_it(self):
        lua = setup('''bagsFull = true
            mail({ sender = "A", subject = "x", item = { "Ore", 1 } }); mail({ sender = "B", subject = "y" })''')
        lua.execute("chat = {}; tick(1); tick(2); click(MailTakeButton); answerAll()")
        self.assertEqual(log(lua), ["delete 2", "item 1"])
        self.assertIn("Emptied and deleted 1 mail.", lua.eval("chatText()"))
        self.assertIn("bags are full", lua.eval("chatText()"))

    def test_stop_ends_it(self):
        lua = setup(PLAYERS)
        lua.execute("tick(1); tick(4); click(MailTakeButton); nextMessage(); click(MailOpenAllButton); answerAll()")
        self.assertEqual(log(lua), ["item 4"])
        self.assertEqual(lua.eval("#inbox"), 6)

    def test_a_right_click_meanwhile_joins_the_take(self):
        lua = setup(PLAYERS)
        lua.execute("tick(1); tick(4); click(MailTakeButton); rightClickRow(5); answerAll()")
        self.assertEqual(log(lua), ["item 4", "delete 4", "item 1", "delete 1", "money 3", "delete 3"])
        self.assertEqual([m["sender"] for m in lua.eval("inbox").values()],
                         ["Orgrimmar Auction House", "Bob", "Gamemaster"])
        self.assertEqual(lua.eval("#luaErrors"), 0)
        self.assertEqual(dropped(lua), [])


class Deleting(unittest.TestCase):
    def test_mails_that_carry_nothing_go_at_once(self):
        lua = setup(PLAYERS + LETTER)
        lua.execute("chat = {}; tick(6); tick(7); click(MailDeleteButton)")
        self.assertEqual(lua.eval("shownPopup"), None, "nothing to lose: no question")
        lua.execute("answerAll()")
        self.assertEqual(log(lua), ["delete 7", "delete 6"])
        self.assertEqual(list(lua.eval("chat").values()), ["|cffff9e38Mail:|r Deleted 2 mails."])
        self.assertEqual(dropped(lua), [])

    def test_it_asks_before_destroying_and_takes_nothing(self):
        lua = setup(PLAYERS + LETTER)
        lua.execute("chat = {}; tick(2); tick(3); tick(7); click(MailDeleteButton)")
        self.assertEqual(lua.eval("shownPopup"), "MAIL_DELETE_TICKED")
        self.assertEqual(lua.eval("popupArg"), "Delete 3 mails?\nThe money and items in 2 of them will be destroyed.")
        self.assertEqual(log(lua), [], "nothing is asked of the server before Accept")
        lua.execute("acceptPopup(); answerAll()")
        self.assertEqual(log(lua), ["delete 7", "delete 3", "delete 2"])
        self.assertEqual(lua.eval("money"), 1000000)
        self.assertEqual(lua.eval("#taken"), 0)
        self.assertEqual(list(lua.eval("chat").values()), ["|cffff9e38Mail:|r Deleted 3 mails."])

    def test_a_players_mail_that_carries_something_is_not_deleted(self):
        lua = setup(PLAYERS)
        lua.execute("tick(1); tick(5); tick(6); click(MailDeleteButton); answerAll()")
        self.assertEqual(log(lua), ["delete 6"], "the client would not")
        self.assertEqual(dropped(lua), [])

    def test_the_question_for_one_mail_and_for_all(self):
        lua = setup(PLAYERS)
        lua.execute("tick(2); click(MailDeleteButton)")
        self.assertEqual(lua.eval("popupArg"), "Delete this mail?\nIts money and items will be destroyed.")
        lua.execute("tick(3); click(MailDeleteButton)")
        self.assertEqual(lua.eval("popupArg"), "Delete 2 mails?\nThe money and items in all of them will be destroyed.")

    def test_no_answer_keeps_the_ticks(self):
        lua = setup(PLAYERS)
        lua.execute("tick(2); click(MailDeleteButton); shownPopup = nil")
        self.assertEqual(lua.eval("MailDeleteButton:IsShown()"), 1)
        self.assertEqual(lua.eval("tickOf(2):GetChecked()"), 1)
        self.assertEqual(log(lua), [])

    def test_closing_the_mailbox_drops_the_question(self):
        lua = setup(PLAYERS)
        lua.execute("tick(2); click(MailDeleteButton); fire('MAIL_CLOSED')")
        self.assertEqual(lua.eval("hiddenPopup"), "MAIL_DELETE_TICKED")
        lua.execute("StaticPopupDialogs.MAIL_DELETE_TICKED.OnAccept(); answerAll()")
        self.assertEqual(log(lua), [], "an Accept after closing does nothing")

    def test_cod_mail_is_left(self):
        lua = setup(COD + LETTER)
        lua.execute("tick(1); tick(2); click(MailDeleteButton); answerAll()")
        self.assertEqual(log(lua), ["delete 2"])

    def test_a_mail_that_moved_is_found_and_one_gone_is_left_with_a_word(self):
        lua = setup(PLAYERS)
        lua.execute("chat = {}; tick(2); tick(3); inbox[3].sender = 'Someone'; drop(inbox, 1)")
        lua.execute("click(MailDeleteButton); acceptPopup(); answerAll()")
        self.assertEqual(log(lua), ["delete 1"], "the auction mail, one place up")
        self.assertIn("1 mail moved or can't be deleted", lua.eval("chatText()"))


class GivingUp(unittest.TestCase):
    def test_a_return_the_server_never_answers_stops_with_a_word(self):
        lua = setup(PLAYERS)
        lua.execute("chat = {}; tick(1); tick(4); click(MailReturnButton); nextMessage(); requests = {}")
        lua.execute("for _ = 1, 3 do step(3.1) end")
        self.assertEqual(lua.eval("MailOpenAllButton:GetText()"), "Open All")
        self.assertEqual(list(lua.eval("chat").values()),
                         ["|cffff9e38Mail:|r The server did not answer. A /reload may help."])
        self.assertEqual(log(lua), ["return 4"], "the client waits for it still: nothing else goes")

    def test_a_delete_answered_late_counts(self):
        lua = setup(PLAYERS)
        lua.execute("chat = {}; tick(6); click(MailDeleteButton); step(3.1); step(3.1); answerAll(); step(10)")
        self.assertEqual(list(lua.eval("chat").values()), ["|cffff9e38Mail:|r Deleted 1 mail."])


class RightClickLimit(unittest.TestCase):
    def test_an_item_you_carry_the_most_of_does_not_take_the_next_mail(self):
        # Before 2026-12-09 a right-click take that hit the limit went on to the mail below it.
        lua = setup('''
            local m = mail({ sender = "B", subject = "y", item = { "Unique", 1 } }); m.max = true
            mail({ sender = "C", subject = "z", item = { "Cloth", 1 } })''')
        lua.execute("rightClickRow(1); answerAll()")
        self.assertEqual(log(lua), ["item 1"])
        self.assertEqual(lua.eval("#inbox"), 2)


class SelectAll(unittest.TestCase):
    ALL = '''
    function allBox()
        for _, w in ipairs(widgets) do
            if w.kind == "CheckButton" and w.parent == InboxFrame then return w end
        end
    end
    function selectAll() local a = allBox(); a:SetChecked(not a:GetChecked()); run(a, "OnClick", "LeftButton") end
    '''

    def open(self, mails):
        lua = setup(mails)
        lua.execute(self.ALL)
        return lua

    def test_it_ticks_every_mail_on_every_page_and_unticks_them(self):
        lua = self.open("for i = 1, 10 do mail({ sender = 'S' .. i, subject = 'x', money = 1 }) end")
        lua.execute("selectAll()")
        self.assertEqual(checked(lua, 7), [1] * 7)
        self.assertEqual(lua.eval("MailTakeButton.n"), 10, "the second page too")
        self.assertEqual(lua.eval("allBox():GetChecked()"), 1)
        lua.execute("selectAll()")
        self.assertEqual(checked(lua, 7), [None] * 7)
        self.assertEqual(lua.eval("MailOpenAllButton:IsShown()"), 1)

    def test_it_shows_whether_everything_is_ticked(self):
        lua = self.open(PLAYERS)
        lua.execute("for i = 1, 5 do tick(i) end")
        self.assertFalse(lua.eval("allBox():GetChecked()"))
        lua.execute("tick(6)")
        self.assertEqual(lua.eval("allBox():GetChecked()"), 1, "every mail ticked by hand")
        lua.execute("tick(3)")
        self.assertFalse(lua.eval("allBox():GetChecked()"))
        lua.execute("selectAll()")
        self.assertEqual(checked(lua), [1] * 6, "from some ticked, it ticks the rest")

    def test_it_counts_what_each_button_can_do(self):
        lua = self.open(PLAYERS + COD)
        lua.execute("selectAll()")
        self.assertEqual(counts(lua), [4, 6, 3],
                         "auction, returned and NPC mail can't go back; C.O.D. only can; "
                         "a player's mail that carries something can't be deleted")

    def test_it_is_centred_over_the_list_and_goes_with_the_mail(self):
        lua = self.open(PLAYERS)
        words = "(function() for _, w in ipairs(widgets) do if w.kind == 'FontString' and w.parent == allBox() then return w end end end)()"
        # The words centred on row 1's middle, 22 over it: the strip's middle, between
        # the title bar (36 down) and row 1 (80 down). Shifted 10 right, since the box hangs at their left.
        self.assertEqual(lua.eval(f"{words}.points[1][1]"), "CENTER")
        self.assertEqual(lua.eval(f"{words}.points[1][2] == MailItem1"), True)
        self.assertEqual(lua.eval(f"{words}.points[1][3]"), "TOP")
        self.assertEqual(lua.eval(f"{words}.points[1][4]"), 10)
        self.assertEqual(lua.eval(f"{words}.points[1][5]"), 22)
        self.assertEqual(lua.eval("allBox().points[1][1]"), "RIGHT")
        self.assertEqual(lua.eval(f"allBox().points[1][2] == {words}"), True)
        self.assertEqual(lua.eval("allBox().points[1][3]"), "LEFT")
        self.assertEqual(lua.eval("allBox().points[1][5]"), 0, "level with its words")
        self.assertEqual(lua.eval("allBox():IsShown()"), 1)
        lua.execute("for i = 6, 1, -1 do drop(inbox, i) end; InboxFrame_Update()")
        self.assertEqual(lua.eval("allBox():IsShown()"), None, "no box over an empty inbox")

    def test_a_shift_click_after_it_starts_fresh(self):
        lua = self.open(PLAYERS)
        lua.execute("selectAll(); selectAll(); shiftTick(4)")
        self.assertEqual(checked(lua), [None, None, None, 1, None, None])


class Clearing(unittest.TestCase):
    def test_a_ticked_mail_that_moved_clears_the_ticks(self):
        lua = setup(PLAYERS)
        lua.execute("tick(2); drop(inbox, 1); InboxFrame_Update()")
        self.assertEqual(lua.eval("MailOpenAllButton:IsShown()"), 1)
        self.assertEqual(lua.eval("tickOf(1):GetChecked()"), None)
        self.assertEqual(lua.eval("tickOf(2):GetChecked()"), None)

    def test_a_mail_gone_below_the_ticked_keeps_them(self):
        lua = setup(PLAYERS)
        lua.execute("tick(1); tick(2); drop(inbox, 6); InboxFrame_Update()")
        self.assertEqual(checked(lua, 2), [1, 1])
        self.assertEqual(lua.eval("MailTakeButton.n"), 2)

    def test_new_mail_waits_until_nothing_is_ticked(self):
        # A new list puts the new mail on top and the ticked mail a place down.
        lua = setup(PLAYERS)
        lua.execute("closeMailbox(); arrive({ sender = 'Zed', subject = 'New', money = 5 }); step(10); "
                    "fire('MAIL_SHOW'); tick(2); step(61); answerAll()")
        self.assertEqual(lua.eval("fetches"), 1, "the ticks hold")
        self.assertEqual(lua.eval("tickOf(2):GetChecked()"), 1)
        lua.execute("tick(2); answerAll()")
        self.assertEqual(lua.eval("fetches"), 2, "the new mail comes once nothing is ticked")
        self.assertEqual(lua.eval("inbox[1].sender"), "Zed")

    def test_closing_the_mailbox_clears_the_ticks(self):
        lua = setup(PLAYERS)
        lua.execute("tick(1); fire('MAIL_CLOSED'); fire('MAIL_SHOW'); answerAll(); InboxFrame_Update()")
        self.assertEqual(lua.eval("MailOpenAllButton:IsShown()"), 1)
        self.assertEqual(lua.eval("tickOf(1):GetChecked()"), None)

    def test_ticks_follow_the_page(self):
        lua = setup("for i = 1, 10 do mail({ sender = 'S' .. i, subject = 'x', money = 1 }) end")
        lua.execute("tick(1); InboxFrame.pageNum = 2; InboxFrame_Update()")
        self.assertEqual(lua.eval("tickOf(1):GetChecked()"), None, "mail 8 is not ticked")
        lua.execute("InboxFrame.pageNum = 1; InboxFrame_Update()")
        self.assertEqual(lua.eval("tickOf(1):GetChecked()"), 1)


if __name__ == "__main__":
    unittest.main()
