"""spells.py reads the table the client would, and finds spells by what they do."""
import contextlib
import io
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import spells  # noqa: E402


def table(width, *rows):
    """A client table: each row a {field: value}, a text given as a string."""
    texts, body = b"\0", b""
    for row in rows:
        values = [0] * width
        for field, value in row.items():
            if isinstance(value, str):
                values[field], texts = len(texts), texts + value.encode() + b"\0"
            else:
                values[field] = value
        body += struct.pack("<%di" % width, *values)
    return struct.pack("<4s4I", b"WDBC", len(rows), width, width * 4, len(texts)) + body + texts


def spell(number, name, rank="", mechanic=0, effects=(), **fields):
    """effects: (effect, aura, points, dice, misc, mechanic) each."""
    row = {0: number, spells.NAME: name, spells.RANK: rank, spells.MECHANIC: mechanic}
    row.update({getattr(spells, key): value for key, value in fields.items()})
    for e, values in enumerate(effects):
        for start, value in zip((spells.EFFECT, spells.AURA, spells.POINTS, spells.DICE, spells.MISC,
                                 spells.EFFECT_MECHANIC), values):
            row[start + e] = value
    return row


SHIELD_WALL = spell(871, "Shield Wall", effects=[(6, 87, -76, 1, 127, 0)], DURATION=1, CATEGORY_RECOVERY=1800000)
SHADOWFORM = spell(15473, "Shadowform", effects=[(6, 36, -1, 1, 28, 0), (6, 87, -16, 1, 1, 0)], DURATION=2)
KICK = spell(1769, "Kick", "Rank 4", effects=[(2, 0, 79, 1, 0, 0), (68, 0, -1, 1, 0, 26)], RECOVERY=10000)
FLASH = spell(19943, "Flash of Light", "Rank 6", effects=[(77, 0, 342, 1, 0, 0)], CASTING=1)
TOUGH = spell(9, "Toughness", effects=[(6, 87, -11, 1, 127, 0)], ATTRIBUTES=spells.PASSIVE)
FILES = {
    "Spell": table(173, SHIELD_WALL, SHADOWFORM, KICK, FLASH, TOUGH),
    "SpellMechanic": table(10, {0: 26, 1: "interrupted"}),
    "SpellDuration": table(4, {0: 1, 1: 10000}, {0: 2, 1: -1}),
    "SpellCastTimes": table(4, {0: 1, 1: 1500}),
    "SkillLineAbility": table(15, {0: 1, 1: 257, 2: 871}, {0: 2, 1: 78, 2: 15473}, {0: 3, 1: 162, 2: 9}),
    "SkillLine": table(22, {0: 257, 1: 7}, {0: 78, 1: 7}, {0: 162, 1: 6}),
}


class FakeArchive:
    contents = {}

    def __init__(self, path):
        self.files = self.contents[Path(path).name]

    def read_file(self, name):
        return self.files.get(name)

    def close(self):
        pass


class SpellTests(unittest.TestCase):
    def run_main(self, *args, patch=None):
        files = {"DBFilesClient\\%s.dbc" % name: data for name, data in FILES.items()}
        archives = {"dbc.MPQ": files}
        if patch:
            archives["patch-5.mpq"] = {"DBFilesClient\\Spell.dbc": patch}
        with tempfile.TemporaryDirectory() as client, mock.patch.object(FakeArchive, "contents", archives), \
                mock.patch.object(spells, "MPQArchive", FakeArchive), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            (Path(client) / "Data").mkdir()
            for name in archives:
                (Path(client) / "Data" / name).write_bytes(b"fixture")
            code = spells.main(["--client", client, *args])
        return code, out.getvalue().splitlines()

    def test_a_spell_by_id_or_by_name(self):
        self.assertEqual(self.run_main("1769", "flash of light"), (0, [
            "19943 Flash of Light (Rank 6); 1.5 s cast; effect 77 = 343",
            "1769 Kick (Rank 4); cooldown 10 s; effect 2 = 80; effect 68 = 0 mechanic 26 interrupted",
            "2 of 5 spells."]))

    def test_the_spells_with_a_code(self):
        everyone = self.run_main("--aura", "87")[1]
        self.assertEqual(everyone[0], "15473 Shadowform; lasts until cancelled; effect 6 aura 36 = 0 [28]; "
                                      "effect 6 aura 87 = -15 [1]")
        self.assertEqual(everyone[1], "871 Shield Wall; lasts 10 s; cooldown 1800 s; effect 6 aura 87 = -75 [127]")
        self.assertEqual(everyone[2], "9 Toughness; passive; effect 6 aura 87 = -10 [127]")
        self.assertEqual(self.run_main("--mechanic", "26")[1][-1], "1 of 5 spells.")
        self.assertEqual(self.run_main("--effect", "77")[1][-1], "1 of 5 spells.")

    def test_class_leaves_out_what_no_class_skill_has(self):
        self.assertEqual(self.run_main("--aura", "87", "--class")[1][-1], "2 of 5 spells.")

    def test_the_highest_archive_has_the_word(self):
        patch = table(173, spell(871, "Shield Wall", effects=[(6, 87, -61, 1, 127, 0)]))
        self.assertEqual(self.run_main("871", patch=patch)[1],
                         ["871 Shield Wall; effect 6 aura 87 = -60 [127]", "1 of 1 spells."])

    def test_nothing_found_or_asked(self):
        self.assertEqual(self.run_main("No such spell"), (1, ["0 of 5 spells."]))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            spells.main([])


if __name__ == "__main__":
    unittest.main()
