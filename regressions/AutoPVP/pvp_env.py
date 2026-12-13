"""AutoPVP 1.0 (AutoBG and AutoArena made one, 2026-12-04) on the shared game model (wowkit).

The world is modelled as the docs describe it: units by GUID, named by tokens
and GUID literals (### Unit tokens (GUID literals)); GUID registrations
(### frame:RegisterGUIDEvent, in the kit); auras with instance IDs
(### UNIT_AURA_DELTA, ### C_UnitAuras.GetAuraDataByAuraInstanceID); casts in
GetTime() milliseconds (### C_Spell.UnitCastingInfo); positions in the
C_PlayerInfo shape (### UnitPosition); the battlefield queue calls of the
client's FrameXML (BattlefieldFrame.lua, OctoWoW's Minimap.lua and
Turtle_ArenaUI.lua); duration objects, text bindings and rule formatters
(### C_DurationUtil.*, ### C_StringUtil.CreateNumericRuleFormatter) with their
text worked out when a test asks (`clock(fontString)`); unit buttons' click
verbs (### frame:SetAttribute ... unit-frame mouseover). Nothing is drawn.
"""
from pathlib import Path
import os
import wowkit

ROOT = Path(os.environ["VANILLAFORGE_ADDON_ROOT"])

MOCK = r'''
CLASSIC_API_VERSION = 12404
function GetNampowerVersion() return 5, 0, 0 end
UNKNOWNOBJECT = "Unknown"
RAID_CLASS_COLORS = {}
for _, c in ipairs({ "WARRIOR", "ROGUE", "MAGE", "PRIEST", "PALADIN", "DRUID", "HUNTER", "WARLOCK", "SHAMAN" }) do
    RAID_CLASS_COLORS[c] = { r = 0.5, g = 0.5, b = 0.5 }
end
RAID_CLASS_COLORS.ROGUE = { r = 1, g = 0.96, b = 0.41 }
Enum = {
    StatusBarTimerDirection = { ElapsedTime = 0, RemainingTime = 1 },
    StatusBarInterpolation = { Immediate = 0, ExponentialEaseOut = 1 },
    NumericRuleFormatRounding = { Nearest = 0, Up = 1, Down = 2 },
    DurationTextBindingProperty = { RemainingDuration = 0, RemainingPercent = 1, ElapsedDuration = 2 },
}
log = {}
function note(what) log[#log + 1] = what end
function said(pattern)
    for _, l in ipairs(log) do if string.find(l, pattern) then return true end end
    return false
end
function count(pattern)
    local n = 0
    for _, l in ipairs(log) do if string.find(l, pattern) then n = n + 1 end end
    return n
end
function heard(pattern)
    for _, l in ipairs(chat) do if string.find(l, pattern) then return l end end
end

-- A working hooksecurefunc: the hook runs after the function.
function hooksecurefunc(name, fn)
    local old = _G[name]
    _G[name] = function(a, b, c, d) local r = old and old(a, b, c, d); fn(a, b, c, d); return r end
end

-- The screen: UIParent 1024 x 768 with its top left at 0, 768 (### frame:SetDontSavePosition).
UIParent.left, UIParent.top = 0, 768
function Widget:SetDontSavePosition(v) self.dontSave = v ~= false end
function Widget:GetDontSavePosition() return self.dontSave and 1 or nil end
-- The point a frame is placed at last: "TOPLEFT 300 -268".
function placed(f) local p = f.points[#f.points]; return p and (p[1] .. " " .. p[4] .. " " .. p[5]) end

-- Widgets: what the addon writes.
Widget.SetStatusBarColor = colorRecorder("barColor")
function Widget:SetTimerDuration(d, _, direction) self.timer, self.direction = d, direction end
function Widget:SetCooldown(start, duration) if type(start) ~= "number" or type(duration) ~= "number" then error("Usage: <unnamed>:SetCooldown(start, duration[, modRate])", 2) end; self.cdStart, self.cdDuration = start, duration; note("SetCooldown") end
function Widget:Clear() self.cdStart, self.cdDuration = nil, nil end
-- A cooldown's countdown: its formatter, and its own font string (### CreateFrame("Cooldown")).
function Widget:SetCountdownFormatter(f) self.countdownFormatter = f end
function Widget:GetCountdownFontString()
    self.countdownText = self.countdownText or self:CreateFontString(nil, "OVERLAY")
    return self.countdownText
end
function Widget:SetTexture(path, g, b) self.texture = path end
function Widget:SetAttribute(k, v) self.attrs = self.attrs or {}; self.attrs[string.lower(k)] = v end
function Widget:GetAttribute(k) return self.attrs and self.attrs[string.lower(k)] end
-- A click resolves the verb as the unit buttons do; an unknown verb reaches OnClick.
function Widget:Click(button)
    local n = button == "RightButton" and 2 or 1
    local prefix = (ctrl and "ctrl-" or "") .. (shift and "shift-" or "")
    local verb = self:GetAttribute(prefix .. "type" .. n) or self:GetAttribute("type" .. n)
    local unit = self:GetAttribute("unit")
    if (verb == "target" or verb == "focus") and unit then
        note(verb .. ":" .. tostring(UnitName(unit)))
        if verb == "target" then setTarget(resolve(unit)) else focusGUID = resolve(unit); fire("PLAYER_FOCUS_CHANGED") end
    elseif verb == "spell" and unit then
        -- Cast on the unit's GUID, the target kept (### frame:SetAttribute, C_Spell.CastAtUnit).
        local spell = self:GetAttribute(prefix .. "spell" .. n) or self:GetAttribute("spell" .. n)
        note("spell:" .. tostring(spell) .. ":" .. tostring(UnitName(unit)))
    else
        -- ClassicAPI's chained OnClick hands a click with no verb to the frame's own
        -- handler with no arguments (seen in play 2026-11-23: self and button nil);
        -- GetMouseButtonClicked names the button while it runs.
        local f = self.scripts.OnClick
        if f then
            local outer = clicked
            clicked = button or "LeftButton"
            f()
            clicked = outer
        end
    end
end
function GetMouseButtonClicked() return clicked end
ctrl, shift = false, false
function IsControlKeyDown() return ctrl end
function IsShiftKeyDown() return shift end

-- Durations, bindings and formatters.
local Duration = {}
Duration.__index = Duration
function Duration:SetTimeSpan(s, e) self.s, self.e = s, math.max(s, e) end
function Duration:GetRemainingDuration() return math.max(0, (self.e or 0) - math.max(now, self.s or 0)) end
function Duration:GetElapsedDuration() return math.min((self.e or 0) - (self.s or 0), math.max(0, now - (self.s or 0))) end
C_DurationUtil = {}
function C_DurationUtil.CreateDuration() return setmetatable({ s = 0, e = 0 }, Duration) end
local function round(v, step, mode)
    if not step or step <= 0 then return v end
    local q = v / step
    if mode == 1 then q = math.ceil(q - 1e-9) elseif mode == 2 then q = q >= 0 and math.floor(q) or math.ceil(q)
    else q = math.floor(q + 0.5) end
    return q * step
end
local Formatter = {}
Formatter.__index = Formatter
function Formatter:SetBreakpoints(b) self.b = b end
function Formatter:FormatNumber(n)
    local best
    for _, bp in ipairs(self.b) do if bp.threshold <= n and (not best or bp.threshold > best.threshold) then best = bp end end
    if not best then return tostring(n) end
    local v = round(n, best.step, best.rounding)
    if not best.components then return string.format(best.format, math.floor(v)) end
    local vals = {}
    for i, c in ipairs(best.components) do
        local x = v
        if c.div then x = x / c.div end
        if c.mod then x = math.fmod(x, c.mod) end
        vals[i] = math.floor(round(x, c.step, c.rounding))
    end
    return string.format(best.format, unpack(vals))
end
C_StringUtil = { CreateNumericRuleFormatter = function() return setmetatable({ b = {} }, Formatter) end }
local Binding = {}
Binding.__index = Binding
bindings = {}
function Binding:SetFontString(fs) self.fs = fs; bindings[fs] = self end
function Binding:SetDuration(d) self.d = d end
function Binding:SetFormatter(f) self.f, self.format = f, nil end
function Binding:SetTextFormat(fmt, comps) self.format, self.comps = fmt, comps end
function Binding:SetEnabled(on) self.on = on end
function Binding:GetFormattedText()
    local d = self.d
    if not self.format then return self.f:FormatNumber(d:GetRemainingDuration()) end
    local i = 0
    return (string.gsub(self.format, "{}", function()
        i = i + 1
        local c = self.comps[i]
        return c.formatter:FormatNumber(c.property == 2 and d:GetElapsedDuration() or d:GetRemainingDuration())
    end))
end
function C_DurationUtil.CreateDurationTextBinding() return setmetatable({}, Binding) end
-- The text a font string shows now: its binding's while enabled, else its own.
function clock(fs)
    local b = bindings[fs]
    if b and b.on then return b:GetFormattedText() end
    return fs.text
end

-- Units: by GUID, named by tokens and GUID literals.
units, tokens = {}, {}
function resolve(u)
    if not u then return nil end
    if tokens[u] then return tokens[u] end
    if units[u] then return u end
    -- "0x...target" (### Unit tokens (GUID literals)): the unit's own `target` field.
    local g = string.match(u, "^(0x%x+)target$")
    if g then return units[g] and units[g].target end
    for g, d in pairs(units) do if d.name == u and d.inGroup then return g end end
end
local function d(u) local g = resolve(u); return g and units[g] end
function unit(guid, t)
    t.guid, t.hp, t.max = guid, t.hp or 100, t.max or 100
    if t.visible == nil then t.visible = true end
    t.auras = t.auras or {}
    units[guid] = t
    return t
end
me = unit("0x0000000000000001", { name = "Claude", class = "ROGUE", player = true, faction = "Horde", inGroup = true })
tokens.player = me.guid
function UnitGUID(u) return resolve(u) end
function UnitExists(u) if d(u) then return 1 end end
function UnitName(u) local x = d(u); return x and x.name end
function UnitClass(u) local x = d(u); if x and x.class then return string.lower(x.class), x.class end end
function UnitRace(u) local x = d(u); if x and x.race then return x.race, x.race end end
function UnitLevel(u) local x = d(u); return x and (x.level or 60) end
function UnitIsPlayer(u) local x = d(u); if x and x.player then return 1 end end
function UnitCanAttack(_, u) local x = d(u); if x and x.enemy then return 1 end end
function UnitFactionGroup(u) local x = d(u); return x and x.faction end
function UnitHealth(u) local x = d(u); return x and x.hp or 0 end
function UnitHealthMax(u) local x = d(u); return x and x.max or 0 end
function UnitIsDeadOrGhost(u) local x = d(u); if x and (x.dead or x.ghost) then return 1 end end
function UnitIsFeignDeath(u) local x = d(u); return x and x.feign and true or false end
function UnitIsGhost(u) local x = d(u); if x and x.ghost then return 1 end end
function UnitIsVisible(u) local x = d(u); if x and x.visible then return 1 end end
function UnitIsAFK() return afk end
-- ClassicAPI PartyInfo.md "UnitInAnyGroup": your party or raid; you are in it while you have a group.
function UnitInAnyGroup(u)
    local x = d(u)
    if x == me then return IsInGroup() end
    return x ~= nil and x.inGroup == true
end
function UnitTokenFromName(name)
    for g, x in pairs(units) do
        if x.name == name and (x.visible or x.inGroup) then
            if x == me then return "player" end
            return g
        end
    end
end
function UnitPower(u) local x = d(u); return x and x.power or 0 end
function UnitPowerMax(u) local x = d(u); return x and 100 or 0 end
function UnitPowerType(u) local x = d(u); return x and x.powerType or 0 end
function UnitIsMinion(u) local x = d(u); if x and x.owner then return 1 end end
function UnitOwnerGUID(u) local x = d(u); return x and x.owner end
function UnitCreatureType(u) local x = d(u); return x and x.creature end
inCombat = false
function UnitAffectingCombat(u) if u == "player" and inCombat then return 1 end end
-- The game's name cache by GUID, in view or not (### GetPlayerInfoByGUID): a player
-- unit's own record, or nameCache[guid] = { name, class, race, realm } for one the
-- client has no unit for.
nameCache = {}
function GetPlayerInfoByGUID(g)
    local x = units[g]
    local c = x and x.player and { x.name, x.class, x.race, "" } or nameCache[g]
    if c then return c[2], c[2], c[3], c[3], 2, c[1], c[4] or "" end
end
-- The same memory by name (### C_PlayerCache.GetPlayerInfoByName): players in
-- view and the cache's; "Name-Realm" only from the cache. Case does not matter.
C_PlayerCache = {}
function C_PlayerCache.GetPlayerInfoByName(name)
    local want = string.lower(name)
    if not string.find(name, "-", 1, true) then
        for g, x in pairs(units) do
            if x.player and x.name and string.lower(x.name) == want then
                return x.class, x.class, x.race, x.race, 2, x.name, "", g
            end
        end
    end
    for g, c in pairs(nameCache) do
        local full = string.lower(c[1] .. ((c[4] or "") ~= "" and "-" .. c[4] or ""))
        if full == want or string.lower(c[1]) == want and (c[4] or "") == "" then
            return c[2], c[2], c[3], c[3], 2, c[1], c[4] or "", g
        end
    end
end
function GetRaidTargetIndex(u) local x = d(u); return x and x.mark end
function SetRaidTargetIconTexture(t, i) t.markIndex = i end
-- ClassicAPI 1.24.1 (### UnitDistanceSquared(unit)): checked is true for you and
-- a group unit even when the distance is not known, which gives (0, true); a group
-- unit out of view is measured at his last sent spot (far).
function UnitDistanceSquared(u)
    local x = d(u)
    if x and x.visible and x.yards then return x.yards * x.yards, true end
    if x and x.inGroup then
        if x.far then return x.far * x.far, true end
        return 0, true
    end
    return 0, false
end
-- A unit's pos is { x, y }; UnitPosition returns x (north) first, and a group
-- unit out of view his last spot at height 0 (### UnitPosition(unit), 1.24.1).
C_PlayerInfo = { UnitPosition = function(u)
    local x = d(u)
    if x and x.pos and x.visible then return x.pos[1], x.pos[2], 5, 529 end
    if x and x.pos and x.inGroup then return math.floor(x.pos[1]), math.floor(x.pos[2]), 0, 529 end
    return nil, nil, nil, nil
end }
raid, afk = false, nil
-- The raid roster as the raid window reads it (FrameXML Blizzard_RaidUI.lua:93): each
-- { name, rank, online }, rank 0 a member, 1 an assistant, 2 the leader. A promotion is
-- a request: the server's `answer()` makes the ranks and fires RAID_ROSTER_UPDATE.
roster, promoting = {}, {}
function GetNumRaidMembers() return #roster > 0 and #roster or raid and 10 or 0 end
function GetRaidRosterInfo(i)
    local m = roster[i]
    if m then return m.name, m.rank, 1, 60, "Warrior", "WARRIOR", "Alterac Valley", m.online ~= false and 1 or nil, nil end
end
function IsRaidLeader()
    for _, m in ipairs(roster) do if m.name == me.name and m.rank == 2 then return 1 end end
end
function PromoteToAssistant(name) note("promote:" .. name); promoting[#promoting + 1] = name end
function answer()
    for _, name in ipairs(promoting) do
        for _, m in ipairs(roster) do if m.name == name then m.rank = 1 end end
    end
    promoting = {}
    fire("RAID_ROSTER_UPDATE")
end
function promotions() return count("^promote:") end
function GetNumPartyMembers() return partySize or 0 end
-- ClassicAPI State.md: IsInRaid, IsInGroup, GetNumGroupMembers (you included; 0 solo).
function IsInRaid() return GetNumRaidMembers() > 0 end
function IsInGroup() return GetNumRaidMembers() > 0 or GetNumPartyMembers() > 0 end
function GetNumGroupMembers()
    if GetNumRaidMembers() > 0 then return GetNumRaidMembers() end
    return GetNumPartyMembers() > 0 and GetNumPartyMembers() + 1 or 0
end
targetGUID, focusGUID = nil, nil
function setTarget(g) targetGUID = g; tokens.target = g; fire("PLAYER_TARGET_CHANGED") end
-- UnitXP (README ### Units): "inSight" answers false for a unit marked blocked; the
-- enemy cycle moves your target, within the range it is given (### Targeting:
-- UXP_TargetFarRange, 41 yards, without one). cycleRanges lists the range of each call.
cycleRanges = {}
function UnitXP(u, what, other)
    if u == "inSight" then local x = d(other); if x then return not x.blocked end return nil end
    assert(u == "target" and what == "nextEnemyInCycle")
    local range = other or 41
    cycleRanges[#cycleRanges + 1] = range
    for g, x in pairs(units) do
        if x.enemy and x.player and x.visible and not x.cycled and not x.gated and (x.yards or 20) <= range then
            x.cycled = true; setTarget(g); return true
        end
    end
    return false
end
-- The game's Tab (### TargetNearestEnemy): enemies in view within the cvar
-- targetNearestDistance (41 yards), behind the gates too (`gated`, which the
-- UnitXP cycle above skips). Nothing left: the target stays. reaches lists the reach of each call.
reaches = {}
function TargetNearestEnemy()
    local reach = tonumber(cvars.targetNearestDistance or "41")
    reaches[#reaches + 1] = reach
    for g, x in pairs(units) do
        if x.enemy and x.visible and not x.tabbed and (x.yards or 20) <= reach then x.tabbed = true; setTarget(g); return end
    end
end
function ClearTarget() note("ClearTarget"); targetGUID, tokens.target = nil, nil end

-- Auras: instance IDs; the spell IDs and names a test gives.
local nextID = 0
-- duration: a cast the client saw (### C_UnitAuras, Caster & timing): the full
-- time, no diminishing returns, and its caster (here the unit itself).
function aura(guid, spellId, name, filter, duration)
    nextID = nextID + 1
    local harmful = filter == "HARMFUL"
    local a = { spellId = spellId, name = name or ("Spell" .. spellId), auraInstanceID = nextID, applications = 1,
        harmful = harmful, isHarmful = harmful, isHelpful = not harmful, sourceGUID = duration and guid or nil,
        expirationTime = duration and now + duration or 0, duration = duration or 0 }
    table.insert(units[guid].auras, a)
    return nextID
end
local function find(u, id)
    for _, a in ipairs(units[resolve(u)].auras) do if a.auraInstanceID == id then return a end end
end
C_UnitAuras = {
    GetAuraDataByAuraInstanceID = function(u, id, buf)
        local a = find(u, id)
        if not a then return nil end
        for k, v in pairs(a) do buf[k] = v end
        return buf
    end,
    GetAuraDataBySpellName = function(u, name, filter, buf)
        local x = d(u)
        for _, a in ipairs(x and x.auras or {}) do
            if a.name == name and (filter ~= "HARMFUL" or a.harmful) then
                if not buf then return a end
                for k, v in pairs(a) do buf[k] = v end
                return buf
            end
        end
    end,
    GetAuraSlots = function(u, filter, _, _, t)
        local n = 0
        local harmful = filter == "HARMFUL"
        for i, a in ipairs(d(u).auras) do if (a.harmful or false) == harmful then n = n + 1; t[n] = i end end
        for i = n + 1, #t do t[i] = nil end
        t.n = n
        return nil, n
    end,
    GetAuraDataBySlot = function(u, slot, buf)
        local a = d(u).auras[slot]
        if not (a and buf) then return a end
        for k, v in pairs(a) do buf[k] = v end
        return buf
    end,
    -- The 16 positional values of C_UnitAuras.UnitAura: spellId 10th, auraInstanceID 16th.
    UnitAuraBySlot = function(u, slot)
        local a = d(u).auras[slot]
        if not a then return nil end
        return a.name, a.icon, a.applications, nil, 0, a.expirationTime, nil, false, false, a.spellId,
            false, false, false, false, 1, a.auraInstanceID
    end,
}
function removeAura(guid, id)
    for i, a in ipairs(units[guid].auras) do if a.auraInstanceID == id then table.remove(units[guid].auras, i) end end
end
-- An aura change as the engine reports it to GUID registrations.
function auraEvent(guid, added, removed)
    fireGUID("UNIT_AURA_DELTA", guid, { addedAuraInstanceIDs = added, removedAuraInstanceIDs = removed })
end

-- Casts and spells.
C_Spell = {
    -- Cast at a unit, the target kept (### C_Spell.CastAtUnit).
    CastAtUnit = function(spell, unit) note("cast:" .. tostring(spell) .. ":" .. tostring(UnitName(unit))); return true end,
    UnitCastingInfo = function(u) local c = d(u) and d(u).cast
        if c and not c.channel then return c.name, c.name, c.icon, c.from * 1000, c.to * 1000, false, nil, c.locked or false, c.spell end end,
    UnitChannelInfo = function(u) local c = d(u) and d(u).cast
        if c and c.channel then return c.name, c.name, c.icon, c.from * 1000, c.to * 1000, false, c.locked or false, c.spell end end,
}
function GetSpellInfo(id) return "Spell" .. id, nil, "Icon" .. id end
-- The client's spell data as a test gives it: spells[id] = { mechanic = n,
-- effects = { n, n, n }, cd = ms, category = ms } (### C_Spell.GetSpellMechanicByID,
-- NamPower GetSpellRecField). A spell not given has none of them.
spells = {}
C_Spell.GetSpellMechanicByID = function(id) local x = spells[id]; return x and x.mechanic or 0 end
-- auras = { n, n, n }: each effect's aura code, points = { n, n, n } its amount and
-- misc = { n, n, n } its parameter (a school mask) (### C_Spell.GetSpellEffectInfo: the
-- stored basePoints is one under the amount, baseDice 1); passive
-- (### C_Spell.IsSpellPassive); ms: the base duration (NamPower GetSpellDuration).
C_Spell.GetSpellEffectInfo = function(id)
    local x, out = spells[id] or {}, {}
    for i = 1, 3 do
        local v = x.points and x.points[i]
        out[i] = { effect = 0, auraName = x.auras and x.auras[i] or 0, basePoints = v and v - 1 or 0,
            baseDice = v and 1 or 0, miscValue = x.misc and x.misc[i] or 0 }
    end
    return out
end
C_Spell.IsSpellPassive = function(id) local x = spells[id]; return x and x.passive or false end
function GetSpellDuration(id) local x = spells[id]; return x and x.ms or 0 end
function GetSpellRecField(id, field)
    local x = spells[id] or {}
    if field == "effectMechanic" then return x.effects or { 0, 0, 0 } end
    if field == "recoveryTime" then return x.cd or 0 end
    if field == "categoryRecoveryTime" then return x.category or 0 end
    if field == "powerType" then return x.power or 0 end
    if field == "manaCost" then return x.mana or 0 end
    if field == "manaCostPercentage" then return x.manaPct or 0 end
    error("field " .. field)
end

-- The battlefield: three queues, the battlemaster window, the scoreboard.
MAX_BATTLEFIELD_QUEUES = 3
OCTO_BG_ROW_XF_ID, OCTO_BG_ROW_FX_ID = 9001, 9002
queues = { {}, {}, {} } -- { status, map, instance, waited, estimate, expires }
function GetBattlefieldStatus(i) local q = queues[i]; return q.status or "none", q.map, q.instance or 0 end
function GetBattlefieldTimeWaited(i) return queues[i].waited or 0 end
function GetBattlefieldEstimatedWaitTime(i) return queues[i].estimate or 0 end
function GetBattlefieldPortExpiration(i) return queues[i].expires or 0 end
function OctoBGQueueName(map, id) return map .. (id == 9001 and " (Cross-Faction)" or "") end
battlemaster = { 0, 9001, 9002 } -- the instance number of each row
shownBattlefield = nil
function GetBattlefieldInfo() return shownBattlefield end
function GetNumBattlefields() return #battlemaster - 1 end
function GetBattlefieldInstanceInfo(k) return battlemaster[k + 1] end
function SetSelectedBattlefield(k) note("select:" .. k) end
function JoinBattlefield(k) note("join:" .. k) end
function CloseBattlefield() note("close") end
function JoinBattlegroundQueue(kind) note("request:" .. kind) end
function JoinArenaQueue(kind) note("arena:" .. kind) end
function LeaveArenaQueue() note("leaveArena") end
function AcceptBattlefieldPort(i, accept) note("port:" .. i .. ":" .. tostring(accept)) end
function HideUIPanel(f) f:Hide() end
BattlefieldFrame = CreateFrame("Frame", "BattlefieldFrame")
BattlefieldFrame:Hide()
winner = nil
function GetBattlefieldWinner() return winner end
function LeaveBattlefield() note("LeaveBattlefield") end
function SpellStopCasting() note("SpellStopCasting") end
function SpellStopTargeting() note("SpellStopTargeting") end
soulstone = nil
function HasSoulstone() return soulstone end
function RepopMe() note("RepopMe") end
function StaticPopup_Hide(which) note("hide:" .. which) end
function PlaySound(s) note("sound:" .. s) end
function FlashClientIcon() note("flash") end
function SendChatMessage(text, channel) note("say:" .. channel .. ":" .. text) end
UIErrorsFrame = { AddMessage = function(_, text) note("error:" .. text) end }
GameTooltip = CreateFrame("Frame", "GameTooltip")
SettingsPanel = CreateFrame("Frame", "SettingsPanel")
SettingsPanel:Hide()
scores = {} -- { name, faction (0 Horde, 1 Alliance), race, class }
function GetNumBattlefieldScores() return #scores end
function GetBattlefieldScore(i)
    local s = scores[i]
    if s then return s[1], 0, 0, 0, 0, s[2], 0, s[3], s[4] end
end
function RequestBattlefieldScoreData() note("RequestScores") end
-- The score window's tabs filter by faction (WorldStateFrame.lua:650): nil asks every row.
function SetBattlefieldScoreFaction(f) note("ScoreFaction:" .. tostring(f)) end
-- ClassicAPI: the GUIDs of every unit with a nameplate (### C_NamePlate.GetNamePlateGUIDs).
plateGUIDs = {}
C_NamePlate = C_NamePlate or {}
C_NamePlate.GetNamePlateGUIDs = function(buf)
    if not buf then return plateGUIDs end
    for i = 1, math.max(#buf, #plateGUIDs) do buf[i] = plateGUIDs[i] end
    return buf
end
-- The arena's own scoreboard (Turtle_ArenaUI.lua): a TW_ARENA addon message answers.
function RequestArenaScoreInfo() note("ArenaScore") end
cvars = {}
function GetCVar(name) return cvars[name] end
function SetCVar(name, value) cvars[name] = tostring(value) end
MAX_WORLDSTATE_SCORE_BUTTONS = 3
WorldStateScoreScrollFrame = CreateFrame("Frame")
function FauxScrollFrame_GetOffset() return 0 end
for i = 1, 3 do CreateFrame("Frame", nil):CreateFontString("WorldStateScoreButton" .. i .. "NameButtonName", "OVERLAY", "x") end
function WorldStateScoreFrame_Update() end
worldStates = {}
function GetNumWorldStateUI() return #worldStates end
-- state, text, icon, ... as the client's WorldStateFrame.lua:39 reads them (the text second).
function GetWorldStateUIInfo(i) if worldStates[i] then return 0, worldStates[i], "Interface\WorldStateFrame\HordeFlag" end end
healerTime = 0
function GetAreaSpiritHealerTime() return healerTime end
-- The battleground's run time (### GetBattlefieldInstanceRunTime), from when a test
-- says it was made; the clock (time()) in whole seconds.
bgStart = nil
function GetBattlefieldInstanceRunTime() return bgStart and math.floor((now - bgStart) * 1000) or 0 end
function time() return 1800000000 + math.floor(now) end

-- The zone.
zone = { name = "Orgrimmar", kind = "none", map = 1, inside = false }
function GetInstanceInfo() return zone.name, zone.kind, 1, "Normal", 40, 0, false, zone.map, 40 end
function IsInInstance() return zone.inside and 1 or nil, zone.kind end
function IsActiveBattlefieldArena() return zone.arena end
function GetRealZoneText() return zone.name end
local MAPS = { ["Warsong Gulch"] = 489, ["Arathi Basin"] = 529, ["Alterac Valley"] = 30 }
function enter(name, arena)
    if name then
        zone = { name = name, kind = "pvp", map = MAPS[name] or 0, inside = true, arena = arena }
    else
        zone = { name = "Orgrimmar", kind = "none", map = 1, inside = false }
    end
    fire("PLAYER_ENTERING_WORLD")
    fire("ZONE_CHANGED_NEW_AREA")
    step()
end
function line(text, event) fire(event or "CHAT_MSG_BG_SYSTEM_NEUTRAL", text) end
-- The map you are on (### The closed world map follows the player's zone): your place
-- and the carriers' flags as shares of it (FrameXML WorldMapFrame.lua:608), its yards.
mapPos, flags, mapSize = nil, {}, { 1000, 2000 }
function GetPlayerMapPosition(u) if u == "player" and mapPos then return mapPos[1], mapPos[2] end return 0, 0 end
function GetNumBattlefieldFlagPositions() return #flags end
function GetBattlefieldFlagPosition(i) local f = flags[i]; if f then return f[1], f[2], f[3] end return 0, 0 end
C_Map = { GetMapWorldSize = function() return mapSize[1], mapSize[2] end }

-- An enemy player in view, with a GUID; seen on a plate.
local plateN = 0
function enemy(guid, t)
    t.player, t.enemy = true, true
    t.faction = t.faction or "Alliance"
    return unit(guid, t)
end
function plate(guid)
    plateN = plateN + 1
    tokens["nameplate" .. plateN] = guid
    fire("NAME_PLATE_UNIT_ADDED", "nameplate" .. plateN)
    step()
    return "nameplate" .. plateN
end
function onUpdates() local n = 0; for _, w in ipairs(widgets) do if w.scripts.OnUpdate then n = n + 1 end end; return n end
function row(i) return AutoPVP_Enemies.rows[i] end
'''


def load(saved=None, setup="", world=True, cache=None):
    """The addon over `saved` (Lua that sets AutoPVPDB); with `world`, a first
    login: the client puts the frames of `cache` (name -> (x, y)) back at the
    first step, after PLAYER_ENTERING_WORLD."""
    lua = wowkit.runtime()
    lua.execute(MOCK)
    for name, (x, y) in (cache or {}).items():
        lua.execute(f'layoutCache["{name}"] = {{ {x}, {y} }}')
    lua.execute(setup)
    wowkit.load_addon(lua, ROOT, "AutoPVP", saved=saved)
    if world:
        lua.execute('fire("VARIABLES_LOADED") fire("PLAYER_LOGIN") fire("PLAYER_ENTERING_WORLD") step()')
    return lua


def ns(lua, path):
    return lua.eval("__addon_ns." + path)
