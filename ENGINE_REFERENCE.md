# Engine reference: SuperWoW, NamPower, UnitXP SP3 and the native UI

What the sources do not say, or say where nobody looks. The functions, events and
arguments themselves are in the maintainers' docs: `.private/upstream/<DLL>/`
(`python -B tools/fetch_upstream_docs.py`). A copy of them here would go stale.

## The DLLs

All four load with the client; `/reload` reloads Lua, not a DLL. Where two of them do
one job, take the one whose event fits: subscribing to both means reconciling them.
DXVK and VanillaFixes have no Lua functions.

### SuperWoW (`superwow/wiki/Features.md`)

- `UnitExists(unit)` returns the GUID second, and every function that takes a unit
  takes a GUID. Other functions do not.
- `SUPERWOW_VERSION` is a string. A `UnitGUID` or the SuperAPI addon does not prove
  SuperWoW is loaded: ClassicAPI has the same names.
- **`UnitPosition` exists twice.** SuperWoW's and ClassicAPI's answer differently and
  the DLL that loads last wins. `C_PlayerInfo.UnitPosition` is always ClassicAPI's.
- `UNIT_CASTEVENT` also reports swings (`MAINHAND`, `OFFHAND`), for every unit around.

### NamPower (`nampower/SCRIPTS.md`, `EVENTS.md`, `CHANGELOG.md`)

The only one is [brues-code/nampower](https://github.com/brues-code/nampower).

- Truth values are `1` and `nil`, so write `if IsSpellUsable(spell) then`. Only
  `IsSpellInRange` answers `0`.
- A unit is a string, a token or a GUID.
- Registering an event enables it. Its aura events for other units fire for everyone
  around you, raids included: register them only while they are needed.
- Aura events: `arg7` is 0 for added, 1 for removed, 2 for a stack change. A `REMOVED`
  event with 2 is a lost stack, not the end of the aura. `arg2` is the Lua slot
  (0 for a hidden aura), `arg6` the raw one, from 0.
- Outside a group `SetRaidTarget` sets a mark only this client sees, and fires
  `RAID_TARGET_UPDATE` like a real one.
- `SPELL_ENERGIZE` amounts are in the unit of the power field: rage in tenths,
  happiness in thousandths.
- The queue (`NP_*` CVars) decides when a spell is cast. An addon does not work around it.
- The DLL brings its own settings addon, NampowerSettings, with a minimap button.

### UnitXP SP3 (`unitxp_sp3/README.md`, every command)

- The client has a `UnitXP` function of its own, and an unknown command reaches that
  one. So neither its presence nor a call without an error proves a command exists.
- Its settings are `UXP_` CVars in `Config.wtf` (README "All settings"): an addon reads
  them with `GetCVar`, never from the settings addon's saved table, which is gone.

## The native UI

Blizzard's own code answers most questions:
`python -B tools/extract_framexml.py --client "<client>" --all`, then search
`.private/framexml/`.

- **Data archives** (WoW.exe 1.12.1, 0x403740, read 2026-12-13): the client ranks its
  archives, lowest first: `dbc`, `speech`, `fonts`, `interface`, `misc`, `sound`, `wmo`,
  `terrain`, `texture` and `model.MPQ`, then `patch.MPQ`, then every `patch-?.MPQ` in
  `Data` by name with case ignored. A file is read from the highest-ranked archive that
  has it, so a later patch replaces a whole file of an earlier one, a FrameXML file or a
  client table (`DBFilesClient\Spell.dbc`) alike. `base.MPQ` and `backup.MPQ` are never
  opened. `tools/extract_framexml.py` reads them in this order.
- **Entering the world** (WoW.exe 1.12.1, 0x4908C0, read 2026-12-16), at a login, a
  `/reload` and every loading screen: one full garbage collection, `PLAYER_LOGIN` the
  first time, `PLAYER_ENTERING_WORLD`, then a `BAG_UPDATE` for each bag you wear and none
  for the backpack (0x4F8CC0).
- **Leaving the world** (the same reading): at a logout, a quit, a disconnect or a far
  teleport your character is freed first (0x467800). Only then come `PLAYER_LEAVING_WORLD`
  (0x490A80, after clean-ups of which one can still fire `PLAYER_MONEY`) and, when the UI
  goes too, `PLAYER_LOGOUT`, `ADDONS_UNLOADING` and the writing of the saved variables
  (0x490BD0). There `UnitName`, `GetMoney`, the bags, the gear and the auras answer nil, 0
  or empty. A `/reload` goes straight to 0x490BD0 with the character still there, so it
  hides the fault: Bags wrote every character down with 0 gold and no bags at each logout
  for three weeks. Save what is the character's as it changes, and only while
  `IsPlayerInWorld()`. What the UI itself holds (its tables, chat lines, frame places) can
  be saved there.
- **Garbage in play** (the same reading): Lua collects in one full pass when its memory
  passes what the last pass left by a quarter (0x6FAE00). With the `scriptMemory` CVar
  above 0 it also does so each time memory is over it (0x495590). An addon needs no
  collection of its own at a loading screen: the client runs one.
- **A window that is not `gxResolution`'s shape stretches the UI:** in a 1920x1009 window
  at 1920x1080 a unit is 1.125 pixels across and 1.051 down (on the player's screenshot,
  2026-12-18, a raid frame of 55.2 by 42 units drew 62 by 44). Sizes read off a screenshot
  need both numbers; letters have the wider one both ways.
- **Bag events:** `BAG_CLOSED` fires before the bag is gone: it still answers. A worn
  item's durability and a weapon's poison charge fire `BAG_UPDATE` for bag 0.
- **Cooldown sweeps of the 1.12 Model:** `CooldownFrame_SetTimer` restarts the animation
  on every call, also with the same times. Call it when the spell or its times change,
  not on every aura event. Its disabled path only hides the Model; a 1.12 Model has no
  `SetCooldown` or `Clear`, a ClassicAPI `Cooldown` frame has both.
- **Target auras:** `TargetDebuffButton_Update` draws them, also when the target of
  target redraws. Replaced icons are hidden after it, and the scan stays on the event.
- **Reused buttons** (auras, rows): clear the sweep, texts, border, colour and alpha, and
  what the button stands for. A timer that ran out does not mean the aura is gone.
- **Hiding a Blizzard frame:** read how it updates first. With its events left
  registered it comes back by its own update; after `UnregisterAllEvents` only a reload
  brings it back.
- **Another addon's frame** (a launcher, a minimap button): anchor it, do not reparent it,
  and leave its scripts alone. Remember its anchors, size, alpha, strata, level, mouse
  and own shown state before taking it, follow what its owner asks for meanwhile, and put
  a wrapped method back only where your wrapper still is.
- **What still gets no `self`:** a StaticPopup's `OnShow`, `OnAccept` and edit box
  handlers are called by FrameXML with the popup's `data` alone (`StaticPopup.lua`
  1925, 1950), and a `hooksecurefunc` hook gets only what the stock function got: both
  read `this`. `OnTooltipSetItem` does get `(self, itemGUID)`; ClassicAPI's
  `GameTooltip.md` says it has no `self`, its source passes one (`SetEvents.cpp`
  `FireItem`, 1.26.0).
- **An event fired inside a handler:** a call such as `CheckInbox` or `GetInboxText`
  fires its event at once, and that event's handlers run there and then. The client
  saves `event` before it signals and puts it back after (WoW.exe 1.12.1, 0x703E50,
  read 2026-12-11), so the outer handler and the ones after it keep theirs. Not read:
  whether an event with arguments puts `arg1`... back.
- **Mail requests** (WoW.exe 1.12.1, read 2026-12-10 and 12-11): the client takes one at
  a time. `CheckInbox`, `TakeInboxMoney`, `TakeInboxItem`, `TakeInboxTextItem`,
  `ReturnInboxItem`, `DeleteInboxItem` and `SendMail` each set its wait, and one made
  while it waits is dropped without a word. Every answer ends with `MAIL_FAILED`, the
  client free again: the answer's handler clears the wait just before it and does
  nothing after it (0x4AD050), so a request made inside `MAIL_FAILED` goes out as one
  made a frame later would, only sooner. Any answer frees the client, also the answer
  to a request it did not wait on, while another may still be out. A list comes as
  `MAIL_INBOX_UPDATE` alone. The wait clears only at
  an answer or as the UI reloads or the player logs out (the routine that fires
  `PLAYER_LOGOUT` resets the mail state), so a request never answered blocks the game's
  own mail buttons too until a `/reload`. Not waited on: a read (`GetInboxText` sends
  the mark-as-read), and the client's own delete of a mail emptied of its money or
  item (auction mail, a C.O.D. payment), sent at that answer before
  `CLOSE_INBOX_ITEM`. That mail stays in the list until its delete is answered
  (0x4AD910 takes it out, then `MAIL_INBOX_UPDATE`); the answer to a delete of a mail
  no longer listed changes nothing. `TakeInboxMoney` sends nothing for a mail
  without money, `TakeInboxItem` nothing for one without an item, and
  `DeleteInboxItem` asks again for a mail whose delete is on its way. How fast a
  server takes them is the server's (servers/).
- **Battleground chat** is `BATTLEGROUND`, not `RAID`.
