"""Doodle avatar composed from parts (hair, top, item, glasses + colors).

Every part is hand-written SVG on a 200x200 bust canvas, drawn in the same
thick-ink style as the mascot. Parts declare a ``back`` layer (drawn behind
the face, e.g. long hair) and a ``front`` layer (drawn over it).
"""

from __future__ import annotations

from dataclasses import dataclass

INK = "#141414"

SKIN_TONES = ("#FFFFFF", "#F8DCC8", "#EBBE9B", "#C98E66", "#946140", "#5E3D2A")
CLOTH_COLORS = ("#FFFFFF", "#CDEBDC", "#F7DDA8", "#CAD8F4", "#F4CCD7", "#2A2A2A")
BACKGROUNDS = ("#F1EEE6", "#FBE6A2", "#CFEBDD", "#D8E4FA", "#F8DAE1", "#E6E0FA", "#1D1D1B")
ACCENTS = ("#F2C14E", "#21A86E", "#E8664A", "#4C7BE0")


@dataclass(frozen=True, slots=True)
class Part:
    key: str
    label: str
    back: str = ""
    front: str = ""


def _hair(key: str, label: str, back: str = "", front: str = "") -> Part:
    return Part(key, label, back, front)


HAIR: tuple[Part, ...] = (
    _hair("curly", "Curly", front=(
        '<g fill="{ink}" stroke="none">'
        '<circle cx="70" cy="78" r="15"/><circle cx="82" cy="58" r="16"/><circle cx="101" cy="49" r="17"/>'
        '<circle cx="120" cy="56" r="16"/><circle cx="133" cy="75" r="15"/><circle cx="66" cy="98" r="10"/>'
        '<circle cx="136" cy="96" r="10"/><circle cx="92" cy="66" r="12"/><circle cx="112" cy="64" r="12"/></g>'
    )),
    _hair("bob", "Bob", back=(
        '<path d="M60 116 C50 70 70 38 101 38 C132 38 152 70 142 116 C136 121 128 121 124 116 L76 116 C72 121 64 121 60 116 Z" fill="{ink}"/>'
    ), front=(
        '<path d="M68 84 C70 58 84 46 101 46 C120 46 132 58 134 84 C120 80 106 72 98 60 C92 72 80 80 68 84 Z" fill="{ink}"/>'
    )),
    _hair("short", "Short", front=(
        '<path d="M67 90 C62 60 78 42 101 42 C124 42 140 58 134 90 C130 78 124 70 114 66 C100 74 84 76 72 74 C69 79 68 84 67 90 Z" fill="{ink}"/>'
    )),
    _hair("long", "Long", back=(
        '<path d="M64 82 C62 52 80 38 101 38 C122 38 140 52 138 82 L146 200 L56 200 Z" fill="{ink}"/>'
    ), front=(
        '<path d="M69 86 C70 60 86 47 102 47 C121 47 132 60 132 86 C118 80 106 70 101 60 C94 72 82 82 69 86 Z" fill="{ink}"/>'
    )),
    _hair("bun", "Bun", front=(
        '<circle cx="101" cy="32" r="14" fill="{ink}"/>'
        '<path d="M68 88 C64 60 80 44 101 44 C122 44 138 60 134 88 C126 70 114 62 101 62 C88 62 76 70 68 88 Z" fill="{ink}"/>'
    )),
    _hair("spiky", "Spiky", front=(
        '<path d="M68 88 L62 62 L76 68 L72 44 L88 58 L94 36 L104 56 L118 38 L120 60 L136 50 L130 70 L142 72 L134 90 C122 74 84 72 68 88 Z" fill="{ink}"/>'
    )),
    _hair("beanie", "Beanie", front=(
        '<circle cx="101" cy="34" r="9" fill="{accent}"/>'
        '<path d="M66 82 C64 54 80 40 101 40 C122 40 138 54 136 82 Z" fill="{accent}"/>'
        '<path d="M62 78 L140 78 L140 92 L62 92 Z" fill="{accent}"/>'
        '<path d="M76 80 L76 90 M88 80 L88 90 M100 80 L100 90 M112 80 L112 90 M124 80 L124 90" fill="none" stroke-width="3"/>'
    )),
    _hair("none", "Bald"),
)

TOPS: tuple[Part, ...] = (
    Part("shirt", "Shirt", front=(
        '<path d="M36 204 C40 170 58 150 90 145 L112 145 C144 150 162 170 166 204 Z" fill="{cloth}"/>'
        '<path d="M101 162 L101 204" fill="none" stroke="{detail}"/>'
        '<path d="M90 145 L82 162 L100 158 Z M112 145 L120 162 L102 158 Z" fill="{cloth}" stroke="{detail}"/>'
        '<path d="M66 176 L64 204 M136 176 L138 204" fill="none" stroke="{detail}"/>'
    )),
    Part("tee", "Tee", front=(
        '<path d="M36 204 C40 170 58 150 90 145 L112 145 C144 150 162 170 166 204 Z" fill="{cloth}"/>'
        '<path d="M89 146 Q101 160 113 146" fill="none" stroke="{detail}"/>'
        '<path d="M118 174 L136 174 L136 190 C136 193 134 194 131 194 L123 194 C120 194 118 193 118 190 Z" fill="none" stroke="{detail}" stroke-width="4"/>'
    )),
    Part("hoodie", "Hoodie", front=(
        '<path d="M34 204 C38 168 56 148 88 143 L114 143 C146 148 164 168 168 204 Z" fill="{cloth}"/>'
        '<path d="M78 146 C80 166 122 166 124 146" fill="none" stroke="{detail}"/>'
        '<path d="M93 160 L91 182 M109 160 L111 182" fill="none" stroke="{detail}" stroke-width="4"/>'
        '<circle cx="91" cy="185" r="3" fill="{detail}" stroke="none"/><circle cx="111" cy="185" r="3" fill="{detail}" stroke="none"/>'
    )),
    Part("turtleneck", "Turtleneck", front=(
        '<path d="M36 204 C40 170 58 152 88 147 L114 147 C144 152 162 170 166 204 Z" fill="{cloth}"/>'
        '<path d="M86 130 L116 130 L118 152 C108 156 94 156 84 152 Z" fill="{cloth}" stroke="{detail}"/>'
        '<path d="M88 140 L114 140" fill="none" stroke="{detail}" stroke-width="3"/>'
    )),
    Part("jacket", "Jacket", front=(
        '<path d="M36 204 C40 170 58 150 90 145 L112 145 C144 150 162 170 166 204 Z" fill="{cloth}"/>'
        '<path d="M92 146 L101 176 L110 146 Z" fill="#FFFFFF"/>'
        '<path d="M90 145 L78 168 L92 176 L101 200 M112 145 L124 168 L110 176 L101 200" fill="none" stroke="{detail}"/>'
    )),
)

ITEMS: tuple[Part, ...] = (
    Part("none", "None"),
    Part("headphones", "Headphones", front=(
        '<path d="M64 96 C58 40 144 40 138 96" fill="none" stroke-width="7"/>'
        '<rect x="54" y="86" width="16" height="28" rx="7" fill="{accent}"/>'
        '<rect x="132" y="86" width="16" height="28" rx="7" fill="{accent}"/>'
    )),
    Part("flower", "Flower", front=(
        '<g transform="translate(130 56)" stroke-width="3.5">'
        '<circle cx="0" cy="-9" r="7" fill="{accent}"/><circle cx="9" cy="-2" r="7" fill="{accent}"/>'
        '<circle cx="5" cy="8" r="7" fill="{accent}"/><circle cx="-6" cy="8" r="7" fill="{accent}"/>'
        '<circle cx="-9" cy="-2" r="7" fill="{accent}"/><circle cx="0" cy="1" r="5" fill="#FFFFFF"/></g>'
    )),
    Part("earring", "Earring", front=(
        '<circle cx="68" cy="116" r="5" fill="{accent}" stroke-width="3.5"/>'
        '<circle cx="134" cy="116" r="5" fill="{accent}" stroke-width="3.5"/>'
    )),
    Part("pencil", "Pencil", front=(
        '<g transform="rotate(-38 140 70)">'
        '<rect x="128" y="64" width="44" height="11" rx="2" fill="{accent}" stroke-width="3.5"/>'
        '<path d="M128 64 L116 69.5 L128 75 Z" fill="#F6E3C0" stroke-width="3.5"/></g>'
    )),
    Part("mug", "Coffee", front=(
        '<path d="M124 168 L150 168 L148 196 C148 199 146 200 143 200 L131 200 C128 200 126 199 126 196 Z" fill="{accent}"/>'
        '<path d="M149 174 C160 174 160 188 148 188" fill="none" stroke-width="4"/>'
        '<path d="M132 160 C130 156 134 154 132 150 M142 160 C140 156 144 154 142 150" fill="none" stroke-width="3"/>'
    )),
)

GLASSES: tuple[Part, ...] = (
    Part("none", "None"),
    Part("round", "Round", front=(
        '<circle cx="87" cy="97" r="11" fill="none" stroke-width="4"/><circle cx="115" cy="97" r="11" fill="none" stroke-width="4"/>'
        '<path d="M98 96 Q101 93 104 96 M76 95 L70 92 M126 95 L132 92" fill="none" stroke-width="4"/>'
    )),
    Part("square", "Square", front=(
        '<rect x="74" y="88" width="24" height="18" rx="4" fill="none" stroke-width="4"/>'
        '<rect x="104" y="88" width="24" height="18" rx="4" fill="none" stroke-width="4"/>'
        '<path d="M98 95 L104 95 M74 94 L68 91 M128 94 L134 91" fill="none" stroke-width="4"/>'
    )),
    Part("shades", "Shades", front=(
        '<path d="M72 90 L99 90 L97 104 C96 109 90 111 85 111 C78 111 74 108 73 103 Z" fill="{ink}" stroke-width="3.5"/>'
        '<path d="M103 90 L130 90 L129 103 C128 108 124 111 117 111 C112 111 106 109 105 104 Z" fill="{ink}" stroke-width="3.5"/>'
        '<path d="M99 92 L103 92 M72 91 L66 88 M130 91 L136 88" fill="none" stroke-width="3.5"/>'
    )),
)

PARTS = {"hair": HAIR, "top": TOPS, "item": ITEMS, "glasses": GLASSES}

_FACE = (
    '<path d="M91 128 L91 150 M111 128 L111 150" fill="none"/>'
    '<path d="M70 98 C61 95 59 110 71 111 M132 98 C141 95 143 110 131 111" fill="{skin}"/>'
    '<path d="M70 86 C70 62 84 50 101 50 C118 50 132 62 132 86 L132 104 C132 124 119 134 101 134 C83 134 70 124 70 104 Z" fill="{skin}"/>'
    '<circle cx="88" cy="97" r="4.5" fill="{ink}" stroke="none"/><circle cx="114" cy="97" r="4.5" fill="{ink}" stroke="none"/>'
    '<path d="M95 117 Q101 121 107 117" fill="none" stroke-width="3.5"/>'
)

DEFAULT_AVATAR: dict[str, object] = {
    "hair": "curly", "top": "shirt", "item": "none", "glasses": "none",
    "skin": 0, "cloth": 0, "background": 0, "accent": 0,
}  # fmt: skip


def _find(parts: tuple[Part, ...], key: object) -> Part:
    return next((p for p in parts if p.key == key), parts[0])


def _pick(options: tuple[str, ...], index: object) -> str:
    try:
        return options[int(index) % len(options)]  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return options[0]


def avatar_svg(config: dict | None = None, *, background: bool = True, round_tile: bool = False) -> str:
    cfg = {**DEFAULT_AVATAR, **(config or {})}
    hair, top = _find(HAIR, cfg["hair"]), _find(TOPS, cfg["top"])
    item, glasses = _find(ITEMS, cfg["item"]), _find(GLASSES, cfg["glasses"])
    cloth = _pick(CLOTH_COLORS, cfg["cloth"])
    colors = {
        "ink": INK,
        "skin": _pick(SKIN_TONES, cfg["skin"]),
        "cloth": cloth,
        "detail": "#F4F2EC" if cloth == CLOTH_COLORS[-1] else INK,
        "accent": _pick(ACCENTS, cfg["accent"]),
    }
    layers = [hair.back, top.front, _FACE, hair.front, item.front, glasses.front]
    body = "".join(layers).format(**colors)
    bg = ""
    if background:
        fill = _pick(BACKGROUNDS, cfg["background"])
        bg = f'<circle cx="100" cy="100" r="100" fill="{fill}"/>' if round_tile else f'<rect width="200" height="200" fill="{fill}"/>'
    clip_open, clip_close, defs = "", "", ""
    if round_tile:
        defs = '<defs><clipPath id="c"><circle cx="100" cy="100" r="100"/></clipPath></defs>'
        clip_open, clip_close = '<g clip-path="url(#c)">', "</g>"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">{defs}{clip_open}{bg}'
        f'<g stroke="{INK}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">{body}</g>'
        f"{clip_close}</svg>"
    )


def part_thumb_svg(category: str, key: str, base: dict | None = None) -> str:
    """A preview tile for one option, rendered on top of the current avatar."""
    cfg = {**DEFAULT_AVATAR, **(base or {}), category: key}
    return avatar_svg(cfg, background=False)
