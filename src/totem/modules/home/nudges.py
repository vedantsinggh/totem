"""What Tot says on the Home page.

Pure function of the dashboard state, so it is unit tested and never
surprises: the most actionable observation wins, then encouragement, then a
gentle default. Clicking Tot cycles through usage tips instead.
"""

from __future__ import annotations

from dataclasses import dataclass

from totem.core.dto import DashboardStats
from totem.ui.doodles.mascot import Mood


@dataclass(frozen=True, slots=True)
class Nudge:
    mood: Mood
    text: str
    action: str | None = None  # module id to open when the bubble is clicked


TIPS: tuple[str, ...] = (
    "Ctrl+K finds anything, and runs any command.",
    "Type “Call mom @sun !high #family” in Task capture.",
    "Ctrl+Shift+N adds a task from anywhere.",
    "Right-click anything to pin it to the sidebar.",
    "The scratchpad saves as you type. Dump thoughts there.",
    "A 25-minute focus session beats an hour of maybe.",
    "Ctrl+J opens today’s journal entry.",
    "Ctrl+\\ folds the sidebar when you need room.",
)


def nudge_for(
    stats: DashboardStats,
    *,
    hour: int,
    streak: int = 0,
    done_today: int = 0,
    focusing: bool = False,
    mood: int | None = None,
) -> Nudge:
    if focusing:
        return Nudge(Mood.FOCUSED, "Deep work mode. I’ll keep quiet.")
    if hour < 5:
        return Nudge(Mood.SLEEPY, "It’s really late. Future-you would love some sleep.")
    if mood is not None and mood <= 2:
        return Nudge(Mood.CURIOUS, "Rough day? Pick one tiny task. Small wins count.", "tasks")
    if stats.overdue:
        s = "thing is" if stats.overdue == 1 else "things are"
        return Nudge(Mood.CURIOUS, f"{stats.overdue} {s} overdue. Make one today’s win?", "tasks")
    if stats.inbox_count >= 5:
        return Nudge(Mood.CURIOUS, f"{stats.inbox_count} things in your inbox. Two minutes to sort them?", "inbox")
    if done_today >= 3:
        return Nudge(Mood.PROUD, f"{done_today} things done today. You’re on a roll!")
    if streak >= 3:
        return Nudge(Mood.HAPPY, f"{streak}-day streak! Keep the sprout growing.")
    if stats.due_today:
        s = "task is" if stats.due_today == 1 else "tasks are"
        return Nudge(Mood.CALM, f"{stats.due_today} {s} due today. You’ve got this.", "tasks")
    if stats.inbox_count:
        return Nudge(Mood.CALM, f"{stats.inbox_count} in the inbox, waiting for a home.", "inbox")
    if stats.open_tasks == 0:
        return Nudge(Mood.WAVE, "A clean slate! Capture what matters below.")
    if hour < 12:
        return Nudge(Mood.WAVE, "Morning! What’s the one thing for today?")
    if hour >= 21:
        return Nudge(Mood.SLEEPY, "Winding down? Jot tomorrow’s first task.")
    return Nudge(Mood.CALM, "One small step at a time.")
