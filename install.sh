#!/bin/bash
# Installs PinchZoom into DaVinci Resolve for the current user.
set -euo pipefail
cd "$(dirname "$0")"

[ "$(uname)" = "Darwin" ] || { echo "PinchZoom only works on macOS."; exit 1; }
[ -d "/Applications/DaVinci Resolve/DaVinci Resolve.app" ] || { echo "DaVinci Resolve was not found in /Applications."; exit 1; }

SCRIPTS="$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts"
SUPPORT="$HOME/Library/Application Support/PinchZoom"
mkdir -p "$SCRIPTS/Utility" "$SUPPORT"
cp PinchZoom.py "$SCRIPTS/Utility/PinchZoom.py"
cp PinchZoom.scriptlib "$SCRIPTS/PinchZoom.scriptlib"
cp logo.png "$SUPPORT/logo.png"

echo "Installed. In DaVinci Resolve, open Workspace > Scripts > PinchZoom."
