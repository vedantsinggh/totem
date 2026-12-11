"""Secure secret storage backed by the OS credential store.

On KDE Plasma ``keyring`` talks to KWallet or the Secret Service; on GNOME to
GNOME Keyring. Secrets never touch SQLite, the settings file or logs.
"""

from __future__ import annotations

import logging

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

log = logging.getLogger(__name__)

SERVICE_NAME = "totem"
GEMINI_API_KEY = "gemini_api_key"


class KeyStoreError(RuntimeError):
    """The OS credential store is unavailable or refused the operation."""


class KeyStore:
    def __init__(self, service: str = SERVICE_NAME) -> None:
        self._service = service

    def get(self, name: str) -> str | None:
        try:
            return keyring.get_password(self._service, name)
        except KeyringError as exc:
            log.warning("Could not read secret %r from keyring: %s", name, type(exc).__name__)
            raise KeyStoreError("The system credential store is unavailable.") from exc

    def set(self, name: str, secret: str) -> None:
        secret = secret.strip()
        if not secret:
            raise ValueError("Refusing to store an empty secret.")
        try:
            keyring.set_password(self._service, name, secret)
        except KeyringError as exc:
            log.warning("Could not store secret %r: %s", name, type(exc).__name__)
            raise KeyStoreError("The system credential store refused the secret.") from exc

    def delete(self, name: str) -> None:
        try:
            keyring.delete_password(self._service, name)
        except PasswordDeleteError:
            pass  # already absent
        except KeyringError as exc:
            raise KeyStoreError("The system credential store is unavailable.") from exc

    def has(self, name: str) -> bool:
        try:
            return bool(self.get(name))
        except KeyStoreError:
            return False

    @staticmethod
    def mask(secret: str | None) -> str:
        """Display-safe form of a secret, e.g. ``••••••3f9a``."""
        if not secret:
            return ""
        return "•" * 6 + secret[-4:] if len(secret) > 8 else "•" * 8
