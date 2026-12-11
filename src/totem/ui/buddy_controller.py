"""Runs Tot's Gemini calls off the UI thread and broadcasts the results.

Every network call happens in a QThreadPool worker; results come back through
queued signals, so the UI never blocks and never touches services from a
worker thread (the digest is built on the UI thread before the worker starts).
"""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal

from totem.core.context import AppContext
from totem.integrations.gemini.buddy import Buddy, BuddyMessage, digest
from totem.integrations.gemini.client import GeminiClient, GeminiError, Message, pick_model
from totem.security.key_store import GEMINI_API_KEY, KeyStoreError


class _Relay(QObject):
    done = Signal(object, object)  # (callback, result | exception)


class _Job(QRunnable):
    def __init__(self, fn: Callable[[], object], relay: _Relay, callback: Callable[[object], None]) -> None:
        super().__init__()
        self.fn, self.relay, self.callback = fn, relay, callback

    def run(self) -> None:
        try:
            result: object = self.fn()
        except Exception as exc:  # delivered to the UI thread as a value
            result = exc
        self.relay.done.emit(self.callback, result)


class BuddyController(QObject):
    messages_changed = Signal()          # new proactive messages
    busy_changed = Signal(bool)
    error = Signal(str)

    def __init__(self, ctx: AppContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.messages: list[BuddyMessage] = []
        self.last_check = 0.0
        self.busy = False
        self._relay = _Relay(self)
        self._relay.done.connect(lambda cb, result: cb(result))
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)
        self._timer = QTimer(self, interval=10 * 60 * 1000)  # look every 10 min; check in per settings
        self._timer.timeout.connect(lambda: self.check_in(force=False))
        self._timer.start()
        QTimer.singleShot(4000, lambda: self.check_in(force=False))

    # -- state -----------------------------------------------------------------
    def api_key(self) -> str | None:
        try:
            return self.ctx.key_store.get(GEMINI_API_KEY)
        except KeyStoreError:
            return None

    @property
    def has_key(self) -> bool:
        return bool(self.api_key())

    @property
    def proactive(self) -> bool:
        return self.ctx.settings.current.ai.buddy_enabled and self.has_key

    def _client(self) -> GeminiClient:
        return GeminiClient(self.api_key() or "", timeout=self.ctx.settings.current.ai.request_timeout_s)

    def _model(self, client: GeminiClient) -> str:
        """Use the configured model; resolve "auto" (or nothing) from what the key can call."""
        model = self.ctx.settings.current.ai.model
        if model and model != "auto":
            return model
        picked = pick_model(client.list_models())
        if not picked:
            raise GeminiError("No Gemini chat model is available to this key.")
        return picked

    # -- actions ---------------------------------------------------------------
    def test_connection(self, on_done: Callable[[list[str] | Exception], None]) -> None:
        def work() -> list[str]:
            client = self._client()
            try:
                return client.list_models()
            finally:
                client.close()

        self._run(work, on_done)

    def check_in(self, force: bool = True) -> None:
        if not self.proactive or self.busy:
            return
        hours = self.ctx.settings.current.ai.check_in_hours
        if not force and time.time() - self.last_check < hours * 3600:
            return
        text = digest(self.ctx)  # built here, on the UI thread

        def work() -> list[BuddyMessage]:
            client = self._client()
            try:
                return Buddy(client, self._model(client)).check_in(text)
            finally:
                client.close()

        def done(result: object) -> None:
            if isinstance(result, Exception):
                self.error.emit(str(result) if isinstance(result, GeminiError) else "Tot couldn't reach Gemini.")
                return
            self.messages = list(result)  # type: ignore[arg-type]
            self.last_check = time.time()
            self.messages_changed.emit()

        self._run(work, done)

    def chat(self, history: list[Message], on_reply: Callable[[str | Exception], None]) -> None:
        context = digest(self.ctx) if self.ctx.settings.current.ai.buddy_enabled else None

        def work() -> str:
            client = self._client()
            try:
                return Buddy(client, self._model(client)).chat(history, context)
            finally:
                client.close()

        self._run(work, on_reply)

    def _run(self, fn: Callable[[], object], callback: Callable[[object], None]) -> None:
        self._set_busy(True)

        def finished(result: object) -> None:
            self._set_busy(False)
            callback(result)

        self._pool.start(_Job(fn, self._relay, finished))

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        self.busy_changed.emit(busy)
