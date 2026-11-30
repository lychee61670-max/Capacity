#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -f "$SCRIPT_DIR/plugin/plugin.json" ]; then
  SRC="$SCRIPT_DIR/plugin"
elif [ -f "$SCRIPT_DIR/capacity/plugin.json" ]; then
  SRC="$SCRIPT_DIR/capacity"
else
  echo "[ERROR] Cannot find plugin.json under $SCRIPT_DIR/plugin or $SCRIPT_DIR/capacity" >&2
  exit 1
fi

PLUGINS_DIR="$HOME/.gemini/config/plugins"
DEST="$PLUGINS_DIR/capacity"

mkdir -p "$PLUGINS_DIR"
rm -rf "$DEST"
mkdir -p "$DEST"
cp -R "$SRC/" "$DEST/"
find "$DEST" \( -name "__pycache__" -o -name ".DS_Store" -o -name "*.pyc" \) -exec rm -rf {} + 2>/dev/null || true

echo "[OK] Installed Capacity to: $DEST"
echo "--- Environment Check ---"
command -v node >/dev/null 2>&1 && echo "[OK] node: $(node -v)" || echo "[WARN] node not found in PATH"
command -v python3 >/dev/null 2>&1 && echo "[OK] python3: $(python3 --version)" || echo "[WARN] python3 not found"
command -v git >/dev/null 2>&1 && echo "[OK] git: $(git --version)" || echo "[WARN] git not found"
echo ""
echo "Next: Open Antigravity -> Customizations -> Enable Capacity."
