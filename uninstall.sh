#!/bin/bash
# Removes PinchZoom and its settings for the current user.
set -euo pipefail

SCRIPTS="$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts"
rm -f "$SCRIPTS/Utility/PinchZoom.py" "$SCRIPTS/PinchZoom.scriptlib"
rm -f "$HOME/Library/Application Support/PinchZoom/settings.json" "$HOME/Library/Application Support/PinchZoom/logo.png"
rmdir "$HOME/Library/Application Support/PinchZoom" 2>/dev/null || true
rm -f "$HOME/Library/Caches/"pinchzoom{,-window,-autostart}.log "$HOME/Library/Caches/"pinchzoom-{resolve,window}.lock

echo "Removed. Quit DaVinci Resolve to stop PinchZoom."
echo "You can also remove DaVinci Resolve from System Settings > Privacy & Security > Accessibility."
