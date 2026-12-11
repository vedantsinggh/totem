"""Typed application settings.

Settings are user preferences, not workspace content, so they live in a small
JSON file rather than in SQLite. Secrets (API keys) never live here: they go
through :mod:`totem.security.key_store`.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ThemeMode = Literal["dark", "light"]

HOME_SECTIONS: tuple[str, ...] = (
    "hero",
    "focus",
    "today",
    "momentum",
    "scratchpad",
    "upcoming_tasks",
    "recent_notes",
    "pinned",
    "active_projects",
    "recently_opened",
)


class _Model(BaseModel):
    # Unknown keys from newer/older versions are ignored instead of failing.
    model_config = ConfigDict(extra="ignore", validate_assignment=True)


class AppearanceSettings(_Model):
    theme: ThemeMode = "dark"
    sidebar_collapsed: bool = False


class HomeSettings(_Model):
    hidden_sections: list[str] = Field(default_factory=list)

    def is_visible(self, section: str) -> bool:
        return section not in self.hidden_sections


class ProfileSettings(_Model):
    name: str = Field(default="", max_length=60)
    # Avatar parts/colors (see totem.ui.doodles.avatar); empty = not made yet.
    avatar: dict[str, str | int] = Field(default_factory=dict)
    updated_at: str | None = None  # ISO UTC; lets phone and laptop agree which edit is newer


class FocusSettings(_Model):
    minutes: int = Field(default=25, ge=1, le=180)


class AISettings(_Model):
    """Gemini configuration. The model id is the single source of truth.

    The API key is intentionally absent: it is stored in the OS keyring.
    """

    # "auto": chosen from the models the key can use (see gemini.client.pick_model).
    model: str = "auto"
    request_timeout_s: float = Field(default=60.0, gt=0, le=600)
    # The one explicit opt-in: may Tot send a workspace digest to Gemini on its own?
    buddy_enabled: bool = False
    check_in_hours: float = Field(default=3.0, ge=0.5, le=24)


class PrivacySettings(_Model):
    # TOTEM ships no telemetry. The flag exists so any future opt-in feature
    # has a single, explicit consent switch that defaults to off.
    telemetry_consent: bool = False


class WindowSettings(_Model):
    geometry: str | None = None  # base64 QByteArray from saveGeometry()


class AppSettings(_Model):
    version: int = 1
    appearance: AppearanceSettings = Field(default_factory=AppearanceSettings)
    home: HomeSettings = Field(default_factory=HomeSettings)
    ai: AISettings = Field(default_factory=AISettings)
    privacy: PrivacySettings = Field(default_factory=PrivacySettings)
    profile: ProfileSettings = Field(default_factory=ProfileSettings)
    focus: FocusSettings = Field(default_factory=FocusSettings)
    window: WindowSettings = Field(default_factory=WindowSettings)
