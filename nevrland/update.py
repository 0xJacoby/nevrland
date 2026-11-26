"""This nevrland on the machine: where it runs from (`checkout_folder`),
the commands that update and uninstall it — pip's, for an install; None
for a git checkout, which git updates and removes, not nevrland — run by
`run` — and the update check (`fetch_latest_version`), the version
announced as current, which the cli hands the app
(`App.check_for_update`). The cli's `nevrland update` and `nevrland
uninstall` narrate around these; the home folder's default goes by the
checkout too (`backend.app.paths`).
"""

import os
import re
import subprocess
import sys
from pathlib import Path

import httpx

# Where nevrland installs from: it is on no package index under its name, so
# pip is given the repository.
_SOURCE = "git+https://github.com/0xJacoby/nevrland"

# What to run by hand when the automatic path fails.
MANUAL_COMMAND = f"pip install --upgrade {_SOURCE}"

# The version announced as current: nevrland's own __init__.py at the tag the
# maintainer moves to a release to announce it. Every installed nevrland reads
# this path, so the file keeps its place and its `__version__` line its
# shape (`_VERSION_LINE`).
_UPDATE_CHECK_TAG = "stable"
_UPDATE_CHECK_URL = (
    f"https://github.com/0xJacoby/nevrland/blob/{_UPDATE_CHECK_TAG}/nevrland/__init__.py"
)
# For nevrland's own tests, which run the real binary — unadvertised.
_UPDATE_CHECK_URL_VAR = "NEVRLAND_UPDATE_URL"
_ASK_SECONDS = 5.0
_VERSION_LINE = re.compile(r'__version__\s*=\s*\\?"(\d+\.\d+\.\d+)\\?"')


# ---------- this install ----------


def checkout_folder() -> Path | None:
    """The folder of the git checkout this nevrland runs from — the one
    holding its `.git`, a file in a worktree — or None for an install."""
    folder = Path(__file__).resolve().parents[1]
    return folder if (folder / ".git").exists() else None


# ---------- updating and uninstalling it ----------


def upgrade_command() -> list[str] | None:
    """The upgrade command for an install, by pip in the running interpreter
    — None for a source checkout, which git updates, not nevrland."""
    if checkout_folder() is not None:
        return None
    return [sys.executable, "-m", "pip", "install", "--upgrade", _SOURCE]


def uninstall_command() -> list[str] | None:
    """The uninstall command for an install, by pip likewise — None for a
    source checkout, which git removes, not nevrland."""
    if checkout_folder() is not None:
        return None
    return [sys.executable, "-m", "pip", "uninstall", "--yes", "nevrland"]


def run(command: list[str]) -> int:
    """Run an update or uninstall command, its output streaming straight
    through; the exit code, a missing binary counting as failure."""
    try:
        return subprocess.run(command).returncode
    except FileNotFoundError:
        return 1


# ---------- the update check ----------


def fetch_latest_version() -> str | None:
    """The version announced as current — the `X.Y.Z` that nevrland/__init__.py
    names at the update check's tag — or None where it cannot be had: no
    network, no tag yet, a file not in shape."""
    url = os.environ.get(_UPDATE_CHECK_URL_VAR, "").strip() or _UPDATE_CHECK_URL
    try:
        reply = httpx.get(url, timeout=_ASK_SECONDS)
    except (httpx.HTTPError, httpx.InvalidURL):
        return None
    if reply.status_code != 200:
        return None
    text = re.sub(r"<[^>]*>", "", reply.text).replace("&quot;", '"')
    found = _VERSION_LINE.search(text)
    return found.group(1) if found else None
