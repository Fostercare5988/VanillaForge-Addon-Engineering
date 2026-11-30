"""!ErrorLog 1.0: every Lua error kept across sessions (spec K1, K2, K3, N7, the sweep)."""
import unittest
from el_env import load

OLD = '''ErrorLog_DB = { session = 390, popup = true, slowCount = 3, button = { point = "TOP" }, checks = {},
  trace = { "Bag" }, xml = { frames = 9965 }, profile = false,
  errors = { { msg = "Interface\\\\AddOns\\\\Mail\\\\Inbox.lua:39: boom", stack = "s", addon = "Mail", count = 2,
    first = "2026-11-22 10:33:12", last = "2026-11-22 10:34:00", zone = "Orgrimmar", session = 131,
    lastSession = 131, seen = true } } }'''


class SavedFile(unittest.TestCase):
    def test_a_first_login_makes_the_tables(self):
        lua = load()
        self.assertEqual(lua.eval("ErrorLog_DB.session"), 1)
        for key in ("errors", "hitches", "slow"):
            self.assertEqual(lua.eval(f"#ErrorLog_DB.{key}"), 0, key)
        self.assertFalse(lua.eval("ErrorLog_DB.profile"))
        self.assertTrue(lua.eval("ErrorLog_DB.minimap"))

    def test_the_old_file_keeps_its_errors_and_loses_retired_keys(self):
        lua = load(OLD)
        self.assertEqual(lua.eval("ErrorLog_DB.session"), 391)
        self.assertEqual(lua.eval("ErrorLog_DB.errors[1].addon"), "Mail")
        for key in ("popup", "slowCount", "button", "checks", "trace", "xml"):
            self.assertIsNone(lua.eval(f"ErrorLog_DB.{key}"), key)


class Catching(unittest.TestCase):
    def test_a_new_error_is_saved_with_where_it_failed(self):
        lua = load("", setup='zone = "Arathi Basin"')
        lua.execute(r'raise("Interface\\AddOns\\Raid\\Grid.lua:40: attempt to index nil", 15)')
        e = "ErrorLog_DB.errors[1]"
        self.assertEqual(lua.eval(f"{e}.addon"), "Raid")
        # the code that failed: 20 levels now, 15 at the error, so 6 up from the handler
        self.assertEqual(lua.eval(f"{e}.stack"), "stack from level 6")
        self.assertEqual(lua.eval(f"{e}.locals"), "locals at level 6")
        self.assertEqual(lua.eval(f"{e}.zone"), "Arathi Basin")
        self.assertEqual((lua.eval(f"{e}.count"), lua.eval(f"{e}.session")), (1, 1))
        self.assertEqual(lua.eval("chat[#chat]"), "|cffff9e38!ErrorLog:|r new error in Raid - /err")
        self.assertEqual(lua.eval("classicCalls"), 0, "ClassicAPI's window is never fed")

    def test_a_direct_call_has_a_stack_and_no_locals(self):
        lua = load()
        lua.execute('raise("plain text")')
        self.assertEqual(lua.eval("ErrorLog_DB.errors[1].stack"), "stack from level 2")
        self.assertIsNone(lua.eval("ErrorLog_DB.errors[1].locals"))
        self.assertEqual(lua.eval("ErrorLog_DB.errors[1].addon"), "?")

    def test_the_addon_comes_from_the_stack_when_the_message_has_no_path(self):
        lua = load("", setup=r'stackLine = "Interface\\AddOns\\Bags\\Bag.lua:9: in function <x>"')
        lua.execute('raise("bad argument", 15)')
        self.assertEqual(lua.eval("ErrorLog_DB.errors[1].addon"), "Bags")

    def test_a_repeat_bumps_the_count_and_reads_no_stack(self):
        lua = load()
        lua.execute('raise("x", 15) lines = #chat stackLine = "other" now = now + 5 raise("x", 15)')
        e = "ErrorLog_DB.errors[1]"
        self.assertEqual(lua.eval(f"{e}.count"), 2)
        self.assertEqual(lua.eval(f"{e}.stack"), "stack from level 6")
        self.assertEqual(lua.eval("#ErrorLog_DB.errors"), 1)
        self.assertEqual(lua.eval("#chat"), lua.eval("lines"), "no line for an unread repeat")

    def test_a_read_error_coming_back_says_so(self):
        lua = load(OLD)
        lua.execute(r'raise("Interface\\AddOns\\Mail\\Inbox.lua:39: boom", 15)')
        self.assertEqual(lua.eval("chat[#chat]"), "|cffff9e38!ErrorLog:|r again in Mail (x3) - /err")
        self.assertEqual(lua.eval("ErrorLog_DB.errors[1].lastSession"), 391)
        self.assertIsNone(lua.eval("ErrorLog_DB.errors[1].seen"))

    def test_the_101st_error_drops_the_oldest(self):
        lua = load()
        lua.execute('for i = 1, 101 do raise("error " .. i) end')
        self.assertEqual(lua.eval("#ErrorLog_DB.errors"), 100)
        msgs = lua.eval("(function() local t = {} for _, e in ipairs(ErrorLog_DB.errors) do t[e.msg] = true end "
                        "return t end)()")
        self.assertIn("error 101", list(msgs.keys()))
        self.assertEqual(len(list(msgs.keys())), 100)
        lua.execute('raise("error 101")')
        self.assertEqual(lua.eval("#ErrorLog_DB.errors"), 100, "the newest is still known")

    def test_an_error_before_the_world_is_kept(self):
        lua = load(world=False)
        lua.execute('raise("while loading")')
        self.assertEqual(lua.eval("ErrorLog_DB.errors[1].msg"), "while loading")

    def test_an_error_inside_the_handler_raises_nothing(self):
        lua = load()
        lua.execute('GetRealZoneText = function() error("no zone") end raise("x")')
        self.assertEqual(lua.eval("#ErrorLog_DB.errors"), 0)


if __name__ == "__main__":
    unittest.main()
