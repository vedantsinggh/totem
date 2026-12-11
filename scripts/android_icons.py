"""Generate the Android app's icons (VectorDrawables) from Tot's SVG geometry.

Run from the repo root: python3 scripts/android_icons.py
Writes adaptive launcher foreground/monochrome and the status-bar icon into
android/app/src/main/res so the phone icon always matches the desktop one.
"""
import re
from pathlib import Path

RES = Path(__file__).resolve().parent.parent / "android" / "app" / "src" / "main" / "res"
INK, PAPER, LEAF, CHEEK = "#141414", "#FFFDF7", "#21A86E", "#F4A58C"

HEAD = "M33 44 C32 30 44 23 60 23 C77 23 88 30 88 45 L88.5 68 C89 83 78 91 60 91 C42 91 31 84 32 69 Z"
STEM = "M61 23 C60.5 17 62 12 66 8"
LEAF_R = "M66 9 C70 2 81 1 86 3 C83 11 74 15 66 9 Z"
LEAF_L = "M61.5 16 C57 10 49 9 45 11 C48 17 56 19 61.5 16 Z"
BODY = "M36 150 L41 103 C42 95 49 91 60 91 C71 91 78 95 79 103 L84 150"
COLLAR = "M50 93 L60 104 L70 93"
GEM = "M60 112 L66.5 120 L60 128.5 L53.5 120 Z"
SMILE = "M56 71 Q60.5 75 65 71"


def ellipse(cx, cy, rx, ry):
    return f"M{cx - rx},{cy} a{rx},{ry} 0 1,0 {2 * rx},0 a{rx},{ry} 0 1,0 {-2 * rx},0 Z"


def path(d, fill=None, stroke=None, width=5.0):
    attrs = [f'android:pathData="{d}"']
    if fill:
        attrs.append(f'android:fillColor="{fill}"')
    if stroke:
        attrs += [f'android:strokeColor="{stroke}"', f'android:strokeWidth="{width}"',
                  'android:strokeLineCap="round"', 'android:strokeLineJoin="round"']
    return "<path " + " ".join(attrs) + " />"


def tot_parts(ink, paper, leaf, cheek, body=True):
    parts = []
    if body:
        parts += [path(BODY, paper, ink), path(COLLAR, None, ink), path(GEM, leaf, ink, 3.5)]
    parts += [path(HEAD, paper, ink), path(STEM, None, ink), path(LEAF_R, leaf, ink), path(LEAF_L, leaf, ink)]
    if cheek:
        parts += [path(ellipse(43.5, 70, 5.5, 3.2), cheek), path(ellipse(77.5, 70, 5.5, 3.2), cheek)]
    parts += [path(ellipse(50, 58, 4.2, 4.2), ink), path(ellipse(71, 58, 4.2, 4.2), ink), path(SMILE, None, ink, 3.5)]
    return "\n        ".join(parts)


def vector(size_dp, viewport, group_attrs, body):
    return (f'<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
            f'    android:width="{size_dp}dp" android:height="{size_dp}dp"\n'
            f'    android:viewportWidth="{viewport}" android:viewportHeight="{viewport}">\n'
            f'    <group {group_attrs}>\n        {body}\n    </group>\n</vector>\n')


def main():
    (RES / "drawable").mkdir(parents=True, exist_ok=True)
    (RES / "mipmap-anydpi-v26").mkdir(parents=True, exist_ok=True)
    # Adaptive icon: 108x108 canvas, important content inside the middle 72. Tot's bust is cropped by
    # the mask at the bottom, like the desktop icon.
    group = 'android:translateX="14.4" android:translateY="20" android:scaleX="0.66" android:scaleY="0.66"'
    (RES / "drawable" / "ic_launcher_foreground.xml").write_text(vector(108, 108, group, tot_parts(INK, PAPER, LEAF, CHEEK)))
    mono = tot_parts("#000000", "#00000000", "#000000", None)
    (RES / "drawable" / "ic_launcher_monochrome.xml").write_text(vector(108, 108, group, mono))
    (RES / "drawable" / "ic_launcher_background.xml").write_text(
        '<shape xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <gradient android:angle="270" android:startColor="#F5C542" android:endColor="#EBAF2C" />\n</shape>\n')
    (RES / "mipmap-anydpi-v26" / "ic_launcher.xml").write_text(
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@drawable/ic_launcher_background" />\n'
        '    <foreground android:drawable="@drawable/ic_launcher_foreground" />\n'
        '    <monochrome android:drawable="@drawable/ic_launcher_monochrome" />\n</adaptive-icon>\n')
    # Status bar: white head silhouette with the sprout (system tints it).
    head = "\n        ".join([path(HEAD, "#FFFFFF"), path(STEM, None, "#FFFFFF", 6), path(LEAF_R, "#FFFFFF"), path(LEAF_L, "#FFFFFF")])
    stat_group = 'android:translateX="10" android:translateY="8" android:scaleX="1.05" android:scaleY="1.05"'
    (RES / "drawable" / "ic_stat_totem.xml").write_text(vector(24, 120, stat_group, head))
    print("icons written to", RES)


if __name__ == "__main__":
    main()
