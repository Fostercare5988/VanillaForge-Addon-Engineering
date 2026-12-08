"""RaidFrames 1.0 (a rebuild: the grid of the old Tweaks) on the
shared game model (wowkit).

VANILLAFORGE_ADDON_ROOT names the addon's folder (tools/run_suite.py sets it).

The game is modelled as ClassicAPI documents it (docs/api): unit events
reach a frame only for the units it registered (### frame:RegisterUnitEvent);
UNIT_IN_RANGE_UPDATE carries the new range; C_UnitAuras.GetAuraSlots fills a
table and UnitAuraBySlot gives the classic positional values, own auras first
as the game orders them; GetAuraDataByAuraInstanceID fills the given buffer;
C_Spell.GetSpellEffectInfo gives three effects with their aura codes. The
client's group grid follows FrameXML Turtle_GroupUI.lua: GroupFrame listens
to PLAYER_ENTERING_WORLD, its member frames to nine unit events, and
GroupFrame_Toggle registers its events and shows it when GROUP_ENABLED is
"1". The place: GetInstanceInfo's name and type, IsInInstance,
IsActiveBattlefieldArena and the zone text (`where(...)`), and combat
(`combat(on)`). Enemies in view are your target and
the nameplates (nameplateN), whose targets chain (nameplateNtarget) and
whose UNIT_TARGET and NAME_PLATE_UNIT_* events say when one changes. The
mocks do not prove drawing, the client's saved positions, or when the
client sends events.
"""
from pathlib import Path
import os
import wowkit

ROOT = Path(os.environ["VANILLAFORGE_ADDON_ROOT"])

MOCK = r'''
CLASSIC_API_VERSION = 12100
UNKNOWNOBJECT, STANDARD_TEXT_FONT = 'Unknown', 'Fonts\\FRIZQT__.TTF'
calls = {}
function count(name) return calls[name] or 0 end
local function hit(name) calls[name] = (calls[name] or 0) + 1 end

function Widget:SetAttribute(k, v) self.attrs = self.attrs or {}; self.attrs[k] = v end
function Widget:SetBackdropBorderColor(r, g, b, a) self.borderColor = { r, g, b, a } end
function Widget:GetAttribute(k) return self.attrs and self.attrs[k] end
function Widget:GetFrameLevel() return 1 end
function Widget:SetText(text) self.text = text; hit('SetText') end
function Widget:SetCooldown(start, duration) self.cooldown = { start, duration } end
function Widget:Clear() self.cooldown = nil end
function Widget:SetHideCountdownNumbers(hide) self.hideNumbers = hide end
function Widget:GetCountdownFontString() self.numbers = self.numbers or CreateFrame('FontString'); return self.numbers end
-- Positions, dragging and the client's saved places: the kit's (wowkit.py, "Positions").
-- The merged reads lag MODIFIER_STATE_CHANGED; the left and right ones do not
-- (CLASSICAPI_MASTER_REFERENCE, "Modifier event state ordering").
local was
function IsShiftKeyDown() if was then return was.shift end return shift end
function IsControlKeyDown() if was then return was.ctrl end return ctrl end
function IsLeftShiftKeyDown() return shift end
function IsRightShiftKeyDown() return nil end
function IsLeftControlKeyDown() return ctrl end
function IsRightControlKeyDown() return nil end
function press(s, c)
    was = { shift = shift, ctrl = ctrl }
    shift, ctrl = s, c
    fire('MODIFIER_STATE_CHANGED', s and 'LSHIFT' or 'LCTRL', s and 1 or 0)
    was = nil
end

-- Units: token -> member. `who` resolves a token to a member's name.
members = {}
-- A player keeps one GUID (by name), as in the game, whatever token names him.
local guids, guidOf = 0, {}
function member(token, name, class, t)
    t = t or {}
    t.name, t.class = name, class
    if not t.guid and not guidOf[name] then guids = guids + 1; guidOf[name] = '0x' .. guids end
    t.guid = t.guid or guidOf[name]
    t.hp, t.max = t.hp or 3000, t.max or 3000
    t.mana, t.maxMana, t.power = t.mana or 1000, t.maxMana or 1000, t.power or 0
    if t.online == nil then t.online = true end
    members[token] = t
    return t
end
local function m(unit) return members[unit] end
function UnitName(u) return m(u) and m(u).name end
function UnitGUID(u) return m(u) and m(u).guid end
function UnitClass(u) local x = m(u); if x and x.class then return x.class, x.class end end
function UnitHealth(u) return m(u) and m(u).hp or 0 end
function UnitHealthMax(u) hit('UnitHealthMax'); return m(u) and m(u).max or 0 end
function UnitHealthMissing(u) local x = m(u); return x and x.max - x.hp or 0 end
function UnitMana(u) return m(u) and m(u).mana or 0 end
function UnitManaMax(u) return m(u) and m(u).maxMana or 0 end
local TOKENS = { [0] = 'MANA', 'RAGE', 'FOCUS', 'ENERGY' }
function UnitPowerType(u) local p = m(u) and m(u).power or 0; return p, TOKENS[p] end
function UnitIsConnected(u) return m(u) and m(u).online and 1 or nil end
function UnitIsDead(u) return m(u) and m(u).dead and 1 or nil end
function UnitIsGhost(u) return m(u) and m(u).ghost and 1 or nil end
function UnitExists(u) return m(u) and 1 or nil end
function UnitIsUnit(a, b) return m(a) and m(a) == m(b) and 1 or nil end
function UnitCanAttack(a, b) return m(b) and m(b).enemy and 1 or nil end
function UnitIsPartyLeader(u) return m(u) and m(u).leader and 1 or nil end
inRange = {}
function UnitInRange(u) hit('UnitInRange'); return inRange[u] and true or false, true end
marks = {}
function GetRaidTargetIndex(u) return marks[u] end
function SetRaidTargetIconTexture(tex, i) tex.markIndex = i end
function AbbreviateNumbers(n) hit('AbbreviateNumbers'); if n >= 1000 then return string.format('%.1fK', math.floor(n / 100) / 10) end; return tostring(n) end

-- Enemies in view (### Unit tokens (nameplateN)): plate(i, name, target) puts an
-- enemy on nameplate i attacking the member with token `target`; its target's
-- token chains (nameplateNtarget). The removed event comes while the token still names it.
function plate(i, name, target)
    local token = 'nameplate' .. i
    member(token, name, 'WARRIOR', { enemy = true })
    members[token .. 'target'] = target and members[target] or nil
    fire('NAME_PLATE_UNIT_ADDED', token)
end
function retarget(i, target)
    members['nameplate' .. i .. 'target'] = target and members[target] or nil
    fire('UNIT_TARGET', 'nameplate' .. i)
end
function unplate(i)
    fire('NAME_PLATE_UNIT_REMOVED', 'nameplate' .. i)
    members['nameplate' .. i], members['nameplate' .. i .. 'target'] = nil, nil
end
-- Where you are (### GetInstanceInfo): where(name, kind, arena, zoneText) moves you
-- there and fires the zone's event. Open world by default.
place = { name = 'Kalimdor', kind = 'none', text = 'Orgrimmar' }
function GetInstanceInfo() return place.name, place.kind, 1, 'Normal', 0, 0, false, 1, 0 end
function IsInInstance() return place.kind ~= 'none' and 1 or nil, place.kind end
function IsActiveBattlefieldArena() return place.arena and 1 or nil, nil end
function GetRealZoneText() return place.text end
function where(name, kind, arena, text)
    place = { name = name, kind = kind, arena = arena, text = text or name }
    fire('ZONE_CHANGED_NEW_AREA'); runTimers()
end
fighting = false
function UnitAffectingCombat(u) return u == 'player' and fighting and 1 or nil end
function combat(on)
    fighting = on
    -- ### PLAYER_IN_COMBAT_CHANGED event: just before the REGEN pair, the state in hand.
    fire('PLAYER_IN_COMBAT_CHANGED', on)
    fire(on and 'PLAYER_REGEN_DISABLED' or 'PLAYER_REGEN_ENABLED')
end
-- ClassicAPI's Settings window frame (Settings/Blizzard_SettingsPanel.xml).
SettingsPanel = CreateFrame('Frame', 'SettingsPanel'); SettingsPanel:Hide()

-- Party and raid.
party, raid = {}, {}
function GetNumPartyMembers() return #party end
function GetNumRaidMembers() return #raid end
function GetRaidRosterInfo(i)
    local r = raid[i]; local x = members['raid' .. i]
    return x.name, r.rank or 0, r.group, 60, x.class, x.class, 'Zone', x.online and 1 or nil
end
function joinParty(...)
    party = { ... }
    for i, name in ipairs(party) do member('party' .. i, name, 'PRIEST') end
    fire('GROUP_ROSTER_UPDATE'); runTimers()
end

-- Auras: auras[token] = { HELPFUL = { ... }, HARMFUL = { ... } } in the game's order.
auras = {}
local function list(u, f) auras[u] = auras[u] or { HELPFUL = {}, HARMFUL = {} }; return auras[u][f] end
function aura(u, f, t) local l = list(u, f); l[#l + 1] = t; t.instance = t.instance or (#l + (f == 'HARMFUL' and 100 or 0)); return t end
C_UnitAuras = {
    -- RAID on debuffs: only those you can dispel (an aura's `yours`); DISPELLABLE:
    -- those with a dispel type; CROWD_CONTROL: an aura's `cc` (### Filter parsing).
    GetAuraSlots = function(u, f, max, token, out)
        f = f or 'HELPFUL'
        local harmful, raid = string.find(f, 'HARMFUL') ~= nil, string.find(f, 'RAID') ~= nil
        local dispellable, cc = string.find(f, 'DISPELLABLE') ~= nil, string.find(f, 'CROWD_CONTROL') ~= nil
        if not raid and not cc then hit('GetAuraSlots') end
        local l, n = list(u, harmful and 'HARMFUL' or 'HELPFUL'), 0
        for i = 1, #l do
            local a = l[i]
            if (not raid or a.yours) and (not dispellable or a.dispel) and (not cc or a.cc) then
                n = n + 1; out[n] = (harmful and 1000 or 0) + i
            end
        end
        for i = n + 1, #out do out[i] = nil end
        out.n = n
        return nil, n
    end,
    UnitAuraBySlot = function(u, slot)
        local a = list(u, slot > 1000 and 'HARMFUL' or 'HELPFUL')[slot % 1000]
        if not a then return end
        -- The 16 positional values of C_UnitAuras.UnitAura: auraInstanceID is the 16th.
        return 'Aura', a.icon, a.stacks or 1, a.dispel, a.duration or 0, a.expires or 0, a.source, false, false, a.id,
            false, false, false, false, 1, a.instance
    end,
    GetAuraDataByAuraInstanceID = function(u, id, buf)
        for _, f in ipairs({ 'HELPFUL', 'HARMFUL' }) do
            for _, a in ipairs(list(u, f)) do
                if a.instance == id then
                    buf.auraInstanceID, buf.isHarmful = id, f == 'HARMFUL'
                    buf.spellId, buf.isHelpful, buf.applications = a.id, f == 'HELPFUL', a.stacks or 1
                    buf.duration, buf.expirationTime, buf.sourceUnit = a.duration or 0, a.expires or 0, a.source
                    return buf
                end
            end
        end
    end,
}
-- spellFx[id] = { aura codes... } (a code may be { code, points, misc }); healFx[id] =
-- { basePoints, baseDice, dieSides }: a heal effect (code 10) in the first slot.
-- passive[id], selfBuff[id]: ### C_Spell.IsSpellPassive, C_Spell.IsSelfBuff.
spellFx, healFx, passive, selfBuff = {}, {}, {}, {}
local function fx(code)
    local points, misc = 0, 0
    if type(code) == 'table' then code, points, misc = code[1], code[2], code[3] end
    return { effect = 0, auraName = code or 0, basePoints = points or 0, baseDice = 0, dieSides = 0, miscValue = misc or 0 }
end
C_Spell = { GetSpellEffectInfo = function(id)
    hit('GetSpellEffectInfo')
    local codes, heal = spellFx[id], healFx[id]
    if not codes and not heal then return end
    codes = codes or {}
    local t = { fx(codes[1]), fx(codes[2]), fx() }
    if heal then t[1].effect, t[1].basePoints, t[1].baseDice, t[1].dieSides = 10, heal[1], heal[2], heal[3] end
    return t
end, IsSpellPassive = function(id) return passive[id] or false end,
    IsSelfBuff = function(id) return selfBuff[id] or false end }

-- NamPower (EVENTS.md): its events carry their values in order.
function GetNampowerVersion() return 5, 0, 0 end
function startHeal(caster, target, spell, ms) fire('SPELL_START_OTHER', 0, spell, UnitGUID(caster), UnitGUID(target), 0, ms or 2500, 0, 0) end
function goHeal(caster, spell) fire('SPELL_GO_OTHER', 0, spell, UnitGUID(caster), '0x0', 0, 1, 0) end
function healed(caster, target, spell, amount, crit) fire('SPELL_HEAL_BY_OTHER', UnitGUID(target), UnitGUID(caster), spell, amount, crit or 0, 0) end

-- Ready check (Blizzard_RaidUI): DoReadyCheck asks, ConfirmReadyCheck answers.
function hooksecurefunc(name, fn)
    local old = _G[name]
    _G[name] = function(...) local r = old(...); fn(...); return r end
end
leader, officer = true, false
function IsRaidLeader() return leader end
function IsRaidOfficer() return officer end
function DoReadyCheck() hit('DoReadyCheck') end
function ConfirmReadyCheck() end
function delta(u, info) fire('UNIT_AURA_DELTA', u, info) end

-- Colours (### C_ClassColor.GetClassColor returns RAID_CLASS_COLORS' own table).
RAID_CLASS_COLORS = {}
for _, c in ipairs({ 'WARRIOR', 'PRIEST', 'MAGE', 'ROGUE', 'DRUID', 'HUNTER', 'WARLOCK', 'SHAMAN', 'PALADIN' }) do
    RAID_CLASS_COLORS[c] = { r = 0.5, g = 0.5, b = 0.5, name = c }
end
C_ClassColor = { GetClassColor = function(c) return RAID_CLASS_COLORS[c] end }
known = {}
C_PlayerCache = { GetPlayerInfoByName = function(name) local c = known[name]; if c then return c, c end end }
ManaBarColor = { [0] = { r = 0, g = 0, b = 1 }, [1] = { r = 1, g = 0, b = 0 }, [3] = { r = 1, g = 1, b = 0 } }
DebuffTypeColor = { none = { r = 0.8, g = 0, b = 0 }, Magic = { r = 0.2, g = 0.6, b = 1 }, Curse = { r = 0.6, g = 0, b = 1 } }
GameTooltip = CreateFrame('GameTooltip', 'GameTooltip')
function GameTooltip:SetUnit(u) self.unit = u end
function GameTooltip_SetDefaultAnchor() end

-- The stock party frames (FrameXML PartyMemberFrame.lua, PartyFrameTemplates.xml
-- OnLoad, UnitFrame.lua UnitFrame_Initialize): each frame, its two bars, its pet
-- frame and the pet's bar listen to every unit's events, shown or hidden.
MAX_PARTY_MEMBERS = 4
function UnitFrameHealthBar_Initialize(unit, bar)
    bar.unit = unit; bar:RegisterEvent('UNIT_HEALTH'); bar:RegisterEvent('UNIT_MAXHEALTH')
end
function UnitFrameManaBar_Initialize(unit, bar)
    if bar then bar.unit = unit; bar:RegisterEvent('UNIT_MANA'); bar:RegisterEvent('UNIT_DISPLAYPOWER') end
end
function UnitFrame_Initialize(unit, name, portrait, healthbar, healthtext, manabar)
    this.unit = unit
    UnitFrameHealthBar_Initialize(unit, healthbar); UnitFrameManaBar_Initialize(unit, manabar)
    this:RegisterEvent('UNIT_NAME_UPDATE')
end
function PartyMemberFrame_OnLoad() hit('PartyMemberFrame_OnLoad'); this:RegisterEvent('UNIT_AURA'); this:RegisterEvent('PARTY_MEMBERS_CHANGED') end
for i = 1, 4 do
    local p = 'PartyMemberFrame' .. i
    local frame = CreateFrame('Button', p)
    for _, s in ipairs({ 'Name', 'Portrait', 'HealthBarText', 'ManaBarText', 'PetFrameName', 'PetFramePortrait',
        'PetFrameHealthBarText' }) do CreateFrame('Frame', p .. s) end
    CreateFrame('StatusBar', p .. 'HealthBar', frame); CreateFrame('StatusBar', p .. 'ManaBar', frame)
    local pet = CreateFrame('Button', p .. 'PetFrame', frame)
    CreateFrame('StatusBar', p .. 'PetFrameHealthBar', pet)
    this = pet
    UnitFrame_Initialize('partypet' .. i, _G[p .. 'PetFrameName'], nil, _G[p .. 'PetFrameHealthBar'])
    this = frame
    UnitFrame_Initialize('party' .. i, _G[p .. 'Name'], nil, _G[p .. 'HealthBar'], nil, _G[p .. 'ManaBar'])
    PartyMemberFrame_OnLoad()
    this = nil
    frame:Hide()
end
calls.PartyMemberFrame_OnLoad = nil
function UnitHasIncomingResurrection(u) return m(u) and m(u).res and true or false end
function HidePartyFrame() for i = 1, 4 do _G['PartyMemberFrame' .. i]:Hide() end end
function ShowPartyFrame() for i = 1, #party do _G['PartyMemberFrame' .. i]:Show() end end

-- The client's group grid (FrameXML Turtle_GroupUI.lua).
GROUP_ENABLED = '1'
local GROUP_EVENTS = { 'CHAT_MSG_ADDON', 'PLAYER_TARGET_CHANGED', 'PARTY_MEMBERS_CHANGED', 'RAID_ROSTER_UPDATE' }
local MEMBER_EVENTS = { 'UNIT_AURA', 'UNIT_HEALTH', 'UNIT_DISPLAYPOWER', 'UNIT_ENERGY', 'UNIT_MAXENERGY',
    'UNIT_MANA', 'UNIT_MAXMANA', 'UNIT_RAGE', 'UNIT_MAXRAGE' }
GroupFrame = CreateFrame('Frame', 'GroupFrame'); GroupFrame:Hide()
GroupFrame:RegisterEvent('PLAYER_ENTERING_WORLD')
GroupPetsClusterFrame = CreateFrame('Frame', 'GroupPetsClusterFrame')
function GroupMemberFrame_OnLoad() for _, e in ipairs(MEMBER_EVENTS) do this:RegisterEvent(e) end end
function GroupMemberFrame_OnUpdate() hit('nativeRange') end
for g = 1, 8 do
    CreateFrame('Frame', 'GroupClusterFrame' .. g)
    for k = 1, 5 do
        local f = CreateFrame('Button', 'GroupClusterFrame' .. g .. 'MemberFrame' .. k)
        this = f; GroupMemberFrame_OnLoad(); this = nil
        f:SetScript('OnEvent', function() hit('nativeMember') end)
        f:SetScript('OnUpdate', GroupMemberFrame_OnUpdate)
    end
end
local pet = CreateFrame('Button', 'GroupPetsClusterFramePet1'); pet:RegisterEvent('UNIT_HEALTH')
function GroupFrame_Update() hit('GroupFrame_Update'); for g = 1, 8 do _G['GroupClusterFrame' .. g]:Show() end end
function GroupFrame_UpdateLayout() hit('GroupFrame_UpdateLayout') end
function GroupFrame_Toggle()
    hit('GroupFrame_Toggle')
    if GROUP_ENABLED == '1' then
        for _, e in ipairs(GROUP_EVENTS) do GroupFrame:RegisterEvent(e) end
        GroupFrame:Show(); GroupFrame_Update()
    else
        GroupFrame:UnregisterAllEvents(); GroupFrame:Hide(); ShowPartyFrame()
    end
end
function GroupFrame_OnEvent() hit('GroupFrame:' .. event); if event == 'PLAYER_ENTERING_WORLD' then GroupFrame_Toggle() end end
GroupFrame:SetScript('OnEvent', function() GroupFrame_OnEvent() end)

-- Reading back.
function btn(g, k) return _G['RaidFramesG' .. g .. 'M' .. k] end
function shown(g, k) local b = btn(g, k); return b and b:IsShown() and b.nameText.text or nil end
function grid() return RaidFramesMain end
function unitsOf(e) local u = grid().units[e]; return u and table.concat(u, ',') or (grid().events[e] and 'all') end
function iconsOf(b)
    local out = {}
    for _, icon in ipairs(b.icons) do if icon:IsShown() then out[#out + 1] = icon.path .. '@' .. icon.size end end
    return table.concat(out, ' ')
end
function listening(w)
    local out = {}
    for e in pairs(w.events) do out[#out + 1] = e end
    table.sort(out)
    return table.concat(out, ',')
end
R = nil

-- Garbage: the kit's own widget methods that build a table per call (points,
-- colours, unit lists) made to reuse theirs, so only the addon's garbage counts.
function quietKit()
    local function color(field)
        return function(self, r, g, b, a)
            local c = self[field] or {}
            self[field] = c
            c[1], c[2], c[3], c[4] = r, g, b, a
        end
    end
    Widget.SetVertexColor, Widget.SetTextColor = color('color'), color('color')
    Widget.SetBackdropBorderColor = color('borderColor')
    function Widget:ClearAllPoints() for i = #self.points, 1, -1 do self.points[i] = nil end end
    function Widget:SetPoint(...)
        self.spare = self.spare or {}
        local n = #self.points + 1
        local p = self.spare[n] or {}
        self.spare[n] = p
        for i = 1, 6 do p[i] = (select(i, ...)) end
        self.points[n] = p
    end
    local plain = Widget.RegisterEvent
    function Widget:RegisterUnitEvent(e, ...)
        self.unitSpare = self.unitSpare or {}
        local units = self.unitSpare[e] or {}
        self.unitSpare[e] = units
        local n = 0
        for i = 1, select('#', ...) do
            local u = select(i, ...)
            if type(u) == 'string' then n = n + 1; units[n] = string.lower(u) end
        end
        for i = #units, n + 1, -1 do units[i] = nil end
        plain(self, e)
        if n > 0 then self.units[e] = units end
        return 1
    end
    function Widget:UnregisterAllEvents()
        for e in pairs(self.events) do self.events[e] = nil end
        for e in pairs(self.units) do self.units[e] = nil end
    end
    -- Next-frame timers in a list that keeps its slots (the client's are not addon Lua).
    local after, run, queue, queued = C_Timer.After, runTimers, {}, 0
    C_Timer.After = function(seconds, fn)
        if seconds ~= 0 then return after(seconds, fn) end
        queued = queued + 1
        queue[queued] = fn
    end
    function runTimers(...)
        local i = 1
        while i <= queued do
            local fn = queue[i]
            queue[i], i = nil, i + 1
            fn()
        end
        queued = 0
        return run(...)
    end
end
-- The bytes of garbage `fn` makes a run, over `times` runs after one to warm up.
-- The collection comes before the warm run: after one, lupa's Lua 5.1 has a table
-- whose key went nil build its slots anew at the next insert (a dead key; the game's
-- 5.0 keeps the key), a cost of the collection, not of each run. Two series of runs,
-- the smaller counted: a one-off of the test VM in one of them (1.2 KB once, when
-- the kit's timer code changed its layout, 2026-12-08) is not garbage per run, and
-- garbage per run shows in both.
function garbage(fn, times)
    times = times or 10
    collectgarbage('collect')
    collectgarbage('stop')
    fn()
    local a = collectgarbage('count')
    for _ = 1, times do fn() end
    local b = collectgarbage('count')
    for _ = 1, times do fn() end
    local made = math.min(b - a, collectgarbage('count') - b)
    collectgarbage('restart')
    return math.floor(made * 1024 / times + 0.5)
end
-- The same with a collection before every run, as the game collects between frames:
-- a string made again each run counts here (garbage keeps it alive for the next one).
-- `this` stays a value, so the kit's own event calls leave no global to build again.
function strictGarbage(fn, times)
    times = times or 10
    this = this or false
    fn()
    local made = 0
    for _ = 1, times do
        collectgarbage('collect'); collectgarbage('stop')
        local before = collectgarbage('count')
        fn()
        made = made + collectgarbage('count') - before
        collectgarbage('restart')
    end
    return math.floor(made * 1024 / times + 0.5)
end
'''

GLOBALS = ("RaidFramesDB", "RaidFramesMain", "RaidFrames_Minimap", "SLASH_RAIDFRAMES1", "SLASH_RAIDFRAMES2",
           "GroupFrame_Toggle", "GroupFrame_Update", "GroupFrame_UpdateLayout")


def load(saved="", setup="", world=True):
    """The addon over `saved` (Lua that sets RaidFramesDB), as the player
    Claude logs in solo; with `world`, the login events have fired and their
    roster pass has run."""
    lua = wowkit.runtime()
    lua.execute(MOCK)
    lua.execute("member('player', 'Claude', 'ROGUE')")
    lua.execute(setup)
    wowkit.load_addon(lua, ROOT, "RaidFrames", saved=saved or None)
    lua.execute("R = __addon_ns")
    if world:
        lua.execute('fire("VARIABLES_LOADED") fire("PLAYER_ENTERING_WORLD") runTimers()')
    return lua


def in_party(saved="", setup=""):
    """Claude with Ann and Bob in a party, all in range."""
    lua = load(saved, setup)
    lua.execute("inRange.party1, inRange.party2 = true, true; joinParty('Ann', 'Bob')")
    return lua


def in_raid(lua, groups):
    """A raid: `groups` is a list of (name, class, group); member i is raid<i>."""
    rows = ", ".join("{%r, %r, %d}" % g for g in groups)
    lua.execute("""
        raid = {}
        for i, r in ipairs({ %s }) do
            member('raid' .. i, r[1], r[2]); raid[i] = { group = r[3] }; inRange['raid' .. i] = true
        end
        members.raid1 = members.player; members.player.name = 'Claude'
        fire('GROUP_ROSTER_UPDATE'); runTimers()
    """ % rows)
    return lua
