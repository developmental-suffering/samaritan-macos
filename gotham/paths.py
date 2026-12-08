from __future__ import annotations

import os
import sys
from pathlib import Path


def app_data_dir() -> Path:
    """Directory for Gotham's private data (memory, keys, logs).

    GOTHAM_HOME overrides everything (useful for tests and portable installs).
    LOCALAPPDATA is honoured on every platform so existing Windows data and
    test suites keep working unchanged. macOS uses the standard Application
    Support location; Linux follows the XDG base-directory spec.
    """
    override = os.environ.get("GOTHAM_HOME")
    if override:
        return Path(override).expanduser()
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local).expanduser() / "Gotham"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Gotham"
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg).expanduser() / "Gotham"
    return Path.home() / ".local" / "share" / "Gotham"


def memory_dir() -> Path:
    return app_data_dir() / "memory"
