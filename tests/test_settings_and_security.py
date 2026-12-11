from __future__ import annotations

import json

import pytest

from totem.security.key_store import GEMINI_API_KEY, KeyStore
from totem.settings.manager import SettingsManager
from totem.settings.paths import AppPaths


def test_settings_defaults_and_persistence(paths):
    mgr = SettingsManager(paths.settings_file)
    assert mgr.current.appearance.theme == "dark"
    seen = []
    mgr.subscribe(seen.append)
    with mgr.edit() as s:
        s.appearance.theme = "light"
        s.home.hidden_sections = ["pinned"]
    assert len(seen) == 1
    reloaded = SettingsManager(paths.settings_file)
    assert reloaded.current.appearance.theme == "light"
    assert not reloaded.current.home.is_visible("pinned")


def test_settings_noop_edit_does_not_notify(paths):
    mgr = SettingsManager(paths.settings_file)
    seen = []
    mgr.subscribe(seen.append)
    with mgr.edit():
        pass
    assert seen == []


def test_invalid_edit_is_rejected(paths):
    mgr = SettingsManager(paths.settings_file)
    with pytest.raises(ValueError):
        with mgr.edit() as s:
            s.appearance.theme = "neon"  # validate_assignment
    assert mgr.current.appearance.theme == "dark"


def test_corrupt_settings_fall_back_to_defaults(paths):
    paths.settings_file.write_text("{ not json")
    mgr = SettingsManager(paths.settings_file)
    assert mgr.current.appearance.theme == "dark"
    assert paths.settings_file.with_suffix(".json.broken").exists()


def test_unknown_keys_ignored(paths):
    paths.settings_file.write_text(json.dumps({"appearance": {"theme": "light", "future": 1}, "x": 2}))
    assert SettingsManager(paths.settings_file).current.appearance.theme == "light"


def test_settings_never_contain_api_key(paths):
    mgr = SettingsManager(paths.settings_file)
    mgr.save()
    assert "key" not in paths.settings_file.read_text().lower()


def test_paths_env_override(monkeypatch, tmp_path):
    monkeypatch.setenv("TOTEM_HOME", str(tmp_path))
    p = AppPaths.default()
    assert p.database_file == tmp_path / "data" / "totem.db"
    assert p.settings_file == tmp_path / "config" / "settings.json"


def test_key_store_roundtrip(memory_keyring):
    ks = KeyStore()
    assert ks.get(GEMINI_API_KEY) is None and not ks.has(GEMINI_API_KEY)
    ks.set(GEMINI_API_KEY, "  AIzaSecretValue1234  ")
    assert ks.get(GEMINI_API_KEY) == "AIzaSecretValue1234"
    assert memory_keyring.store[("totem", GEMINI_API_KEY)] == "AIzaSecretValue1234"
    ks.delete(GEMINI_API_KEY)
    ks.delete(GEMINI_API_KEY)  # idempotent
    assert not ks.has(GEMINI_API_KEY)
    with pytest.raises(ValueError):
        ks.set(GEMINI_API_KEY, "   ")


def test_mask():
    assert KeyStore.mask("AIzaSecretValue1234") == "••••••1234"
    assert KeyStore.mask("short") == "••••••••"
    assert KeyStore.mask(None) == ""
