"""The pages, a first login over the old file, Move text areas and the combat log
filter (spec BattleText.md 4.5, tests 1, 2, 12 and 13). BattleText 1.0, written
new 2026-11-22; 1.1.0 (2026-11-29) brings the main page's look and alerts and a
Lines page. Every test logs in fresh (no /reload).
"""
import unittest
from pathlib import Path
from bt_env import load, CLAUDE_243

PAGE = "settingsWindow.find('BattleText')"
PAGES = {name: f"settingsWindow.find('{name}')" for name in ("Alerts", "Hits", "Numbers", "Notices")}
DEFAULTS = {"enabled": True, "minimap": True, "size": 20, "speed": 75, "font": "INTER", "icons": True,
            "inMelee": True, "inSpells": True, "inDots": True, "inMisses": True, "inHeals": True, "inHots": True,
            "outMelee": True, "outSpells": True, "outDots": True, "outMisses": True, "outHeals": True,
            "outHots": True, "throttleDots": 0, "throttleHots": 0, "throttlePower": 0, "minDamage": 0, "minHeals": 0, "minPower": 0, "numbers": "plain", "overkill": False,
            "tailAbsorb": True, "tailBlock": True, "tailResist": True, "tailCrushing": True, "tailGlancing": True,
            "tailOverheal": True, "hideOverheals": True, "merge": True, "auras": True, "combat": True,
            "power": True,
            "combo": True, "progress": True, "honor": True, "kills": True, "extras": True,
            "loot": False, "lootQuality": 1, "money": False, "emotes": False, "enemyBuffs": False,
            "manaGains": True, "alertWindfury": True, "alertLowHealth": False, "alertLowMana": True,
            "alertClearcasting": True, "alertReady": True, "alertCooldowns": False, "cooldownMin": 3,
            "lowHealth": 40, "lowMana": 35}
MAIN = ("Show battle text|Text|Text size|Scroll speed|Font|Spell icons|Move text areas|Test|"
        "The BattleText window|Each line|Areas|Hidden spells|Spells|Triggers|Profiles|Minimap button")
HITS = ("Hits on you|Melee|Spells|Damage over time|Misses|Heals|Heals over time|"
        "Your hits|Melee|Spells|Damage over time|Misses|Heals|Heals over time")
NUMBERS = ("Hide damage below|Hide heals below|Hide power below|Number style|Overkill|Hide full overheals|"
           "Collect ticks|Damage over time|Heals over time|Power gains|Merge like lines|"
           "Partial effects|Absorbed|Blocked|Resisted|Crushing|Glancing|Overheal")
REAL = Path.home() / "Desktop" / "OctoWoW" / "WTF" / "Account" / "NIKORULES" / "SavedVariables" / "BattleText.lua"


def rows(lua, page=PAGE):
    """The names of the rows a player sees, in order."""
    return lua.eval(f'''(function()
        local out = {{}}
        for _, r in ipairs({page}.layout.rows) do
            if settingsWindow.visible(r) then out[#out + 1] = r:GetName() end
        end
        return table.concat(out, '|')
    end)()''')


class Page(unittest.TestCase):
    def test_a_rogue_who_knows_riposte(self):
        lua = load(setup="known.Riposte = 'Interface\\\\Icons\\\\Ability_Warrior_Challange'")
        self.assertEqual(rows(lua), MAIN)
        self.assertEqual(rows(lua, PAGES["Alerts"]), "Windfury!|Low Health!|Low Health! below|Ready alerts|Cooldowns|Cooldowns ready|"
                         "Shortest cooldown")
        self.assertEqual(rows(lua, PAGES["Hits"]), HITS)
        self.assertEqual(rows(lua, PAGES["Numbers"]), NUMBERS)
        self.assertEqual(rows(lua, PAGES["Notices"]), "You|Buffs and debuffs|Combat|Power|Combo points|"
                         "Extra attacks and more|Progress|XP and skill-ups|Honor and reputation|Killing blows|"
                         "Loot|Loot|Loot from|Money|Around you|Creature emotes|Your enemy target's buffs")
        for key, value in DEFAULTS.items():
            self.assertEqual(lua.eval(f"BattleTextDB.{key}"), value, key)
            self.assertEqual(lua.eval(f"Settings.GetSetting('BattleText_{key}'):GetDefaultValue()"), value, key)

    def test_a_mage_has_the_mana_rows_and_clearcasting(self):
        lua = load(setup="playerClass = 'MAGE'")
        self.assertEqual(rows(lua, PAGES["Alerts"]), "Windfury!|Low Health!|Low Health! below|Low Mana!|Low Mana! below|Clearcasting!|Cooldowns|"
                         "Cooldowns ready|Shortest cooldown")
        self.assertIn("|Power|All mana gains|Extra attacks and more|", rows(lua, PAGES["Notices"]))
        self.assertNotIn("Combo points", rows(lua, PAGES["Notices"]))

    def test_defaults_put_each_back_and_leave_the_places(self):
        lua = load(setup="playerClass = 'MAGE'")
        lua.execute("BattleTextDB.areas = { Incoming = { x = 1, y = 2 } } BattleTextDB.minimapAngle = 40")
        changed = {bool: lambda v: "false" if v else "true", int: lambda v: str(v + 5), str: lambda v: "'FRIZ'"}
        for key, value in DEFAULTS.items():
            lua.execute(f"settingsWindow.use('BattleText_{key}', {changed[type(value)](value)})")
        lua.execute(f"settingsWindow.defaults({PAGE})")
        for page in PAGES.values():
            lua.execute(f"settingsWindow.defaults({page})")
        for key, value in DEFAULTS.items():
            self.assertEqual(lua.eval(f"BattleTextDB.{key}"), value, key)
        self.assertEqual(lua.eval("BattleTextDB.areas.Incoming.x"), 1)
        self.assertEqual(lua.eval("BattleTextDB.minimapAngle"), 40)

    def test_bt_opens_the_page(self):
        lua = load()
        self.assertEqual(lua.eval("SLASH_BATTLETEXT1"), "/bt")
        self.assertIsNone(lua.eval("SLASH_BATTLETEXT2"))
        lua.execute("SlashCmdList.BATTLETEXT('')")
        self.assertEqual(lua.eval("settingsWindow.opened:GetName()"), "BattleText")


class FirstLogin(unittest.TestCase):
    def test_the_old_file_is_swept_and_the_defaults_filled(self):
        lua = load(CLAUDE_243)
        self.assertIsNone(lua.eval("BattleTextDB.UserDisabled"))
        self.assertIsNone(lua.eval("BattleTextDB.Profiles"))
        for key, value in DEFAULTS.items():
            self.assertEqual(lua.eval(f"BattleTextDB.{key}"), value, key)

    @unittest.skipUnless(REAL.exists(), "no client")
    def test_claudes_real_243_file(self):
        lua = load(REAL.read_bytes().decode("utf-8", errors="replace"))
        keys = lua.eval("(function() local t = {} for k in pairs(BattleTextDB) do t[#t + 1] = k end "
                        "table.sort(t) return table.concat(t, ',') end)()")
        self.assertEqual(keys, ",".join(sorted(list(DEFAULTS) + ["filters", "spells", "kinds", "triggers", "profile"])))

    def test_an_empty_file(self):
        lua = load("BattleTextDB = {}")
        for key, value in DEFAULTS.items():
            self.assertEqual(lua.eval(f"BattleTextDB.{key}"), value, key)

    def test_a_stray_area_goes_and_a_saved_place_is_used(self):
        lua = load("BattleTextDB = { areas = { Pet = { x = 1, y = 1 }, Outgoing = { x = 40, y = 50 },"
                   " Incoming = { x = 'a' } } }", world=False)
        self.assertIsNone(lua.eval("BattleTextDB.areas.Pet"))
        self.assertIsNone(lua.eval("BattleTextDB.areas.Incoming"))
        self.assertEqual(list(lua.eval("{__addon_ns.areas.Outgoing.frame:GetPoint(1)}").values())[2:], ["CENTER", 40, 50])
        self.assertTrue(lua.eval("select(2, __addon_ns.areas.Outgoing.frame:GetPoint(1)) == UIParent"))

    def test_the_areas_stand_before_the_first_frame_and_nothing_is_cached(self):
        lua = load(world=False)
        for name, x, y in (("Incoming", -159, -46), ("Outgoing", 153, -43), ("Notification", -5, 169)):
            point = list(lua.eval(f"{{__addon_ns.areas.{name}.frame:GetPoint(1)}}").values())
            self.assertEqual(point[0], "BOTTOM")
            self.assertEqual(point[2:], ["CENTER", x, y], name)
            self.assertIsNone(lua.eval(f"__addon_ns.areas.{name}.frame:GetName()"))
        self.assertEqual(lua.eval("#restoring"), 0)


class Move(unittest.TestCase):
    def handles(self, lua):
        return lua.eval('''(function()
            local out = {}
            for _, w in ipairs(widgets) do
                if w.kind == "Button" and w.parent == BattleTextMover and w.scripts.OnDragStart then out[#out + 1] = w end
            end
            return out
        end)()''')

    def test_the_button_shows_three_handles_a_drag_saves_a_right_click_restores(self):
        lua = load()
        lua.execute(f"settingsWindow.click(settingsWindow.row({PAGE}, 'Move text areas'))")
        self.assertTrue(lua.eval("BattleTextMover:IsShown()"))
        self.assertEqual(len(self.handles(lua)), 3)
        # The Outgoing handle dragged: its centre 100 right of and 20 above the screen's.
        lua.execute('''for _, w in ipairs(widgets) do
            if w.kind == "Button" and w.parent == BattleTextMover and w.scripts.OnDragStart then
                local _, _, _, x = w:GetPoint(1)
                if x == 153 then dragged = w end
            end
        end
        run(dragged, "OnDragStart")
        dragged.left, dragged.top = 512 + 100 - 60, 384 + 20 + 12
        run(dragged, "OnDragStop")''')
        self.assertEqual((lua.eval("BattleTextDB.areas.Outgoing.x"), lua.eval("BattleTextDB.areas.Outgoing.y")), (100, 20))
        self.assertEqual(list(lua.eval("{__addon_ns.areas.Outgoing.frame:GetPoint(1)}").values())[3:], [100, 20])
        lua.execute('run(dragged, "OnClick", "RightButton")')
        self.assertIsNone(lua.eval("BattleTextDB.areas.Outgoing"))
        self.assertEqual(list(lua.eval("{__addon_ns.areas.Outgoing.frame:GetPoint(1)}").values())[3:], [153, -43])

    def test_escape_hides_them(self):
        lua = load()
        lua.execute("__addon_ns.Move()")
        names = lua.eval("(function() local t = {} for _, n in ipairs(UISpecialFrames) do t[#t + 1] = n end "
                         "return table.concat(t, ',') end)()")
        self.assertIn("BattleTextMover", names.split(","))
        lua.execute("__addon_ns.Move()")
        self.assertEqual(names.count("BattleTextMover"), 1)


class Filter(unittest.TestCase):
    TARGET_AURAS = ("SPELL_AURA_APPLIED,SPELL_AURA_APPLIED_DOSE,SPELL_AURA_REMOVED", None, 0x10000)
    TARGET_CASTS = ("SPELL_CAST_START", 0x10000, None)

    def made(self, lua):
        return [(lua.eval(f"filters[{i}].events"), lua.eval(f"filters[{i}].source"), lua.eval(f"filters[{i}].dest"))
                for i in range(3, lua.eval("#filters") + 1)]

    def test_reset_and_set_to_you_once_with_no_pet_filter(self):
        lua = load()
        self.assertEqual(lua.eval("filters.resets"), 1)
        self.assertEqual((lua.eval("filters[1].source"), lua.eval("filters[1].dest")), (0x511, None))
        self.assertEqual((lua.eval("filters[2].source"), lua.eval("filters[2].dest")), (None, 0x511))
        events = lua.eval("filters[1].events").split(",")
        self.assertIn("SWING_DAMAGE", events)
        self.assertIn("PARTY_KILL", events)
        self.assertNotIn("SPELL_CAST_START", events)  # your casts come as UNIT_SPELLCAST_SUCCEEDED
        self.assertEqual(lua.eval("filters[1].events"), lua.eval("filters[2].events"))
        lua.execute('fire("PLAYER_ENTERING_WORLD")')
        self.assertEqual(lua.eval("filters.resets"), 1)
        self.assertIn(",COMBAT_LOG_EVENT,", lua.eval("listening()"))
        self.assertNotIn("COMBAT_LOG_EVENT_UNFILTERED", lua.eval("listening()"))

    def test_your_targets_auras_and_casts_only_while_something_reads_them(self):
        # A raid boss's every debuff reached Lua with no trigger and enemy buffs off (1.6.0).
        lua = load()
        self.assertEqual(self.made(lua), [])
        lua.execute("settingsWindow.use('BattleText_enemyBuffs', true)")
        self.assertEqual(self.made(lua), [self.TARGET_AURAS])
        lua.execute("settingsWindow.use('BattleText_enemyBuffs', false)")
        self.assertEqual(self.made(lua), [])
        lua.execute("__addon_ns.Window('triggers') run(__addon_ns.triggerPanel.new, 'OnClick') "
                    "t = BattleTextDB.triggers[1] __addon_ns.SetTrigger(t, 'spell', 'Renew')")
        self.assertEqual(self.made(lua), [], "an aura on you needs nothing of your target")
        lua.execute("__addon_ns.SetTrigger(t, 'unit', 'target')")
        self.assertEqual(self.made(lua), [self.TARGET_AURAS])
        lua.execute("__addon_ns.SetTrigger(t, 'when', 'targetCast')")
        self.assertEqual(self.made(lua), [self.TARGET_CASTS])
        lua.execute("__addon_ns.SetTrigger(t, 'on', false)")
        self.assertEqual(self.made(lua), [])

    def test_a_saved_target_trigger_sets_it_at_login(self):
        lua = load("BattleTextDB = { triggers = { { on = true, when = 'fade', unit = 'target', spell = 'Sunder Armor' } } }")
        self.assertEqual(lua.eval("filters.resets"), 1)
        self.assertEqual(self.made(lua), [self.TARGET_AURAS])


if __name__ == "__main__":
    unittest.main()
