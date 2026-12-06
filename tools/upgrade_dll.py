#!/usr/bin/env python3
"""Take a new DLL release in one command.

    python -B tools/upgrade_dll.py [component] [--pin | --next]
    python -B tools/upgrade_dll.py --check

For the component (default classicapi) it reports the pinned and the latest
release, the release notes (or the commits), the doc headings that were added or
removed, and what it means for the maintained addons:

- what they use of the functions and events the release changed. A function can
  answer differently under an unchanged heading: NamPower 5.0 did that to about
  25 of them (2026-12-04);
- the gaps it may close: every `-- GAP:` (a job we do because no DLL did it), the
  ones that name an API the release adds first, and the planned gaps of the
  rebuild's wishlist (.private/rebuild/WISHLIST.md) the same way. A gap a release
  covers is deleted (VANILLAFORGE.md section 8 rule 4);
- the replacement-rule leads.

The full doc diff goes to .private/upgrade-<component>-<old>-<new>.diff.

--pin also writes the release into UPSTREAM_VERSIONS.json, the only file that
names a DLL version. What remains is the real work: the reference, the rules in
tools/replacements.json and the refactors the leads point to.

--next reads the default branch instead: what the next release will bring, so a
spec is not built on a gap that is about to close. It never pins: the client runs
releases.

--check prints one line for each DLL with a newer release than the pinned one
(the weekly GitHub check).

Maintained addons are the installed ones with a suite in regressions/. The AddOns
folder comes from --addons or .private/workspace.json.
"""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True
import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fetch_upstream_docs import CONFIG, DOCS, clone, git, main as fetch  # noqa: E402

PRIVATE = ROOT / ".private"
REGRESSIONS = ROOT / "regressions"


def maintained(addons_dir, regressions=REGRESSIONS):
    """Installed folders of the addons that have a regression suite."""
    suites = {p.name.lower() for p in regressions.iterdir() if p.is_dir() and any(p.glob("test_*.py"))}
    return sorted(d for d in Path(addons_dir).iterdir() if d.is_dir() and d.name.lstrip("!").lower() in suites)


# Releases ----------------------------------------------------------------------

def release_of(data):
    """What GitHub's release says: version, tag, notes, and its download's digest
    (the DLL's when there is one): SuperWoW released again under the same tag."""
    number = re.compile(r"\d+(?:\.\d+)*")
    assets = sorted(data["assets"], key=lambda asset: not asset["name"].lower().endswith(".dll"))
    return {"version": (number.search(data["tag_name"]) or number.search(data["name"])).group(0),
            "tag": data["tag_name"], "notes": data["body"] or "",
            "sha256": (assets[0].get("digest") or "")[len("sha256:"):] if assets else ""}


def latest(repository):
    done = subprocess.run(["gh", "api", "repos/%s/releases/latest" % repository], capture_output=True, encoding="utf-8")
    if done.returncode:
        raise SystemExit("gh api %s: %s" % (repository, done.stderr.strip()))
    return release_of(json.loads(done.stdout))


def is_new(entry, release):
    return (release["version"], release["sha256"]) != (entry["version"], entry["sha256"])


# What the docs changed -----------------------------------------------------------

# An API-shaped name: a C_ namespace, CamelCase with an inner capital, a
# lowerCamel cvar, an EVENT_NAME. Plain words ("Until", "Frame") are left out.
API_SHAPE = (r"C_[A-Za-z]\w*|[A-Z][a-z0-9]+(?:[A-Z][A-Za-z0-9]*)+|[a-z]+[A-Z][A-Za-z0-9]*"
             r"|[A-Z][A-Z0-9]*(?:_[A-Za-z0-9]+)+")
API_NAME = re.compile(r"\b(?:%s)\b" % API_SHAPE)
# The same, but a namespaced function is one name (C_Spell.GetSpellCooldown).
FULL_NAME = re.compile(r"\bC_\w+\.\w+|\b(?:%s)\b" % API_SHAPE)
CALLED = re.compile(r"[A-Za-z_][\w.:]*(?=\s*\()")
# `Name` or `Name(arguments)` in release notes: not a path, not a piece of code.
NOTED = re.compile(r"`([A-Za-z_][\w.:]*(?:\([^`]*\))?)`")


WORDS = {"AddOns", "ClassicAPI"}  # words of that shape


def api_names(text):
    return set(API_NAME.findall(text)) - WORDS


def sections(text):
    """{heading: its text}, code blocks' own # lines left alone. A heading is known by
    its words, not its level, and a link by its text, not its target: a section that
    only moved is no change (ClassicAPI 1.24.4 split docs/API.md into docs/api/, one
    level down). A heading that comes more than once keeps all its texts, in order."""
    chunks, heading, fenced = {}, "", False
    for line in text.splitlines():
        fenced ^= line.lstrip().startswith("```")
        if not fenced and re.match(r"#{1,6} ", line):
            heading = line.lstrip("#").strip()
            chunks.setdefault(heading, []).append("")
            continue
        texts = chunks.setdefault(heading, [""])
        texts[-1] += re.sub(r"\]\([^)]*\)", "]", line) + "\n"
    return {heading: "".join(sorted(texts)) for heading, texts in chunks.items()}


def heading_names(heading):
    """What a doc section is about: the functions its heading calls (a method
    without its frame), or the events and functions it names."""
    return {name.split(":")[-1] for name in CALLED.findall(heading) or FULL_NAME.findall(heading)
            if re.search("[A-Z]", name)} - WORDS


def changed_names(before, after, notes=""):
    """Names whose section changed or went, names the docs no longer have, and the
    ones the release notes name as code."""
    old, new = sections(before), sections(after)
    names = api_names(before) - api_names(after)
    for heading, text in old.items():
        if new.get(heading) != text:
            names |= heading_names(heading)
    for code in NOTED.findall(notes):
        names |= heading_names(code)
    return names


def addon_uses(addons, names):
    """[(name, addon, [file:line])] for the changed names an addon's code has."""
    found = []
    for addon in addons:
        places = {}
        for rel, code in addon.code().items():
            for number, line in enumerate(code.split("\n"), 1):
                for name in set(re.findall(r"\bC_\w+\.\w+|[A-Za-z_]\w*", line)) & names:
                    places.setdefault(name, []).append("%s:%d" % (rel, number))
        found += [(name, addon.name, where) for name, where in places.items()]
    return sorted(found)


# What the addons want ------------------------------------------------------------

def wishlist_gaps(path=PRIVATE / "rebuild" / "WISHLIST.md"):
    """The wishlist's table rows (planned gaps too), when the file is there."""
    if not path.is_file():
        return []
    return [{"where": f"{path.name}:{number}", "text": line.strip()}
            for number, line in enumerate(path.read_text("utf-8").splitlines(), 1)
            if line.startswith("| ") and not re.match(r"^\|[\s|:-]+\|$", line.strip())]


def gap_hits(gaps, added):
    """The gaps whose text names something the release adds."""
    hits = []
    for gap in gaps:
        names = sorted(api_names(gap["text"]) & added)
        if names:
            hits.append(dict(gap, names=names))
    return hits


def report_gaps(gaps, planned, added):
    """The gaps against what the newer docs add: the ones that name an added API
    first, then every gap in the code, to read beside the new headings."""
    hits = gap_hits(gaps + planned, added)
    print(f"\nGaps that name an API the newer docs add ({len(hits)}; read these first):")
    for hit in hits:
        print(f"  {hit['where']}: {', '.join(hit['names'])}")
    print(f"\nEvery gap in the maintained addons ({len(gaps)}; does the release do one of them?):")
    for gap in gaps:
        text = gap["text"] if len(gap["text"]) <= 110 else gap["text"][:107] + "..."
        print(f"  {gap['where']}: {text}")


def report_addons(folders, changed, added):
    from find_holes import Addon, gaps, replacements
    addons = [Addon(folder) for folder in folders]
    uses = addon_uses(addons, changed)
    print(f"\nWhat the maintained addons use of it ({len(uses)}; read each in the diff):")
    for name, addon, where in uses:
        print(f"  {name}: {addon} {', '.join(where[:3])}{' ...' if len(where) > 3 else ''}")
    if added:
        report_gaps([dict(gap, where=f"{a.name} {gap['where']}") for a in addons for gap in gaps(a)],
                    wishlist_gaps(), added)
    leads = {}
    for addon in addons:
        for hit in replacements(addon):
            leads.setdefault(hit["id"], []).append(f"{addon.name} ({hit['hits']}: {', '.join(hit['where'])})")
    print(f"\nReplacement leads in {len(addons)} maintained addons ({len(leads)} rules hit):")
    for rule, hits in sorted(leads.items()):
        print("\n    ".join(["  " + rule] + hits))


def report_docs(name, folder, old, new, notes, diff_path):
    """Print what the docs changed; (changed, added) names for the addons. The changed
    pages are read as one text, so a section that moved to another page is no change."""
    spec = [":(glob)" + pattern.lstrip("/") for pattern in DOCS[name]]
    diff_path.write_text(git(folder, "diff", old, new, "--", *spec), "utf-8")
    moves = [line.split("\t") for line in git(folder, "diff", "--name-status", "--no-renames", old, new,
                                                 "--", *spec).splitlines() if line.endswith(".md")]
    texts = [""] * 2
    for status, path in moves:
        for i, ref in enumerate((old, new)):
            if status != ("A" if i == 0 else "D"):
                texts[i] += git(folder, "show", f"{ref}:{path}") + "\n"
    before, after = texts
    changed, added = changed_names(before, after, notes), api_names(after) - api_names(before)
    for status, word in (("A", "added"), ("D", "deleted")):
        paths = [path for s, path in moves if s == status]
        if paths:
            shown = ", ".join(paths[:5]) + (f" and {len(paths) - 5} more" if len(paths) > 5 else "")
            print(f"\nPages {word} ({len(paths)}): {shown}")
    was, now = sections(before), sections(after)
    print(f"\nThe docs ({len(moves)} pages changed): {sum(h in now and now[h] != was[h] for h in was)} sections changed")
    for sign, these, others in (("+", now, was), ("-", was, now)):
        for heading in these:
            if heading and heading not in others:
                print(f"  {sign} {heading}")
    print(f"\nFull doc diff: {diff_path}")
    return changed, added


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("component", nargs="?", default="classicapi", choices=list(DOCS))
    parser.add_argument("--pin", action="store_true", help="write the latest release into UPSTREAM_VERSIONS.json")
    parser.add_argument("--next", action="store_true", help="read the default branch's unreleased work; never pins")
    parser.add_argument("--check", action="store_true", help="one line for each DLL with a newer release")
    parser.add_argument("--addons", type=Path, help="the client's Interface/AddOns folder")
    args = parser.parse_args(argv)
    if args.pin and args.next:
        parser.error("--next never pins: the client runs releases")
    config = json.loads(CONFIG.read_text("utf-8"))
    if args.check:
        for name, entry in config.items():
            release = latest(entry["repository"])
            if is_new(entry, release):
                print("%s %s is out (pinned: %s)" % (name, release["version"], entry["version"]))
        return 0

    entry = config[args.component]
    folder = clone(args.component, entry["repository"])
    release = latest(entry["repository"])
    ref = "origin/HEAD" if args.next else release["tag"]
    commit = git(folder, "rev-parse", ref + "^{commit}").strip()
    label = "next" if args.next else release["version"]
    print(f"{args.component}: pinned {entry['version']}, {'unreleased work' if args.next else 'latest ' + label}")
    changed, added = set(), set()
    if commit != entry["commit"]:
        notes = "" if args.next else release["notes"]
        # ClassicAPI's notes are one link to the commits: those say it then.
        print("\n" + (notes if len(notes.splitlines()) > 3 else
                      git(folder, "log", "--format=%h %s", f"{entry['commit']}..{commit}")).strip())
        PRIVATE.mkdir(exist_ok=True)
        changed, added = report_docs(args.component, folder, entry["commit"], commit, notes,
                                     PRIVATE / f"upgrade-{args.component}-{entry['version']}-{label}.diff")
    if args.pin and is_new(entry, release):
        entry.update(version=release["version"], commit=commit, sha256=release["sha256"])
        CONFIG.write_text(json.dumps(config, indent=2) + "\n", "utf-8")
        fetch([args.component])
        print(f"Pinned in {CONFIG.name}. Next: the reference, new rules, the refactors below.")

    workspace = PRIVATE / "workspace.json"
    addons = args.addons or (json.loads(workspace.read_text("utf-8")).get("addons") if workspace.is_file() else None)
    if addons:
        report_addons(maintained(addons), changed, added)
    else:
        print("\nNo AddOns folder (--addons or .private/workspace.json): the addons were not read.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
