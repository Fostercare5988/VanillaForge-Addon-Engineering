"""Stage 4 of the deep addon (2026-12-06): triggers and sounds. A trigger is one
"when" (Triggers.lua, BT.WHEN), what it watches and what shows; a kind of line and
a trigger can play a sound (BT.SOUNDS, PlaySoundFile); the Low Health! and Low
Mana! shares are the page's. Every test logs in fresh.
"""
import unittest
from bt_env import load

THUG = {"guid": "0xMOB", "name": "Defias Thug"}


def says(lua, code):
    lua.execute("forget() " + code + " step(0.3)")
    return lua.eval("texts()")


def trigger(lua, **fields):
    """A trigger made in the window, then given these fields."""
    lua.execute("__addon_ns.Window('triggers') run(__addon_ns.triggerPanel.new, 'OnClick')")
    for field, value in fields.items():
        v = repr(value) if not isinstance(value, bool) else ("true" if value else "false")
        lua.execute(f"__addon_ns.SetTrigger(BattleTextDB.triggers[#BattleTextDB.triggers], '{field}', {v})")


class Auras(unittest.TestCase):
    def test_an_aura_gained_on_you_shows_its_text_and_plays_its_sound(self):
        lua = load()
        trigger(lua, spell="Slice and Dice", text="%s up!", sound="raid")
        self.assertIn("Slice and Dice up!", says(lua, "cleu('SPELL_AURA_APPLIED', you, you, 6774, 'Slice and Dice', 1, 'BUFF')"))
        self.assertEqual(lua.eval("sounds[#sounds]"), "Sound\\Interface\\RaidWarning.wav")
        self.assertEqual(says(lua, "step(2) cleu('SPELL_AURA_APPLIED', you, you, 2983, 'Sprint', 1, 'BUFF')"), "[Sprint]")

    def test_stacks_show_when_they_reach_the_number(self):
        lua = load()
        trigger(lua, spell="sunder armor", value=3, text="%a %s")
        sunder = "cleu('SPELL_AURA_APPLIED_DOSE', mob, you, 11597, 'Sunder Armor', 1, 'DEBUFF', {})"
        self.assertNotIn("Sunder Armor", says(lua, sunder.format(2)).replace("[Sunder Armor 2]", ""))
        self.assertIn("3 Sunder Armor", says(lua, "step(2) " + sunder.format(3)))
        self.assertNotIn("4 Sunder Armor", says(lua, "step(2) " + sunder.format(4)))

    def test_a_fade_and_your_targets_auras(self):
        lua = load(setup="targetGUID = '0xMOB'")
        trigger(lua, when="fade", spell="Slice and Dice", text="%s gone")
        trigger(lua, when="aura", unit="target", spell="Blessing of Protection", text="BoP%n")
        self.assertIn("Slice and Dice gone", says(lua, "cleu('SPELL_AURA_REMOVED', you, you, 6774, 'Slice and Dice', 1, 'BUFF')"))
        self.assertEqual(says(lua, "cleu('SPELL_AURA_APPLIED', mob, mob, 1022, 'Blessing of Protection', 2, 'BUFF')"),
                         "BoP (Defias Thug)")
        self.assertEqual(says(lua, "step(2) cleu('SPELL_AURA_APPLIED', mob, mob2, 1022, 'Blessing of Protection', 2, 'BUFF')"), "")


class Shares(unittest.TestCase):
    def test_your_health_below_a_share_once_until_it_rises(self):
        lua = load()
        self.assertFalse(lua.eval("listensFor('UNIT_HEALTH', 'player')"))
        trigger(lua, when="health", value=50, text="Heal me! %a%%")
        self.assertTrue(lua.eval("listensFor('UNIT_HEALTH', 'player')"))
        self.assertEqual(says(lua, "health = 1400 fire('UNIT_HEALTH', 'player')"), "Heal me! 47%")
        self.assertEqual(says(lua, "step(2) health = 1000 fire('UNIT_HEALTH', 'player')"), "")
        self.assertEqual(says(lua, "step(2) health = 3000 fire('UNIT_HEALTH', 'player') health = 900 fire('UNIT_HEALTH', 'player')"),
                         "Heal me! 30%")

    def test_a_new_target_already_low_shows_at_once(self):
        lua = load()
        trigger(lua, when="health", unit="target", value=20, text="Execute%n")
        self.assertTrue(lua.eval("listensFor('UNIT_HEALTH', 'target')"))
        self.assertEqual(says(lua, "targetGUID = '0xMOB' target.health = 150 fire('PLAYER_TARGET_CHANGED')"),
                         "Execute (Defias Thug)")
        self.assertEqual(says(lua, "targetGUID = nil fire('PLAYER_TARGET_CHANGED')"), "")

    def test_the_target_power_share(self):
        lua = load(setup="targetGUID = '0xMOB'")
        trigger(lua, when="power", unit="target", value=10, text="OOM %a")
        self.assertEqual(says(lua, "target.power = 40 fire('UNIT_POWER_UPDATE', 'target', 'MANA')"), "OOM 8")

    def test_low_health_and_mana_alerts_take_the_pages_share(self):
        lua = load("BattleTextDB = { alertLowHealth = true, lowHealth = 60 }")
        self.assertIn("Low Health!", says(lua, "health = 1700 fire('UNIT_HEALTH', 'player')"))

    def test_what_changes_in_play_is_not_saved_or_exported(self):
        # 1.6.0 wrote last, armed and low into the saved trigger, so an export carried them.
        lua = load()
        trigger(lua, when="health", value=50, text="Heal me!")
        trigger(lua, spell="Slice and Dice")
        says(lua, "health = 1400 fire('UNIT_HEALTH', 'player') "
                  "cleu('SPELL_AURA_APPLIED', you, you, 6774, 'Slice and Dice', 1, 'BUFF')")
        self.assertEqual(lua.eval("texts()").count("!"), 2)
        for i in (1, 2):
            fields = lua.eval(f"(function() local t = {{}} for k in pairs(BattleTextDB.triggers[{i}]) do "
                              "t[#t + 1] = k end table.sort(t) return table.concat(t, ',') end)()")
            for state in ("last", "armed", "open", "low"):
                self.assertNotIn(state, fields.split(","), i)
        self.assertNotIn("s4:last", lua.eval("__addon_ns.ExportProfile(BattleTextDB.profile)"))


class Whens(unittest.TestCase):
    def test_a_spell_that_lights_up(self):
        lua = load(setup="known['Shield Slam'] = 'Interface\\\\Icons\\\\INV_Shield_05'")
        trigger(lua, when="usable", spell="Shield Slam", text="%s!")
        self.assertTrue(lua.eval("listening():find(',SPELL_UPDATE_USABLE,', 1, true) ~= nil"))
        self.assertEqual(says(lua, "reactive['Shield Slam'] = { true } fire('SPELL_UPDATE_USABLE')"), "Shield Slam!")
        self.assertEqual(says(lua, "step(2) fire('SPELL_UPDATE_USABLE')"), "", "once while it stays lit")

    def test_your_cast_and_your_targets_cast(self):
        lua = load(setup="targetGUID = '0xMOB'")
        trigger(lua, when="cast", spell="Vanish", text="Gone!")
        trigger(lua, when="targetCast", text="Kick %s%n")
        self.assertEqual(says(lua, "spellNames[1856] = 'Vanish' castSpell(1856)"), "Gone!")
        self.assertEqual(says(lua, "cleu('SPELL_CAST_START', mob, nil, 133, 'Fireball', 4)"), "Kick Fireball (Defias Thug)")
        self.assertEqual(says(lua, "step(2) cleu('SPELL_CAST_START', mob2, nil, 133, 'Fireball', 4)"), "")

    def test_crits_at_least_a_number(self):
        lua = load()
        trigger(lua, when="crit", value=1000, text="BIG %a")
        hit = "cleu('SWING_DAMAGE', you, mob, {}, 0, 1, nil, nil, nil, {})"
        self.assertNotIn("BIG", says(lua, hit.format(900, 1)))
        self.assertIn("BIG 1200", says(lua, hit.format(1200, 1)))
        self.assertNotIn("BIG", says(lua, "step(2) " + hit.format(1500, "nil")))

    def test_dodges_yours_and_on_you(self):
        lua = load()
        trigger(lua, when="dodged", text="Overpower!")
        trigger(lua, when="block", text="Revenge!")
        self.assertIn("Overpower!", says(lua, "cleu('SWING_MISSED', you, mob, 'DODGE')"))
        self.assertIn("Revenge!", says(lua, "cleu('SWING_MISSED', mob, you, 'BLOCK')"))
        self.assertIn("Revenge!", says(lua, "step(2) cleu('SWING_DAMAGE', mob, you, 300, 0, 1, nil, 40, nil, nil)"))

    def test_only_in_combat_off_and_once_a_second(self):
        lua = load()
        trigger(lua, when="dodged", text="Overpower!", combat=True)
        dodge = "cleu('SWING_MISSED', you, mob, 'DODGE')"
        self.assertNotIn("Overpower!", says(lua, dodge))
        self.assertIn("Overpower!", says(lua, "inCombat = true " + dodge))
        self.assertNotIn("Overpower!", says(lua, dodge), "once a second")
        lua.execute("__addon_ns.SetTrigger(BattleTextDB.triggers[1], 'on', false)")
        self.assertNotIn("Overpower!", says(lua, "step(2) " + dodge))

    def test_battletext_off_listens_to_none(self):
        lua = load()
        trigger(lua, when="health", value=50)
        lua.execute("settingsWindow.use('BattleText_enabled', false)")
        self.assertFalse(lua.eval("listensFor('UNIT_HEALTH', 'player')"))


class Saved(unittest.TestCase):
    def test_a_bad_trigger_or_field_goes_at_load(self):
        lua = load("BattleTextDB = { triggers = { { when = 'nope' }, 'x', { when = 'dodge', text = '%d', sound = 'boom', "
                   "area = 'Nowhere', size = 200, value = -1, extra = 1, r = 0.5 } } }")
        self.assertEqual(lua.eval("#BattleTextDB.triggers"), 1)
        t = "BattleTextDB.triggers[1]"
        self.assertEqual((lua.eval(f"{t}.text"), lua.eval(f"{t}.area"), lua.eval(f"{t}.on"), lua.eval(f"{t}.r")),
                         ("%s!", "Notification", True, 0.5))
        for field in ("sound", "size", "value", "extra"):
            self.assertIsNone(lua.eval(f"{t}.{field}"), field)

    def test_a_deleted_area_sends_its_triggers_to_the_notices(self):
        lua = load()
        lua.execute("local name = __addon_ns.NewArea()")
        trigger(lua, area="Custom1")
        lua.execute("__addon_ns.DeleteArea('Custom1')")
        self.assertEqual(lua.eval("BattleTextDB.triggers[1].area"), "Notification")


class Window(unittest.TestCase):
    def test_new_pick_a_when_name_a_spell_and_delete(self):
        lua = load()
        lua.execute("__addon_ns.Window('triggers')")
        self.assertFalse(lua.eval("__addon_ns.triggerPanel.when:IsVisible()"))
        lua.execute("run(__addon_ns.triggerPanel.new, 'OnClick')")
        lua.execute("pick(__addon_ns.triggerPanel.when, 'Health falls below')")
        t = "BattleTextDB.triggers[1]"
        self.assertEqual((lua.eval(f"{t}.when"), lua.eval(f"{t}.value")), ("health", 30))
        self.assertFalse(lua.eval("__addon_ns.triggerPanel.spell:IsShown()"))
        lua.execute("pick(__addon_ns.triggerPanel.when, 'You cast a spell') "
                    "BattleTextTriggerSpell:SetText('  Vanish ') BattleTextTriggerSpell:GetScript('OnEnterPressed')()")
        self.assertEqual(lua.eval(f"{t}.spell"), "Vanish")
        self.assertEqual(lua.eval("__addon_ns.triggerLines[1].label:GetText()"), "You cast a spell: Vanish")
        lua.execute("BattleTextTriggerText:SetText('100%') BattleTextTriggerText:GetScript('OnEnterPressed')()")
        self.assertEqual(lua.eval(f"{t}.text"), "%s!", "a text it cannot show is refused")
        lua.execute("pick(__addon_ns.triggerPanel.sound, 'Gong')")
        self.assertEqual(lua.eval(f"{t}.sound"), "gong")
        self.assertEqual(lua.eval("sounds[#sounds]"), "Sound\\Doodad\\G_GongTroll01.wav", "a pick plays it")
        lua.execute("run(__addon_ns.triggerPanel.delete, 'OnClick')")
        self.assertEqual(lua.eval("#BattleTextDB.triggers"), 0)

    def test_a_kind_of_line_plays_its_sound(self):
        lua = load()
        lua.execute("__addon_ns.SetKind('OUT_DODGE', 'sound', 'ping')")
        says(lua, "cleu('SWING_MISSED', you, mob, 'DODGE')")
        self.assertEqual(lua.eval("sounds[#sounds]"), "Sound\\Interface\\MapPing.wav")
        lua.execute("__addon_ns.SetKind('OUT_DODGE', 'sound', 'nope')")
        self.assertIsNone(lua.eval("BattleTextDB.kinds.OUT_DODGE"))


if __name__ == "__main__":
    unittest.main()
