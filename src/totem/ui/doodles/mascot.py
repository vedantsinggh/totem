"""Tot — TOTEM's mascot, drawn as a bold-ink doodle.

A little totem spirit with an emerald sprout (knowledge that grows) and a
gem on its chest (the Totem of Undying nod). Moods change with your day:
sleepy late at night, focused while a timer runs, delighted at inbox zero.

All geometry is hand-written SVG on a 120x150 grid. Colors are injected per
theme so the same drawing works on paper and ink backgrounds.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Mood(StrEnum):
    CALM = "calm"
    HAPPY = "happy"
    SLEEPY = "sleepy"
    FOCUSED = "focused"
    PROUD = "proud"  # arms up, sparkles
    CURIOUS = "curious"
    WAVE = "wave"


@dataclass(frozen=True, slots=True)
class DoodleColors:
    ink: str  # outlines and eyes
    paper: str  # fills inside the outline
    leaf: str  # emerald sprout + gem
    cheek: str  # gold blush
    spark: str  # gold sparkles


_HEAD = "M33 44 C32 30 44 23 60 23 C77 23 88 30 88 45 L88.5 68 C89 83 78 91 60 91 C42 91 31 84 32 69 Z"
_SPROUT = (
    '<path d="M61 23 C60.5 17 62 12 66 8" fill="none"/>'
    '<path d="M66 9 C70 2 81 1 86 3 C83 11 74 15 66 9 Z" fill="{leaf}"/>'
    '<path d="M61.5 16 C57 10 49 9 45 11 C48 17 56 19 61.5 16 Z" fill="{leaf}"/>'
)
_BODY = (
    '<path d="M36 150 L41 103 C42 95 49 91 60 91 C71 91 78 95 79 103 L84 150" fill="{paper}"/>'
    '<path d="M50 93 L60 104 L70 93" fill="none"/>'
)
_GEM = '<path d="M60 112 L66.5 120 L60 128.5 L53.5 120 Z" fill="{leaf}" stroke-width="3.5"/>'
_ARMS_DOWN = '<path d="M41.5 107 C34 111 28 117 26 124" fill="none"/><path d="M78.5 107 C86 111 92 117 94 124" fill="none"/>'
_ARMS_UP = '<path d="M42 106 C33 99 28 88 27 78" fill="none"/><path d="M78 106 C87 99 92 88 93 78" fill="none"/>'
_ARM_WAVE = '<path d="M41.5 107 C34 111 28 117 26 124" fill="none"/><path d="M78 106 C88 101 94 92 97 82" fill="none"/><path d="M101 76 C104 79 104 84 102 87" fill="none" stroke-width="3"/>'
_CHEEKS = '<ellipse cx="43.5" cy="70" rx="5.5" ry="3.2" fill="{cheek}" stroke="none"/><ellipse cx="77.5" cy="70" rx="5.5" ry="3.2" fill="{cheek}" stroke="none"/>'


def _spark(x: float, y: float, s: float) -> str:
    return (
        f'<path d="M{x} {y - s} Q{x + s * 0.18} {y - s * 0.18} {x + s} {y} '
        f'Q{x + s * 0.18} {y + s * 0.18} {x} {y + s} Q{x - s * 0.18} {y + s * 0.18} {x - s} {y} '
        f'Q{x - s * 0.18} {y - s * 0.18} {x} {y - s} Z" fill="{{spark}}" stroke-width="2.5"/>'
    )


_FACES: dict[Mood, str] = {
    Mood.CALM: (
        '<circle cx="50" cy="58" r="4.2" fill="{ink}" stroke="none"/><circle cx="71" cy="58" r="4.2" fill="{ink}" stroke="none"/>'
        '<path d="M56 71 Q60.5 75 65 71" fill="none" stroke-width="3.5"/>'
    ),
    Mood.HAPPY: (
        '<path d="M45 60 Q50 52 55 60" fill="none" stroke-width="4"/><path d="M66 60 Q71 52 76 60" fill="none" stroke-width="4"/>'
        '<path d="M53.5 69 Q60.5 80 67.5 69 Z" fill="{ink}" stroke-width="3"/>'
    ),
    Mood.SLEEPY: (
        '<path d="M45 59 Q50 63 55 59" fill="none" stroke-width="3.5"/><path d="M66 59 Q71 63 76 59" fill="none" stroke-width="3.5"/>'
        '<ellipse cx="60.5" cy="73" rx="3" ry="3.6" fill="{ink}" stroke="none"/>'
        '<path d="M92 26 L100 26 L92 34 L100 34" fill="none" stroke-width="3"/>'
        '<path d="M103 12 L109 12 L103 18 L109 18" fill="none" stroke-width="2.6"/>'
    ),
    Mood.FOCUSED: (
        '<path d="M44 49 L55 52" fill="none" stroke-width="3.5"/><path d="M77 49 L66 52" fill="none" stroke-width="3.5"/>'
        '<circle cx="50" cy="59" r="3.6" fill="{ink}" stroke="none"/><circle cx="71" cy="59" r="3.6" fill="{ink}" stroke="none"/>'
        '<path d="M56 72 L65 72" fill="none" stroke-width="3.5"/>'
    ),
    Mood.PROUD: (
        '<path d="M45 60 Q50 52 55 60" fill="none" stroke-width="4"/><path d="M66 60 Q71 52 76 60" fill="none" stroke-width="4"/>'
        '<path d="M53.5 69 Q60.5 80 67.5 69 Z" fill="{ink}" stroke-width="3"/>'
    ),
    Mood.CURIOUS: (
        '<circle cx="50" cy="58" r="3.6" fill="{ink}" stroke="none"/><circle cx="71" cy="57" r="5.4" fill="{ink}" stroke="none"/>'
        '<circle cx="72.6" cy="55.4" r="1.5" fill="{paper}" stroke="none"/>'
        '<path d="M66 46 Q71 43 76 46" fill="none" stroke-width="3"/>'
        '<ellipse cx="60.5" cy="73" rx="3.2" ry="3.2" fill="none" stroke-width="3"/>'
    ),
    Mood.WAVE: (
        '<circle cx="50" cy="58" r="4.2" fill="{ink}" stroke="none"/><path d="M66 60 Q71 52 76 60" fill="none" stroke-width="4"/>'
        '<path d="M54 70 Q60.5 77 67 70" fill="none" stroke-width="3.5"/>'
    ),
}


def mascot_svg(mood: Mood | str, colors: DoodleColors, *, body: bool = True) -> str:
    mood = Mood(mood)
    arms = {Mood.PROUD: _ARMS_UP, Mood.WAVE: _ARM_WAVE}.get(mood, _ARMS_DOWN)
    extras = ""
    if mood is Mood.PROUD:
        extras = _spark(16, 60, 7) + _spark(104, 56, 6) + _spark(98, 30, 4)
    elif mood is Mood.HAPPY:
        extras = _spark(102, 40, 5)
    parts = []
    if body:
        parts += [_BODY, arms, _GEM]
    parts += [f'<path d="{_HEAD}" fill="{{paper}}"/>', _SPROUT, _CHEEKS, _FACES[mood], extras]
    view = "0 0 120 150" if body else "12 0 100 96"
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}">'
        '<g stroke="{ink}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">'
        + "".join(parts)
        + "</g></svg>"
    )
    return svg.format(ink=colors.ink, paper=colors.paper, leaf=colors.leaf, cheek=colors.cheek, spark=colors.spark)


ICON_COLORS = DoodleColors(ink="#141414", paper="#FFFDF7", leaf="#21A86E", cheek="#F4A58C", spark="#FFFFFF")


def app_icon_svg(colors: DoodleColors = ICON_COLORS, background: str = "#F5C542") -> str:
    """The application icon: Tot's bust on a Totem-gold tile."""
    inner = mascot_svg(Mood.CALM, colors)
    body = inner[inner.index("<g ") : inner.rindex("</svg>")]
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<defs><clipPath id="tile"><rect width="120" height="120" rx="27"/></clipPath>'
        '<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{background}"/><stop offset="1" stop-color="#EBAF2C"/>'
        "</linearGradient></defs>"
        '<g clip-path="url(#tile)"><rect width="120" height="120" fill="url(#bg)"/>'
        f'<g transform="translate(-3 5) scale(1.05)">{body}</g></g>'
        f'<rect x="1.5" y="1.5" width="117" height="117" rx="25.5" fill="none" stroke="{colors.ink}" stroke-width="3" opacity="0.9"/>'
        "</svg>"
    )
