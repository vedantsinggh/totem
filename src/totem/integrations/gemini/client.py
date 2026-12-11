"""Minimal Gemini API client (Google AI Studio keys), independent of the UI.

Uses the REST API directly with HTTPX:
  GET  /v1beta/models                         -> which models this key can call
  POST /v1beta/models/{model}:generateContent -> a reply

The key travels only in the ``x-goog-api-key`` header and is never logged.
Model ids are not hardcoded: :func:`pick_model` chooses from what the key can
actually use, because Google renames models often.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import httpx

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiError(RuntimeError):
    """A failure explained in words a person can act on."""


@dataclass(frozen=True, slots=True)
class Message:
    role: str  # "user" | "model"
    text: str


def _version(model_id: str) -> tuple[float, ...]:
    return tuple(float(n) for n in re.findall(r"\d+(?:\.\d+)?", model_id)[:2]) or (0.0,)


def pick_model(ids: list[str]) -> str | None:
    """Best everyday model: newest "flash" (fast, cheap, good), else newest anything."""
    usable = [i for i in ids if "gemini" in i and not any(x in i for x in ("embedding", "image", "tts", "transcribe",
                                                                            "banana", "omni", "live", "audio"))]
    if not usable:
        return None
    flash = [i for i in usable if "flash" in i and "lite" not in i]
    pool = flash or usable
    return max(pool, key=lambda i: (_version(i), "preview" not in i and "exp" not in i))


class GeminiClient:
    def __init__(self, api_key: str, *, timeout: float = 60.0, transport: httpx.BaseTransport | None = None) -> None:
        if not api_key:
            raise GeminiError("Add your Gemini API key in Settings first.")
        self._http = httpx.Client(
            base_url=BASE_URL,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            timeout=httpx.Timeout(timeout, connect=10.0),
            transport=transport,
        )

    def close(self) -> None:
        self._http.close()

    def list_models(self) -> list[str]:
        data = self._call("GET", "/models", params={"pageSize": 200})
        ids = []
        for m in data.get("models", []):
            if "generateContent" in m.get("supportedGenerationMethods", []):
                ids.append(str(m.get("name", "")).removeprefix("models/"))
        return sorted(i for i in ids if i)

    def generate(self, model: str, messages: list[Message], *, system: str = "", json_output: bool = False,
                 temperature: float = 0.8) -> str:
        body: dict = {
            "contents": [{"role": m.role, "parts": [{"text": m.text}]} for m in messages],
            "generationConfig": {"temperature": temperature},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        if json_output:
            body["generationConfig"]["responseMimeType"] = "application/json"
        data = self._call("POST", f"/models/{model}:generateContent", json=body)
        candidates = data.get("candidates") or []
        if not candidates:
            reason = (data.get("promptFeedback") or {}).get("blockReason")
            raise GeminiError(f"Gemini didn't answer{f' ({reason})' if reason else ''}.")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            raise GeminiError("Gemini sent an empty answer.")
        return text

    def _call(self, method: str, path: str, **kwargs) -> dict:  # noqa: ANN003
        try:
            response = self._http.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            raise GeminiError("Gemini took too long to answer. Try again.") from exc
        except httpx.HTTPError as exc:
            raise GeminiError("Can't reach Gemini. Check your internet connection.") from exc
        if response.status_code in (400, 401, 403) and "API key" in response.text:
            raise GeminiError("Gemini rejected the API key. Check it in Settings.")
        if response.status_code == 429:
            raise GeminiError("Gemini's rate limit was reached. Tot will try again later.")
        if response.status_code == 404:
            raise GeminiError("That Gemini model isn't available to your key. Pick another in Settings.")
        if response.status_code >= 400:
            try:
                message = response.json().get("error", {}).get("message", "")
            except ValueError:
                message = ""
            raise GeminiError(f"Gemini error {response.status_code}{': ' + message[:160] if message else ''}")
        try:
            return response.json()
        except ValueError as exc:
            raise GeminiError("Gemini sent an unreadable answer.") from exc
