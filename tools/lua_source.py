"""Reading Lua source: comments and strings out of the way, and does it compile?"""
import re
from functools import lru_cache

TOKEN = re.compile(r"--\[(=*)\[.*?\]\1\]|--[^\n]*|\[(=*)\[.*?\]\2\]"
                   r"|\"(?:\\.|[^\"\\\n])*\"?|'(?:\\.|[^'\\\n])*'?", re.S)
BLANK = re.compile(r"[^\n]")


def strip_lua(text, keep_strings=False):
    """Lua source with comments (and strings, unless kept) blanked; newlines stay."""
    def blank(match):
        token = match.group(0)
        if token.startswith("--"):
            return BLANK.sub(" ", token)
        if keep_strings:
            return token
        if token[0] in "\"'":
            return token[0] + BLANK.sub(" ", token[1:-1]) + token[-1] if len(token) > 1 else token
        return BLANK.sub(" ", token)
    return TOKEN.sub(blank, text)


@lru_cache(None)
def compiler():
    from lupa import lua51
    return lua51.LuaRuntime(encoding=None).eval(
        b"function(text) local ok, why = loadstring(text, '=lua') return not ok and why or nil end")


def syntax_error(text):
    """(line, message) when Lua cannot compile the text, else None."""
    why = compiler()(text.encode("utf-8"))
    if why:                                 # it can cut a character in half
        line, message = re.match(r"lua:(\d+): (.*)", why.decode("utf-8", "replace"), re.S).groups()
        return int(line), message
