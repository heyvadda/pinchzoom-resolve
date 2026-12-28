#!/bin/bash
# Builds PinchZoom-Setup.pkg, a double-click installer for the current user.
set -euo pipefail
cd "$(dirname "$0")"
export COPYFILE_DISABLE=1

VERSION="${1:-1.0}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

SCRIPTS="$WORK/root/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts"
SUPPORT="$WORK/root/Library/Application Support/PinchZoom"
mkdir -p "$SCRIPTS/Utility" "$SUPPORT" "$WORK/pages"
cat PinchZoom.py > "$SCRIPTS/Utility/PinchZoom.py"
cat PinchZoom.scriptlib > "$SCRIPTS/PinchZoom.scriptlib"
cat logo.png > "$SUPPORT/logo.png"

STYLE='<meta charset="utf-8"><style>body{font:13px -apple-system,sans-serif;line-height:1.5} @media (prefers-color-scheme:dark){body{color:#eee}}</style>'
cat > "$WORK/pages/welcome.html" <<HTML
$STYLE
<h2>PinchZoom</h2>
<p>Pinch on your Mac trackpad to zoom in DaVinci Resolve: the timeline, Fusion nodes and Color nodes.</p>
<p>PinchZoom is a script that runs inside Resolve. It adds no separate app and makes no internet connections.</p>
HTML
cat > "$WORK/pages/done.html" <<HTML
$STYLE
<h2>PinchZoom is installed</h2>
<ol>
<li>Open DaVinci Resolve and a project.</li>
<li>Choose <b>Workspace &gt; Scripts &gt; PinchZoom</b>.</li>
<li>If PinchZoom asks for a permission, click <b>Open System Settings</b> and turn on <b>DaVinci Resolve</b>.</li>
</ol>
<p>After that, PinchZoom starts together with Resolve.</p>
HTML
cp LICENSE "$WORK/pages/LICENSE.txt"

pkgbuild --quiet --root "$WORK/root" --identifier io.github.vaddadev.pinchzoom \
    --version "$VERSION" --install-location / "$WORK/PinchZoom.pkg"

cat > "$WORK/distribution.xml" <<XML
<?xml version="1.0" encoding="utf-8"?>
<installer-gui-script minSpecVersion="2">
    <title>PinchZoom</title>
    <welcome file="welcome.html" mime-type="text/html"/>
    <license file="LICENSE.txt" mime-type="text/plain"/>
    <conclusion file="done.html" mime-type="text/html"/>
    <domains enable_anywhere="false" enable_currentUserHome="true" enable_localSystem="false"/>
    <options customize="never" require-scripts="false" hostArchitectures="arm64,x86_64"/>
    <installation-check script="check()"/>
    <script><![CDATA[
function check() {
    if (system.files.fileExistsAtPath("/Applications/DaVinci Resolve/DaVinci Resolve.app")) return true;
    my.result.type = "Fatal";
    my.result.title = "DaVinci Resolve was not found";
    my.result.message = "Install DaVinci Resolve in Applications first, then open this setup again.";
    return false;
}
    ]]></script>
    <choices-outline><line choice="main"/></choices-outline>
    <choice id="main" title="PinchZoom"><pkg-ref id="io.github.vaddadev.pinchzoom"/></choice>
    <pkg-ref id="io.github.vaddadev.pinchzoom" version="$VERSION">PinchZoom.pkg</pkg-ref>
</installer-gui-script>
XML

productbuild --quiet --distribution "$WORK/distribution.xml" --resources "$WORK/pages" \
    --package-path "$WORK" PinchZoom-Setup.pkg
echo "Built PinchZoom-Setup.pkg"
