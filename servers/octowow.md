# OctoWoW

## Identity

- Realmlist: `play.octowow.st` (realms C'Thun, N'Zoth, Y'Shaarj)
- Website: https://octowow.st/
- Server patch: custom 1.18.1 content on the 1.12.1 client (build 5875, Interface 11200)
- Client distribution: revision 2026.12.27.3 (2026-12-28; earlier revisions 2026.12.15,
  2026.12.04, 2026.10.31 and 2026.10.10). The client names it itself now:
  `/run print(OCTO_CONTENT_VERSION)` (OctoClientVersion.lua). Started with DXVK through our own
  [VanillaFixes](https://github.com/Fostercare5988/VanillaFixes). WoW.exe names its build
  after its image: "OCTOWOW CLIENT BUILD gen=8 date=2026-12-16", changes
  horizon-nearclamp, transmog-durability, coalesce, herb-track-quest, autoloot-off,
  shadowform-tint, mailbox-ghost-use, questlog40 and machprint. The FrameXML files behind
  the source-verified facts below are the same as in 2026.12.04.
- An update through Octolauncher takes DLLs out of `dlls.txt` (the player's word,
  2026-12-18). So the DLLs are listed in `dlls_extra.txt`, which our VanillaFixes reads too
  and the launcher leaves alone; `dlls.txt` is empty (2026-12-28). When every addon fails
  right after a client update, look at these two first.
- Language: English (enUS) only

## Where game data comes from

1. In game: `/run` checks against the live client and server.
2. The OctoWoW database: https://octowow.st/db/ (items, spells, NPCs, quests).
3. The official client change list: https://octowow.st/client-interface-improvements

A spell's name, icon and tooltip in game (`GetSpellInfo`, auras, the combat log) come
from the client's own tables, `DBFilesClient\Spell.dbc` (read it with
`python -B tools/spells.py`) and the rest. OctoWoW ships its
own in patch-4 and patch-5 (2026.12.27.3: 30,793 spells), and a later patch archive with
the same table replaces it whole (ENGINE_REFERENCE, Data archives). Until 2026-12-13 a
patch-O.mpq did: "Twow Raid Visuals" 1.4.18, a Turtle WoW visuals mod built on Turtle's
1.18.0 tables (its Patch.toc). It hid OctoWoW's spells 70000-72734, all 2,735 of them,
and gave a few others Turtle's data (War Stomp 20549 not in druid forms). The player
deleted it that day. While a mod with its own Spell.dbc is installed, a `/run` that finds
no spell for an ID proves nothing: check the database.

Do not trust for this server:

- **Turtle WoW data.** OctoWoW shares some ancestry, but that proves neither its
  content nor its IDs.
- **Blizzard Classic, Classic Era, Season of Discovery and Wowhead.** A later
  client, with different spells, items, numbers and rules.
- Third-party addon catalogs and spell tables. They are leads to check, not facts.

## Known differences from stock 1.12

- The client adds a larger quest log (below), a calendar, a profession UI and a group
  finder, among other changes (official change list). These show which UI
  surfaces exist, not their function names or signatures. **Unverified** beyond that.
- Battleground rules, spells, items and talents may differ from vanilla 1.12.
  Check every number against the database or in game.
- Source-verified 2026-11-01 (client FrameXML, patch-4.mpq, via
  `tools/extract_framexml.py`): the world map has a windowed mode. The map's
  minimize and maximize buttons call `WorldMapFrame_Minimize`/`_Maximize`
  (detail scale 0.7, draggable, Escape closes), and the choice is saved per
  account as `WORLDMAP_WINDOWED` (`RegisterForSave`).
- Read 2026-12-13 in WoW.exe (build gen=6): it patches the Lua functions `UnitBuff`,
  `UnitDebuff`, `UnitExists`, `UnitMana`, `UnitManaMax`, `CreateMacro`, `EditMacro`,
  `GetAuctionSellItemInfo`, `CheckInteractDistance`, `GetItemQualityColor` and
  `GetLootMethod`, and adds `GetSelectedChallengeModes` and `SetSelectedChallengeModes`
  (Turtle's challenge modes). What each patch changes was not read: a lead when one of
  them behaves unlike its doc.
- Source-verified 2026-12-18 (client 2026.12.15, QuestLogFrame.lua): the quest log holds up
  to 40 quests. `GetNumQuestLogEntries()` returns a third value, the slots WoW.exe can show
  (40). The realm decides the cap: the client asks at each loading screen and the answer
  (addon message `OCTOQL`) sets `MAX_QUESTLOG_QUESTS`, 25 until then, so read that global
  when it is needed and never keep or hardcode it. Slots 21-40 sit on other update fields,
  for which the client fires no quest-log change of its own: a frame of its Lua calls
  `GetNumQuestLogEntries()` five times a second, and that call rebuilds the log.
- Read 2026-12-30 in WoW.exe (gen 8) and ClassicAPI's source: `C_QuestLog` sees all 40.
  `IsOnQuest`, `GetLogIndexForQuestID` and `GetQuestIDForLogIndex` read the rows of that log
  (0x4DE510), the quests under a collapsed header too: those come after the rows that
  `GetNumQuestLogEntries` counts. Listen to `QUEST_LOG_UPDATE`, which every rebuild fires:
  `QUEST_ACCEPTED` and `QUEST_REMOVED` come for slots 1-20 only (0x5DD96F), and
  `C_QuestLog.IsUnitOnQuest` looks at those only (Bags and AutoLazy still wait for
  `QUEST_ACCEPTED`).
- Source-verified 2026-12-18 (client 2026.12.15, OctoStatistics.lua): the character window
  has a Stats tab, the last `CharacterFrameTab<n>` (6 with the pet tab counted), its frame
  `OctoStatisticsFrame` in `CHARACTERFRAME_SUBFRAMES`. While the window is open the client
  resizes the row of tabs to fit.
- Source-verified 2026-12-28 (client 2026.12.27.3): at login, and 3 s after each later
  loading screen, the client sends its revision to the realm as a SAY dot line
  (`.owl ver <stamp>`, OctoClientVersion.lua). It never reaches the chat log, but a hook on
  `SendChatMessage` sees it. The group finder keeps each character's roles
  (`OCTO_LFT_ROLES`, LFT.lua).
- Since WoW.exe gen 6 a ghost can use a mailbox: its right-click fires `MAIL_SHOW`
  (source-verified 2026-12-13, OctoGhostMail.lua). On the hardcore realm the stock window
  opens read-only; on the others the client's own Lua shuts it on the next frame with the
  stock refusal, so an addon sees `MAIL_SHOW`, then `MAIL_CLOSED`. Unverified: whether the
  server answers the `CheckInbox` that the stock `MAIL_SHOW` handler sends for a ghost
  there (MailFrame.lua:43); if not, the client waits for it until the mailbox closes
  (ENGINE_REFERENCE, Mail requests).
- Source-verified 2026-12-13 (client 2026.12.04): a GM-flagged chat line names its badge
  in the alpha byte of the colour code that starts its text (10 GM, 11 CM, 12 DJ, 13 DEV;
  `OctoStaffChatFlag`, ChatFrame.lua), and `ITEM_REQ_REPUTATION` has a UTF-8 em dash
  (E2 80 94) between faction and standing where it had "--": a tooltip pattern built
  from it must allow that.

## Facts learned while building addons

- 2026-10-21, measured in play: a battleground invite runs out after about
  80 seconds (one ran out at 79 s).
- 2026-10-21, confirmed in play on Y'Shaarj: an Arathi Basin base takes 60 seconds
  to capture, an Alterac Valley tower or graveyard 5 minutes, and a Warsong Gulch
  flag returns 23 seconds after a capture. Every PvP trinket has a 3-minute cooldown.
- 2026-10-26, confirmed by the player: an Alterac Valley mine timer of 5 minutes
  from "The <faction> has taken the <mine>! Its supplies will now be used for
  reinforcements!" (as BigWigs counts it) is right on OctoWoW.
- 2026-10-21, from the database: the PvP trinket spells are 52317 (Insignia, all
  crowd control) and 5579, 23273, 23274, 23276, 23277 (the Immune ... effects).
  10793, 10795 and 10796 are mounts; 8342 is Defibrillate; 23133 and 23134 are
  engineering summons; 32612 does not exist. Vanish casts 1856/1857 apply auras
  11327/11329.
- 2026-10-27, seen in AutoBG's saved Spy stats: battlegrounds are cross-realm and
  name players from another realm "Name-Realm" ("Mayve-NZ" in Alterac Valley).
  Name matching must handle the suffix.
- 2026-11-13, seen in play: on a Cross-Faction battleground a teammate of the
  other faction showed in AutoBG's enemy list, so on mixed teams your faction is
  not the side you play on. Which side that is shows in the match (a group
  member carrying a flag or claiming a base); AutoPVP learns it there
  (`A.MySide`). Unverified: whether `UnitFactionGroup("player")` or the
  scoreboard's faction column follow the side or the real faction.
- Source-verified 2026-11-13 (client FrameXML BattlefieldFrame.lua:325): the
  client knows an invite's time left, `GetBattlefieldPortExpiration(i)` in ms,
  so the ~80 s invite window is only the slider's bound, not a timing rule.
- 2026-11-14, from the database (?spells=-4, Racial Traits): the racials used in
  a fight and their cooldowns. Perception 20600 180 s, Stoneform 20594 180 s,
  Shadowmeld 20580 60 s, Escape Artist 20589 90 s, Blood Fury 20572 120 s, Will
  of the Forsaken 7744 150 s, War Stomp 20549 150 s, Berserking 20554, 26296,
  26297 (by power type) 180 s. Shadowmeld, War Stomp and Will of the Forsaken
  differ from vanilla. Custom: Spiritwalk 52926 (racial, 180 s, 12 s invisible;
  race not stated).
- 2026-11-17, from the database (?item=N): the battleground marks are 20560
  Alterac Valley Mark of Honor, 20558 Warsong Gulch Mark of Honor and 20559
  Arathi Basin Mark of Honor.
- 2026-11-23, from the database (?spell=N): 22011 Spirit Heal Channel (30 s,
  a periodic trigger every 30 s), 22012 Spirit Heal (instant, 20-yard area),
  24171 Resurrection Impact Visual, 2584 Waiting to Resurrect, 23333 Warsong
  Flag and 23335 Silverwing Flag (the auras a Warsong Gulch carrier wears:
  the Horde and the Alliance flag).
- The spirit healers' wave comes every 30 s: two readings of the server's countdown in one
  match lay 29.5, 30.0 and 60.1 s apart (AutoPVP's saved data, 12 readings of 9 matches,
  2026-12-11 to 12-13). Where in the half minute it falls differs from match to match and
  fits no clock, and Spirit Heal (22012) cast by the spirit guides does not mark it: timed
  from that, the bar was 16 s off (2026-11-23). So the countdown while dead at a healer
  (`GetAreaSpiritHealerTime`, whole seconds rounded down) is the only exact source.
- Unverified: Arathi Basin resource ticks. AutoPVP learns what each base count
  earns from the score in play (`AutoPVPDB.ticks`) and uses the vanilla
  ticks, marked `~`, until then.
- Source-verified 2026-11-03 (client 2026.10.31 FrameXML): the battlemaster window
  lists two reserved instance numbers after First Available, `OCTO_BG_ROW_XF_ID`
  9001 (Cross-Faction) and `OCTO_BG_ROW_FX_ID` 9002 (Factioned); a pick is joined
  by its list index, and the queue status reports the number (9000 labels First
  Available). `OctoBGQueueName(map, id)` names the queue. The client announces it
  can draw them with ".owl caps 1" at each loading screen. Arenas
  (Turtle_ArenaUI.lua, unchanged since 2026.10.10): `JoinArenaQueue(0)` Skirmish,
  1-3 Rated 2v2/3v3/5v5, `LeaveArenaQueue()`; one arena queue at a time, status
  map `ARENA`. New `OctoBGQueueCounts`: queue counts on the minimap tooltip,
  hardcore realm only (CHAT_MSG_ADDON prefix OCTO_BGQ).
- 2026-11-28, seen in AutoArena's match log (two matches, Sunstrider Court and
  Lordaeron Arena): before the gates open the arena scoreboard
  (`GetBattlefieldScore`) has no rows and the server's TW_ARENA list
  (`S2C_SCOREBOARD`) names your own team only; both name the whole other team
  the moment the gates open (61 s after the loading screen). After the end the
  arena group is gone while the scoreboard still lists both teams.
- 2026-12-16, from AutoPVP's match log (8 arena matches): the gates opened about a minute
  after the loading screen in seven and after 20 s in one. Before they opened neither the
  nameplates nor changing the target nor Tab found an enemy in any of them. An enemy who
  stealths in your view is gone from it within 0.1 s (10 of 10).
- 2026-11-29, seen in AutoArena's match log (three matches): the loading screen
  out comes 1.5 to 4 s after the end, and there the zone still reads the arena's
  name and `GetBattlefieldWinner()` still names the winner. A score request then
  opens the stock score window, empty, in the open world (WorldStateFrame.lua:354).
- 2026-12-08, the player's `/run` while an Instant Poison waited for a weapon:
  `C_Spell.TargetSpellIsEnchanting()` is true and `C_Spell.GetTargetSpellID()`
  is 11340. A rogue poison counts as an enchant, so ClassicAPI's enchant
  targeting (`C_Item.DoesItemMatchTargetEnchantingSpell`, the two events) covers
  poisons too (Bags and GearRack 1.3.0 light the weapons it fits).
- Read 2026-12-13 in the client's own tables (patch-5.mpq): `SpellItemEnchantment.dbc`
  names the rogue poisons Instant, Deadly, Crippling, Wound, Corrosive, Dissolvent
  and Agitating ("Agitating Poison I"), and Mind-numbing three ways: "Mind Numbing
  Poison", "Mind-numbing Poison II", "Mind-Numbing Poison III". `Spell.dbc` names 59
  spells "Food" and 15 "Drink" (no "Refreshment" aura).
- 2026-12-11, seen in play (Mail's Open All, on an alt): with each mail read and
  then emptied, each next read and take sent from inside the answer before it,
  while the client's own delete of the emptied auction mail was still on its way,
  two mails were taken and then the server answered no mail request again, the
  game's own buttons included, until a `/reload` (the client waits for its one
  answer: ENGINE_REFERENCE, Mail requests). Sent 0.5 s apart, every one went
  through. The player's earlier mailbox addon (Mailroom, 2026-11) asked of the
  next mail only once the last had left the list, which an emptied mail does as the
  client's delete is answered (ENGINE_REFERENCE, Mail requests), and was fast here.
  Unverified: the server's rule. Mail asks only while nothing else is out, the
  client's own deletes included, as each answer comes.
- Source-verified 2026-12-13 (client 2026.12.04, OctoRaidLockNotice.lua): entering a raid
  your group is saved to, without a save of your own, does not save you at once. The
  server gives a grace (its setting, 60 s by default) to leave unsaved, and a boss kill
  saves you at once. The client counts it down from the addon message `TW_RAIDLOCK`
  (`S2C_NOTICE;<seconds>[;<bosses killed>]`, `S2C_CLOSE`; Acknowledge sends `C2S_ACK`).
- Source-verified 2026-12-13 (client 2026.12.04, OctoHardcoreReleaseHold.lua): on the
  hardcore realm (C'Thun) the server makes a dead character a ghost by itself after 3 s,
  outside battlegrounds, and the client wraps `StaticPopup_Show` to hold the Release
  Spirit dialog (`DEATH`) back for up to 6 s meanwhile.
