"""Design tokens: the single source of truth for color, type and spacing.

Components never hardcode colors; they read tokens (directly when painting,
or through the generated stylesheet).
"""

from __future__ import annotations

from dataclasses import dataclass, fields


@dataclass(frozen=True, slots=True)
class Palette:
    name: str
    bg_app: str  # main content canvas
    bg_sidebar: str
    bg_surface: str  # panels
    bg_elevated: str  # popovers, menus, palette
    bg_input: str
    bg_hover: str
    bg_active: str
    border: str
    border_strong: str
    text: str
    text_secondary: str
    text_tertiary: str
    text_disabled: str
    accent: str  # emerald: progress, completion, links
    accent_hover: str
    accent_muted: str  # tinted backgrounds
    accent_text: str  # accent used as text on bg
    on_accent: str
    gold: str  # Totem gold: streaks, highlights, sparkles
    gold_muted: str
    ink_fill: str  # primary "ink pill" buttons
    ink_hover: str
    on_ink: str
    danger: str
    warning: str
    info: str
    scrim: str  # overlay backdrop (rgba)
    scrollbar: str
    scrollbar_hover: str
    # Doodle illustration colors
    doodle_ink: str
    doodle_paper: str
    doodle_leaf: str
    doodle_cheek: str
    # Heatmap ramp, empty -> most active
    heat: tuple[str, str, str, str, str]

    def as_dict(self) -> dict[str, str]:
        return {f.name: getattr(self, f.name) for f in fields(self) if isinstance(getattr(self, f.name), str)}


# "Ink": warm charcoal night mode.
DARK = Palette(
    name="dark",
    bg_app="#151412",
    bg_sidebar="#1A1916",
    bg_surface="#1E1D1A",
    bg_elevated="#252420",
    bg_input="#191815",
    bg_hover="#272622",
    bg_active="#302E29",
    border="#2C2A26",
    border_strong="#3C3A34",
    text="#EFECE4",
    text_secondary="#ABA69B",
    text_tertiary="#7A766C",
    text_disabled="#504D46",
    accent="#45C88F",
    accent_hover="#5AD69F",
    accent_muted="#1A2D23",
    accent_text="#62D3A2",
    on_accent="#0C1A12",
    gold="#F2C14E",
    gold_muted="#3A3120",
    ink_fill="#EFECE4",
    ink_hover="#FFFFFF",
    on_ink="#151412",
    danger="#EF6B5B",
    warning="#E8B44C",
    info="#82A7F2",
    scrim="rgba(0, 0, 0, 150)",
    scrollbar="#3A3833",
    scrollbar_hover="#4C4943",
    doodle_ink="#EFECE4",
    doodle_paper="#26251F",
    doodle_leaf="#45C88F",
    doodle_cheek="#C77D6B",
    heat=("#24231F", "#1F4634", "#25694A", "#33985F", "#4FD08F"),
)

# "Paper": warm off-white, black ink, the default personality.
LIGHT = Palette(
    name="light",
    bg_app="#F7F5F0",
    bg_sidebar="#EFECE5",
    bg_surface="#FFFFFF",
    bg_elevated="#FFFFFF",
    bg_input="#FFFFFF",
    bg_hover="#EEEBE3",
    bg_active="#E6E2D8",
    border="#E6E2D8",
    border_strong="#D2CDC0",
    text="#171614",
    text_secondary="#5E5A52",
    text_tertiary="#8F8A7F",
    text_disabled="#BEB9AD",
    accent="#1E9E68",
    accent_hover="#178A5A",
    accent_muted="#E1F2E8",
    accent_text="#13824F",
    on_accent="#FFFFFF",
    gold="#F2C14E",
    gold_muted="#FBF0CF",
    ink_fill="#171614",
    ink_hover="#34322D",
    on_ink="#FFFFFF",
    danger="#D7473A",
    warning="#BE8410",
    info="#3D6ED8",
    scrim="rgba(23, 22, 20, 70)",
    scrollbar="#D3CEC2",
    scrollbar_hover="#B9B3A6",
    doodle_ink="#171614",
    doodle_paper="#FFFFFF",
    doodle_leaf="#1E9E68",
    doodle_cheek="#F6B3A0",
    heat=("#ECE8DF", "#C9E8D5", "#8FD1AC", "#46B17C", "#16824F"),
)

PALETTES = {"dark": DARK, "light": LIGHT}
THEME_NAMES = {"light": "Paper", "dark": "Ink"}


class Space:
    XXS = 2
    XS = 4
    SM = 8
    MD = 12
    LG = 16
    XL = 24
    XXL = 32
    XXXL = 48


class Radius:
    SM = 6
    MD = 8
    LG = 14
    XL = 20


class Type:
    FAMILY_CANDIDATES = ("Inter", "Inter Variable", "Noto Sans", "Cantarell")
    DISPLAY = "Bricolage Grotesque"  # bundled (OFL): headings, numbers
    HAND = "Caveat"  # bundled (OFL): Tot's handwriting
    MONO_CANDIDATES = ("JetBrains Mono", "Hack", "Noto Sans Mono", "Monospace")
    XS = 11
    SM = 12
    BASE = 13
    MD = 14
    LG = 16
    XL = 22
    XXL = 30


# Priority colors are semantic and identical across themes.
PRIORITY_COLORS = {1: "#6B9BEF", 2: "#D9A33A", 3: "#E8813A", 4: "#E5534B"}

# Note card colors (same in both themes: they carry dark ink text).
NOTE_COLORS: dict[str, str] = {
    "sun": "#FFCB6B",
    "coral": "#FF9B76",
    "lilac": "#B89CF7",
    "lime": "#DDEB8A",
    "sky": "#9ED2F7",
    "mint": "#A6E3C4",
}
NOTE_INK = "#1B1A17"


def note_color(key: str | None, item_id: str) -> str:
    """Chosen color, or a stable pick derived from the id so cards stay put."""
    if key in NOTE_COLORS:
        return NOTE_COLORS[key]
    keys = list(NOTE_COLORS)
    return NOTE_COLORS[keys[int(item_id[:8], 16) % len(keys)]] if item_id else NOTE_COLORS["sun"]
