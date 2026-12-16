#!/usr/bin/env python3
"""What a spell is on the server: its record in the client's own Spell.dbc.

    python -B tools/spells.py 19943 "Kidney Shot"     # by ID, or every spell of a name
    python -B tools/spells.py --aura 87 --class       # the class spells with an aura code
    python -B tools/spells.py --effect 77             # ... an effect code, or --mechanic 13

A rule that sorts spells by effect, aura or mechanic (a big defensive, a slow, an
interrupt) is tried here on every spell it can meet before it is trusted: RaidFrames
called Shadowform a big defensive and Chilled crowd control (2026-12-16). An addon reads
the same numbers with C_Spell.GetSpellEffectInfo: effect, auraName, miscValue, and
basePoints + baseDice, the value shown here. The codes' names: vmangos
SpellAuraDefines.h and SpellDefines.h, which NamPower's EVENTS.md links.

Only Data/*.MPQ is read, as the client ranks them (extract_framexml.py).
"""
import sys
sys.dont_write_bytecode = True
import argparse
import struct
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_framexml import MPQArchive, archive_order  # noqa: E402
from workspace import addons_folder  # noqa: E402

# Where the fields are in a row of the 1.12.1 tables (build 5875). The second line's
# hold one value for each of a spell's three effects.
MECHANIC, ATTRIBUTES, CASTING, RECOVERY, CATEGORY_RECOVERY, DURATION, NAME, RANK = 5, 6, 18, 19, 20, 30, 120, 129
EFFECT, DICE, POINTS, EFFECT_MECHANIC, AURA, MISC = 61, 67, 76, 79, 91, 106
PASSIVE = 0x40
CLASS_SKILLS = 7  # SkillLine's category of them: the classes', their pets' and their talents'


class Table:
    """A client table (DBFilesClient): its rows by their first field, and its texts."""

    def __init__(self, data):
        magic, count, _, size, _ = struct.unpack_from("<4s4I", data)
        if magic != b"WDBC":
            raise ValueError("not a client table")
        self.texts = data[20 + count * size:]
        rows = (struct.unpack_from("<%di" % (size // 4), data, 20 + number * size) for number in range(count))
        self.rows = {row[0]: row for row in rows}

    def text(self, offset):
        return self.texts[offset:self.texts.index(b"\0", offset)].decode("utf-8", "replace")


def tables(client, *names):
    """The named tables, each from the highest archive that has it."""
    found = {}
    for path in reversed(archive_order(Path(client) / "Data")):
        archive = MPQArchive(path)
        try:
            for name in names:
                data = None if name in found else archive.read_file("DBFilesClient\\%s.dbc" % name)
                if data:
                    found[name] = Table(data)
        finally:
            archive.close()
    missing = [name for name in names if name not in found]
    if missing:
        raise SystemExit("No %s.dbc in %s" % (missing[0], client))
    return [found[name] for name in names]


def matches(row, effect=None, aura=None, mechanic=None):
    return ((effect is None or effect in row[EFFECT:EFFECT + 3])
            and (aura is None or aura in row[AURA:AURA + 3])
            and (mechanic is None or mechanic in (row[MECHANIC], *row[EFFECT_MECHANIC:EFFECT_MECHANIC + 3])))


def describe(row, spells, mechanics, durations, casts):
    """One line: the spell, then each effect as its code, aura, value and [misc value]."""
    def mechanic(number):
        return "mechanic %d %s" % (number, mechanics.text(mechanics.rows[number][1]) if number in mechanics.rows else "?")

    rank = spells.text(row[RANK])
    parts = ["%d %s%s" % (row[0], spells.text(row[NAME]), " (%s)" % rank if rank else "")]
    if row[ATTRIBUTES] & PASSIVE:
        parts.append("passive")
    if row[MECHANIC]:
        parts.append(mechanic(row[MECHANIC]))
    cast, span, wait = casts.rows.get(row[CASTING]), durations.rows.get(row[DURATION]), max(row[RECOVERY], row[CATEGORY_RECOVERY])
    if cast and cast[1] > 0:
        parts.append("%g s cast" % (cast[1] / 1000))
    if span:
        parts.append("lasts %g s" % (span[1] / 1000) if span[1] >= 0 else "lasts until cancelled")
    if wait > 0:
        parts.append("cooldown %g s" % (wait / 1000))
    for e in range(3):
        if row[EFFECT + e]:
            parts.append("effect %d%s = %d%s%s" % (
                row[EFFECT + e], " aura %d" % row[AURA + e] if row[AURA + e] else "", row[POINTS + e] + row[DICE + e],
                " [%d]" % row[MISC + e] if row[MISC + e] else "",
                " " + mechanic(row[EFFECT_MECHANIC + e]) if row[EFFECT_MECHANIC + e] else ""))
    return "; ".join(parts)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("spell", nargs="*", help="a spell's ID, or a name: every spell that has it")
    for code in ("effect", "aura", "mechanic"):
        parser.add_argument("--" + code, type=int, help="the spells with this %s code" % code)
    parser.add_argument("--class", dest="classes", action="store_true", help="only the spells of the class skills")
    parser.add_argument("--client", type=Path, help="the client folder (default: the workspace's)")
    args = parser.parse_args(argv)
    codes = {"effect": args.effect, "aura": args.aura, "mechanic": args.mechanic}
    if not args.spell and all(code is None for code in codes.values()):
        parser.error("name a spell, or give a code")
    addons = addons_folder()
    client = args.client or addons and addons.parents[1]
    if not client:
        raise SystemExit("No client: write .private/workspace.json or pass --client")
    spells, *others, lines, skills = tables(client, "Spell", "SpellMechanic", "SpellDuration", "SpellCastTimes",
                                            "SkillLineAbility", "SkillLine")
    names = {name.casefold() for name in args.spell}
    found = [row for row in spells.rows.values()
             if matches(row, **codes) and (not names or str(row[0]) in names or spells.text(row[NAME]).casefold() in names)]
    if args.classes:
        learned = {row[2] for row in lines.rows.values()
                   if row[1] in skills.rows and skills.rows[row[1]][1] == CLASS_SKILLS}
        found = [row for row in found if row[0] in learned]
    for row in sorted(found, key=lambda row: (spells.text(row[NAME]), row[0])):
        print(describe(row, spells, *others))
    print("%d of %d spells." % (len(found), len(spells.rows)))
    return 0 if found else 1


if __name__ == "__main__":
    raise SystemExit(main())
