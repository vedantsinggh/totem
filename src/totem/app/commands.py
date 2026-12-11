"""Command registry shared by keyboard shortcuts and the command palette."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Command:
    id: str
    title: str
    handler: Callable[[], None] = field(compare=False)
    section: str = "General"
    shortcut: str | None = None  # Qt portable text, e.g. "Ctrl+Shift+N"
    icon: str | None = None
    keywords: tuple[str, ...] = ()


def fuzzy_score(query: str, text: str) -> float:
    """Score how well ``query`` matches ``text`` (0 = no match).

    Prefers exact prefix > word prefix > substring > in-order subsequence,
    with subsequence matches rewarded for consecutive characters.
    """
    q, t = query.lower().strip(), text.lower()
    if not q:
        return 1.0
    if t.startswith(q):
        return 100.0 - len(t) * 0.01
    words = t.replace("-", " ").split()
    if any(w.startswith(q) for w in words):
        return 80.0 - len(t) * 0.01
    if q in t:
        return 60.0 - t.index(q) * 0.1
    score, pos, streak = 0.0, 0, 0
    for ch in q:
        found = t.find(ch, pos)
        if found < 0:
            return 0.0
        streak = streak + 1 if found == pos else 0
        score += 1 + streak
        pos = found + 1
    return min(40.0, score)


class CommandRegistry:
    def __init__(self) -> None:
        self._commands: dict[str, Command] = {}

    def register(self, command: Command) -> Command:
        if command.id in self._commands:
            raise ValueError(f"Duplicate command id: {command.id}")
        self._commands[command.id] = command
        return command

    def get(self, command_id: str) -> Command:
        return self._commands[command_id]

    def run(self, command_id: str) -> None:
        self._commands[command_id].handler()

    def all(self) -> list[Command]:
        return list(self._commands.values())

    def search(self, query: str, limit: int = 20) -> list[Command]:
        scored = []
        for cmd in self._commands.values():
            # Keyword hits count, but less than title hits.
            best = max([fuzzy_score(query, cmd.title), *(0.7 * fuzzy_score(query, k) for k in cmd.keywords)])
            if best > 0:
                scored.append((best, cmd))
        scored.sort(key=lambda p: -p[0])
        return [cmd for _, cmd in scored[:limit]]
