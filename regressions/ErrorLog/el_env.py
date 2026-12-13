"""!ErrorLog 1.0 (written new, 2026-11-30) on the shared game model (wowkit).

The game is modelled as ClassicAPI documents it (docs/api):

* Script binding types (### Script binding types): each script has an intrinsic
  precall, the handler and an intrinsic postcall, run in that order; `SetScript`
  and `GetScript` see the handler only; `HookScript(script, fn, bindingType)`
  adds to a part; an error in one part goes to the error handler and the other
  parts still run (modelled with `securecall`).
* The error handler (`seterrorhandler`, `geterrorhandler`), `securecall`, and
  the error's stack level: `raise(msg, height)` calls the handler as the engine
  does after an error, with `GetErrorCallstackHeight()` answering `height`
  (nil: a direct call). `debugstack(level)` and `debuglocals(level)` name the
  level they were asked for, so a test sees which level was read.
* `_classicapi_GcTagOf`: the owner a test gave a function with `tag(fn, addon)`;
  nil (the game's own code) otherwise. `GetSourceLocation`: a frame's `source`.
* `C_AddOnProfiler`: the metrics a test sets in `metrics[name][metric]` and
  `app[metric]`.
* The clock: `debugprofilestop()` is `ms`; `step(dt)` moves it by dt seconds and
  `spend(ms)` inside a handler makes it slow. Lua memory: `gcinfo()` is `kb,
  threshold`; `alloc(kb)` grows it, `collect(kb)` frees and sets a new
  threshold (Lua 5.0 does after each collection).
* `GetEventCPUUsage()`: its count is every `fire`.
* `HasScript`: OnClick only on buttons; `GetScript` of a script the frame type
  lacks raises, as `HookScript` does (### frame:HookScript).
* `EventRegistry` (ClassicAPI Util/CallbackRegistry.lua): callbacks get their
  owner first; `settingsPage(name)` is a Settings category with that qualified name.

Not proven: what the real client puts in a stack line, an owner or a source
location; whether an OnUpdate with only intrinsic parts keeps running.
"""
from pathlib import Path
import os
import wowkit

ROOT = Path(os.environ["VANILLAFORGE_ADDON_ROOT"])

MOCK = r'''
CLASSIC_API_VERSION = 12401
LE_SCRIPT_BINDING_TYPE_INTRINSIC_PRECALL, LE_SCRIPT_BINDING_TYPE_EXTRINSIC, LE_SCRIPT_BINDING_TYPE_INTRINSIC_POSTCALL = 0, 1, 2

-- The error handler. ClassicAPI's own feeds its window; it must never be called.
classicCalls = 0
local handler = function() classicCalls = classicCalls + 1 end
function seterrorhandler(fn) handler = fn end
function geterrorhandler() return handler end
errorHeight = nil
function GetCallstackHeight() return 20 end
function GetErrorCallstackHeight() return errorHeight end
function debugstack(level) return stackLine or ("stack from level " .. level) end
function debuglocals(level) return "locals at level " .. level end
function raise(msg, height)
    errorHeight = height
    handler(msg)
    errorHeight = nil
end
local function finish(ok, ...)
    if not ok then handler((...)) return end
    return ...
end
function securecall(fn, ...) return finish(pcall(fn, ...)) end

-- Script binding types.
local function compose(w, script)
    local pre, post = w.pre and w.pre[script], w.post and w.post[script]
    w.handlers = w.handlers or {}
    if not (pre or w.handlers[script] or post) then w.scripts[script] = nil return end
    w.scripts[script] = function(...)
        if pre then for _, f in ipairs(pre) do securecall(f, ...) end end
        local h = w.handlers[script]
        if h then securecall(h, ...) end
        if post then for _, f in ipairs(post) do securecall(f, ...) end end
    end
end
function Widget:SetScript(script, f)
    self.handlers = self.handlers or {}
    self.handlers[script] = f
    compose(self, script)
end
-- A script the frame type lacks raises an error (### frame:HookScript, "Doesn't
-- have a ... script"): OnClick is a button's.
local CLICKABLE = { Button = true, CheckButton = true }
function Widget:HasScript(script) return script ~= "OnClick" or CLICKABLE[self.kind] == true end
function Widget:GetScript(script)
    if not self:HasScript(script) then error('Doesn\'t have a "' .. script .. '" script') end
    return self.handlers and self.handlers[script]
end

-- EventRegistry (ClassicAPI Util/CallbackRegistry.lua): a function callback gets its
-- owner first. The Settings window fires Settings.CategoryChanged with the page shown.
EventRegistry = { callbacks = {} }
function EventRegistry:RegisterCallback(event, fn, owner)
    self.callbacks[event] = self.callbacks[event] or {}
    self.callbacks[event][owner] = fn
end
function EventRegistry:TriggerEvent(event, ...)
    for owner, fn in pairs(self.callbacks[event] or {}) do fn(owner, ...) end
end
function settingsPage(name) return { GetQualifiedName = function() return name end } end
function Widget:HookScript(script, f, binding)
    if binding == 0 or binding == 2 then
        local part = binding == 0 and "pre" or "post"
        self[part] = self[part] or {}
        self[part][script] = self[part][script] or {}
        table.insert(self[part][script], f)
        compose(self, script)
        return
    end
    local old = self:GetScript(script)
    self:SetScript(script, old and function(...) old(...); f(...) end or f)
end
function hooks(w) local n = 0 for _, part in ipairs({ "pre", "post" }) do
    for _, list in pairs(w[part] or {}) do n = n + #list end end return n end
function Widget:GetSourceLocation() return self.source end
function Widget:GetDebugName() return self.name or "" end
function Widget:GetStringHeight() return 12 end

tags = {}
function tag(fn, addon) tags[fn] = addon return fn end
function _classicapi_GcTagOf(v) return tags[v] end

function EnumerateFrames(after)
    local i = 0
    if after then for j, w in ipairs(widgets) do if w == after then i = j break end end end
    for j = i + 1, #widgets do
        local k = widgets[j].kind
        if k ~= "Texture" and k ~= "FontString" then return widgets[j] end
    end
end

-- The clock and Lua memory.
ms, kb, threshold = 1000, 20000, 40000
function debugprofilestop() return ms end
function spend(n) ms = ms + n end
function alloc(n) kb = kb + n end
function collect(n) kb = kb - n; threshold = threshold + 1 end
function gcinfo() return kb, threshold end
local kitStep = step
function step(dt) ms = ms + (dt or 0) * 1000; kitStep(dt) end

-- Events fired, for GetEventCPUUsage's count.
fired = 0
local kitFire = fire
function fire(...) fired = fired + 1; kitFire(...) end
function GetEventCPUUsage() return 0, fired end

-- The game's per-addon CPU (### C_AddOnProfiler.GetAddOnMetric).
addons = { "!ErrorLog", "Raid", "Bags" }
metrics, app = {}, { [0] = 8.5, [4] = 310, [9] = 4 }
function GetNumAddOns() return #addons end
function GetAddOnInfo(i) return addons[i] end
C_AddOnProfiler = {
    GetAddOnMetric = function(name, m) return metrics[name] and metrics[name][m] or 0 end,
    GetApplicationMetric = function(m) return app[m] or 0 end,
}

zone, raid, party, combat = "Orgrimmar", 0, 0, nil
function GetRealZoneText() return zone end
function GetNumRaidMembers() return raid end
function GetNumPartyMembers() return party end
-- ClassicAPI State.md: IsInRaid, IsInGroup, GetNumGroupMembers (you included; 0 solo).
function IsInRaid() return GetNumRaidMembers() > 0 end
function IsInGroup() return GetNumRaidMembers() > 0 or GetNumPartyMembers() > 0 end
function GetNumGroupMembers()
    if GetNumRaidMembers() > 0 then return GetNumRaidMembers() end
    return GetNumPartyMembers() > 0 and GetNumPartyMembers() + 1 or 0
end
function UnitAffectingCombat() return combat end
reloads = 0
function ReloadUI() reloads = reloads + 1 end
clipboard = nil
function CopyToClipboard(text, strip)
    if strip then text = string.gsub(string.gsub(text, "|c%x%x%x%x%x%x%x%x", ""), "|r", "") end
    clipboard = text
    return #text
end

-- Another addon's frame: its handler owned by `addon`, made at `source`.
function addonFrame(addon, source, script, fn)
    local f = CreateFrame("Frame")
    f.source = source
    f:SetScript(script or "OnEvent", tag(fn or function() end, addon))
    return f
end
function report() local _, _, body = ErrorLogReport() return body end
'''


def load(saved="", profile=False, setup="", world=True):
    """The addon loaded over `saved` (Lua that sets ErrorLog_DB), with the
    profiler on when `profile`; with `world`, the login events have fired."""
    lua = wowkit.runtime()
    lua.execute(MOCK)
    lua.execute(setup)
    if profile:
        saved = (saved or "ErrorLog_DB = {}") + " ErrorLog_DB.profile = true"
    wowkit.load_addon(lua, ROOT, "!ErrorLog", saved=saved or None)
    lua.execute("EL = __addon_ns; ErrorLogReport = EL.Report")
    if world:
        lua.execute('fire("VARIABLES_LOADED") fire("PLAYER_LOGIN") fire("PLAYER_ENTERING_WORLD") step(0.016)')
    return lua


def walk(lua):
    """Enough ticks for the profiler's walk to pass every frame."""
    lua.execute("for _ = 1, 3 do step(0.016) end")
