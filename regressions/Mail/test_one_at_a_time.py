"""One at a time (seen in play 2026-12-11). Open All read and took two mails,
asking of each next mail from inside the client's answer, while the client's own
delete of the one before was still on its way, and then the server answered
nothing more: not Mail, not the client's own buttons. Mail now asks only while
nothing else is on its way, the client's own deletes and buttons included, on
the frame after each answer and never inside its events (mail_env: `wire`,
`inside`, `overlap`). It waits for nothing else: answered at once, a whole run
goes in one frame."""
import unittest
from mail_env import load
from test_return import PLAYERS, setup as ticked
from test_send import ITEMS, form

MIXED = '''
    mail({ sender = "Orgrimmar Auction House", subject = "Auction successful: Ore", money = 4500 })
    mail({ sender = "Orgrimmar Auction House", subject = "Auction won: Sword", item = { "Sword", 1 } })
    mail({ sender = "Ann", subject = "Gold", money = 300, read = 1 })
    mail({ sender = "Bob", subject = "Ore", money = 50, item = { "Copper Ore", 5 } })'''


def values(lua, name):
    return list(lua.eval(name).values())


def clocks(lua):
    """The frame's clock at each request, list and letter sent."""
    return [w[2] for w in lua.eval("wire").values()]


class OneAtATime(unittest.TestCase):
    def assertOneAtATime(self, lua):
        self.assertEqual(values(lua, "inside"), [], "none sent inside an answer's events")
        self.assertEqual(values(lua, "overlap"), [], "none sent while another was out")
        self.assertEqual(lua.eval("#luaErrors"), 0)

    def test_open_all(self):
        # Each emptied auction mail's delete is the client's ("auto"): the next mail
        # waits for its answer. Answered at once, the run takes no time of its own.
        lua = load(setup=MIXED)
        lua.execute("click(MailOpenAllButton); answerAll()")
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(values(lua, "taken"), ["Sword", "Copper Ore"])
        self.assertEqual(values(lua, "log"), ["money 1", "auto 1", "item 1", "auto 1", "money 1", "delete 1",
                                              "money 1", "item 1", "delete 1"])
        self.assertEqual(set(clocks(lua)), {100}, "all in the first frame")
        self.assertOneAtATime(lua)

    def test_with_the_server_a_quarter_second_away_a_run_takes_its_answers_time(self):
        # Each request goes on the frame of the answer before it: the run is over
        # with the last answer, nine of them (the client's own three deletes too).
        lua = load(setup=MIXED)
        lua.execute('''click(MailOpenAllButton); start = now
            while #requests > 0 do step(0.25); answer() end''')
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(lua.eval("now - start"), 0.25 * 9)
        self.assertOneAtATime(lua)

    def test_returns_and_deletes(self):
        lua = ticked(PLAYERS)
        lua.execute("tick(1); tick(4); click(MailReturnButton); answerAll()")
        self.assertEqual(values(lua, "sentBack"), ["Joe", "Ann"])
        lua.execute("tick(4); click(MailDeleteButton); answerAll()")
        self.assertEqual([m["sender"] for m in lua.eval("inbox").values()], ["Orgrimmar Auction House", "Bob", "Kim"])
        self.assertEqual(values(lua, "log"), ["return 4", "return 1", "delete 4"])
        self.assertOneAtATime(lua)

    def test_letters(self):
        lua = load(setup=ITEMS, saved="MailDB = {}")
        lua.execute("rightClickBag(0, 1); rightClickBag(0, 2); rightClickBag(0, 3)")
        form(lua)
        lua.execute("click(SendMailMailButton); deliverAll()")
        self.assertEqual(lua.eval("#sent"), 3)
        self.assertEqual(lua.eval("droppedLetters"), 0)
        self.assertEqual(set(clocks(lua)), {100}, "all in the first frame")
        self.assertOneAtATime(lua)

    def test_a_list_on_its_way_is_waited_for(self):
        lua = load(setup="mail({ sender = 'Ann', money = 5, read = 1 })", show=False)
        lua.execute("fire('MAIL_SHOW'); click(MailOpenAllButton)")
        self.assertEqual(values(lua, "log"), [], "the list is out")
        lua.execute("answer()")
        self.assertEqual(values(lua, "log"), ["money 1"])
        self.assertOneAtATime(lua)

    def test_a_request_of_the_clients_own_is_waited_for(self):
        # An open mail's Take button (FrameXML MailFrame.xml:1822), then a right-click.
        lua = load(setup="mail({ sender = 'A', money = 1, read = 1 }); mail({ sender = 'B', money = 2, read = 1 })")
        lua.execute("TakeInboxMoney(1); rightClickRow(2)")
        self.assertEqual(values(lua, "log"), ["money 1"], "the client's own request is out")
        lua.execute("answerAll()")
        self.assertEqual(values(lua, "log"), ["money 1", "money 2", "delete 2"])
        self.assertOneAtATime(lua)

    def test_a_click_in_the_frame_an_answer_came_is_waited_for(self):
        # Between Open All's answer and its next request the client is free for a
        # frame: a Take clicked then goes, and the run waits for its answer.
        lua = load(setup='''
            mail({ sender = "Orgrimmar Auction House", subject = "Auction successful: Ore", money = 4500 })
            mail({ sender = "Ann", subject = "Gold", money = 300, read = 1 })''')
        lua.execute("click(MailOpenAllButton); answer(function() TakeInboxMoney(2) end)")
        self.assertEqual(values(lua, "log"), ["money 1", "auto 1", "money 2"])
        lua.execute("answerAll()")
        self.assertEqual(values(lua, "log"), ["money 1", "auto 1", "money 2", "delete 1"])
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(values(lua, "dropped"), [])
        self.assertEqual(values(lua, "inside"), [])
        self.assertEqual(values(lua, "overlap"), ["money 2"], "the player's, beside the client's delete: not Mail's")
        self.assertEqual(lua.eval("#luaErrors"), 0)

    def test_a_click_between_letters_is_waited_for(self):
        # Between letters the client is free for a frame: a Take clicked then goes,
        # and the next letter waits for its answer (the client would drop it).
        lua = load(setup=ITEMS + "mail({ sender = 'Ann', money = 5, read = 1 })", saved="MailDB = {}")
        lua.execute("rightClickBag(0, 1); rightClickBag(0, 2); rightClickBag(0, 3)")
        form(lua)
        lua.execute("click(SendMailMailButton); deliver(function() TakeInboxMoney(1) end)")
        self.assertEqual(values(lua, "log"), ["money 1"])
        self.assertEqual(lua.eval("#sent"), 1, "the next letter waits for that answer")
        lua.execute("answer(); deliverAll()")
        self.assertEqual([letter["item"] for letter in lua.eval("sent").values()], ["Linen Cloth", "Copper Ore", "Jade"])
        self.assertEqual(lua.eval("droppedLetters"), 0)
        self.assertEqual(lua.eval("money"), 1000005)
        self.assertOneAtATime(lua)


if __name__ == "__main__":
    unittest.main()
