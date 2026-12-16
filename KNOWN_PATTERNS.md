# Known patterns

Hazards that came back, each seen in play or in more than one addon, and what to do
instead. What a DLL now does better is in [tools/replacements.json](tools/replacements.json),
which `tools/find_holes.py` reads; what the linter checks is not repeated here.

A new one needs evidence (where and when it was seen) and no older entry with the same
cause. Numbers keep their meaning; the missing ones are retired (most on 2026-12-04:
plain advice, or overtaken by a DLL).

## Settings

Options are a page in ClassicAPI's Settings window
([CLASSICAPI_MASTER_REFERENCE.md](CLASSICAPI_MASTER_REFERENCE.md#settings-window);
VANILLAFORGE.md section 2). A window the Settings window cannot draw (a list editor, a
handle to drag) stays small and plain: hover feedback, native close, Escape and drag, no
polling.

- **KP-44 A switch says what the player gets** ("Hide loot roll messages", not "Clean
  chat") and whether it happens by itself. No DLL, hook or memory talk. Before adding a
  control, look for the setting that already does it.
- **KP-62 Optional controls move fixed text.** A title anchored to the sort button jumped
  when the button was switched off (Bagnon). Anchor fixed text to what is always there,
  shown or not, so every combination of the options holds.

## Events and state

- **KP-11 One event, many frames.** One listener looks up the frame it concerns. A burst
  marks what changed and redraws once; clear the mark before redrawing, so a change during
  the redraw gets its own. Ignoring events for some time after one loses the last of them.
- **KP-33 The GUID is the unit, the name is its label.** For items the same: two copies of
  one item share a link.
- **KP-34 Nameplates are reused.** When a plate gets another unit, drop everything kept
  about the last one.
- **KP-47 Work that takes several events has an owner.** Each event is checked against the
  current request, so a late or double one cannot move a newer request on. What the player
  asked last wins. Check that your own calls cannot fire the event that cancels you (Mail,
  `MAIL_FAILED`), and walk through A, then B, then A.
- **KP-63 Errors caught before the error handler** never reach `/err` with their stack. Use
  `xpcall(func, geterrorhandler())`. A `C_Timer` callback needs no guard. `pcall` with a
  chat line only for code the player wrote.
- **KP-66 Positions read before the client lays frames out.** The client puts a moved,
  named frame back after PLAYER_ENTERING_WORLD of a first login (not of a `/reload`):
  until then `IsUserPlaced` is 1 and `GetLeft`, `GetTop` and `GetCenter` are nil. ActionBars
  did arithmetic on one, stopped, and never set its key overrides (2026-11-17). Check for
  nil, and keep keys, events and layout as separate steps so one error does not stop the
  others. Make every movable named frame while the addon loads, or its place is never saved;
  a frame the client still loses saves its own place (`SetDontSavePosition`; AutoBG's queue
  bars, 2026-11-23).
- **KP-67 A timer that finds itself a little early gives up.** GetTime() reads the clock
  live (ClassicAPI docs/api/Time.md "GetTimeCached()"), so a timer set from an event late in a frame
  can run a few ms short by GetTime(). A callback that checks the clock and returns leaves
  no timer behind: ThreatMeter stopped asking, UnitFrames' buffs stopped flashing and a
  missed cast stop left the bar up (2026-12-05). Know a timer by its request (a count, a
  token, one cancellable handle), not by the clock, and when it is short, wait the rest.

## Cost

- **KP-16 A timer that asks "has it changed?"** GearRack's one-second tick measured nearly
  free and woke 1,800 times for a poison whose label changes 30 times. Now each view says
  when it next changes and one timer sleeps until then (2026-11-13). OnUpdate is for
  animation and dragging. Before removing a poll, check that the events cover every change.
- **KP-17 Hidden work.** Nothing on screen and nothing to keep up to date: stop the timer,
  do not wake it to return. Read everything again when the window opens.
- **KP-18 Writes that change nothing.** Remember the last value where it is written often.
  A property that the game writes too is compared with the live one.
- **KP-19, KP-58 Garbage per call.** Tables, closures and joined strings built on an event
  or a frame. The hidden one: the client's Lua makes a table for every call of a function
  that reads its `...` (ClassicAPI `docs/api/Lua.md`; one that only declares it makes
  none). Nameplates' OnUpdate wrapper made 320 KB/s with 40 plates (2026-10-26). Hot
  handlers and hooks take fixed parameters. A Lua function given to `C_Timer` makes a
  container per call: pass one made once (`C_FunctionContainers.CreateCallback`).
- **KP-51 Say what was measured.** Fewer calls, less garbage and less time are three
  different things, and only the game measures them (`/lag`).
- **KP-57 Searching all frames on a click** makes the click wait, and a timer only moves the
  wait. Search at load, keep a list, let the click read the list.

## Drawing

- **KP-24 Drawn under the bar's own fill.** A texture on `ARTWORK` of a stock StatusBar
  shares the layer of its fill: UnitFrames' energy line showed only on the empty part
  (2026-11-30, now `OVERLAY`). Read the frame's XML first.
- **KP-32 The client recolours its own nameplate bar** on its own updates. A class colour
  goes on a bar of ours above it.
- **KP-56 Two addons, one tooltip.** Post-hook, keep your marks on the tooltip under your
  own key, and clear them when it clears.
- **KP-60 Single backslashes in Lua paths.** Lua drops the backslash of an unknown escape
  without an error, and the texture is missing. The usual source is a shell heredoc. Patch
  with [tools/addon_edit.py](tools/addon_edit.py); linter rule A5 warns, so read the warnings.

## Data

- **KP-37 "The Horde flag was picked up by X!"** makes X an Alliance carrier: the flag named
  is the one X took.
- **KP-39 `GetBattlefieldScore` returns nine values,** the class as an English name
  (WorldStateFrame.lua:477). Later clients return others.
- **KP-35 Sorting bags takes several server updates** and `BAG_UPDATE_DELAYED` is not its
  end. Never start a sort from a bag event.
- **KP-36 A shown bank is not always the bank:** a saved or another character's view takes
  no moves.
- **KP-61 Container calls that cover only some bags.** `C_Container.HasContainerItem`
  answers for bags 0 to 4 and says "empty" for every bank slot: GearRack put sets into full
  ones (2026-11-07). Read which bags a call covers before looping over bag IDs;
  `GetContainerFreeSlots` and `GetContainerNumFreeSlots` take the bank while it is open. What
  no DLL can do for a bag gets no control.
- **KP-64 Saved keys cleared one line each** are forgotten: eight characters still held one
  five days after its line was removed (Tweaks, 2026-11-13). One sweep at load clears every
  key nothing owns. A migration that moves data stays until no saved file has the old form.
- **KP-65 One list counted two ways.** `table.insert` and `table.remove` count with a stored
  length that `t[#t + 1] = v` never raises; ClassicAPI mends one that is too long, never one
  too short (`src/table/Length.cpp`). `table.remove` then removes nothing, or another entry:
  taken-off items stayed in Mail's list (2026-11-17), a deleted trigger of BattleText took
  the last one with it (2026-12-16). `table.insert` writes over the last entry: Bags took
  the place of AutoLazy's tray in the game's `UISpecialFrames` and AtlasLoot those of two
  more windows, so Escape could not close them (read, 2026-12-16). Use one form per list: `#` and
  assignment (to remove: `for j = i, #t do t[j] = t[j + 1] end`), or only the `table`
  functions, and always those for a list that is not yours. `table.wipe` goes with both.
  Linter rule A7.
- **KP-68 A rule about spells, tried on a few of them.** RaidFrames called every buff that
  lowers damage taken a big defensive (Shadowform 15 %, Dampen Magic 3 %) and every slow with
  a second effect crowd control (Chilled, Mind Flay). Nameplates showed the first
  `CROWD_CONTROL` aura, often a slow over a Polymorph. AutoPVP took Freezing Trap for a root.
  Flash of Light heals by a script effect, so its heal never showed on its way (all found in
  the table, 2026-12-16). Name what the rule wants, not what it leaves out, and run it on the server's
  whole table before trusting it: `python -B tools/spells.py --aura 87 --class`.
