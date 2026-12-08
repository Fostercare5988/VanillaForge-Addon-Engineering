"""The game's Lua for the regression tests: a lupa Lua 5.1 runtime shaped like
WoW 1.12.1 with ClassicAPI loaded.

Every suite builds its runtime with this module (`from wowlua import LuaRuntime`),
never with `lupa.lua51` directly, so a test cannot pass on Lua the game does not
have. lupa is stock 5.1 with the 5.0 compatibility switches on (`arg`,
`table.getn`, `string.gfind`, `math.mod`), which is close to the game; the
differences that change results are fixed here:

* The base library. Blizzard's is the stock 5.0 set minus `dofile`, `loadfile`
  and `require`, plus `date` and `time`; only the base, string, table and math
  libraries are opened, so there is no `os`, `io`, `debug` or `package`
  (.private/upstream/classicapi/docs/BlizzardScriptAPI.md section 3).
  `coroutine` and `difftime` are ClassicAPI backports (docs/api/Lua.md).
* `string.gsub`. A replacement function that returns anything but a string or a
  number removes the match, `nil` and `false` included; stock 5.1 keeps it
  (docs/api/Lua.md, "string.gsub replacements"). The global `gsub` and `s:gsub` are the
  same function.
* `table.setn` and `table.getn`. 5.1 throws on `setn`; the game keeps it, and
  `getn` answers an explicit numeric `t.n` first, then the stored size
  (docs/api/Lua.md, Stale table lengths). A stored size whose last slot is empty is
  healed to a border; a stored size of 0 stays 0.
* `table.insert` and `table.remove` count with `getn` and store the new size,
  as Lua 5.0 does; `#` reads a border and ignores the stored size. So a list
  grown with `t[#t + 1]` and shrunk with `table.remove` stops shrinking once
  the stored size reaches 0: `table.remove` then does nothing. Seen in play in
  Mail, 2026-11-17 (MailTrace); KNOWN_PATTERNS KP-65.
* `ipairs`. Lua 5.0's luaB_ipairs has two forms: with one argument the
  `for` loop's, with a second argument (even nil) one step, returning
  `n + 1, t[n + 1]`. So `for _, v in ipairs(f())` breaks when `f` returns two
  values: the loop gets a number as its function ("attempt to call a number
  value"). Seen in play in GearRack, 2026-11-18 (`ipairs(GR.Sets())`).
* The short global aliases. Upstream does not list them (they come from an
  embedded chunk, BlizzardScriptAPI.md section 3), so only aliases FrameXML
  calls as globals are given, plus ClassicAPI's documented `wipe`, `strmatch`
  and `gmatch`. Trigonometry aliases are left out on purpose: the game's take
  degrees.
* Garbage. `garbage(fn [, times])` gives the bytes one run of `fn` makes, the
  collector stopped, with the game's vararg tables counted and lupa's left out
  (the meter at the top of PRELUDE); `strictGarbage` collects before each run.
  A garbage test asserts on it, never on `collectgarbage("count")` with the
  collector running.

Not modelled: ClassicAPI's table-length healing (docs/api/Lua.md, Stale table
lengths) and the engine's widgets and events (wowkit.py has the shared widget
model). A suite still mocks every game function it calls.
"""
from lupa import lua51

PRELUDE = r'''
-- The garbage meter: the bytes a function makes as the game's Lua would. The
-- collector is stopped while it runs, so every byte made is counted (a collection
-- in the middle would hide garbage). Two differences from 5.1 are put right per
-- call of an addon function (a chunk named "@file", as the loader names them):
-- the game makes a table for the varargs of a function that reads its `...`
-- (ClassicAPI docs/api/Lua.md, "A call to a function that reads its `...`";
-- KNOWN_PATTERNS KP-58), which 5.1 does not, so one is added; and lupa's 5.0
-- compatibility makes an `arg` table for a function that declares `...` and never
-- reads it, which the game does not, so that one is taken off. A function that
-- reads the 5.0 `arg` table counts as not reading it (none of ours does: linter A4).
-- `kitGarbage` is the bytes the test model made where the engine makes none
-- (wowkit's SetFormattedText text, counted with `kitCount()`); the meter leaves
-- them out.
kitGarbage = 0
do
    local count, dump, byte, getinfo, getlocal, sethook = collectgarbage, string.dump, string.byte,
        debug.getinfo, debug.getlocal, debug.sethook
    local OP_VARARG = 37 -- Lua 5.1 lopcodes.h; the opcode is an instruction's low 6 bits
    local function int(s, at)
        local a, b, c, d = byte(s, at, at + 3)
        return a + b * 256 + c * 65536 + d * 16777216
    end
    -- "game": reads its `...`; a number: lupa's arg table is that local; false: neither.
    local kinds = setmetatable({}, { __mode = "k" })
    local function kind(f)
        local ok, s = pcall(dump, f)
        if not ok or byte(s, 13 + byte(s, 9)) ~= 64 then return false end -- a C function or not an addon's
        local at = 13 + byte(s, 9) + int(s, 13) + 8 -- past the header, the source and two line numbers
        local params, vararg = byte(s, at + 1), byte(s, at + 2)
        if vararg == 0 then return false end
        local n = int(s, at + 4)
        for i = 0, n - 1 do
            if byte(s, at + 8 + i * 4) % 64 == OP_VARARG then return "game" end
        end
        return vararg >= 4 and params + 1 or false -- VARARG_NEEDSARG
    end
    local sized = {} -- lupa's arg table for n varargs, in bytes
    local function needs(...) end
    local function argBytes(n)
        if not sized[n] then
            local list = {}
            for i = 1, n do list[i] = i end
            local before = count("count")
            needs(unpack(list, 1, n))
            sized[n] = (count("count") - before) * 1024
        end
        return sized[n]
    end
    local hookKB, lupaBytes, tables = 0, 0, 0
    local function hook()
        local k = count("count")
        local f = getinfo(2, "f").func
        local kd = kinds[f]
        if kd == nil then kd = kind(f); kinds[f] = kd end
        if kd == "game" then
            tables = tables + 1
        elseif kd then
            local _, list = getlocal(2, kd)
            lupaBytes = lupaBytes + argBytes(type(list) == "table" and list.n or 0)
        end
        hookKB = hookKB + count("count") - k
    end
    -- Lua memory in KB without the meter's own bytes: the kit counts its
    -- `kitGarbage` with this.
    function kitCount() return count("count") - hookKB end
    -- The bytes `fn` makes, as the game would; the collector must be stopped.
    local function made(fn)
        argBytes(0)
        local kit = kitGarbage
        sethook(hook, "c")
        local before = count("count")
        hookKB, lupaBytes, tables = 0, 0, 0
        fn()
        local after = count("count")
        local hooked, lupa, made = hookKB, lupaBytes, tables -- before the hook sees sethook's call
        sethook()
        return (after - before - hooked) * 1024 - lupa + made * argBytes(0) - (kitGarbage - kit)
    end
    -- The bytes of garbage `fn` makes a run, over `times` runs after one to warm up.
    -- The collection comes before the warm run: after one, 5.1 has a table whose
    -- key went nil build its slots anew at the next insert (a dead key; the game's
    -- 5.0 keeps the key), a cost of the collection, not of each run. Two series of
    -- runs, the smaller counted: a one-off of the test VM in one of them (1.2 KB
    -- once, when the kit's timer code changed its layout, 2026-12-08) is not
    -- garbage per run, and garbage per run shows in both.
    function garbage(fn, times)
        times = times or 10
        local series = function() for _ = 1, times do fn() end end
        count("collect")
        count("stop")
        fn()
        local a = made(series)
        local b = made(series)
        count("restart")
        local bytes = a < b and a or b
        return math.floor(bytes / times + 0.5)
    end
    -- The same with a collection before every run, as the game collects between
    -- frames: a string made again each run counts here (in `garbage` the last run's
    -- copy is still alive and the new one is found, not made). `this` stays a
    -- value, so the kit's own event calls leave no global to build again.
    function strictGarbage(fn, times)
        times = times or 10
        this = this or false
        fn()
        local bytes = 0
        for _ = 1, times do
            count("collect")
            count("stop")
            bytes = bytes + made(fn)
            count("restart")
        end
        return math.floor(bytes / times + 0.5)
    end
end

date, time, difftime = os.date, os.time, os.difftime
os, io, debug, package = nil, nil, nil, nil
require, module, dofile, loadfile = nil, nil, nil, nil

do
    -- One wrapper made once, the replacement functions on a stack (a gsub may run
    -- inside another's replacement): a closure per call would be the model's garbage.
    local stock, current, depth = string.gsub, {}, 0
    local function replace(...)
        local v = current[depth](...)
        local kind = type(v)
        if kind == "string" or kind == "number" then return v end
        return ""
    end
    local function done(ok, ...)
        current[depth], depth = nil, depth - 1
        if not ok then error((...), 0) end
        return ...
    end
    function string.gsub(s, pattern, repl, n)
        if type(repl) ~= "function" then return stock(s, pattern, repl, n) end
        depth = depth + 1
        current[depth] = repl
        return done(pcall(stock, s, pattern, replace, n))
    end
end

function table.wipe(t)
    for k in pairs(t) do t[k] = nil end
    return t
end

do
    local sizes, length = setmetatable({}, { __mode = "k" }), table.getn
    function table.setn(t, n) sizes[t] = n end
    function table.getn(t)
        local n = rawget(t, "n")
        if type(n) == "number" then return n end
        local stored = sizes[t]
        if stored == nil then return length(t) end
        if stored > 0 and rawget(t, stored) == nil then return length(t) end -- ClassicAPI's healing
        return stored
    end
    local getn = table.getn
    local function setn(t, n) -- luaL_setn: an explicit numeric t.n, else the stored size
        if type(rawget(t, "n")) == "number" then rawset(t, "n", n) else sizes[t] = n end
    end
    -- Lua 5.0's ltablib.c, luaB_tinsert and luaB_tremove.
    function table.insert(t, ...)
        local n = getn(t) + 1
        local pos, value
        if select("#", ...) == 1 then
            pos, value = n, ...
        else
            pos, value = ...
            if pos > n then n = pos end
        end
        setn(t, n)
        for i = n - 1, pos, -1 do rawset(t, i + 1, rawget(t, i)) end
        rawset(t, pos, value)
    end
    function table.remove(t, pos)
        local n = getn(t)
        pos = pos or n
        if n <= 0 then return end
        setn(t, n - 1)
        local value = rawget(t, pos)
        for i = pos, n - 1 do rawset(t, i, rawget(t, i + 1)) end
        rawset(t, n, nil)
        return value
    end
end

do -- Lua 5.0's luaB_ipairs: a second argument makes it the one-step form.
    local loop = ipairs
    function ipairs(t, ...)
        if select("#", ...) == 0 then return loop(t) end
        local n = (tonumber((...)) or 0) + 1
        return n, rawget(t, n)
    end
end

function getglobal(name) return _G[name] end
function setglobal(name, value) _G[name] = value end

wipe = table.wipe
tinsert, tremove, getn = table.insert, table.remove, table.getn
strfind, strsub, strlen = string.find, string.sub, string.len
strlower, strupper, format, gsub = string.lower, string.upper, string.format, string.gsub
strmatch, gmatch = string.match, string.gmatch
floor, ceil, abs, sqrt, random = math.floor, math.ceil, math.abs, math.sqrt, math.random
max, min, mod = math.max, math.min, math.mod
'''


class LuaRuntime(lua51.LuaRuntime):
    """lupa's LuaRuntime with the game's library. Tuples unpack by default."""

    def __new__(cls, *args, **kwargs):
        kwargs.setdefault("unpack_returned_tuples", True)
        return super().__new__(cls, *args, **kwargs)

    def __init__(self, *args, **kwargs):
        self.execute(PRELUDE)
