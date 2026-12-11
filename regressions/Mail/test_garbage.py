"""Garbage while items go out (/lag, 2026-12-08: Send.lua:367 timer 0.048 KB/s,
Send.lua:239 hook 0.010). Measured with wowlua's garbage, the collector stopped.
Mail 1.0.2 made a timer and a function per letter, a location table per slot on
each redraw, and redrew the postage on a C.O.D. click."""
import unittest
from mail_env import load

ITEMS = "for s = 1, 21 do give(s <= 16 and 0 or 1, s <= 16 and s or s - 16, 'Item' .. s, 2) end"


def waiting(lua, n=21):
    lua.execute(f"MailFrameTab_OnClick(2); for s = 1, {n} do rightClickBag(s <= 16 and 0 or 1, s <= 16 and s or s - 16) end "
                "SendMailNameEditBox:SetText('Bagholder'); SendMailSubjectEditBox:SetText('Mats')")


class Garbage(unittest.TestCase):
    def setUp(self):
        self.lua = load(setup=ITEMS, saved="MailDB = {}")

    def test_a_letter_makes_its_location_and_its_subject_only(self):
        lua = self.lua
        waiting(lua)
        # The server's record of a letter is not addon Lua: the last subject only.
        # Each answer, then the pace (Inbox.lua's header) and the next letter.
        lua.execute("function SendMail(to, subject) lastSubject = subject; letterOut = true end "
                    "click(SendMailMailButton) deliver() step(0.6)")
        made = lua.eval("garbage(function() deliver(); step(0.6) end, 5)")
        # PickupContainerItem takes a bag and a slot: one location table a letter
        # (### C_Item.GetItemLocation), and the letter's numbered subject.
        location = lua.eval("(function() local g = bags[1][5].guid "
                            "return garbage(function() local at = C_Item.GetItemLocation(g) end, 5) end)()")
        subject = 24 + len("Mats [9/21]") + 1  # a 5.1 string; 1.0.2 joined five
        self.assertEqual(lua.eval("lastSubject"), "Mats [13/21]")
        self.assertLessEqual(made, location + subject + 1, f"{made} bytes a letter")

    def test_a_cod_click_with_items_waiting_leaves_the_postage_alone(self):
        # The client's MoneyFrame_Update builds the coin texts (FrameXML MoneyFrame.lua);
        # a click changes no postage, so it is not redrawn.
        lua = self.lua
        waiting(lua, 3)
        lua.execute("drawn = 0; local Update = MoneyFrame_Update "
                    "function MoneyFrame_Update(...) drawn = drawn + 1; return Update(...) end")
        self.assertEqual(lua.eval("garbage(function() SendMailRadioButton_OnClick(2); SendMailRadioButton_OnClick(1) end)"), 0)
        self.assertEqual(lua.eval("drawn"), 0)
        lua.execute("SendMailRadioButton_OnClick(2)")
        self.assertEqual(lua.eval("SendMailMoneyText:GetText()"), "C.O.D. each mail:")

    def test_a_bag_update_while_items_wait_makes_none(self):
        lua = self.lua
        waiting(lua)
        self.assertEqual(lua.eval("garbage(function() fire('BAG_UPDATE_DELAYED') end)"), 0)


if __name__ == "__main__":
    unittest.main()
