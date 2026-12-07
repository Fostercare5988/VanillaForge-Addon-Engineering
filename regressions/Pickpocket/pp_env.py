"""Pickpocket 1.0.0 (written new, 2026-12-07) on the shared game model (wowkit).

The game is modelled as the DLL docs describe it: GetSpellInfo("name") with the spell ID
as the 10th return, C_Spell.IsSpellInRange (nil for the wrong creature type),
C_Spell.GetSpellCooldown with `buf`, CastSpellByID(spellID, unit), C_NamePlate.GetNamePlateGUIDs
with `buf`, GUID strings as unit tokens, IsStealthed (ClassicAPI docs/api); SPELL_GO_SELF,
SPELL_FAILED_SELF and UNIT_DIED (NamPower EVENTS.md).

What the server answers is the test's guess, not proof: a pick that works fires SPELL_GO_SELF
then opens a loot window that closes when it is empty; a mob with no pockets left fires the
"No pockets to pick" error and SPELL_FAILED_SELF. The spell ID 921 is test data.
"""
from pathlib import Path
import os
import wowkit

ROOT = Path(os.environ["VANILLAFORGE_ADDON_ROOT"])

MOCK = r'''
CLASSIC_API_VERSION = 12302
SPELL_FAILED_ONLY_STEALTHED = "You must be in stealth mode"
SPELL_FAILED_TARGET_NO_POCKETS = "No pockets to pick"
errors = {}
UIErrorsFrame = { AddMessage = function(_, m) errors[#errors + 1] = m end }

knowsPickPocket, stealthed, onCooldownUntil = true, true, 0
function GetSpellInfo(name)
    if name == "Pick Pocket" and knowsPickPocket then
        return "Pick Pocket", "", "icon", 0, false, 3, 0, 0, 0, 921
    end
end
function IsStealthed() return stealthed end

-- Mobs by GUID: { humanoid, player, dead, combat, hostile, near, plate, pockets (items left, or false) }
mobs, target, mouseover = {}, nil, nil
function mob(guid, t)
    t = t or {}
    local m = { humanoid = t.humanoid ~= false, near = t.near ~= false, plate = t.plate ~= false, hostile = t.hostile ~= false,
                player = t.player, dead = t.dead, combat = t.combat, pockets = t.pockets }
    if m.pockets == nil then m.pockets = 2 end
    mobs[guid] = m
    return m
end
function UnitGUID(u)
    if u == "target" then return target elseif u == "mouseover" then return mouseover end
end
function UnitExists(g) return mobs[g] ~= nil end
function UnitIsPlayer(g) return mobs[g] and mobs[g].player end
function UnitIsDead(g) return mobs[g] and mobs[g].dead end
function UnitAffectingCombat(g) return mobs[g] and mobs[g].combat end
function UnitCanAttack(a, g) return mobs[g] and mobs[g].hostile end
plateReads = 0
C_NamePlate = { GetNamePlateGUIDs = function(buf)
    plateReads = plateReads + 1
    local n = 0
    for _, g in ipairs(plateOrder) do if mobs[g] and mobs[g].plate then n = n + 1; buf[n] = g end end
    for i = n + 1, #buf do buf[i] = nil end
    return buf
end }
plateOrder = {}
C_Spell = {
    IsSpellInRange = function(id, g)
        local m = mobs[g]
        if id ~= 921 or not m or not m.humanoid then return nil end
        return m.near
    end,
    GetSpellCooldown = function(id, buf)
        buf.startTime, buf.duration = 0, 0
        if onCooldownUntil > GetTime() then buf.startTime, buf.duration = onCooldownUntil - 1, 1 end
        return buf
    end,
}

-- The cast and the server's answer.
casts, lastCast = {}, nil
function CastSpellByID(id, unit) casts[#casts + 1] = unit; lastCast = unit; return true end
loot = nil
function GetNumLootItems() return loot and #loot or 0 end
function LootSlot(i)
    table.remove(loot, i)
    if #loot == 0 then loot = nil; fire("LOOT_CLOSED") end
end
-- The server answers the last cast: the pick works and its window opens, or the mob has
-- no pockets, or (fail) the pick fails for another reason.
function answer(how)
    local g = lastCast
    lastCast = nil
    if not g then return false end
    local m = mobs[g]
    if how == "fail" then
        fire("SPELL_FAILED_SELF", 921, 0, 1)
    elseif m.pockets == false then
        fire("UI_ERROR_MESSAGE", SPELL_FAILED_TARGET_NO_POCKETS)
        fire("SPELL_FAILED_SELF", 921, 0, 1)
    else
        fire("SPELL_GO_SELF", 0, 921, "0xPLAYER", g, 0, 0, 0)
        if how ~= "nowindow" then
            loot = {}
            for i = 1, m.pockets do loot[i] = "item" end
            m.pockets = false
            fire("LOOT_OPENED")
        else
            m.pockets = false
        end
    end
    return true
end
-- Answers every cast until the run asks for no more (at most 20).
function finish()
    for _ = 1, 20 do
        step(0.05)
        if not answer() then return end
    end
end
function said() return table.concat(errors, "|") end
function cast() return table.concat(casts, ",") end
function listening()
    local out = {}
    for _, w in ipairs(widgets) do
        for e in pairs(w.events) do out[#out + 1] = e end
        if w.scripts.OnUpdate then out[#out + 1] = 'OnUpdate' end
    end
    table.sort(out)
    return table.concat(out, ',')
end
function liveTimers() local n = 0; for _, t in ipairs(timers) do if not t.cancelled then n = n + 1 end end; return n end
'''


def load(setup=""):
    """The addon loaded at a first login, with `setup` (Lua) run before it."""
    lua = wowkit.runtime()
    lua.execute(MOCK)
    lua.execute(setup)
    wowkit.load_addon(lua, ROOT, "Pickpocket")
    lua.execute('fire("VARIABLES_LOADED") fire("PLAYER_LOGIN") fire("PLAYER_ENTERING_WORLD") step()')
    return lua


def press(lua):
    lua.execute("Pickpocket.Run()")
