"""The linter: what is wrong in an addon's files without running them.

tools/run_suite.py runs it before the tests. Errors are Lua that does not compile,
a TOC or XML the client cannot load, and a function or event that nothing knows
(rules K1 and K2, known_api.py). Warnings are hints: read them, then the code.
`-- vanillaforge-ignore: <rule>` on a line silences a rule there.
"""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from known_api import KnownAPI, addon_files, check_addon, lua_parts, suppressed
from lua_source import TOKEN, strip_lua, syntax_error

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
    for path in addon_files(folder):
        name = path.relative_to(folder).as_posix()
        if LOCALE_FILE.search(name):
            found.append((name, 1, "L1", ENGLISH))
        if path.suffix.lower() == ".xml":
            found += [(name, *finding) for finding in lint_xml(folder, path)]
        for offset, text in lua_parts(path):
            lines = text.split("\n")
            found += [(name, offset + line, rule, message) for line, rule, message in lint_lua(text)
                      if not suppressed(lines[min(line, len(lines)) - 1], rule)]
    found += check_addon(folder, known or KnownAPI())
    texts = [("%s:%d %s: %s" % finding, finding[2] in ERRORS) for finding in found]
    return [text for text, error in texts if error], [text for text, error in texts if not error]
