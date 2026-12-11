from __future__ import annotations

import json

import httpx
import pytest

from totem.core.models import ItemKind
from totem.core.timeutil import local_today
from totem.integrations.gemini.buddy import Buddy, digest, parse_messages
from totem.integrations.gemini.client import GeminiClient, GeminiError, Message, pick_model


def client_with(handler):
    return GeminiClient("secret-key", transport=httpx.MockTransport(handler))


def reply(text):
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


def test_pick_model_prefers_newest_flash():
    ids = ["gemini-3.5-flash", "gemini-3.8-flash", "gemini-3.8-flash-lite", "gemini-4-carbon",
           "gemini-embedding-2", "gemini-nano-banana-3"]
    assert pick_model(ids) == "gemini-3.8-flash"
    assert pick_model(["gemini-4-carbon", "gemini-embedding-2"]) == "gemini-4-carbon"
    assert pick_model(["text-embedding"]) is None


def test_list_models_and_generate_send_key_in_header_only():
    seen = []

    def handler(request):
        seen.append(request)
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"models": [
                {"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-embedding-2", "supportedGenerationMethods": ["embedContent"]}]})
        body = json.loads(request.content)
        assert body["systemInstruction"]["parts"][0]["text"] == "be kind"
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        return httpx.Response(200, json=reply('{"messages": []}'))

    c = client_with(handler)
    assert c.list_models() == ["gemini-3.8-flash"]
    assert c.generate("gemini-3.8-flash", [Message("user", "hi")], system="be kind", json_output=True)
    assert all(r.headers["x-goog-api-key"] == "secret-key" for r in seen)
    assert all("secret-key" not in str(r.url) for r in seen)


@pytest.mark.parametrize("status,body,expected", [
    (400, {"error": {"message": "API key not valid"}}, "rejected the API key"),
    (429, {"error": {"message": "quota"}}, "rate limit"),
    (404, {"error": {"message": "not found"}}, "isn't available"),
    (500, {"error": {"message": "boom"}}, "Gemini error 500"),
])
def test_errors_are_human(status, body, expected):
    c = client_with(lambda r: httpx.Response(status, json=body))
    with pytest.raises(GeminiError, match=expected):
        c.generate("m", [Message("user", "x")])


def test_network_failure_is_human():
    def boom(request):
        raise httpx.ConnectError("down")

    with pytest.raises(GeminiError, match="internet"):
        client_with(boom).list_models()


def test_empty_key_refused():
    with pytest.raises(GeminiError):
        GeminiClient("")


def test_parse_messages_is_tolerant():
    ok = parse_messages('```json\n{"messages": [{"text": "Hi Alex", "mood": "wave", "action": "tasks"},'
                        ' {"text": "x", "mood": "angry", "action": "rocket"}, {"text": ""}]}\n```')
    assert [(m.text, m.mood, m.action) for m in ok] == [("Hi Alex", "wave", "tasks"), ("x", "calm", None)]
    assert parse_messages("just words")[0].text == "just words"
    assert parse_messages("") == []


def test_digest_has_titles_not_bodies(ctx):
    ctx.tasks.create("Renew passport", due_date=local_today(), priority=4)
    note = ctx.workspace.create(ItemKind.NOTE, "Trip ideas", content="lake " * 200)
    ctx.workspace.set_content(ctx.workspace.scratchpad().id, "my bank PIN is 1234")
    with ctx.settings.edit() as s:
        s.profile.name = "Alex Doe"
    text = digest(ctx)
    assert "Renew passport (Today, priority 4)" in text
    assert "Trip ideas" in text and len(text) < 1500
    assert "PIN" not in text  # the scratchpad is never sent
    assert "Name: Alex" in text and "Doe" not in text
    assert note.id not in text


def test_buddy_check_in_and_chat_context():
    systems = []

    def handler(request):
        body = json.loads(request.content)
        systems.append(body["systemInstruction"]["parts"][0]["text"])
        if body["generationConfig"].get("responseMimeType"):
            return httpx.Response(200, json=reply('{"messages": [{"text": "Proud of you!", "mood": "proud"}]}'))
        return httpx.Response(200, json=reply("Let's do it."))

    buddy = Buddy(client_with(handler), "gemini-3.8-flash")
    assert buddy.check_in("Open tasks: 2")[0].mood == "proud"
    assert buddy.chat([Message("user", "plan my day")], None) == "Let's do it."
    assert "can't see the workspace" in systems[-1]
    buddy.chat([Message("user", "plan my day")], "Open tasks: 2")
    assert "Open tasks: 2" in systems[-1]
