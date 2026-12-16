#!/usr/bin/env python3
"""The linter: what is wrong in an addon's files without running them.

    python -B tools/lint.py Tweaks            # an installed addon
    python -B tools/lint.py --all             # every maintained addon, one line each
    python -B tools/lint.py --folder <path>   # an addon folder that is not installed

Errors are Lua that does not compile, a TOC or XML the client cannot load, and a
function or event that nothing knows (rules K1 and K2, known_api.py). Warnings
are hints: read them, then the code. `-- vanillaforge-ignore: <rule>` on a line
silences a rule there. The exit code is 1 when there is an error.
"""
import sys
sys.dont_write_bytecode = True
import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from known_api import LUA, KnownAPI, addon_files, addon_names, check_addon, lua_parts, suppressed  # noqa: E402
from lua_source import TOKEN, strip_lua, syntax_error  # noqa: E402
from workspace import addons_folder, installed, maintained  # noqa: E402

LOCALE = r"(?:enUS|enGB|deDE|frFR|esES|esMX|ruRU|zhCN|zhTW|koKR|ptBR|itIT)"
LOCALE_FILE = re.compile(r"(?:^|/)(?:Locales?|Localization)/|(?:^|[/._-])%s\.(?:lua|xml)$" % LOCALE, re.I)
ENGLISH = "the client is English only: keep the English strings where they are used"

LINES = [(rule, re.compile(pattern), message) for rule, pattern, message in (
    ("A4", r"(?<![\w.:])(?:math\.)?mod\s*\(", "mod(a, b) is a % b"),
    ("A4", r"\bgfind\s*\(", "gfind is gmatch, or match for the first one"),
    ("A4", r"\bstring\.len\s*\(|(?<![\w.:])strlen\s*\(", "string.len(s) is #s"),
    ("A4", r"(?<![\w.:])getglobal\s*\(", "getglobal(name) is the frame's name, or _G[name]"),
    ("A4", r"\bunpack\s*\(\s*arg\s*\)", "unpack(arg) is ..., which also keeps trailing nils"),
    ("D1", r"\{\s*(?:\w+:)?Get(?:Children|Regions)\(\)\s*\}", "a table per call: rare enough?"),
    ("L1", r"\bGetLocale\s*\(|\bAceLocale\b|:NewLocale\s*\(|\bLibBabble\b", ENGLISH),
)]
# A5: Lua 5.0 drops the backslash of an unknown escape, so "Interface\Icons\X" names
# "InterfaceIconsX" (KNOWN_PATTERNS KP-60). Only letters: "\." in a pattern is harmless.
DROPPED = re.compile(r"(?<!\\)(?:\\\\)*\\([c-eg-mo-qsuw-zA-Z])")
# A7: t[#t + 1] = v, and the calls that count with a stored length it never raises.
GROWN = re.compile(r"([\w.]+)\s*\[\s*#\s*\1\s*\+\s*1\s*\]\s*=(?!=)")
COUNTED = re.compile(r"\b(?:table\.(?:insert|remove)|tinsert|tremove)\s*\(\s*([\w.]+)\s*[,)]")
# D2: a function named for a busy path.
BUSY = re.compile(r"(\s*)(?:(?:local\s+)?function\s+([\w.:]*?(?:Update|OnEvent|OnUpdate|Refresh|Handler))\s*\("
                  r"|.*SetScript\(\s*[\"'](On(?:Update|Event))[\"']\s*,\s*function\b)", re.I)


def busy_tables(code, kept):
    """(line, name) of the first table each busy function builds. A function ends at
    the `end` with its own indent, or on its own line."""
    for start, header in enumerate(kept):
        busy = BUSY.match(header)
        if not busy:
            continue
        opened = len(re.findall(r"\b(?:function|if|do|repeat)\b", code[start]))
        if len(re.findall(r"\b(?:end|until)\b", code[start])) >= opened:
            if "{" in code[start]:
                yield start + 1, busy.group(2) or busy.group(3)
            continue
        for number in range(start + 1, len(code)):
            if re.match(busy.group(1) + r"end\b", kept[number]):
                break
            if "{" in code[number]:
                yield number + 1, busy.group(2) or busy.group(3)
                break


def early_calls(code):
    """(line, name) of calls to a local function above the line that defines it: there
    it is still a global, nil at run time (Tweaks 1.12.0, AnchorWeapon)."""
    text = "\n".join(code)
    for made in re.finditer(r"^\s*local\s+function\s+(\w+)", text, re.M):
        name, above = made.group(1), text[:made.start()]
        if re.search(r"^\s*local\s+[\w\s,]*\b%s\b\s*(?:$|=|,)|function\s+%s\b" % (name, name), above, re.M):
            continue
        call = re.search(r"(?<![\w.:])%s\s*\(" % name, above)
        if call:
            yield above.count("\n", 0, call.start()) + 1, name


def mixed_lists(parts, own):
    """(part, line, list) of each t[#t + 1] = v on a list that table.insert or remove
    changes too (KNOWN_PATTERNS KP-65): in the same file, in any of them when it is a
    field (db.triggers), or anywhere when the addon does not define it. Such a list is
    the game's, as UISpecialFrames is, and everyone else counts it their way."""
    codes = [strip_lua(part[2]) for part in parts]
    counted = [set(COUNTED.findall(code)) for code in codes]
    fields = {name for names in counted for name in names if "." in name}
    for part, code, names in zip(parts, codes, counted):
        for grown in GROWN.finditer(code):
            name = grown.group(1)
            if name in names | fields or name.split(".")[0] not in own | LUA:
                yield part, code.count("\n", 0, grown.start()) + 1, name


def lint_lua(text):
    """(line, rule, message) for a piece of Lua."""
    wrong = syntax_error(text)
    if wrong:
        yield wrong[0], "SYNTAX", wrong[1]
        return
    code, kept = strip_lua(text).split("\n"), strip_lua(text, True).split("\n")
    for number, line in enumerate(code, 1):
        for rule, pattern, message in LINES:
            if pattern.search(line):
                yield number, rule, message
    for token in TOKEN.finditer(text):
        if token.group(0)[0] in "\"'" and DROPPED.search(token.group(0)):
            yield text.count("\n", 0, token.start()) + 1, "A5", "Lua drops this backslash: " + token.group(0)[:60]
    for number, name in early_calls(code):
        yield number, "A6", "%s is called above its definition, where it is nil" % name
    for number, name in busy_tables(code, kept):
        yield number, "D2", "%s builds a table each call: reuse one, or is this path rare?" % name


def missing(folder, base, names):
    return ["missing file " + name for name in names if not (folder / base / name.replace("\\", "/")).is_file()]


def lint_toc(folder, toc):
    """(line, rule, message) for a TOC: it loads on this client, and its files exist."""
    lines = toc.read_text("utf-8-sig").splitlines()
    fields = {}
    for number, line in enumerate(lines, 1):
        field = re.match(r"##\s*([\w-]+)\s*:\s*(.*)", line.strip())
        if field:
            fields[field.group(1).lower()] = field.group(2)
            if re.fullmatch(r"(?:title|notes)-" + LOCALE, field.group(1), re.I):
                yield number, "L1", ENGLISH
        elif line.strip() and not line.startswith("#"):
            for message in missing(folder, "", [line.strip()]):
                yield number, "TOC", message
    if "11200" not in re.split(r"[,\s]+", fields.get("interface", "")):
        yield 1, "TOC", "## Interface: has no 11200"


def lint_xml(folder, path):
    try:
        for element in ET.parse(path).iter():
            if element.tag.split("}")[-1] in ("Script", "Include") and element.get("file"):
                for message in missing(folder, path.parent, [element.get("file")]):
                    yield 1, "XML", message
    except ET.ParseError as error:
        yield error.position[0], "XML", str(error)


ERRORS = {"SYNTAX", "TOC", "XML", "K1", "K2"}


def lint(folder, known=None):
    """(errors, warnings), each a list of "file:line rule: message"."""
    folder, found = Path(folder), []
    tocs = sorted(folder.glob("*.toc"))
    if not tocs:
        found.append((folder.name, 1, "TOC", "no .toc file"))
    for toc in tocs:
        found += [(toc.name, *finding) for finding in lint_toc(folder, toc)]
    parts = []
    for path in addon_files(folder):
        name = path.relative_to(folder).as_posix()
        if LOCALE_FILE.search(name):
            found.append((name, 1, "L1", ENGLISH))
        if path.suffix.lower() == ".xml":
            found += [(name, *finding) for finding in lint_xml(folder, path)]
        parts += [(name, offset, text) for offset, text in lua_parts(path)]
    marks = [(part, *finding) for part in parts for finding in lint_lua(part[2])]
    marks += [(part, line, "A7", "%s grows by assignment here and by table.insert or remove elsewhere, which "
                                 "count apart: use one form" % name)
              for part, line, name in mixed_lists(parts, addon_names(folder))]
    for (name, offset, text), line, rule, message in marks:
        lines = text.split("\n")
        if not suppressed(lines[min(line, len(lines)) - 1], rule):
            found.append((name, offset + line, rule, message))
    found += check_addon(folder, known or KnownAPI())
    texts = [("%s:%d %s: %s" % finding, finding[2] in ERRORS) for finding in found]
    return [text for text, error in texts if error], [text for text, error in texts if not error]


def summary(errors, warnings, known):
    return "%d errors, %d warnings%s" % (len(errors), len(warnings),
                                         "" if known.loaded else ", API names not checked (no doc copies)")


def lint_all(addons_dir, known):
    """One line for every maintained addon; 1 when one has an error."""
    folders = maintained(addons_dir)
    width = max((len(folder.name) for folder in folders), default=0)
    bad = []
    for folder in folders:
        errors, warnings = lint(folder, known)
        print("%-*s  %s" % (width, folder.name, summary(errors, warnings, known)))
        if errors:
            bad.append(folder.name)
    print("%d addons, %s." % (len(folders), "no errors" if not bad else "errors in " + ", ".join(bad)))
    return 1 if bad else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("addon", nargs="?", help="an installed addon's folder name")
    parser.add_argument("--all", action="store_true", help="every maintained addon, one line each")
    parser.add_argument("--folder", type=Path, help="an addon folder that is not installed")
    args = parser.parse_args(argv)
    if args.all and (args.addon or args.folder):
        parser.error("--all takes no addon or folder")
    if not (args.all or args.addon or args.folder):
        parser.error("name an addon, or give --folder or --all")
    addons = None if args.folder else addons_folder()
    if addons is None and not args.folder:
        raise SystemExit("No AddOns folder: write .private/workspace.json or pass --folder")
    known = KnownAPI()
    if args.all:
        return lint_all(addons, known)
    folder = args.folder or installed(args.addon, addons)
    if folder is None or not folder.is_dir():
        raise SystemExit("No addon folder for %s" % (args.addon or args.folder))
    errors, warnings = lint(folder, known)
    print("\n".join(errors + warnings + ["%s: %s" % (folder.name, summary(errors, warnings, known))]))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
