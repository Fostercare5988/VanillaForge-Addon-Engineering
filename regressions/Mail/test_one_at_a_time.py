"""One at a time (seen in play 2026-12-11). Open All read and took two mails,
asking of each next mail in the moment the client sent its own delete of the one
before, and then the server answered nothing more: not Mail, not the client's own
buttons. Mail now asks only while nothing else is on its way, the client's own
deletes and buttons included, and then as each answer comes, inside its events:
the client does nothing after MAIL_FAILED (WoW.exe 1.12.1, 0x4AD050). After a list
it waits a frame, so as not to ask in the moment the client sends deletes of
expired mail with it (mail_env: `wire`, `inside`, `together`, `overlap`). It waits
for nothing else: answered at once, a whole run goes in one frame."""
import unittest
from mail_env import load
from test_return import PLAYERS, setup as ticked
from test_send import ITEMS, form

MIXED = '''
    mail({ sender = "Orgrimmar Auction House", subject = "Auction successful: Ore", money = 4500 })
    mail({ sender = "Orgrimmar Auction House", subject = "Auction won: Sword", item = { "Sword", 1 } })
    mail({ sender = "Ann", subject = "Gold", money = 300, read = 1 })
    mail({ sender = "Bob", subject = "Ore", money = 50, item = { "Copper Ore", 5 } })'''
# Open All on MIXED: every request but the first goes inside the answer before it.
MIXED_LOG = ["money 1", "auto 1", "item 1", "auto 1", "money 1", "delete 1", "money 1", "item 1", "delete 1"]
MIXED_AT_ANSWERS = ["item 1", "money 1", "delete 1", "money 1", "item 1", "delete 1"]


def values(lua, name):
    return list(lua.eval(name).values())


def clocks(lua):
    """The frame's clock at each request, list and letter sent."""
    return [w[2] for w in lua.eval("wire").values()]


class OneAtATime(unittest.TestCase):
    def assertOneAtATime(self, lua):
        self.assertEqual(values(lua, "together"), [], "none in an answer in which the client sent its own")
        self.assertEqual(values(lua, "overlap"), [], "none while another was out")
        self.assertEqual(lua.eval("#luaErrors"), 0)

    def test_open_all(self):
        # Each emptied auction mail's delete is the client's ("auto"): the next mail
        # is asked of as that delete is answered. Answered at once, the run takes no
        # time of its own.
        lua = load(setup=MIXED)
        lua.execute("click(MailOpenAllButton); answerAll()")
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(values(lua, "taken"), ["Sword", "Copper Ore"])
        self.assertEqual(values(lua, "log"), MIXED_LOG)
        self.assertEqual(values(lua, "inside"), MIXED_AT_ANSWERS, "each as the answer before it comes")
        self.assertEqual(set(clocks(lua)), {100}, "all in the first frame")
        self.assertOneAtATime(lua)

    def test_with_the_server_a_quarter_second_away_a_run_takes_its_answers_time(self):
        # The run is over with the last answer, nine of them (the client's own three
        # deletes too): Mail adds no wait.
        lua = load(setup=MIXED)
        lua.execute('''click(MailOpenAllButton); start = now
            while #requests > 0 do step(0.25); answer() end''')
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(lua.eval("now - start"), 0.25 * 9)
        self.assertEqual(values(lua, "inside"), MIXED_AT_ANSWERS)
        self.assertOneAtATime(lua)

    def test_returns_and_deletes(self):
        lua = ticked(PLAYERS)
        lua.execute("tick(1); tick(4); click(MailReturnButton); answerAll()")
        self.assertEqual(values(lua, "sentBack"), ["Joe", "Ann"])
        lua.execute("tick(4); click(MailDeleteButton); answerAll()")
        self.assertEqual([m["sender"] for m in lua.eval("inbox").values()], ["Orgrimmar Auction House", "Bob", "Kim"])
        self.assertEqual(values(lua, "log"), ["return 4", "return 1", "delete 4"])
        self.assertEqual(values(lua, "inside"), ["return 1"], "the second return as the first is answered")
        self.assertOneAtATime(lua)

    def test_letters(self):
        lua = load(setup=ITEMS, saved="MailDB = {}")
        lua.execute("rightClickBag(0, 1); rightClickBag(0, 2); rightClickBag(0, 3)")
        form(lua)
        lua.execute("click(SendMailMailButton); deliverAll()")
        self.assertEqual(lua.eval("#sent"), 3)
        self.assertEqual(lua.eval("droppedLetters"), 0)
        self.assertEqual(values(lua, "inside"), ["letter", "letter"], "each as the one before is answered")
        self.assertEqual(set(clocks(lua)), {100}, "all in the first frame")
        self.assertOneAtATime(lua)

    def test_a_list_on_its_way_is_waited_for(self):
        lua = load(setup="mail({ sender = 'Ann', money = 5, read = 1 })", show=False)
        lua.execute("fire('MAIL_SHOW'); click(MailOpenAllButton)")
        self.assertEqual(values(lua, "log"), [], "the list is out")
        lua.execute("answer()")
        self.assertEqual(values(lua, "log"), ["money 1"])
        self.assertEqual(values(lua, "inside"), [], "a frame after the list")
        self.assertOneAtATime(lua)

    def test_after_a_list_with_expired_mail_a_frame_apart(self):
        # The client deletes expired mail as the list comes, unannounced: Mail cannot
        # wait for that answer, but does not ask in the same moment.
        lua = load(setup="mail({ sender = 'Ann', money = 5, read = 1 }); mail({ sender = 'Old', money = 9, expired = true })",
                   show=False)
        lua.execute("fire('MAIL_SHOW'); click(MailOpenAllButton); answer()")
        self.assertEqual(values(lua, "log"), ["money 1"])
        self.assertEqual(values(lua, "together"), [])
        self.assertEqual(values(lua, "overlap"), ["money 1"], "the expired mail's delete, unseen, still out")
        lua.execute("answerAll()")
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(lua.eval("#luaErrors"), 0)

    def test_a_request_of_the_clients_own_is_waited_for(self):
        # An open mail's Take button (FrameXML MailFrame.xml:1822), then a right-click.
        lua = load(setup="mail({ sender = 'A', money = 1, read = 1 }); mail({ sender = 'B', money = 2, read = 1 })")
        lua.execute("TakeInboxMoney(1); rightClickRow(2)")
        self.assertEqual(values(lua, "log"), ["money 1"], "the client's own request is out")
        lua.execute("answerAll()")
        self.assertEqual(values(lua, "log"), ["money 1", "money 2", "delete 2"])
        self.assertEqual(values(lua, "inside"), ["money 2", "delete 2"])
        self.assertOneAtATime(lua)

    def test_a_click_while_the_clients_delete_is_out_is_waited_for(self):
        # As Open All's take of an auction mail is answered, the client sends its own
        # delete and is free: a Take clicked then goes too, and the run waits for both.
        lua = load(setup='''
            mail({ sender = "Orgrimmar Auction House", subject = "Auction successful: Ore", money = 4500 })
            mail({ sender = "Ann", subject = "Gold", money = 300, read = 1 })''')
        lua.execute("click(MailOpenAllButton); answer(function() TakeInboxMoney(2) end)")
        self.assertEqual(values(lua, "log"), ["money 1", "auto 1", "money 2"])
        lua.execute("answerAll()")
        self.assertEqual(values(lua, "log"), ["money 1", "auto 1", "money 2", "delete 1"])
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(values(lua, "dropped"), [])
        self.assertEqual(values(lua, "together"), [])
        self.assertEqual(values(lua, "overlap"), ["money 2"], "the player's, beside the client's delete: not Mail's")
        self.assertEqual(lua.eval("#luaErrors"), 0)

    def test_a_click_as_a_letter_is_answered_finds_the_next_on_its_way(self):
        # The next letter goes inside the answer, so the client drops a Take clicked
        # in that frame, as it drops any click while it waits; no letter is lost.
        lua = load(setup=ITEMS + "mail({ sender = 'Ann', money = 5, read = 1 })", saved="MailDB = {}")
        lua.execute("rightClickBag(0, 1); rightClickBag(0, 2); rightClickBag(0, 3)")
        form(lua)
        lua.execute("click(SendMailMailButton); deliver(function() TakeInboxMoney(1) end)")
        self.assertEqual(lua.eval("#sent"), 2)
        self.assertEqual(values(lua, "dropped"), ["money 1"])
        lua.execute("deliverAll()")
        self.assertEqual([letter["item"] for letter in lua.eval("sent").values()], ["Linen Cloth", "Copper Ore", "Jade"])
        self.assertEqual(lua.eval("droppedLetters"), 0)
        self.assertEqual(lua.eval("money"), 1000000)
        self.assertOneAtATime(lua)


if __name__ == "__main__":
    unittest.main()
