"""Stage 3 of the deep addon (2026-12-06): loot, money, creature emotes, your enemy
target's buffs, item cooldowns, the shortest cooldown and hidden spells in the
cooldown notices. The new rows are off until turned on. Every test logs in fresh.
"""
import unittest
from bt_env import load


def use(lua, key, value):
    lua.execute(f"settingsWindow.use('BattleText_{key}', {value})")


def says(lua, code):
    lua.execute("forget() " + code + " step(0.3)")
    return lua.eval("texts()")


def on(*rows, saved=None, setup=""):
    lua = load(saved, setup=setup)
    for row in rows:
        use(lua, row, "true")
    return lua


class Loot(unittest.TestCase):
    def test_off_until_turned_on_and_only_then_it_listens(self):
        lua = load()
        for e in ("CHAT_MSG_LOOT", "PLAYER_MONEY", "CHAT_MSG_MONSTER_EMOTE", "CHAT_MSG_RAID_BOSS_EMOTE"):
            self.assertNotIn(f",{e},", lua.eval("listening()"), e)
        use(lua, "loot", "true")
        self.assertIn(",CHAT_MSG_LOOT,", lua.eval("listening()"))
        use(lua, "enabled", "false")
        self.assertNotIn(",CHAT_MSG_LOOT,", lua.eval("listening()"))

    def test_your_loot_with_its_count_and_icon(self):
        lua = on("loot")
        self.assertEqual(says(lua, "fire('CHAT_MSG_LOOT', string.format(LOOT_ITEM_SELF_MULTIPLE, link(2589), 2))"),
                         "+2 " + lua.eval("link(2589)"))
        self.assertEqual(says(lua, "fire('CHAT_MSG_LOOT', string.format(LOOT_ITEM_SELF, link(19019)))"),
                         "+1 " + lua.eval("link(19019)"))
        self.assertEqual(lua.eval("lineOf(last()).icon.texture"), "Interface\\Icons\\INV_Sword_39")
        self.assertEqual(says(lua, "fire('CHAT_MSG_LOOT', string.format(LOOT_ITEM_CREATED_SELF, link(929)))"),
                         "+1 " + lua.eval("link(929)"))

    def test_poor_items_and_others_loot_show_nothing(self):
        lua = on("loot")
        self.assertEqual(says(lua, "fire('CHAT_MSG_LOOT', string.format(LOOT_ITEM_SELF, link(2934)))"), "")
        self.assertEqual(says(lua, "fire('CHAT_MSG_LOOT', 'Halfwit receives loot: ' .. link(2589) .. '.')"), "")
        use(lua, "lootQuality", "0")
        self.assertEqual(says(lua, "fire('CHAT_MSG_LOOT', string.format(LOOT_ITEM_SELF, link(2934)))"),
                         "+1 " + lua.eval("link(2934)"))
        use(lua, "lootQuality", "4")
        self.assertEqual(says(lua, "fire('CHAT_MSG_LOOT', string.format(LOOT_ITEM_SELF, link(2589)))"), "")

    def test_money_gained_in_coins_and_spent_says_nothing(self):
        lua = on("money", setup="money = 5000")
        self.assertEqual(says(lua, "money = 17550 fire('PLAYER_MONEY')"), "+1g 25s 50c")
        self.assertEqual(says(lua, "money = 100 fire('PLAYER_MONEY')"), "")


class Emotes(unittest.TestCase):
    def test_with_the_creatures_name_and_once_a_second(self):
        lua = on("emotes")
        emote = "fire('CHAT_MSG_MONSTER_EMOTE', '%s attempts to run away in fear!', 'Defias Thug')"
        self.assertEqual(says(lua, emote), "Defias Thug attempts to run away in fear!")
        self.assertEqual(says(lua, emote), "")
        lua.execute("step(1)")
        self.assertEqual(says(lua, emote), "Defias Thug attempts to run away in fear!")
        self.assertEqual(says(lua, "fire('CHAT_MSG_RAID_BOSS_EMOTE', '%s takes in a deep breath...', 'Onyxia')"),
                         "Onyxia takes in a deep breath...")


class EnemyBuffs(unittest.TestCase):
    GAIN = "cleu('SPELL_AURA_APPLIED', priest, {'0xP', 'Halfwit', 0x10548}, 1022, 'Blessing of Protection', 2, 'BUFF')"

    def test_your_hostile_targets_buff_with_its_name(self):
        lua = on("enemyBuffs", setup="targetGUID = '0xP'")
        self.assertEqual(says(lua, self.GAIN), "+[Blessing of Protection] (Halfwit)")

    def test_off_or_not_your_target_or_friendly_or_a_debuff(self):
        lua = load(setup="targetGUID = '0xP'")
        self.assertEqual(says(lua, self.GAIN), "")
        lua = on("enemyBuffs", setup="targetGUID = '0xOTHER'")
        self.assertEqual(says(lua, self.GAIN), "")
        lua = on("enemyBuffs", setup="targetGUID = '0xP'")
        self.assertEqual(says(lua, "cleu('SPELL_AURA_APPLIED', priest, {'0xP', 'Halfwit', 0x10518}, 1022, "
                                   "'Blessing of Protection', 2, 'BUFF')"), "")
        self.assertEqual(says(lua, "cleu('SPELL_AURA_APPLIED', priest, {'0xP', 'Halfwit', 0x10548}, 1714, "
                                   "'Curse of Tongues', 32, 'DEBUFF')"), "")


class ItemCooldowns(unittest.TestCase):
    POTION = "itemSpells[441] = 929 itemIcons[929] = 'Interface\\\\Icons\\\\INV_Potion_51'"

    def test_an_item_says_ready_when_its_cooldown_ends(self):
        lua = on("alertCooldowns", setup=self.POTION)
        self.assertIn(",BAG_UPDATE_COOLDOWN,", lua.eval("listening()"))
        lua.execute("itemCooldowns[929] = { GetTime(), 120, 1 } castSpell(441)")
        self.assertEqual(lua.eval("liveTimers()"), 1)
        self.assertEqual(says(lua, "step(119)"), "")
        self.assertEqual(says(lua, "itemCooldowns[929] = nil step(1.1)"), "Healing Potion ready!")
        self.assertEqual(lua.eval("lineOf(last()).icon.texture"), "Interface\\Icons\\INV_Potion_51")

    def test_a_potion_in_combat_waits_for_its_cooldown_to_start(self):
        lua = on("alertCooldowns", setup=self.POTION)
        lua.execute("itemCooldowns[929] = { 0, 0, 0 } castSpell(441) step(60) fire('BAG_UPDATE_COOLDOWN')")
        self.assertEqual(lua.eval("liveTimers()"), 0)
        lua.execute("itemCooldowns[929] = { GetTime(), 120, 1 } fire('BAG_UPDATE_COOLDOWN')")
        self.assertEqual(says(lua, "itemCooldowns[929] = nil step(120.1)"), "Healing Potion ready!")

    def test_an_item_with_no_cooldown_is_forgotten(self):
        lua = on("alertCooldowns", setup=self.POTION)
        lua.execute("castSpell(441) step(2) fire('BAG_UPDATE_COOLDOWN') itemCooldowns[929] = { GetTime(), 120, 1 } "
                    "fire('BAG_UPDATE_COOLDOWN')")
        self.assertEqual(lua.eval("liveTimers()"), 0)


class Shortest(unittest.TestCase):
    VANISH = "spellNames[1856] = 'Vanish' baseCooldowns[1856] = 300000 spellNames[99] = 'Quick' baseCooldowns[99] = 5000"

    def test_the_shortest_cooldown_is_the_pages(self):
        lua = on("alertCooldowns", setup=self.VANISH)
        lua.execute("cooldowns[99] = { GetTime(), 5 } castSpell(99)")
        self.assertEqual(says(lua, "cooldowns[99] = nil step(5.1)"), "Quick ready!")
        use(lua, "cooldownMin", "10")
        lua.execute("cooldowns[99] = { GetTime(), 5 } castSpell(99)")
        self.assertEqual(says(lua, "cooldowns[99] = nil step(5.1)"), "")

    def test_a_spell_hidden_in_notices_says_nothing(self):
        lua = on("alertCooldowns", saved="BattleTextDB = { filters = { { name = 'Vanish', where = 'notices' } } }",
                 setup=self.VANISH)
        lua.execute("cooldowns[1856] = { GetTime(), 300 } castSpell(1856)")
        self.assertEqual(says(lua, "cooldowns[1856] = nil step(300.1)"), "")


if __name__ == "__main__":
    unittest.main()
