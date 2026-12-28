"""find_holes.py finds each kind of hole in small made-up addons."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
SPEC = importlib.util.spec_from_file_location("find_holes", TOOLS / "find_holes.py")
HOLES = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(HOLES)


def write(root, files):
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


class FindHoles(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        write(self.root / "Owner", {
            "Owner.toc": "## Title: Owner\n## SavedVariables: Owner_Config\nOwner.lua\nDead.lua\n",
            "Owner.lua": (
                "Owner = {}\n"
                "if not Alias then\n    Alias = Owner\nend\n"
                "local cfg = { description = 'x', enabled = true }\n"
                "leak = 1\n"
                "_tick = 0\n"
                "-- UNVERIFIED: test in game. C_Item.GetItemSellPriceByID is not in the VanillaForge references.\n"
                "if Banzai and Banzai.Check then end\n"
                "local MIN_CLASSIC_API = 11600\n"
                "seterrorhandler(function() end)\n"
                "local f = CreateFrame('Frame', 'OwnerFrame')\n"
                "if OwnerFrame then end\n"
            ),
            "Dead.lua": "-- Remove the line below to activate.\nif true then return end\nlocal x = 1\n",
            "Unloaded.lua": "local y = 2\n",
            "img/used.tga": "", "img/unused.tga": "",
            "img/Nodes/Farm_Horde.tga": "", "img/Nodes/Mill_Horde.tga": "",
        })
        (self.root / "Owner" / "Owner.lua").write_text(
            (self.root / "Owner" / "Owner.lua").read_text() + "local t = 'Interface\\\\AddOns\\\\Owner\\\\img\\\\used'\n"
            + "local kinds = { 'Farm' }\nlocal p = 'Interface\\\\AddOns\\\\Owner\\\\img\\\\Nodes\\\\' .. kinds[1] .. '_' .. 'Horde'\n")
        write(self.root / "Reader", {
            "Reader.toc": "## Title: Reader\nReader.lua\n",
            "Reader.lua": "local price = Alias and Alias.Price\nlocal timers = { Owner = {} }\n",
        })
        self.everyone = [HOLES.Addon(self.root / name) for name in ("Owner", "Reader")]
        self.owner = self.everyone[0]

    def tearDown(self):
        self.dir.cleanup()

    def test_hidden_connection_in_both_directions(self):
        links = HOLES.connections(self.owner, self.everyone, set())
        alias = [l for l in links if l["name"] == "Alias"]
        self.assertEqual(len(alias), 1)
        self.assertEqual((alias[0]["reader"], alias[0]["owner"], alias[0]["declared"]), ("Reader", "Owner", False))
        # A table key named like another addon's global is not a connection.
        self.assertFalse([l for l in links if l["name"] == "Owner"])

    def test_ghost_names(self):
        names = [g["name"] for g in HOLES.ghosts(self.owner, self.everyone, set(), set(), set())]
        self.assertIn("Banzai", names)
        self.assertNotIn("OwnerFrame", names)  # created by name with CreateFrame

    def test_numbered_names_the_game_builds_are_not_ghosts(self):
        # WorldStateFrame.lua: name = "AlwaysUpFrame"..alwaysUpShown; CreateFrame("Frame", name, ...)
        game = HOLES.global_defs('local name = "AlwaysUpFrame"..alwaysUpShown\nlocal f = CreateFrame("Frame", name)\n')
        write(self.root / "Owner", {"Owner.lua": "if AlwaysUpFrame1 and AlwaysUpFrame1:IsShown() then end\nif Banzai then end\n"})
        owner = HOLES.Addon(self.root / "Owner")
        names = [g["name"] for g in HOLES.ghosts(owner, [owner], game, set(), set())]
        self.assertNotIn("AlwaysUpFrame1", names)
        self.assertIn("Banzai", names)

    def test_leaked_globals_not_table_fields(self):
        names = [l["name"] for l in HOLES.leaks(self.owner, set())]
        self.assertEqual(names, ["_tick", "leak"])

    def test_a_dll_function_the_addon_replaces_is_no_leak(self):
        """ErrorLog's profiler replaces ClassicAPI's hooksecurefunc on purpose."""
        docs = self.root / "upstream"
        write(docs, {"Hooks.md": "## `hooksecurefunc(name, callback)` / `hooksecurefunc(table, name, callback)`\n\n"
                                 "Text that shows `leak(x)`.\n"})
        old, HOLES.UPSTREAM = HOLES.UPSTREAM, docs
        try:
            names = HOLES.documented_globals()
        finally:
            HOLES.UPSTREAM = old
        self.assertEqual(names, {"hooksecurefunc"})
        write(self.root / "Owner", {"Owner.lua": "hooksecurefunc = function() end\nleak = 1\n"})
        owner = HOLES.Addon(self.root / "Owner")
        self.assertEqual([l["name"] for l in HOLES.leaks(owner, names)], ["leak"])

    def test_unused_files(self):
        found = {f["file"]: f["why"] for f in HOLES.unused_files(self.owner)}
        self.assertIn("Unloaded.lua", found)
        self.assertIn("img/unused.tga", found)
        self.assertNotIn("img/used.tga", found)
        # Built from parts: the folder and each part of the name are in the code.
        self.assertNotIn("img/Nodes/Farm_Horde.tga", found)
        self.assertIn("img/Nodes/Mill_Horde.tga", found)
        self.assertIn("returns before", found["Dead.lua"])

    def test_stale_note(self):
        notes = HOLES.stale_notes(self.owner, "### `C_Item.GetItemSellPriceByID(item)`")
        self.assertEqual(notes[0]["covered"], ["C_Item.GetItemSellPriceByID"])

    def test_replacements(self):
        ids = [r["id"] for r in HOLES.replacements(self.owner)]
        self.assertIn("error-handler-silenced", ids)

    def test_version_drift(self):
        drift = HOLES.version_drift(self.owner)
        self.assertTrue(any(d["found"] == "11600" for d in drift))

    def test_version_drift_for_every_dll(self):
        write(self.root / "Pinned", {
            "Pinned.toc": "## Title: Pinned\n## X-NamPower-Min-Version: 4.6.2\nPinned.lua\n",
            "Pinned.lua": 'local s = string.find(tostring(SUPERWOW_VERSION or ""), "^(%d+)")\n'
                          'local major = GetNampowerVersion()\n'
                          'if SUPERWOW_VERSION and GetNampowerVersion then ok = true end\n',
        })
        drift = HOLES.version_drift(HOLES.Addon(self.root / "Pinned"))
        self.assertEqual(len(drift), 3)
        self.assertEqual(drift[0]["found"], "4.6.2")

    def test_settings_off_everywhere_and_stale(self):
        wtf = self.root / "WTF"
        for i, saved in enumerate(["Owner_Config = { Old = 1, ['Owner'] = 0 }",
                                   "Owner_Config = { ['Owner'] = 0 }"]):
            write(wtf / "Account" / "A" / "Realm" / ("Char%d" % i) / "SavedVariables", {"Owner.lua": saved})
        result = HOLES.saved_settings(self.owner, wtf)
        self.assertEqual(result["characters"], 2)
        self.assertEqual([s["key"] for s in result["off_everywhere"]], ["Owner"])
        self.assertEqual([s["key"] for s in result["not_in_code"]], ["Old"])


class DeadAndDuplicateFunctions(unittest.TestCase):
    BODY = "".join("  local v%d = %d\n" % (i, i) for i in range(7))

    def test_unreferenced_and_repeated_functions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Toy", {
                "Toy.toc": "## Title: Toy\nToy.lua\nToy.xml\n",
                "Toy.lua": ("function Dead()\n" + self.BODY + "end\nfunction Alive()\n" + self.BODY + "end\n"
                            "function FromXml()\nend\nfunction FromBinding()\nend\nAlive()\n"),
                "Toy.xml": "<Ui><Button name='B'><Scripts><OnClick>FromXml()</OnClick></Scripts></Button></Ui>",
                # Loaded by the client without a TOC line.
                "Bindings.xml": "<Bindings><Binding name='TOY'>FromBinding()</Binding></Bindings>",
            })
            addon = HOLES.Addon(root / "Toy")
            self.assertEqual([f["name"] for f in HOLES.unreferenced_functions(addon)], ["Dead"])
            self.assertEqual(len(HOLES.duplicate_functions(addon)), 1)


class RepeatingWork(unittest.TestCase):
    def test_every_ticker_and_on_update_is_listed_with_whether_it_stops(self):
        # Not one set in OnDragStart: it runs only while dragged (section 2).
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Toy", {
                "Toy.toc": "## Title: Toy\nForever.lua\nStops.lua\nToy.xml\n",
                "Forever.lua": ("-- C_Timer.NewTicker(1, f) in a comment is no timer\n"
                                "C_Timer.NewTicker(1, function() end)\n"
                                "frame:SetScript('OnUpdate', function() end)\n"
                                "b:SetScript('OnDragStart', function() this:SetScript('OnUpdate', Drag) end)\n"),
                "Stops.lua": ("local t = C_Timer.NewTicker(1, function() end)\nt:Cancel()\n"
                              "f:SetScript(\"OnUpdate\", step)\nf:SetScript(\"OnUpdate\", nil)\n"),
                "Toy.xml": "<Ui><Frame name='F'><Scripts><OnUpdate>Step()</OnUpdate></Scripts></Frame></Ui>",
            })
            found = [(f["kind"], f["where"], f["stops"]) for f in HOLES.repeating_work(HOLES.Addon(root / "Toy"))]
            self.assertEqual(found, [
                ("ticker", "Forever.lua:2", False), ("OnUpdate", "Forever.lua:3", False),
                ("ticker", "Stops.lua:1", True), ("OnUpdate", "Stops.lua:3", True),
                ("XML OnUpdate", "Toy.xml:1", False)])


class StockPerFrame(unittest.TestCase):
    """2026-11-13: FostercareTweaks' biggest saving was FrameXML's own
    ActionButton_OnUpdate on 72 buttons, which no section saw."""

    def test_the_games_onupdate_on_frames_the_addon_touches_is_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "game", {
                "Interface/FrameXML/ActionButton.lua": ("function ActionButton_OnUpdate(e) end\n"
                                                        "function ActionButton_Update() end\n"
                                                        "function UIParent_Helper() end\n"),
                "Interface/FrameXML/ActionBarFrame.xml": (
                    "<Ui><CheckButton name='ActionButton1'><Scripts><OnUpdate>ActionButton_OnUpdate(arg1);"
                    "</OnUpdate></Scripts></CheckButton><Frame name='UIParentish'/></Ui>"),
            })
            write(root / "Bars", {
                "Bars.toc": "## Title: Bars\nBars.lua\n",
                "Bars.lua": ("hooksecurefunc('ActionButton_Update', f)\nUIParent_Helper()\n"),
            })
            write(root / "Plain", {"Plain.toc": "## Title: Plain\nPlain.lua\n", "Plain.lua": "UIParent_Helper()\n"})
            work = HOLES.stock_frame_work(root / "game")
            found = HOLES.stock_per_frame(HOLES.Addon(root / "Bars"), work)
            self.assertEqual([(f["function"], f["touched"], f["names"]) for f in found],
                             [("ActionButton_OnUpdate", [("ActionButton_Update", "Bars.lua:1")], False)])
            # A helper of the same file without the prefix is not the frame's family.
            self.assertEqual(HOLES.stock_per_frame(HOLES.Addon(root / "Plain"), work), [])

    def test_a_frame_counts_only_where_the_addon_changes_it(self):
        # BattleText's audit, 2026-12-02: Minimap_OnUpdate was listed for every
        # addon with a minimap button, from a label or a parent argument.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "game", {
                "Interface/FrameXML/Minimap.lua": "function Minimap_OnUpdate(e) end\nfunction Minimap_Update() end\n",
                "Interface/FrameXML/Minimap.xml": (
                    '<Ui><Frame name="MinimapCluster"><Frames><Minimap name="Minimap"><Scripts><OnUpdate>'
                    'Minimap_OnUpdate(arg1);</OnUpdate></Scripts></Minimap><Button name="MinimapZoomIn"/>'
                    "</Frames></Frame></Ui>"),
            })
            work = HOLES.stock_frame_work(root / "game")
            self.assertEqual(work["Minimap_OnUpdate"]["frames"], {"Minimap", "MinimapCluster", "MinimapZoomIn"})

            def touched(files):
                write(root / "Toy", dict(files, **{"Toy.toc": "## Title: Toy\n" + "\n".join(files) + "\n"}))
                found = HOLES.stock_per_frame(HOLES.Addon(root / "Toy"), work)
                return found[0]["touched"] if found else []
            self.assertEqual(touched({
                "Button.lua": ('local b = CreateFrame("Button", "Toy_Minimap", Minimap)\n'
                               'b:SetPoint("CENTER", Minimap, "CENTER", 0, 0)\n'
                               "local x, y = Minimap:GetCenter()\nlocal s = Minimap:GetEffectiveScale()\n"
                               'Setting(cat, "minimap", "Minimap button")\nlocal ROWS = { "Minimap", { "minimap" } }\n'),
                "Toy.xml": '<Ui><Button name="ToyButton" parent="Minimap"/></Ui>\n',
            }), [])
            self.assertEqual(touched({
                "Map.lua": ("Minimap:SetMaskTexture(path)\nMinimapCluster.ignore = true\n"
                            '_G["MinimapZoomIn"]:Hide()\n'),
            }), [("Minimap", "Map.lua:1"), ("MinimapCluster", "Map.lua:2"), ("MinimapZoomIn", "Map.lua:3")])
            # A function of the family counts wherever it is named.
            self.assertEqual(touched({"Hook.lua": 'hooksecurefunc("Minimap_Update", f)\n'}),
                             [("Minimap_Update", "Hook.lua:1")])


class PiecemealCleanup(unittest.TestCase):
    def test_saved_keys_cleared_one_by_one_are_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Old", {
                "Old.toc": "## Title: Old\n## SavedVariables: Old_DB\nOld.lua\n",
                "Old.lua": 'Old_DB["Gone One"] = nil\nOld_DB.gone2 = nil\nlocal x = nil\n',
            })
            write(root / "Swept", {
                "Swept.toc": "## Title: Swept\n## SavedVariables: Swept_DB\nSwept.lua\n",
                "Swept.lua": "for k in pairs(Swept_DB) do if not OWNED[k] then Swept_DB[k] = nil end end\n"
                             'Swept_DB["One"] = nil\n',
            })
            found = HOLES.piecemeal_cleanup(HOLES.Addon(root / "Old"))
            self.assertEqual([(f["key"], f["where"]) for f in found], [("Gone One", "Old.lua:1"), ("gone2", "Old.lua:2")])
            self.assertEqual(HOLES.piecemeal_cleanup(HOLES.Addon(root / "Swept")), [])   # one line is no pattern


class Gaps(unittest.TestCase):
    def test_every_gap_comment_is_listed_with_the_lines_that_go_on_from_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Toy", {
                "Toy.toc": "## Title: Toy\nToy.lua\nUnloaded.lua\n",
                "Toy.lua": ("local x = 1\n"
                            "-- GAP: no event when a unit's distance changes; a DLL\n"
                            "--   should give UNIT_DISTANCE_THRESHOLD_UPDATE.\n"
                            "-- GAP: no chat filter (ChatFrame_AddMessageEventFilter).\n"
                            "local function Watch() end\n"
                            "    -- GAP: one line only\n"
                            "--\n"
                            "-- not part of it\n"
                            "local s = '-- GAP: in a string, not a comment'\n"),
            })
            found = HOLES.gaps(HOLES.Addon(root / "Toy"))
        self.assertEqual(found, [
            {"where": "Toy.lua:2", "text": "no event when a unit's distance changes; a DLL "
                                           "should give UNIT_DISTANCE_THRESHOLD_UPDATE."},
            {"where": "Toy.lua:4", "text": "no chat filter (ChatFrame_AddMessageEventFilter)."},
            {"where": "Toy.lua:6", "text": "one line only"},
        ])


class ReplacementUnless(unittest.TestCase):
    def test_a_file_already_on_the_event_is_no_lead(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Toy", {
                "Toy.toc": "## Title: Toy\nPoll.lua\nEvent.lua\n",
                "Poll.lua": "C_Timer.NewTicker(0.25, function() return UnitInRange('party1') end)\n",
                "Event.lua": "local f = CreateFrame('Frame')\nf:RegisterEvent(\"UNIT_IN_RANGE_UPDATE\")\nlocal r = UnitInRange('party1')\n",
            })
            leads = {x["id"]: x for x in HOLES.replacements(HOLES.Addon(root / "Toy"))}
            self.assertEqual(leads["range-poll-ticker"]["where"], ["Poll.lua:1"])

    def test_an_addon_on_the_set_store_has_no_swap_engine(self):
        # GearRack 2026-11-29: sets by UseEquipmentSet in one file, a slot
        # pickup (a poison on a weapon) in another; "unless_scope": "addon".
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {"Sets.lua": "C_EquipmentSet.UseEquipmentSet(id)\n", "Bar.lua": "PickupInventoryItem(16)\n"}
            write(root / "Toy", dict(files, **{"Toy.toc": "## Title: Toy\nSets.lua\nBar.lua\n"}))
            leads = {x["id"] for x in HOLES.replacements(HOLES.Addon(root / "Toy"))}
            self.assertNotIn("own-set-swap-engine", leads)
            write(root / "Old", {"Old.toc": "## Title: Old\nBar.lua\n", "Bar.lua": "PickupInventoryItem(16)\n"})
            leads = {x["id"] for x in HOLES.replacements(HOLES.Addon(root / "Old"))}
            self.assertIn("own-set-swap-engine", leads)

    def test_a_reactive_spell_named_in_a_tip_is_no_guess(self):
        # BattleText 2026-12-02: Riposte in a test line and a tip; Notices.lua
        # asks C_Spell.IsSpellReactiveReady.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {"Ready.lua": "local ready = C_Spell.IsSpellReactiveReady(id)\n",
                     "Page.lua": 'local tip = "Riposte!, Overpower! and the like"\n'}
            write(root / "Toy", dict(files, **{"Toy.toc": "## Title: Toy\nReady.lua\nPage.lua\n"}))
            self.assertNotIn("reactive-spell-by-hand", {x["id"] for x in HOLES.replacements(HOLES.Addon(root / "Toy"))})
            write(root / "Old", {"Old.toc": "## Title: Old\nOld.lua\n",
                                 "Old.lua": 'if arg1 == "DODGE" then Show("Overpower") end\n'})
            self.assertIn("reactive-spell-by-hand", {x["id"] for x in HOLES.replacements(HOLES.Addon(root / "Old"))})


class RuleShapes2026_11_25(unittest.TestCase):
    """Three rules hit code their own finding does not describe (the rebuilds'
    lead scan, 2026-11-25): the player's own mana, the stock macro label, a
    scale read on UI_SCALE_CHANGED. The shapes they are about still hit."""

    def leads(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Toy", dict(files, **{"Toy.toc": "## Title: Toy\n" + "\n".join(files) + "\n"}))
            return {x["id"]: x["where"] for x in HOLES.replacements(HOLES.Addon(root / "Toy"))}

    def test_quiet_on_what_the_findings_do_not_describe(self):
        leads = self.leads({
            "Energy.lua": 'local full = UnitMana("player") == UnitManaMax("player")\n',
            "Slots.lua": "b.label:SetText(GetActionText(slot))\n",
            "Size.lua": 'f:RegisterEvent("UI_SCALE_CHANGED")\nlocal k = UIParent:GetScale()\n',
        })
        for rule in ("power-polled", "superwow-action-text", "ui-scale-poll"):
            self.assertNotIn(rule, leads)

    def test_the_shapes_they_are_about_still_hit(self):
        leads = self.leads({
            "Raid.lua": "local max = UnitManaMax(b.unit)\n",
            "Bar.lua": "local text, kind, id = GetActionText(slot)\nlocal id2 = select(3, GetActionText(s))\n",
            "Poll.lua": "C_Timer.NewTicker(1, function() k = UIParent:GetScale() end)\n",
        })
        self.assertEqual(leads["power-polled"], ["Raid.lua:1"])
        self.assertEqual(leads["superwow-action-text"], ["Bar.lua:1", "Bar.lua:2"])
        self.assertEqual(leads["ui-scale-poll"], ["Poll.lua:1"])


class RuleShapes2026_12_02(unittest.TestCase):
    """AutoArena's audit, 2026-12-02: three rules hit code their findings do not
    describe (a drag's OnUpdate and its clears, a cast bar that another file
    fills by SetTimerDuration, the visibility event handled through a table of
    handlers). A deprecated NamPower toggle is a new rule."""

    def leads(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Toy", dict(files, **{"Toy.toc": "## Title: Toy\n" + "\n".join(files) + "\n"}))
            return {x["id"]: x["where"] for x in HOLES.replacements(HOLES.Addon(root / "Toy"))}

    def test_quiet_on_what_the_findings_do_not_describe(self):
        leads = self.leads({
            "Drag.lua": 'b:SetScript("OnDragStart", function() this:SetScript("OnUpdate", Drag) end)\n'
                        'b:SetScript("OnDragStop", function() this:SetScript("OnUpdate", nil) end)\n',
            "Read.lua": "local name = C_Spell.UnitCastingInfo(g)\n",
            "Fill.lua": "bar:SetTimerDuration(span, 0, 0)\n",
            "Seen.lua": "local HANDLE = { UNIT_VISIBILITY_CHANGED = function(e) end }\nlocal v = UnitIsVisible(g)\n",
        })
        for rule in ("countdown-text-per-frame", "cast-bar-value-per-frame", "visibility-polled"):
            self.assertNotIn(rule, leads)

    def test_hidden_numbers_beside_a_formatter_are_no_lead(self):
        # ActionBars' red loss swipe hides its numbers; its cooldowns already count with
        # the formatter the rule advises (audit 2026-12-02).
        leads = self.leads({"Look.lua": "cd:SetCountdownFormatter(f)\n",
                            "Loss.lua": "loss:SetHideCountdownNumbers(true)\n"})
        self.assertNotIn("countdown-text-ticker", leads)
        leads = self.leads({"Text.lua": "cd:SetHideCountdownNumbers(true)\n"})
        self.assertEqual(leads["countdown-text-ticker"], ["Text.lua:1"])

    def test_the_shapes_they_are_about_still_hit(self):
        leads = self.leads({
            "Clock.lua": 'f:SetScript("OnUpdate", function() t:SetText(Left()) end)\n',
            "Cast.lua": "local name = UnitCastingInfo(u)\n",
            "Poll.lua": "C_Timer.NewTicker(1, function() return UnitIsVisible(g) end)\n",
            "Go.lua": 'SetCVar("NP_EnableSpellGoEvents", "1")\n',
        })
        self.assertEqual(leads["countdown-text-per-frame"], ["Clock.lua:1"])
        self.assertEqual(leads["cast-bar-value-per-frame"], ["Cast.lua:1"])
        self.assertEqual(leads["visibility-polled"], ["Poll.lua:1"])
        self.assertEqual(leads["nampower-deprecated-toggle"], ["Go.lua:1"])

    def test_nampower_unit_event_cvars_without_effect(self):
        # 5.0.3 retired four; the GUID ones still work.
        leads = self.leads({"Raid.lua": 'SetCVar("NP_EnableUnitEventsRaid", "0")\n',
                            "Guid.lua": 'SetCVar("NP_EnableUnitEventsGuid", "0")\n'})
        self.assertEqual(leads["nampower-deprecated-toggle"], ["Raid.lua:1"])

    def test_a_saved_macro_run_by_its_text(self):
        # ActionBars' Free.lua (2026-12-25); text that is no saved macro's is no lead.
        leads = self.leads({"Free.lua": "local _, _, body = GetMacroInfo(a.name)\n"
                                        "if body then RunMacroText(body) end\n",
                            "Own.lua": 'RunMacroText("/cast Renew")\n'})
        self.assertEqual(leads["saved-macro-by-its-text"], ["Free.lua:1"])

    def test_what_the_dll_tells_of_guids_cooldowns_and_the_inbox(self):
        # AutoPVP and Mail (2026-12-27).
        leads = self.leads({
            "Guid.lua": 'if string.find(guid, "^0x00000000") then n = 1 end\n',
            "Cool.lua": 'cd = GetSpellRecField(s, "recoveryTime")\nm = GetSpellRecField(s, "effectMechanic")\n',
            "Inbox.lua": "wait = fetched + 60.5 - GetTime()\nCheckInbox()\n"})
        self.assertEqual(leads["player-guid-by-its-text"], ["Guid.lua:1"])
        self.assertEqual(leads["base-cooldown-from-fields"], ["Cool.lua:1"])
        self.assertEqual(leads["inbox-minute-by-hand"], ["Inbox.lua:1"])

    def test_a_reagent_count_made_by_hand(self):
        # ActionBars' Free.lua and Slots.lua (2026-12-26); a count used as a number is no lead.
        leads = self.leads({"Count.lua": "if IsConsumableSpell(s) then n = C_Spell.GetSpellCastCount(s) end\n"})
        self.assertEqual(leads["reagent-count-by-hand"], ["Count.lua:1"])
        self.assertNotIn("reagent-count-by-hand", self.leads({"Low.lua": "low = C_Spell.GetSpellCastCount(s) < 5\n"}))

    def test_rounding_and_looking_up_by_hand(self):
        # 14 addons and Mail (2026-12-28); a plain floor, or a loop that does more, is no lead.
        leads = self.leads({
            "Round.lua": "x = math.floor(a * 10 + 0.5) / 10\ny = floor(b + .5)\nz = math.floor(c / 2)\n",
            "List.lua": "for _, v in ipairs(t) do if v == x then return true end end\n"
                        "for _, v in ipairs(t) do if v == x then n = n + 1 end end\n"})
        self.assertEqual(leads["round-by-floor"], ["Round.lua:1", "Round.lua:2"])
        self.assertEqual(leads["value-in-list-loop"], ["List.lua:1"])


class RuleShapesGearRack(unittest.TestCase):
    """GearRack's audit, 2026-12-02: four rules hit code their findings do not
    describe (a gate that keeps the stock click from running, an Alt read at the
    click, a loop that makes one row per form, a slot's own pickup). The shapes
    they are about still hit."""

    def leads(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Toy", dict(files, **{"Toy.toc": "## Title: Toy\n" + "\n".join(files) + "\n"}))
            return {x["id"]: x["where"] for x in HOLES.replacements(HOLES.Addon(root / "Toy"))}

    def test_quiet_on_what_the_findings_do_not_describe(self):
        leads = self.leads({
            "Sheet.lua": 'local stock = b:GetScript("OnClick")\n'
                         'b:SetScript("OnClick", function(...)\n'
                         '    if not IsAltKeyDown() then return stock(...) end\n'
                         '    Toggle()\nend)\n',
            "Rows.lua": "for i = 1, GetNumShapeshiftForms() do Add(select(2, GetShapeshiftFormInfo(i))) end\n"
                        "local now = GetShapeshiftForm()\n",
            "Menu.lua": "if SpellIsTargeting() then PickupInventoryItem(16) end\n"
                        "local free = C_Container.GetContainerNumFreeSlots(0)\nPickupInventoryItem(s) PutItemInBackpack()\n",
        })
        for rule in ("hand-rolled-hookscript", "modifier-release-polled", "shapeshift-form-loop",
                     "bag-walk-to-pick-up-item"):
            self.assertNotIn(rule, leads)

    def test_the_shapes_they_are_about_still_hit(self):
        leads = self.leads({
            "Hook.lua": 'local old = GameTooltip:GetScript("OnShow")\n'
                        'GameTooltip:SetScript("OnShow", function() if old then old() end Mine() end)\n',
            "Poll.lua": 'f:SetScript("OnUpdate", function()\n    if not IsShiftKeyDown() then Done() end\nend)\n',
            "Form.lua": "for i = 1, GetNumShapeshiftForms() do\n"
                        "    local _, name, active = GetShapeshiftFormInfo(i) if active then return name end\nend\n",
            "Walk.lua": "for bag = 0, 4 do for slot = 1, GetContainerNumSlots(bag) do\n"
                        "    if GetContainerItemLink(bag, slot) == want then PickupContainerItem(bag, slot) end\nend end\n",
        })
        self.assertEqual(leads["hand-rolled-hookscript"], ["Hook.lua:1"])
        self.assertEqual(leads["modifier-release-polled"], ["Poll.lua:1"])
        self.assertEqual(leads["shapeshift-form-loop"], ["Form.lua:1"])
        self.assertEqual(leads["bag-walk-to-pick-up-item"], ["Walk.lua:2"])


class RuleRequires(unittest.TestCase):
    """AutoBG's audit, 2026-12-02: the spell-cast rule's finding is a lead only
    beside SuperWoW's UNIT_CASTEVENT, but it hit AutoBG's GUID-registered
    UNIT_SPELLCAST_SUCCEEDED, its only cast source. "requires" makes it ask."""

    def leads(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Toy", dict(files, **{"Toy.toc": "## Title: Toy\n" + "\n".join(files) + "\n"}))
            return {x["id"]: x["where"] for x in HOLES.replacements(HOLES.Addon(root / "Toy"))}

    def test_one_cast_source_is_no_lead(self):
        leads = self.leads({"Casts.lua": 'f:RegisterGUIDEvent("UNIT_SPELLCAST_SUCCEEDED", g)\n'})
        self.assertNotIn("spellcast-succeeded-beside-castevent", leads)

    def test_two_cast_sources_are_one(self):
        leads = self.leads({"Casts.lua": 'f:RegisterGUIDEvent("UNIT_SPELLCAST_SUCCEEDED", g)\n',
                            "Swing.lua": 'f:RegisterEvent("UNIT_CASTEVENT")\n'})
        self.assertEqual(leads["spellcast-succeeded-beside-castevent"], ["Casts.lua:1"])


class XmlScriptGhosts(unittest.TestCase):
    def test_a_function_an_xml_script_calls_that_nothing_defines_is_a_ghost(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Probe", {
                "Probe.toc": "## Title: Probe\nProbe.xml\nProbe.lua\n",
                "Probe.lua": "function ProbeKnown() end\n",
                "Probe.xml": '<Ui><Button name="ProbeButton"><Scripts><OnClick>ProbeKnown(); ProbeMissing(this);</OnClick></Scripts></Button></Ui>',
            })
            probe = HOLES.Addon(root / "Probe")
            ghosts = HOLES.ghosts(probe, [probe], set(), set(), set())
        self.assertEqual([g["name"] for g in ghosts], ["ProbeMissing"])
        self.assertIn("(script)", ghosts[0]["where"][0])


class FrameNamesFromHelpersAndParents(unittest.TestCase):
    """GearRack 2026-11-08: names made through a helper (a panel maker that passes its
    name on to UI.Button, then CreateFrame) and $parent under parent="X" were ghosts."""

    def test_helper_names_and_explicit_parents_are_defined(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Probe", {
                "Probe.toc": "## Title: Probe\nProbe.xml\nUI.lua\nProbe.lua\n",
                "UI.lua": "local UI = {}\nfunction UI.Button(name, parent)\n    return CreateFrame(\"Button\", name, parent)\nend\n",
                "Probe.lua": ("function Probe.Pill(frame, name, label)\n    return UI.Button(name, frame)\nend\n"
                              "Probe.Pill(UIParent, \"ProbeNext\", \"Next\")\n"
                              "ProbeNext:Show() ProbeOwnerCD:Show() ProbeMissing:Show()\n"),
                "Probe.xml": ('<Ui><Frame name="ProbeHolder"><Frames><Button name="ProbeOwner"/>'
                              '<Cooldown name="$parentCD" parent="ProbeOwner"/></Frames></Frame></Ui>'),
            })
            probe = HOLES.Addon(root / "Probe")
            ghosts = HOLES.ghosts(probe, [probe], {"CreateFrame", "UIParent"}, set(), set())
        self.assertEqual([g["name"] for g in ghosts], ["ProbeMissing"])


class FalseAlarms2026_11_14(unittest.TestCase):
    """A template's $parent children, a helper's name .. "Close" child, a function another
    addon calls, and saved keys that are data were all reported as holes."""

    def test_template_children_and_helper_suffixes_are_defined(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Probe", {
                "Probe.toc": "## Title: Probe\nProbe.xml\nUI.lua\nProbe.lua\n",
                "Probe.xml": ('<Ui><Frame name="ProbeSlots" virtual="true"><Frames>'
                              '<Button name="$parent0"/></Frames></Frame>'
                              '<Frame name="ProbeMain"><Frames><Frame name="$parentBags" inherits="ProbeSlots"/>'
                              '</Frames></Frame></Ui>'),
                "UI.lua": ("local UI = {}\nfunction UI.Window(name, title)\n"
                           "    local f = CreateFrame(\"Frame\", name)\n"
                           "    local close = CreateFrame(\"Button\", name .. \"Close\", f)\nend\n"),
                "Probe.lua": "UI.Window(\"ProbeFrame\", \"x\")\nProbeMainBags0:Show() ProbeFrameClose:Show() ProbeGone:Show()\n",
            })
            probe = HOLES.Addon(root / "Probe")
            ghosts = HOLES.ghosts(probe, [probe], {"CreateFrame"}, set(), set())
        self.assertEqual([g["name"] for g in ghosts], ["ProbeGone"])

    def test_a_function_another_addon_calls_is_not_dead(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Lib", {"Lib.toc": "## Title: Lib\nLib.lua\n",
                                 "Lib.lua": "function Lib_Shared()\nend\nfunction Lib_Dead()\nend\n"})
            write(root / "User", {"User.toc": "## Title: User\nUser.lua\n", "User.lua": "Lib_Shared()\n"})
            lib, user = HOLES.Addon(root / "Lib"), HOLES.Addon(root / "User")
            self.assertEqual([f["name"] for f in HOLES.unreferenced_functions(lib, [lib, user])], ["Lib_Dead"])

    def test_a_replaced_stock_function_is_not_dead(self):
        # The game's Bindings.xml calls ActionButtonDown; ActionBars replaces it (2026-12-02).
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Bars", {"Bars.toc": "## Title: Bars\nBars.lua\n",
                                  "Bars.lua": "function ActionButtonDown(i)\nend\nfunction Bars_Dead()\nend\n"})
            bars = HOLES.Addon(root / "Bars")
            found = HOLES.unreferenced_functions(bars, [bars], {"ActionButtonDown"})
            self.assertEqual([f["name"] for f in found], ["Bars_Dead"])

    def test_saved_data_keys_are_not_stale_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Box", {"Box.toc": "## Title: Box\n## SavedVariables: Box_DB\nBox.lua\n",
                                 "Box.lua": "Box_DB = Box_DB or {}\nlocal s, n = Box_DB.Spy, Box_DB.Names\nif s.Range then end\n"})
            saved = ("Box_DB = { ['Claude of Realm'] = 1, Old = 1, ['Realm|Horde'] = { Ann = 1 },"
                     " Names = { Ann = 1, Bob = 2, Cid = 3 }, Spy = { Range = 1, Gone = 1 } }")
            wtf = root / "WTF"
            write(wtf / "Account" / "A" / "SavedVariables", {"Box.lua": saved})
            result = HOLES.saved_settings(HOLES.Addon(root / "Box"), wtf)
        self.assertEqual(sorted(s["key"] for s in result["not_in_code"]), ["Gone", "Old"])



class AnsweredLeads2026_12_05(unittest.TestCase):
    """The leads of 2026-12-05 were all read and none was work: a line answered says
    so with the linter's marker, next to the code it answers for."""

    def leads(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Toy", dict(files, **{"Toy.toc": "## Title: Toy\n" + "\n".join(files) + "\n"}))
            return {x["id"]: x["where"] for x in HOLES.replacements(HOLES.Addon(root / "Toy"))}

    def test_a_marked_line_is_no_lead_and_the_next_one_still_is(self):
        leads = self.leads({"Look.lua":
            "local a = UnitIsVisible(u) -- vanillaforge-ignore: visibility-polled (once, at a click)\n"
            "local b = UnitIsVisible(v)\n"})
        self.assertEqual(leads["visibility-polled"], ["Look.lua:2"])

    def test_a_marker_for_another_rule_silences_nothing(self):
        leads = self.leads({"Look.lua": "local a = UnitIsVisible(u) -- vanillaforge-ignore: K1\n"})
        self.assertEqual(leads["visibility-polled"], ["Look.lua:1"])


class RuleShapes2026_12_13(unittest.TestCase):
    """VanillaForge's audit, 2026-12-13: ClassicAPI passes positional handler
    arguments by default, and the rebuilt addons still read the 1.12 global
    `this` (223 reads in 15 addons). Prose that says "this" is no lead."""

    def leads(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Toy", dict(files, **{"Toy.toc": "## Title: Toy\n" + "\n".join(files) + "\n"}))
            return {x["id"]: x for x in HOLES.replacements(HOLES.Addon(root / "Toy"))}

    def test_quiet_on_self_and_on_prose(self):
        leads = self.leads({"Page.lua":
            'b:SetScript("OnClick", function(self, button) self:Hide() end)\n'
            'Check(row, "Show this bar.")\n'
            'Slider(row, "Power gained, smaller than this, does not show.")\n'
            'local thisFrame = f\n'
            'local v = t.this\n'
            '-- this:Hide() in a comment\n'})
        self.assertNotIn("this-global", leads)

    def test_reads_of_the_global_hit(self):
        leads = self.leads({"Old.lua":
            'b:SetScript("OnClick", function() this:Hide() end)\n'
            'local v = this.value\n'
            'local b = this\n'
            'if this == f then end\n'
            'Tip(this)\n'})
        self.assertEqual(leads["this-global"]["hits"], 5)
        self.assertEqual(leads["this-global"]["where"], ["Old.lua:1", "Old.lua:2", "Old.lua:3"])


class GearRack2026_12_13(unittest.TestCase):
    """GearRack's audit, 2026-12-13: item IDs parsed out of link text (four places),
    and its replacement of ClassicAPI's EquipmentManager_EquipSet called unused."""

    def leads(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Toy", dict(files, **{"Toy.toc": "## Title: Toy\n" + "\n".join(files) + "\n"}))
            return {x["id"]: x for x in HOLES.replacements(HOLES.Addon(root / "Toy"))}

    def test_an_id_read_from_link_text_hits(self):
        leads = self.leads({"Old.lua":
            'local id = tonumber(string.match(GetInventoryItemLink("player", 13) or "", "item:(%d+)"))\n'
            "local _, _, id2 = string.find(link, 'item:(%d+):')\n"})
        self.assertEqual(leads["item-id-from-link-text"]["hits"], 2)

    def test_an_id_read_from_the_dll_is_quiet(self):
        leads = self.leads({"New.lua":
            'local id = GetInventoryItemID("player", 13)\n'
            "local link = 'item:' .. id\n"
            "local id2 = C_Item.GetItemInfoInstant(link)\n"})
        self.assertNotIn("item-id-from-link-text", leads)

    def test_a_function_of_classicapis_library_is_the_games(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "up" / "classicapi" / "src" / "embed" / "AddOns" / "Lib" / "Util", {
                "EquipmentManager.lua": "function EquipmentManager_EquipSet(setID)\nend\n"})
            write(root / "up" / "classicapi" / "docs", {"Notes.md": "# Notes\nfunction DocOnly_Name() end\n"})
            saved = HOLES.UPSTREAM, HOLES.FRAMEXML, HOLES.WOTLK_CATALOG
            HOLES.UPSTREAM, HOLES.FRAMEXML, HOLES.WOTLK_CATALOG = root / "up", root / "fx", root / "none.md"
            try:
                game, docs, _, _ = HOLES.known_names()
            finally:
                HOLES.UPSTREAM, HOLES.FRAMEXML, HOLES.WOTLK_CATALOG = saved
            self.assertIn("EquipmentManager_EquipSet", game)
            self.assertNotIn("DocOnly_Name", game)
            self.assertIn("DocOnly_Name", docs)


if __name__ == "__main__":
    unittest.main()
