#!/usr/bin/env bash
# Install TOTEM's launcher and icon for the current user (no root needed).
# Usage: scripts/install-desktop-entry.sh            (uses .venv/bin/totem)
#        scripts/install-desktop-entry.sh --uninstall
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"
DESKTOP="$APPS/totem-workspace.desktop"
ICON="$ICONS/totem-workspace.svg"

BIN="$HOME/.local/bin"

if [[ "${1:-}" == "--uninstall" ]]; then
    rm -f "$DESKTOP" "$ICON"
    # Only remove our own links, never someone else's files of the same name.
    for name in totem totem-sync; do
        [[ -L "$BIN/$name" && "$(readlink "$BIN/$name")" == "$ROOT/.venv/bin/$name" ]] && rm -f "$BIN/$name"
    done
    update-desktop-database "$APPS" 2>/dev/null || true
    echo "Removed TOTEM launcher."
    exit 0
fi

EXE="$ROOT/.venv/bin/totem"
[[ -x "$EXE" ]] || { echo "Missing $EXE — run the installation steps in README.md first." >&2; exit 1; }

mkdir -p "$APPS" "$ICONS" "$BIN"
# `totem-sync` on the PATH lets Penger's service sync the TOTEM phone app with this TOTEM.
for name in totem totem-sync; do
    ln -sfn "$ROOT/.venv/bin/$name" "$BIN/$name"
done
install -m 644 "$ROOT/src/totem/resources/icons/totem.svg" "$ICON"
sed "s|^Exec=totem|Exec=$EXE|" "$ROOT/packaging/totem-workspace.desktop" > "$DESKTOP"
chmod 644 "$DESKTOP"
update-desktop-database "$APPS" 2>/dev/null || true
command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 >/dev/null 2>&1 || true
echo "Installed: $DESKTOP"
echo "Linked: $BIN/totem, $BIN/totem-sync"
