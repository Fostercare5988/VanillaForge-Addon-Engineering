"""Where the addons are.

The client's AddOns folder is named in .private/workspace.json
({"addons": "<folder>"}). A maintained addon is an installed one with its own
CLAUDE.md: every addon we maintain keeps its facts there (VANILLAFORGE.md
section 7), and no other addon has one.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / ".private" / "workspace.json"


def addons_folder(workspace=WORKSPACE):
    """The AddOns folder the workspace names, or None."""
    if workspace.is_file():
        folder = json.loads(workspace.read_text("utf-8")).get("addons")
        if folder:
            return Path(folder)
    return None


def maintained(addons_dir):
    """The installed folders of the addons we maintain, by name."""
    return sorted((d for d in Path(addons_dir).iterdir() if d.is_dir() and (d / "CLAUDE.md").is_file()),
                  key=lambda d: d.name.lstrip("!").lower())


def installed(name, addons_dir):
    """An installed addon's folder by its name, with or without the load-order "!"."""
    for candidate in (Path(addons_dir) / name, Path(addons_dir) / ("!" + name.lstrip("!"))):
        if candidate.is_dir():
            return candidate
    return None
