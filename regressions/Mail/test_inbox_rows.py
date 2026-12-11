"""What the inbox rows and the title show (the user's answer of 2026-11-17;
the marks count went the same day), Mail 1.0.0."""
import unittest
from mail_env import load


class Rows(unittest.TestCase):
    def setUp(self):
        self.lua = load(setup='''
            mail({ sender = "Orgrimmar Auction House", subject = "Auction successful: Ore", money = 5 })
            mail({ sender = "Bob", subject = "Back", returned = 1, item = { "Ore", 1 } })
            mail({ sender = "Ann", subject = "Marks", item = { "Warsong Gulch Mark of Honor", 3 } })
            mail({ sender = "Joe", subject = "Auction won: Sword", item = { "Sword", 1 } })
            for i = 1, 6 do mail({ sender = "S" .. i, money = 1 }) end''')
        self.lua.execute("InboxFrame_Update()")

    def badge(self, row, kind, what="w:IsShown()"):
        return self.lua.eval(f'''(function()
            for _, w in ipairs(widgets) do
                if w.parent == MailItem{row}ExpireTime and w.kind == "Frame" then
                    for _, t in ipairs(widgets) do
                        if t.parent == w and t.texture == "Interface\\\\AddOns\\\\Mail\\\\media\\\\{kind}" then return {what} end
                    end
                end
            end
        end)()''')

    def test_the_count_badge_shows_stacks_only(self):
        counts = self.lua.eval('''(function()
            local out = {}
            for i = 1, 7 do
                for _, w in ipairs(widgets) do
                    if w.parent == _G["MailItem" .. i .. "Button"] and w.kind == "FontString" then out[i] = w.text end
                end
            end
            return out
        end)()''')
        self.assertEqual([counts[i] for i in range(1, 5)], ["", "", 3, ""])

    def test_returned_and_auction_marks(self):
        self.assertEqual(self.badge(1, "Auction"), 1)
        self.assertEqual(self.badge(2, "Returned"), 1)
        self.assertEqual(self.badge(2, "Auction"), None)
        self.assertEqual(self.badge(4, "Auction"), 1, "an auction subject counts too")
        self.assertEqual(self.badge(3, "Returned"), None)

    def test_nothing_overlaps(self):
        """The player, 2026-12-10: the hammer sat over the subject and the days left.
        A badge now ends under the days (4 from the right), on the subject's line,
        and the subject stops 8 short of it; the sender ends where the client's does."""
        self.assertEqual(self.badge(1, "Auction", "w.points[1][1]"), "RIGHT")
        self.assertEqual(self.badge(1, "Auction", "w.points[1][2] == MailItem1"), True)
        self.assertEqual(self.badge(1, "Auction", "w.points[1][4]"), -4, "under the days left")
        self.assertEqual(self.badge(1, "Auction", "w.points[1][5]"), -25, "on the subject's line")
        auction = self.badge(1, "Auction", "w.width")
        self.assertEqual(self.lua.eval("MailItem1Sender.points[1][4] + MailItem1Subject:GetWidth()"), 301 - auction - 8)
        self.assertEqual(self.badge(2, "Returned", "w.points[1][4]"), -4)
        returned = self.badge(2, "Returned", "w.width")
        self.assertEqual(self.lua.eval("MailItem2Sender.points[1][4] + MailItem2Subject:GetWidth()"), 301 - returned - 8)
        self.assertEqual(self.lua.eval("MailItem3Sender.points[1][4] + MailItem3Subject:GetWidth()"), 295,
                         "no badge: the subject ends where the client's does")
        self.assertEqual(self.lua.eval("MailItem1Sender.points[1][4] + MailItem1Sender:GetWidth()"), 247,
                         "the sender stops where the client's does, clear of the days left")
        for row in range(1, 5):
            for kind in ("Auction", "Returned"):
                self.assertLessEqual(self.badge(row, kind, "w.height") or 0, 12, "no taller than the subject's text")

    def test_a_page_turn_moves_the_subject_back(self):
        self.lua.execute("InboxFrame.pageNum = 2; InboxFrame_Update()")
        self.assertEqual(self.lua.eval("MailItem1Subject:GetWidth()"), 295 - 74)
        self.assertEqual(self.badge(1, "Auction"), None)

    def test_the_title_has_the_page_only(self):
        self.assertEqual(self.lua.eval("InboxTitleText:GetText()"), "Inbox [1/2]", "no marks count (the user's order, 2026-11-17)")

    def test_an_empty_inbox(self):
        lua = load()
        lua.execute("InboxFrame_Update()")
        self.assertEqual(lua.eval("InboxTitleText:GetText()"), "Inbox [Empty]")


if __name__ == "__main__":
    unittest.main()
