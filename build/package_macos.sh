#!/bin/zsh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="1.0.0"
APP_NAME="SlackSync.app"
STAGE_DIR="$ROOT_DIR/build/stage"
APP_DIR="$STAGE_DIR/$APP_NAME"
DMG_NAME="SlackSync-${VERSION}-macOS.dmg"
DMG_OUT="$ROOT_DIR/website/downloads/$DMG_NAME"

echo "Cleaning build stage..."
rm -rf "$STAGE_DIR"
mkdir -p "$APP_DIR/Contents/MacOS" "$APP_DIR/Contents/Resources"

echo "Compiling native macOS WKWebView host binary..."
mkdir -p /tmp/slacksync-mc
CLANG_MODULE_CACHE_PATH=/tmp/slacksync-mc swiftc \
  -module-cache-path /tmp/slacksync-mc \
  "$ROOT_DIR/build/macos/SlackSyncMain.swift" \
  -framework Cocoa \
  -framework WebKit \
  -O \
  -o "$APP_DIR/Contents/MacOS/SlackSync"

cat > "$APP_DIR/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>
  <string>SlackSync</string>
  <key>CFBundleDisplayName</key>
  <string>SlackSync</string>
  <key>CFBundleIdentifier</key>
  <string>com.slacksync.desktop</string>
  <key>CFBundleVersion</key>
  <string>${VERSION}</string>
  <key>CFBundleShortVersionString</key>
  <string>${VERSION}</string>
  <key>CFBundleExecutable</key>
  <string>SlackSync</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>LSMinimumSystemVersion</key>
  <string>13.0</string>
  <key>NSHighResolutionCapable</key>
  <true/>
</dict>
</plist>
EOF

echo "Bundling backend, desktop UI, and release metadata..."
cp -R "$ROOT_DIR/backend" "$APP_DIR/Contents/Resources/backend"
rm -rf "$APP_DIR/Contents/Resources/backend/data" "$APP_DIR/Contents/Resources/backend/.runtime_secret" "$APP_DIR/Contents/Resources/backend/__pycache__" "$APP_DIR/Contents/Resources/backend/slacksync/__pycache__"
cp -R "$ROOT_DIR/desktop" "$APP_DIR/Contents/Resources/desktop"
mkdir -p "$APP_DIR/Contents/Resources/website/downloads"
cp "$ROOT_DIR/website/"*.html "$ROOT_DIR/website/"*.css "$ROOT_DIR/website/"*.js "$APP_DIR/Contents/Resources/website/"
cp "$ROOT_DIR/website/downloads/releases.json" "$ROOT_DIR/website/downloads/RELEASE_NOTES.md" "$APP_DIR/Contents/Resources/website/downloads/"

echo "Ad-hoc signing SlackSync.app..."
xattr -cr "$APP_DIR"
codesign --force --deep --sign - "$APP_DIR"

echo "Creating compressed macOS Disk Image ($DMG_NAME)..."
DMG_SRC="$STAGE_DIR/dmg_root"
mkdir -p "$DMG_SRC"
ditto "$APP_DIR" "$DMG_SRC/$APP_NAME"
ln -sfn /Applications "$DMG_SRC/Applications"
xattr -cr "$DMG_SRC/$APP_NAME"
codesign --force --deep --sign - "$DMG_SRC/$APP_NAME"

rm -f "$DMG_OUT"
hdiutil create -volname "SlackSync $VERSION" -srcfolder "$DMG_SRC" -ov -format UDZO "$DMG_OUT"
hdiutil verify "$DMG_OUT"

SIZE_BYTES=$(stat -f%z "$DMG_OUT")
SHA256=$(shasum -a 256 "$DMG_OUT" | awk '{print $1}')

echo "Updating website/downloads/releases.json..."
python3 - <<PYEOF
import json
from pathlib import Path

rel_path = Path("$ROOT_DIR/website/downloads/releases.json")
data = json.loads(rel_path.read_text(encoding="utf-8"))
mac = data["platforms"]["macos"]
mac["status"] = "available"
mac["filename"] = "$DMG_NAME"
mac["url"] = "downloads/$DMG_NAME"
mac["sizeBytes"] = int($SIZE_BYTES)
mac["sha256"] = "$SHA256"
mac["note"] = "Verified Apple Silicon / macOS 13+ native desktop bundle (.dmg)."
rel_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print("Updated releases.json:", mac)
PYEOF

echo "Built and verified: $DMG_OUT ($SIZE_BYTES bytes, sha256=$SHA256)"
