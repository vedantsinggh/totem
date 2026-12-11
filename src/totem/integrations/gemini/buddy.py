"""Tot as an AI buddy: proactive check-ins and conversation, powered by Gemini.

Privacy contract (shown to the user in Settings, word for word from ``digest``):
  * Nothing is sent unless the user switched on "Let Tot use Gemini with my
    workspace" *and* saved an API key.
  * What is sent is a compact digest: task titles and dates, note titles with
    a short preview, counts, streak, focus minutes, the time of day and the
    user's first name. Never whole notes, the scratchpad or the journal.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime

from totem.core.context import AppContext
from totem.core.timeutil import due_label, local_today
from totem.integrations.gemini.client import GeminiClient, GeminiError, Message

PERSONA = """You are Tot, a tiny totem spirit with an emerald sprout on your head, living inside TOTEM,
the user's personal workspace. You are their buddy: warm, playful, honest, brief, never cheesy.
Talk like a thoughtful friend texting, not an assistant. Use their name sometimes. No emojis
unless they use them. Notice patterns, celebrate wins, gently challenge procrastination, suggest
concrete next steps and occasionally a fresh idea they didn't ask for (a better way to plan,
something to learn, a break). Never invent tasks or facts that aren't in the workspace digest."""

PROACTIVE_ASK = """Here is my workspace right now:

{digest}

Without me asking, check in on me like a friend would. Return JSON:
{{"messages": [{{"text": "...", "mood": "calm|happy|curious|proud|sleepy|wave|focused", "action": "tasks|notes|focus|inbox|none"}}]}}
Give 1 to 3 messages, each under 110 characters, most useful first. One may be a suggestion or idea."""

MOODS = {"calm", "happy", "curious", "proud", "sleepy", "wave", "focused"}
ACTIONS = {"tasks", "notes", "focus", "inbox"}


@dataclass(frozen=True, slots=True)
class BuddyMessage:
    text: str
    mood: str = "calm"
    action: str | None = None


def digest(ctx: AppContext, now: datetime | None = None) -> str:
    """The exact text Tot sends to Gemini about the workspace."""
    now = now or datetime.now()
    snap = ctx.dashboard.snapshot()
    activity = ctx.activity.snapshot(weeks=4)
    focus = ctx.focus.summary_for()
    name = ctx.settings.current.profile.name.split(" ")[0] if ctx.settings.current.profile.name else ""
    lines = [
        f"Now: {now.strftime('%A %H:%M')}" + (f". Name: {name}" if name else ""),
        f"Open tasks: {snap.stats.open_tasks}; due today: {snap.stats.due_today}; overdue: {snap.stats.overdue}; "
        f"done today: {snap.done_today}; done this week: {snap.stats.completed_this_week}",
        f"Streak: {activity.streak} days (best {activity.best_streak}); focus today: {focus.minutes} min "
        f"in {focus.sessions} sessions; inbox: {snap.stats.inbox_count}",
    ]
    today = local_today()
    if snap.today_tasks:
        lines.append("Due now: " + "; ".join(
            f"{t.display_title} ({due_label(t.due_date, today)}{', priority ' + str(t.priority) if t.priority else ''})"
            for t in snap.today_tasks[:10]))
    upcoming = [t for t in snap.upcoming_tasks if t.id not in {x.id for x in snap.today_tasks}]
    if upcoming:
        lines.append("Next: " + "; ".join(
            f"{t.display_title}{' (' + due_label(t.due_date, today) + ')' if t.due_date else ''}" for t in upcoming[:8]))
    projects = ctx.projects.active(limit=5)
    if projects:
        lines.append("Projects: " + "; ".join(f"{p.display_title} {round(p.progress * 100)}%" for p in projects))
    notes = ctx.workspace.note_cards()[:6]
    if notes:
        lines.append("Recent notes: " + "; ".join(
            f"{n.item.display_title}" + (f" — {n.preview[:80]}" if n.preview else "") for n in notes))
    return "\n".join(lines)


def parse_messages(raw: str) -> list[BuddyMessage]:
    """Tolerant JSON parsing: Gemini usually obeys, but never trust it blindly."""
    text = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        data = json.loads(text)
    except ValueError:
        return [BuddyMessage(text[:140])] if text else []
    items = data.get("messages", []) if isinstance(data, dict) else data if isinstance(data, list) else []
    out = []
    for m in items[:3]:
        if not isinstance(m, dict) or not str(m.get("text", "")).strip():
            continue
        mood = str(m.get("mood", "calm")).lower()
        action = str(m.get("action", "none")).lower()
        out.append(BuddyMessage(str(m["text"]).strip()[:160], mood if mood in MOODS else "calm",
                                action if action in ACTIONS else None))
    return out


class Buddy:
    """Stateless helpers over a client; the UI runs them on a worker thread."""

    def __init__(self, client: GeminiClient, model: str) -> None:
        self.client = client
        self.model = model

    def check_in(self, workspace_digest: str) -> list[BuddyMessage]:
        raw = self.client.generate(self.model, [Message("user", PROACTIVE_ASK.format(digest=workspace_digest))],
                                   system=PERSONA, json_output=True)
        messages = parse_messages(raw)
        if not messages:
            raise GeminiError("Tot couldn't think of anything to say.")
        return messages

    def chat(self, history: list[Message], workspace_digest: str | None) -> str:
        system = PERSONA
        if workspace_digest:
            system += "\n\nThe user's workspace right now (use it, don't recite it):\n" + workspace_digest
        else:
            system += "\n\nYou can't see the workspace (the user hasn't allowed it). Don't pretend you can."
        return self.client.generate(self.model, history[-20:], system=system, temperature=0.9)
