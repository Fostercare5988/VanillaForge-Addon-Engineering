#!/usr/bin/env python3
"""The DLL maintainers' documentation, at the commits UPSTREAM_VERSIONS.json pins.

    python -B tools/fetch_upstream_docs.py [component ...]

.private/upstream/<component> is a git clone that holds only documentation: the
files DOCS names, at the pinned commit. Git downloads no other file. ClassicAPI's
also cover the client's own function and method lists and the Lua of the addons
the DLL embeds (the Settings window and the helper libraries are described nowhere
else). UnitXP SP3 has no prose docs: its command dispatcher stands in for them.
SuperWoW documents its API in the GitHub wiki, which has no releases: the clone in
superwow/wiki follows its head.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "UPSTREAM_VERSIONS.json"
UPSTREAM = ROOT / ".private" / "upstream"
GITHUB = "https://github.com/%s.git"

EMBEDDED = "/src/embed/AddOns/**/*."
DOCS = {
    "classicapi": ["/README.md", "/TODO.md", "/docs/**/*.md", "/docs/raw_globals.txt", "/docs/raw_methods.txt",
                   EMBEDDED + "lua", EMBEDDED + "xml", EMBEDDED + "toc"],
    "superwow": ["/README.md"],
    "nampower": ["/*.md"],
    "unitxp_sp3": ["/README.md", "/dllmain.cpp"],
}


def git(folder, *args):
    done = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise SystemExit("git %s: %s" % (args[0], done.stderr.strip()))
    return done.stdout


def clone(name, repository):
    """The component's clone, with everything GitHub has now; the files stay as they were."""
    folder = UPSTREAM / name
    if (folder / ".git").is_dir():
        git(folder, "fetch", "--quiet", "--tags", "--force", "origin")
    else:
        if folder.is_dir():
            shutil.rmtree(folder)
        folder.parent.mkdir(parents=True, exist_ok=True)
        git(folder.parent, "clone", "--quiet", "--no-checkout", "--filter=blob:none", GITHUB % repository, name)
    git(folder, "sparse-checkout", "set", "--no-cone", *DOCS[name])
    return folder


def main(names=None):
    config = json.loads(CONFIG.read_text("utf-8"))
    for name in names or config:
        folder = clone(name, config[name]["repository"])
        git(folder, "checkout", "--quiet", "--force", "--detach", config[name]["commit"])
        if name == "superwow":
            wiki = folder / "wiki"
            if wiki.is_dir():
                git(wiki, "pull", "--quiet")
            else:
                git(folder, "clone", "--quiet", GITHUB % (config[name]["repository"] + ".wiki"), "wiki")
        print("%s: %s" % (name, config[name]["version"]))


if __name__ == "__main__":
    main(sys.argv[1:])
