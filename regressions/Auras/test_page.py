"""The page, /auras, what runs at rest, the first login and the globals."""
import unittest
import wowkit
from auras_env import load, GLOBALS, MOCK

WATCH = ("AurasDB = { watched = { { name = 'Rupture', unit = 'target', icon = true, "
         "topRight = false, inRow = false, mine = true, cooldown = false } } }")


class Page(unittest.TestCase):
    def test_auras_opens_the_list_and_the_page_has_its_button(self):
        lua = load()
        self.assertEqual(lua.eval("SLASH_AURAS1"), "/auras")
        lua.execute("SlashCmdList.AURAS('')")
        self.assertTrue(lua.eval("AurasList:IsShown()"))
        lua.execute("AurasList:Hide()")
        lua.execute("settingsWindow.click(settingsWindow.row(settingsWindow.find('Auras'), 'Watched auras'))")
        self.assertTrue(lua.eval("AurasList:IsShown()"))


class AtRest(unittest.TestCase):
    def test_only_the_listed_events_and_no_onupdate(self):
        lua = load(saved=WATCH, frames=False)
        events = set(lua.eval("""(function()
            local out = {}
            for _, w in ipairs(widgets) do if w ~= TargetFrame then for e in pairs(w.events) do out[#out + 1] = e end end end  -- TargetFrame: the stock one
            return out end)()""").values())
        # A target debuff with no cooldown: no SPELL_UPDATE_COOLDOWN (class Listening).
        self.assertEqual(events, {"MODIFIER_STATE_CHANGED", "PLAYER_ENTERING_WORLD", "PLAYER_TARGET_CHANGED",
                                  "UNIT_AURA_DELTA", "SPELLS_CHANGED", "LOSS_OF_CONTROL_UPDATE"})
        running = lua.eval("""(function() local n = 0
            for _, w in ipairs(widgets) do  -- ours: unnamed, or named Auras*
                local ours = type(w.name) ~= 'string' or string.find(w.name, '^Auras')
                if ours and w.scripts.OnUpdate and w:IsVisible() then n = n + 1 end
            end
            return n end)()""")
        self.assertEqual(running, 0)

    def test_aura_events_only_for_player_and_target(self):
        lua = load(saved=WATCH, frames=False)
        lua.execute("unit('party1', 'Bob', 'MAGE'); aura('party1', 'HARMFUL', { name = 'Rupture', icon = 'r' })")
        reads = lua.eval("count('GetAuraSlots')")
        lua.execute("delta('party1', { isFullUpdate = true })")
        self.assertEqual(lua.eval("count('GetAuraSlots')"), reads)


# The units a frame of Auras hears an event for: "all", a list, or "none".
HEARD = """function heard(e)
    for _, w in ipairs(widgets) do
        if w ~= TargetFrame and w.events[e] then return w.units[e] and table.concat(w.units[e], ',') or 'all' end
    end
    return 'none'
end"""
MINE = ("AurasDB = { watched = { { name = 'Evasion', unit = 'player', icon = true, "
        "topRight = false, inRow = false, mine = false, cooldown = true } } }")


class Listening(unittest.TestCase):
    """The events follow the list (audit 2026-12-02: of four characters two watch
    nothing and one only their own buffs, and all four heard every aura change on
    them and their target, every new target and every cooldown update)."""

    def listen(self, saved="", setup=""):
        lua = load(saved=saved, setup=setup, frames=False)
        lua.execute(HEARD)
        return lua

    def heard(self, lua):
        return tuple(lua.eval(f"heard('{e}')") for e in
                     ("UNIT_AURA_DELTA", "PLAYER_TARGET_CHANGED", "SPELL_UPDATE_COOLDOWN"))

    def test_an_empty_list_hears_no_aura_target_or_cooldown(self):
        lua = self.listen()
        self.assertEqual(self.heard(lua), ("none", "none", "none"))
        reads = lua.eval("count('GetAuraSlots')")
        lua.execute("delta('player', { isFullUpdate = true }); fire('PLAYER_TARGET_CHANGED')")
        self.assertEqual(lua.eval("count('GetAuraSlots')"), reads)

    def test_your_buffs_only_hear_you_and_the_cooldowns_only_with_cd(self):
        lua = self.listen(MINE)
        self.assertEqual(self.heard(lua), ("player", "none", "all"))
        lua.execute("AurasDB.watched[1].cooldown = false; A.Rebuild()")
        self.assertEqual(self.heard(lua), ("player", "none", "none"))

    def test_a_target_debuff_added_hears_the_target_and_reads_it_at_once(self):
        lua = self.listen(MINE, setup="unit('target', 'Mob', 'WARRIOR')"
                                       "; aura('target', 'HARMFUL', { name = 'Blind', icon = 'blind', source = 'player' })")
        lua.execute("A.List(); AurasListName:SetText('Blind')")
        lua.execute("for _, w in ipairs(widgets) do if w.text == 'Target debuff' then w:GetScript('OnClick')() end end")
        self.assertEqual(self.heard(lua), ("player,target", "all", "all"))
        self.assertTrue(lua.eval("watchIcon('target', 'Blind'):IsShown()"), "read when the event starts")
        lua.execute("A.lines[1].remove:GetScript('OnClick')()")  # Evasion: the target alone is left
        self.assertEqual(self.heard(lua), ("target", "all", "none"))

    def test_an_entry_in_a_group_that_is_off_here_hears_nothing(self):
        saved = ("AurasDB = { groups = { { name = 'General', where = 'all' }, { name = 'Raid', where = 'raid' } },"
                 " watched = { { name = 'Sunder Armor', unit = 'target', group = 'Raid', icon = true,"
                 " topRight = false, inRow = false, mine = false, cooldown = false } } }")
        lua = self.listen(saved)
        self.assertEqual(self.heard(lua), ("none", "none", "none"))
        lua.execute("instanceType = 'raid'; fire('PLAYER_ENTERING_WORLD')")
        self.assertEqual(self.heard(lua), ("target", "all", "none"))


class FirstLogin(unittest.TestCase):
    def test_a_placed_icon_waits_for_the_client(self):
        lua = load(saved=WATCH, frames=False, setup="layoutCache['AurasWatch_target_Rupture'] = { 640, -300 }")
        self.assertEqual(lua.eval("AurasWatch_target_Rupture:GetNumPoints()"), 0)
        lua.execute("step(0)")
        self.assertEqual(lua.eval("AurasWatch_target_Rupture:GetLeft()"), 640)


class Globals(unittest.TestCase):
    def test_only_the_listed_globals(self):
        names = "(function() local t = {} for k in pairs(_G) do t[#t + 1] = k end return t end)()"
        bare = wowkit.runtime()
        bare.execute(MOCK)
        bare.execute("unit('player', 'Claude', 'ROGUE')")
        before = set(bare.eval(names).values())
        lua = load(frames=False)
        made = {n for n in set(lua.eval(names).values()) - before
                if n not in ("A", "__addon_ns", "this", "event") and not n.startswith("arg")
                and not n.startswith("AurasWatch_")}
        self.assertEqual(made, set(GLOBALS))


if __name__ == "__main__":
    unittest.main()
