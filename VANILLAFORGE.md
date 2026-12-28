# VanillaForge

**Goal:** build and modernize World of Warcraft 1.12.1 addons that are lean,
clean and modern: at least as good as the best modern addon that does the same
job. They take their data and events from the client's extension DLLs, do as
little work per frame as possible, and are correct for the server they are
played on.

This file is the whole working contract. Everything else here is reference
material: search it for the question at hand, never read it whole.

## How we think

We audit, clean, refactor, improve, develop and maintain. The work is not done
when the code runs; it is done when nothing in it can be done better. An audit
does not end with a list: it ends with the fixes made, checked and pushed.

- **Every line earns its place.** Deleting is the best fix. Code nobody uses,
  code for things that do not exist, and options nobody turns on are holes.
- **The DLLs first.** When a DLL does it, ours goes. Ask the docs before
  writing a line, and again when reading old code: they grow every release.
- **A copy goes stale.** What the game, a DLL or its docs already hold is read
  there, not kept again. NamPower 5.0 threw out its copies and caches of client
  state: 14,005 lines became 8,561, and the bugs the copies caused went with them.
- **Low coupling, high cohesion.** Each addon owns its data; each module does
  one job. Every connection between addons is visible, narrow and deliberate.
  A hidden connection is a hole.
- **Old is a question, not a verdict.** Most of this code is from 2006. Working
  code still gets asked: why is this here, is there a better way now (a DLL, an
  event, a smaller design)? When there is, replace it. "It works" is not a reason
  to keep it; "players rely on it" is, and that means behaviour and settings,
  not the lines that produce them.
- **Today's best is the yardstick, not 2006.** Asking "what is wrong with these
  lines?" finds only what the old design allows; modern calls in an old shape
  pass it. Ask "how would this be built today?" and compare with a modern addon
  doing the same job (Classic Era or later: GearRack's are ItemRack Classic and
  TrinketMenu). That finds the design holes: what it stores, what it waits for,
  how its files split the work.
- **Wonder.** Read the players' settings, the error log and the stutter report.
  The best findings come from asking what is really used and what really costs.
- **Evidence beats memory.** The docs and the game's own record (`/err`,
  `/lag`) decide; a guess is marked as one until the game confirms it.

## 1. Know the target before writing code

An addon runs on three layers. Each answers different questions and has its
own source of truth:

| Layer | Decides | Source of truth |
| --- | --- | --- |
| **Client engine:** WoW 1.12.1, build 5875, Interface 11200 | Lua syntax, widgets, FrameXML, handler conventions | [ENGINE_REFERENCE.md](ENGINE_REFERENCE.md); native FrameXML via `tools/extract_framexml.py` |
| **Extension DLLs:** ClassicAPI, SuperWoW, NamPower, UnitXP SP3 (pinned in [UPSTREAM_VERSIONS.json](UPSTREAM_VERSIONS.json)) | Which functions, events and arguments exist | The maintainers' docs in `.private/upstream/` (`python -B tools/fetch_upstream_docs.py`), then [CLASSICAPI_MASTER_REFERENCE.md](CLASSICAPI_MASTER_REFERENCE.md) and [ENGINE_REFERENCE.md](ENGINE_REFERENCE.md) |
| **Server:** the active profile in [servers/](servers/) | Game data: spell and item IDs, durations, cooldowns, talents, battleground rules, custom content | The sources listed in that server's profile, then in-game checks |

Rules, in order of importance:

1. **Know the server first.** The workspace `CLAUDE.md` names the active server
   profile. If none is named, ask. Never assume a server.
2. **Game data comes only from the active server's sources.** Never take IDs,
   durations, cooldowns, ranks, talent numbers or battleground rules from
   Blizzard Classic (Classic Era, Season of Discovery, Hardcore, Retail),
   Wowhead, other private servers (Turtle WoW and the like) or memory. Servers
   change spells, items and rules; a matching name or icon proves nothing. If
   the profile's sources do not have it, write `-- UNVERIFIED: test in game`
   and give a one-line check, such as `/run print(GetSpellInfo(12345))`. What a
   spell is and does is in the client's own table: `tools/spells.py` reads it.
3. **Prefer reading data at runtime over hardcoding it.** Ask the client and DLLs
   for names, IDs and durations where an API gives them (spell info, aura data,
   NamPower spell events with IDs). When a table is unavoidable, cite its source
   in a comment.
4. **APIs come only from the DLL docs and these references.** Blizzard's modern
   API documentation (warcraft.wiki.gg, the Classic API) describes a different
   client: the same function name can take other arguments or behave
   differently here. Never invent a function, event, argument or return value;
   grep the docs for the exact name first. If it is not documented, say so and
   mark it unverified. The linter does the grep too: a function or an event
   that is in no DLL doc, not in the client and not the addon's own is an
   error (rules K1 and K2, `tools/known_api.py`). It proves the name, not the
   arguments.
5. **Treat the DLLs as installed.** Do not inspect, hash or verify them, nor
   verify the client installation; the user says when one changes. Never remind
   the user to update them: it is done before you hear of it (2026-12-27). Reading the
   client is fine: extracting FrameXML, reading WoW.exe for what the engine
   does (read only, never patched; the user's word, 2026-12-13), and reading
   config and log files when the user asks for help with performance or
   graphics.

The client and the server are English only: no localization, locale tables or
`GetLocale()` branches. Modernizing an addon removes its locale layer.

Lua is 5.0 with ClassicAPI's 5.1 backports: `#t`, `...`, `select`, `%`,
`string.match`/`gmatch`, string methods, `table.wipe`. Write them, never the 5.0
forms they replace: `%` not `mod`, `gmatch` not `gfind`, `#s` not `string.len`,
`...` not `unpack(arg)` (linter rule A4). `#` is not `table.getn`; leave
`table.getn` where code relies on it. Handlers get positional arguments,
`(self, event, ...)` for OnEvent and `(self, ...)` for the rest, in Lua and in
XML bodies: ClassicAPI turns them on by default (`docs/api/Frame.md`,
`SetModernScriptArgs`; no installed addon turns them off, 2026-12-13). The
`this` and `arg1`... globals are the 1.12 forms they replace: code reads
`self` and named arguments (every maintained addon does, 2026-12-16; hole finder
`this-global`). `this` stays only where stock 1.12 code reads it or passes no
`self` (ENGINE_REFERENCE, "What still gets no `self`"), marked
`-- vanillaforge-ignore: this-global (why)`. Details: ClassicAPI's
`docs/api/Lua.md`.

## 2. How the addons are written

- **Use the DLLs.** Structured events, GUIDs and the `C_` APIs beat tooltip
  scraping, combat-log text parsing, name matching, target swapping and polling.
  Pick the provider by verified behaviour and cost, not by habit. ClassicAPI's
  always-loaded Lua library counts as the DLL too: retail's `Mixin`, frame and
  object pools, `ScrollBox` and `DataProvider`, `MenuUtil`, `EventRegistry`,
  `CallbackRegistryMixin` and `FormattingUtil` (its README, "Bundled addon";
  the code is `src/embed/AddOns/!!!ClassicAPI/` in its checkout). A hand-made
  pool, list or menu is a question, as a hand-made API call is.
- **Start from a modern addon, not the 2006 one.** ClassicAPI aims to run
  Classic Era addons "with little or no change" (its README), so a modern addon
  that does the job is the design to build towards, and its code may be ported
  when its license allows (no credit lines in our addons: user's order, 2026-11-18).
  A new addon starts by looking for one. It was still written for another client:
  every function, event, argument and widget method it calls must be in the DLL
  docs (§1 rule 4), its Lua must run on 5.0 with the backports, its game data
  (spell and item IDs, durations, talent tables) is Classic Era's and is never
  taken over (§1 rule 2), and its locale layer, libraries and settings panel go
  (its options become a Settings window page, below).
- **Events and timers, not OnUpdate,** except for animation and dragging.
  Work that runs while nothing changes is a hole even when it measures cheap:
  wake on the event, or at the moment something will next change (a label's
  next text, a cooldown's end), and sleep otherwise.
  Coalesce bursts into one refresh per frame. Skip UI writes that change nothing.
  Avoid allocations in hot paths (combat, auras, health, nameplates, bags).
- **Never block a frame.** Big scans and rebuilds are split across frames in
  small, time-limited batches.
- **No dead weight.** No stock-client fallbacks, compatibility libraries or
  locale layers. In the code you touch, remove displaced helpers, dead branches
  and options that do nothing.
- **Retire features completely:** code, option, default, slash command and docs
  together, and clear the old saved setting: one sweep at load clears every saved
  key nothing owns, so the retired key needs no line of its own (KNOWN_PATTERNS
  KP-64).
- **Learn the server's numbers instead of assuming them.** A duration or rule the
  server decides (capture times, respawns, invite windows, cooldowns) is either
  verified against the server profile, or measured from events in play and
  saved, like AutoPVP's flag spots. A value that is still a guess looks like
  one to the player (AutoPVP's `~`), and it stops looking like a guess as soon
  as evidence arrives.
- **Fix the kind, not just the case.** After finding a problem, search the whole
  addon by pattern for others of the same kind, not only the path where it
  showed or was measured, and fix them all.
- **Keep what players rely on.** Keep behaviour players notice and their
  SavedVariables, or migrate or clear them on purpose. The code itself is not
  protected: rewrite old working code when the result is leaner, clearer or
  cheaper, and say in the report what players will notice.
- **Own your state.** Asynchronous work tracks its current request and ignores
  stale callbacks. Each addon owns its own data; integrations with other addons
  check availability and use narrow public functions.
- **Settings:** a new or rebuilt addon has no settings window of its own. Its
  options are a page that ClassicAPI's Settings window draws
  ([CLASSICAPI_MASTER_REFERENCE.md](CLASSICAPI_MASTER_REFERENCE.md#settings-window)),
  and its slash command opens that page. Every option needs a real player
  benefit. Player text is short and factual, with no developer jargon.
- Recurring hazards and their fixes are in [KNOWN_PATTERNS.md](KNOWN_PATTERNS.md).

## 3. Measure in game

Static checks cannot see frame time, so evidence from the game decides
performance questions. The `!ErrorLog` addon
([Fostercare5988/ErrorLog](https://github.com/Fostercare5988/ErrorLog)) is the
measuring tool:

- `/err` lists every Lua error with its stack, zone and count.
- `/lag on` starts the stutter profiler (it reloads the UI), `/lag` shows the
  report, `/lag clear` starts fresh, `/lag off` stops it.
- The report gives, for every frame over 100 ms, how much of it was addon code
  and which addon and line; garbage collections, whether they hit a stutter and
  inside which addon they started; Lua memory; and each addon's CPU and new Lua
  memory per second (the addons that make the most memory bring collections on).
  The CPU is the game's own count (ClassicAPI's `C_AddOnProfiler`), always on:
  even with the profiler off, `/lag` shows each addon's longest frame and its
  frames of 100 ms or more since the game started (saved as `addons` and `game`).
  The profiler times the game's own UI scripts too, as "FrameXML". It times
  OnEvent, OnUpdate, OnShow, OnHide, OnClick and OnSizeChanged; time in any other
  script, or in the engine, shows as "longest pause, no script running". A stutter
  that showed a Settings page names it ("Settings page shown", and ", page ..." on
  the slow call), with ", first time" at its first showing since the UI loaded.
- The data is saved in `WTF\Account\<account>\SavedVariables\!ErrorLog.lua` on
  `/reload` or logout, so it can be read directly.

A stutter with almost no addon time is the engine (model loading, shader
compiles, drawing), not addon code. Fix measured problems first.

**No in-game checklists.** The player reports what goes wrong: errors in
`/err`, stutters in `/lag`, things that look wrong (user's order, 2026-11-14).
Audits and reports write no "In-game checks" lists, and an open game check is
not work. A guess in the code is still marked `-- UNVERIFIED:` (§1 rule 2), and
the stutter report and error log are read at the start of every audit. When the
player reports a fault that the files cannot explain, ask for one `/run` line that
prints the deciding value: that is evidence, not a checklist
(`GetBindingAction("F", true)` found ActionBars' missing key override,
2026-11-17).

## 4. Audit: find the holes, then close them

Start every audit with the hole finder; it reads the addon next to all the
others, the game's own code, the DLL docs and every character's saved settings:

```text
python -B tools/find_holes.py "<addon folder>"
```

It needs `python -B tools/fetch_upstream_docs.py` and
`python -B tools/extract_framexml.py --client "<client>" --all` once. Its
findings are leads; read the code before acting. So are earlier audits: what
they kept, and why, is asked again, not inherited (Tweaks' Vendor Values
was kept for a reason the docs contradict). Each reason an audit keeps something
cites its evidence (a doc section, a FrameXML file:line, a measurement), so the
next audit checks it instead of trusting it. Then answer every question
below, in this order, and write the answers in `.private/audit-<Addon>-<date>.md`:

1. **How would it be built today?** Compare with the addon's reference addons
   (named in its `CLAUDE.md`; when none is, find the most used modern addon for
   the job on CurseForge or GitHub, write it there and name it in the report;
   ask the user only when nothing fits): what each saves
   per item, set and character, which events it listens to, when it wakes, how
   its files split the work, what players can do with it. Every gap is a
   finding, and so is anything ours does that it does not need. Of each saved
   record: does it tell apart what the player can (two copies of one item, two
   ranks of one spell), and is it true? Hold the characters' saved files against
   what the characters have: Bags' code read well while it saved every one of them
   with 0 gold and no bags (2026-12-16).
2. **What is unused?** Files, functions, images, options no character turns on,
   saved settings no code reads.
3. **What does a DLL, or the game itself, do or keep now?** Search the docs, the
   FrameXML and ClassicAPI's Lua library (§2) for the job, not just the name.
   Our own version of it goes, and so does a cache of a value that can be read.
   Add each new find to [tools/replacements.json](tools/replacements.json). Ask
   it of every `-- GAP:` the hole finder lists: a gap a DLL now covers is deleted;
   one still open stays marked until a release covers it (`upgrade_dll.py` names
   it). We write no requests or issues to the DLL maintainers (user's order,
   2026-12-13).
4. **What reaches into another addon?** Globals read across addons, aliases,
   shared tables, the game's own lists (`UISpecialFrames`, KNOWN_PATTERNS KP-65).
   Make each connection visible and narrow, or remove it.
5. **What is old or stale?** Code for other clients or missing libraries,
   "unverified" notes the docs now cover, old migrations, version drift.
6. **What runs while nothing changes?** Every repeating timer and OnUpdate (the
   hole finder lists them): what does it wait for, and does it stop when nothing
   will change? Cheap is not a reason to keep one: fix the shape, then the cost
   (§2). The game's own code counts too where the addon takes its frames over:
   the hole finder lists the FrameXML OnUpdates on frames the addon touches
   (Tweaks' 72 action buttons, 2026-11-13). Also garbage built on hot
   paths (Lua 5.0 collects in one full pass).
7. **What do players see and use?** Their settings, errors and stutters; what is
   confusing in the settings window. An option every character leaves alone, or
   that has no reason to be off, becomes permanent: retire it (§2).
8. **What is just old?** The 2006 habits: `getglobal` and name concatenation per
   call, handlers that decode `this` or `arg1` by type, wrapped `Set*` methods
   where a script event exists, fallbacks for things that always exist, two files
   doing one job or one file doing several, two routines doing one job, the same
   work repeated per slot or per event, tables built per call, a settings window
   of the addon's own (its options move to ClassicAPI's Settings window).
9. **Of each finding: is it a kind?** Search the whole addon by pattern for the
   rest of that kind (§2). And of each rule that sorts spells: run it on the
   server's whole table (`tools/spells.py`, KNOWN_PATTERNS KP-68). Each
   `UNVERIFIED` note is asked again too: the client's tables, ClassicAPI's source
   and WoW.exe answer many without a game.

Each fix uncovers more: ask questions 2, 3 and 8 again after the fixes, until a pass
finds nothing.

Then fix everything the audit found, in one pass of coherent batches: the
bugs, the old code, the options that should not exist, the settings window. Each
batch ends with the checks in §5; commit and push it. Stop to ask only when a
fix needs something the DLLs cannot do (say so and offer the options), or would
take away something players rely on.

## 5. Before calling it done

1. From the VanillaForge folder, lint the addon:

   ```text
   python -B tools/lint.py <Addon>
   ```

   Lint warnings are hints, not orders, but read them all (A5 catches string escapes
   Lua 5.0 drops). Errors are orders, rules K1 and K2 too: an unknown function or
   event is fixed, or the line that calls into another addon is marked
   `-- vanillaforge-ignore: K1`.
2. **The game is the test.** Nothing here copies how the game or a DLL behaves
   to run an addon against: that copy went stale with every release, took 82 %
   of VanillaForge's changes, and passed while Mail's Open All stuck in play
   (the suites and their game model were deleted, user's order, 2026-12-13).
   Before a change the docs decide: walk it through the events in their order,
   A then B then A, and the odd cases (an aura with no icon, a missing saved
   key, empty bags, no target, a first login rather than a `/reload`). After it
   the game decides: `/err`, `/lag` and what the player reports (§3).
3. A change to VanillaForge itself (a tool) runs the tools' tests and lints
   every maintained addon: `python -B -m unittest discover -s tests -p "test_*.py"`
   and `python -B tools/lint.py --all`. A tool change that skipped its tests left
   CI red for three days (2026-11-22 to 11-25).
4. Keep each file's line endings (several addons use CRLF). Patch addon files with
   [tools/addon_edit.py](tools/addon_edit.py): it keeps the endings and the
   backslashes of Lua paths (the `@@` placeholder writes two, KNOWN_PATTERNS KP-60;
   `@/` writes one, for a TOC line or an XML file path).
5. Report what changed, the checks and what players will notice; say so when a
   change rests on a guess.
6. Git: run `git fetch` and `git status` before editing: a session in the cloud pushes to
   these repos too (2026-12-28: twelve addons were behind, and some fixes were made
   twice). Commit each coherent step after its
   checks pass. Name the files you commit (`git add <paths>`), never `git add -A`
   or `.`: another session may be working in the same folder (an AutoLazy
   session's tests went into a ActionBars commit, 2026-11-18). A rejected
   push means pull and rebase. Push every commit after its checks pass (user's standing order, 2026-11-01).
   Force-push only to take something out of a repo's history when the user asks
   for that: bundle the repo first (`git bundle create ... --all`), push with
   `--force-with-lease`, and say what was rewritten. Never to get past a
   rejected push (user's order, 2026-11-09).

## 6. Where things are

| Need | Where |
| --- | --- |
| A DLL function, event or argument | `.private/upstream/`; where to look in ClassicAPI's: [CLASSICAPI_MASTER_REFERENCE.md](CLASSICAPI_MASTER_REFERENCE.md) |
| What the DLL docs do not say; native UI behaviour | [ENGINE_REFERENCE.md](ENGINE_REFERENCE.md) |
| A recurring bug or performance hazard | [KNOWN_PATTERNS.md](KNOWN_PATTERNS.md) |
| Old ways a DLL now does better | [tools/replacements.json](tools/replacements.json), read by `tools/find_holes.py` |
| Server facts and data sources | [servers/](servers/) |
| What a spell is on the server: effects, aura codes, mechanic, cooldown; or every spell with a code | `python -B tools/spells.py <ID or name>`, `--aura 87 --class` |
| The settings style | The Settings window: [CLASSICAPI_MASTER_REFERENCE.md](CLASSICAPI_MASTER_REFERENCE.md#settings-window). |
| Whether a function or event exists | `python -B tools/lint.py <Addon>` (rules K1, K2) |
| DLL versions; is there a newer release? | [UPSTREAM_VERSIONS.json](UPSTREAM_VERSIONS.json), `python -B tools/upgrade_dll.py --check` |
| Patch addon files safely | [tools/addon_edit.py](tools/addon_edit.py) |
| Take a new DLL release | `python -B tools/upgrade_dll.py [component] [--pin]`: what changed, where the addons use it, the pin, leads in every addon, and every `-- GAP:` beside the new headings (first the ones that name an API the release adds). `--next` reads the unreleased branch: what the next release brings, before a spec counts on a gap |
| Take a new client revision | `python -B tools/extract_framexml.py --client "<client>" --all` names the FrameXML files the revision added, changed and dropped, and brings the linter's copy up to date; the revision, WoW.exe's build label and the facts that changed go in the server profile |

## 7. Keeping VanillaForge lean

- One fact lives in one place. Improve an existing entry before adding one.
- Local working files do not pile up: an addon's audit replaces its last one,
  and a finished spec's lasting decisions move into the addon's `CLAUDE.md`.
- DLL versions live only in UPSTREAM_VERSIONS.json, always the latest release.
  Addons check that a DLL is loaded in code (a guard file), never its version,
  and their TOC (no `## Dependencies: !!!ClassicAPI`: the tooltip shows it), README
  and headers name no version, so a release changes no addon file by itself.
- The references hold what the DLL docs do not say. A function list here is a copy.
- Add a known pattern only when a hazard recurs and is not covered already.
- Facts about one addon belong in that addon's `CLAUDE.md`, not here. That file
  stays local: every repo, this one too, ignores `CLAUDE.md`, `AGENTS.md` and
  `.claude/`.
- "Maintained" means one thing in every tool: an installed addon with its own
  `CLAUDE.md` (`tools/workspace.py`).
- Facts about one server belong in its profile. A new server starts from
  [servers/TEMPLATE.md](servers/TEMPLATE.md).

## 8. A new addon

The maintained addons were written new, one at a time, from 2026-11-15 to
2026-11-30. What lasts of that work (the user's answers, what was dropped and
why, the server facts) is in each addon's `CLAUDE.md`. A new addon, or one
written again from scratch, follows these rules. Sections 1 and 2 stay in
force; these rules are added, and win where they disagree:

1. **Empty folder.** The old code is read for what the addon does and for the
   server facts it found; no line of it is copied. A modern addon that does the
   job is the design to build towards, and its code may be ported (§2).
2. **Spec before code.** Nothing is built until the kept and dropped lists are
   approved. Only what is turned on in the saved settings is kept. The spec is
   a local file in `.private/`; at the release its lasting decisions move into
   the addon's `CLAUDE.md`, and the spec goes.
3. **A DLL first, with proof.** The spec maps every job to a DLL call or event
   and names its doc heading.
4. **A job no DLL does** is dropped, or is one small function marked
   `-- GAP: <what a DLL should do>`, so it is deleted in one place when a
   release covers it. Name the API you wish for as the modern client names it
   (`C_Spell.EnableSpellRangeCheck`): ClassicAPI ports those names, and
   `upgrade_dll.py` flags a gap whose named API a release adds.
5. **Each addon stands alone.** No shared library addon; addons talk through
   narrow public functions.
6. **The import is part of the spec.** The spec lists everything the player
   built or placed that the new addon carries over, and how; the one-off import
   script is written with the build and run with `--dry-run` on a copy of the
   real saved files. Nothing the player placed by hand is left out
   without asking.
7. **Switch-over:** back up `WTF\Account`, copy a folder's git-ignored files
   (CLAUDE.md) before removing it or its worktree (`git worktree remove` deletes
   them), and make a fresh login with nothing touched the first check: a first
   login differs from a `/reload`.
8. **Release:** a README with the features, the DLLs it really calls and the
   installation; the release workflow (`.github/workflows/release.yml`, one zip per
   TOC version). A forced push does not start the workflow: run it by hand
   (`gh workflow run release.yml`). When the user restarts the version on a fresh
   history, bundle first and delete the old tags, which the workflow would reuse.

Measured at the first checkpoint (2026-11-17): Tweaks' four rebuilds
are 3,750 lines against 7,844 and make 1.27 KB/s of garbage against 5.66
(0.39 ms/s of CPU against 1.59). The rest followed in the order of `/lag`'s
costs.
