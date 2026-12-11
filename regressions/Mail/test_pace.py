"""The pace (seen in play 2026-12-11). Open All read and took two mails, each read
and request sent the moment the answer before it came, and then the server
answered nothing more: not Mail, not the client's own buttons. Every mail message
now goes PACE (0.5 s) after the one before: Mail's reads, requests, lists and
letters wait for it, and the client's own requests and deletes count. The
client's delete of a mail it emptied goes at the answer: the client's, not Mail's."""
import unittest
from mail_env import load
from test_return import PLAYERS, setup as ticked
from test_send import ITEMS, form

PACE = 0.5

MIXED = '''
    mail({ sender = "Orgrimmar Auction House", subject = "Auction successful: Ore", money = 4500 })
    mail({ sender = "Orgrimmar Auction House", subject = "Auction won: Sword", item = { "Sword", 1 } })
    mail({ sender = "Ann", subject = "Gold", money = 300, read = 1 })
    mail({ sender = "Bob", subject = "Ore", money = 50, item = { "Copper Ore", 5 } })'''


def log(lua):
    return list(lua.eval("log").values())


def gaps(lua):
    """Each mail message the client sent, but its own deletes, with the seconds
    since the message before it."""
    wire = [(w[1], w[2]) for w in lua.eval("wire").values()]
    return [(what, round(at - wire[k - 1][1], 3)) for k, (what, at) in enumerate(wire)
            if k > 0 and not what.startswith("auto")]


class Pace(unittest.TestCase):
    def assertPaced(self, lua, prompt=False):
        """Each the pace after the one before (a hundredth early is in time: timers
        end on a frame); with prompt, answered at once, no later than a frame after."""
        sent = gaps(lua)
        self.assertEqual([g for g in sent if g[1] < PACE - 0.011], [], "each the pace after the one before")
        if prompt:
            self.assertEqual([g for g in sent[1:] if g[1] > PACE + 0.05], [], "and no later")

    def test_open_all_reads_and_asks_the_pace_apart(self):
        lua = load(setup=MIXED)
        lua.execute("chat = {}; click(MailOpenAllButton); answerAll()")
        self.assertEqual(lua.eval("#inbox"), 0)
        self.assertEqual(list(lua.eval("taken").values()), ["Sword", "Copper Ore"])
        self.assertPaced(lua, prompt=True)
        self.assertEqual(len(gaps(lua)), 10, "the list, three reads and six requests")
        self.assertEqual(lua.eval("#luaErrors"), 0)

    def test_returns_and_deletes_go_the_pace_apart(self):
        lua = ticked(PLAYERS)
        lua.execute("tick(1); tick(4); click(MailReturnButton); answerAll()")
        self.assertEqual(list(lua.eval("sentBack").values()), ["Joe", "Ann"])
        lua.execute("tick(4); click(MailDeleteButton); answerAll()")
        self.assertEqual([m["sender"] for m in lua.eval("inbox").values()], ["Orgrimmar Auction House", "Bob", "Kim"])
        self.assertPaced(lua)

    def test_letters_go_the_pace_apart(self):
        lua = load(setup=ITEMS, saved="MailDB = {}")
        lua.execute("rightClickBag(0, 1); rightClickBag(0, 2); rightClickBag(0, 3)")
        form(lua)
        lua.execute("click(SendMailMailButton); deliverAll()")
        self.assertEqual(lua.eval("#sent"), 3)
        self.assertPaced(lua, prompt=True)
        self.assertEqual(lua.eval("droppedLetters"), 0)

    def test_a_list_just_asked_for_counts(self):
        lua = load(setup="mail({ sender = 'Ann', money = 5, read = 1 })", show=False)
        lua.execute("fire('MAIL_SHOW'); answerAll(); click(MailOpenAllButton)")
        self.assertEqual(log(lua), [], "the pace after the list")
        lua.execute("nextMessage()")
        self.assertEqual(log(lua), ["money 1"])
        self.assertPaced(lua)

    def test_a_request_of_the_clients_own_counts(self):
        # An open mail's Take button (FrameXML MailFrame.xml:1822), answered at once.
        lua = load(setup="mail({ sender = 'A', money = 1, read = 1 }); mail({ sender = 'B', money = 2, read = 1 })")
        lua.execute("TakeInboxMoney(1); answer(); rightClickRow(2)")
        self.assertEqual(log(lua), ["money 1"], "the pace after the client's own request")
        lua.execute("nextMessage()")
        self.assertEqual(log(lua), ["money 1", "money 2"])
        self.assertPaced(lua)

    def test_a_request_of_the_clients_own_between_letters_is_waited_for(self):
        # Between letters the client is free: an open mail's button works, and the
        # next letter waits for its answer (the client would drop it).
        lua = load(setup=ITEMS + "mail({ sender = 'Ann', money = 5, read = 1 })", saved="MailDB = {}")
        lua.execute("rightClickBag(0, 1); rightClickBag(0, 2); rightClickBag(0, 3)")
        form(lua)
        lua.execute("click(SendMailMailButton); deliver(); TakeInboxMoney(1)")
        self.assertEqual(log(lua), ["money 1"], "the client is free between letters")
        lua.execute("step(2)")
        self.assertEqual(lua.eval("#sent"), 1, "the next letter waits for that answer")
        lua.execute("answer(); deliverAll()")
        self.assertEqual([l["item"] for l in lua.eval("sent").values()], ["Linen Cloth", "Copper Ore", "Jade"])
        self.assertEqual(lua.eval("droppedLetters"), 0)
        self.assertEqual(lua.eval("money"), 1000005)
        # The click is the player's, at once; each letter the pace after the take.
        self.assertEqual([g for g in gaps(lua) if g[0] == "letter" and g[1] < PACE - 0.011], [])
