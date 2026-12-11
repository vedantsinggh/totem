"""Load, mutate and persist :class:`AppSettings`."""

from __future__ import annotations

import json
import logging
import os
import tempfile
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from pydantic import ValidationError

from totem.settings.schema import AppSettings

log = logging.getLogger(__name__)

SettingsListener = Callable[[AppSettings], None]


class SettingsManager:
    """Owns the settings file.

    Writes are atomic (temp file + rename) so a crash never leaves a
    half-written file. A corrupt file is moved aside and defaults are used,
    so a bad edit can never prevent the app from starting.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._listeners: list[SettingsListener] = []
        self._settings = self._load()

    @property
    def path(self) -> Path:
        return self._path

    @property
    def current(self) -> AppSettings:
        return self._settings

    def subscribe(self, listener: SettingsListener) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @contextmanager
    def edit(self) -> Iterator[AppSettings]:
        """Mutate a copy; it is validated, saved and broadcast on exit."""
        draft = self._settings.model_copy(deep=True)
        yield draft
        validated = AppSettings.model_validate(draft.model_dump())
        if validated == self._settings:
            return
        self._settings = validated
        self.save()
        for listener in list(self._listeners):
            try:
                listener(validated)
            except Exception:  # a broken listener must not break saving
                log.exception("Settings listener failed")

    def reload(self) -> bool:
        """Re-read the file (another process may have written it). True if anything changed."""
        fresh = self._load()
        if fresh == self._settings:
            return False
        self._settings = fresh
        for listener in list(self._listeners):
            try:
                listener(fresh)
            except Exception:
                log.exception("Settings listener failed")
        return True

    def save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self._settings.model_dump(), indent=2)
        fd, tmp = tempfile.mkstemp(dir=self._path.parent, prefix=".settings-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp, self._path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def _load(self) -> AppSettings:
        if not self._path.exists():
            return AppSettings()
        try:
            return AppSettings.model_validate_json(self._path.read_text(encoding="utf-8"))
        except (ValidationError, ValueError, OSError):
            broken = self._path.with_suffix(".json.broken")
            log.warning("Settings file unreadable; moved to %s and using defaults", broken)
            try:
                os.replace(self._path, broken)
            except OSError:
                pass
            return AppSettings()
