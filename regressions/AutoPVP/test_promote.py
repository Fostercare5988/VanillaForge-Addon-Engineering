"""Alterac Valley: while you lead the raid, everyone else is made an assistant (the player,
2026-12-11: "if I get Leader then AutoBG promotes everyone in the team (up to 39 players)",
"Let this be a toggle on/off"; a switch first under Match on the Alterac Valley page, on).
As the raid window does it: the roster's name to PromoteToAssistant, one request out at
a time, the next when the roster shows its answer; one still a member is asked again
10 s after his last ask, three times in a row at most."""
import unittest
from pvp_env import load

# You lead; Ann and Bob are members, Cid is offline, Dee is already an assistant.
RAID = ("roster = { { name = 'Claude', rank = 2 }, { name = 'Ann', rank = 0 }, { name = 'Bob', rank = 0 },"
        " { name = 'Cid', rank = 0, online = false }, { name = 'Dee', rank = 1 } }")
LISTENING = ("(function() for _, w in ipairs(widgets) do"
             " if w:IsEventRegistered('RAID_ROSTER_UPDATE') or w:IsEventRegistered('PARTY_LEADER_CHANGED') then return true end"
             " end return false end)()")


def asked(lua):
    return [line[len("promote:"):] for line in lua.eval("log").values() if line.startswith("promote:")]


def lines(lua, text):
    return lua.eval(f"(function() local n = 0 for _, l in ipairs(chat) do if string.find(l, '{text}', 1, true) then n = n + 1 end end"
                    " return n end)()")


class Promote(unittest.TestCase):
    def test_the_leader_makes_everyone_assistant_one_at_a_time(self):
        lua = load(setup=RAID)
        lua.execute("enter('Alterac Valley')")
        self.assertEqual(asked(lua), ["Ann"])
        # Another change to the raid: Ann's answer is still out, so nobody else is asked.
        lua.execute("fire('RAID_ROSTER_UPDATE')")
        self.assertEqual(asked(lua), ["Ann"])
        lua.execute("answer()")
        self.assertEqual(asked(lua), ["Ann", "Bob"])
        # Cid is offline and Dee is one already.
        lua.execute("answer()")
        self.assertEqual(asked(lua), ["Ann", "Bob"])
        # Cid comes back and Eve joins: each is asked as the roster shows them.
        lua.execute("roster[4].online = true; fire('RAID_ROSTER_UPDATE'); answer();"
                    " table.insert(roster, { name = 'Eve', rank = 0 }); fire('RAID_ROSTER_UPDATE'); answer()")
        self.assertEqual(asked(lua), ["Ann", "Bob", "Cid", "Eve"])
        self.assertEqual(lines(lua, "You lead the raid: making everyone an assistant."), 1)
        # Past the 2 s waits and the zone's last read (3.6 s): no timer is left.
        lua.execute("step(4)")
        self.assertEqual(asked(lua), ["Ann", "Bob", "Cid", "Eve"])
        self.assertEqual(lua.eval("liveTimers()"), 0)

    def test_only_while_you_lead_and_again_when_the_lead_comes_back(self):
        lua = load(setup=RAID + "; roster[1].rank = 0; roster[2].rank = 2")
        lua.execute("enter('Alterac Valley')")
        self.assertEqual(asked(lua), [])
        lua.execute("roster[1].rank = 2; roster[2].rank = 0; fire('PARTY_LEADER_CHANGED'); answer(); answer()")
        self.assertEqual(asked(lua), ["Ann", "Bob"])
        # Bob takes the lead and demotes Ann: nobody is asked while you do not lead.
        lua.execute("roster[1].rank = 0; roster[3].rank = 2; fire('PARTY_LEADER_CHANGED');"
                    " roster[2].rank = 0; fire('RAID_ROSTER_UPDATE')")
        self.assertEqual(asked(lua), ["Ann", "Bob"])
        # The lead comes back: Ann is asked again.
        lua.execute("roster[1].rank = 2; roster[3].rank = 1; fire('PARTY_LEADER_CHANGED')")
        self.assertEqual(asked(lua), ["Ann", "Bob", "Ann"])
        self.assertEqual(lines(lua, "making everyone an assistant"), 2)

    def test_only_in_alterac_valley(self):
        lua = load(setup=RAID)
        # Thorn Gorge uses Arathi Basin's page; a battleground with no page uses Alterac Valley's.
        for name in ("Warsong Gulch", "Arathi Basin", "Thorn Gorge", "Another Battleground"):
            lua.execute(f"enter('{name}'); fire('RAID_ROSTER_UPDATE'); fire('PARTY_LEADER_CHANGED')")
            self.assertEqual(asked(lua), [], name)
            self.assertFalse(lua.eval(LISTENING), name)
        lua.execute("enter(nil); fire('RAID_ROSTER_UPDATE')")
        self.assertEqual(asked(lua), [])
        self.assertFalse(lua.eval(LISTENING))

    def test_switched_off_it_asks_nobody_and_follows_no_roster(self):
        lua = load("AutoPVPDB = { places = { av = { promote = false } } }", setup=RAID)
        lua.execute("enter('Alterac Valley'); fire('RAID_ROSTER_UPDATE')")
        self.assertEqual(asked(lua), [])
        self.assertFalse(lua.eval(LISTENING))
        # On in the match: it starts at once.
        lua.execute("settingsWindow.use('AutoPVP_av_promote', true)")
        self.assertEqual(asked(lua), ["Ann"])
        # Off with Ann's answer still out: nobody more is asked, nor when 2 s pass.
        lua.execute("settingsWindow.use('AutoPVP_av_promote', false); answer(); step(2.1)")
        self.assertEqual(asked(lua), ["Ann"])
        self.assertFalse(lua.eval(LISTENING))

    def test_one_with_no_answer_is_asked_again_three_times_in_all(self):
        """2026-12-11, the player: Fugdig-NZ stayed a member all match. Each was asked once
        only, so a request with no answer in 2 s was given up for good. Fails on fb83ca8."""
        lua = load(setup=RAID)
        # The server drops Ann's requests and answers Bob's.
        lua.execute("enter('Alterac Valley'); promoting = {}; step(1.9)")
        self.assertEqual(asked(lua), ["Ann"])
        lua.execute("step(0.2); answer()")
        self.assertEqual(asked(lua), ["Ann", "Bob"])
        # 10 s after her last ask she is asked again, not before.
        lua.execute("step(7.8)")
        self.assertEqual(asked(lua), ["Ann", "Bob"])
        lua.execute("step(0.2)")
        self.assertEqual(asked(lua), ["Ann", "Bob", "Ann"])
        lua.execute("promoting = {}; step(10.1)")
        self.assertEqual(asked(lua), ["Ann", "Bob", "Ann", "Ann"])
        self.assertEqual(lines(lua, "could not be made"), 0)
        # The third with no answer: chat names her, and she is asked no more.
        lua.execute("promoting = {}; step(2.1)")
        self.assertEqual(lines(lua, "Ann|r could not be made an assistant (asked three times)."), 1)
        lua.execute("step(60); fire('RAID_ROSTER_UPDATE')")
        self.assertEqual(asked(lua), ["Ann", "Bob", "Ann", "Ann"])
        self.assertEqual(lua.eval("liveTimers()"), 0)

    def test_one_back_in_the_raid_after_leaving_it_is_asked_again(self):
        """Made an assistant, then out of the raid and back in (a disconnect): a member
        again, who was never asked again. Fails on fb83ca8."""
        lua = load(setup=RAID)
        lua.execute("enter('Alterac Valley'); answer(); answer()")
        self.assertEqual(asked(lua), ["Ann", "Bob"])
        lua.execute("table.remove(roster, 2); fire('RAID_ROSTER_UPDATE');"
                    " table.insert(roster, { name = 'Ann', rank = 0 }); fire('RAID_ROSTER_UPDATE')")
        self.assertEqual(asked(lua), ["Ann", "Bob", "Ann"])
        self.assertEqual(lines(lua, "making everyone an assistant"), 1)

    def test_only_alterac_valley_has_the_switch_and_it_starts_on(self):
        # Its place on the page, first under Match: test_page's ROWS.
        lua = load()
        self.assertTrue(lua.eval("AutoPVPDB.places.av.promote"))
        for key in ("wsg", "ab", "arena", "world"):
            self.assertIsNone(lua.eval(f"AutoPVPDB.places.{key}.promote"), key)


if __name__ == "__main__":
    unittest.main()
