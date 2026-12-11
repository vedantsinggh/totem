"""Filesystem locations used by TOTEM.

Data follows the XDG base directory spec through ``platformdirs``:

* data:   ``~/.local/share/totem``   (SQLite database, backups)
* config: ``~/.config/totem``        (settings.json)

``TOTEM_HOME`` overrides both and points them at a single directory. It is
used by tests and is handy for running a throwaway development workspace.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_config_path, user_data_path

from totem import APP_ID


@dataclass(frozen=True, slots=True)
class AppPaths:
    data_dir: Path
    config_dir: Path

    @property
    def database_file(self) -> Path:
        return self.data_dir / "totem.db"

    @property
    def settings_file(self) -> Path:
        return self.config_dir / "settings.json"

    @property
    def sync_stamp(self) -> Path:
        """Touched by ``totem-sync`` after it writes, so the open app refreshes."""
        return self.data_dir / ".sync-stamp"

    @property
    def backups_dir(self) -> Path:
        return self.data_dir / "backups"

    def ensure(self) -> "AppPaths":
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        return self

    @classmethod
    def at(cls, root: Path) -> "AppPaths":
        """All files under one directory (tests, portable installs)."""
        return cls(data_dir=root / "data", config_dir=root / "config")

    @classmethod
    def default(cls) -> "AppPaths":
        override = os.environ.get("TOTEM_HOME")
        if override:
            return cls.at(Path(override).expanduser())
        return cls(
            data_dir=user_data_path(APP_ID, appauthor=False),
            config_dir=user_config_path(APP_ID, appauthor=False),
        )
