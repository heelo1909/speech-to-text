#!/usr/bin/env bash
# Builds the Electron app for Apple Silicon Macs into dist/release/*.dmg. Runs on a Mac
# (GitHub's macOS runners do this; see .github/workflows/build-mac.yml).
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m venv .venv-mac
source .venv-mac/bin/activate
pip install --upgrade pip
pip install -r requirements-mac.txt pyinstaller
VERSION=$(python -c "import localdictation; print(localdictation.__version__)")

# 1. The speech engine (with MLX for the Apple GPU).
LD_VARIANT=mac pyinstaller --noconfirm --clean --distpath build/engine-mac \
  --workpath build/engine-work-mac packaging/Engine.spec

# 2. The Electron app around it.
cd desktop
npm ci
npm run build:ui
LD_VARIANT=mac npx electron-builder --mac --arm64 --config electron-builder.config.cjs --publish never
cd ..

echo "Built:"; find desktop/dist/mac -maxdepth 3 -name "*.app" -type d
APP="$(find desktop/dist/mac -maxdepth 3 -name "*.app" -type d | head -1)"
if [ -z "$APP" ]; then echo "No .app was built"; exit 1; fi
APP="$(cd "$(dirname "$APP")" && pwd)/$(basename "$APP")"      # absolute, for later steps
APP_BIN="$APP/Contents/MacOS/$(/usr/libexec/PlistBuddy -c 'Print CFBundleExecutable' "$APP/Contents/Info.plist")"
echo "APP=$APP"; echo "APP_BIN=$APP_BIN"
ls "$APP/Contents/Resources/engine" | head
# Not signed by an Apple developer account, so sign it ad hoc (Apple Silicon needs a
# signature to run at all); Gatekeeper still asks the first time.
codesign --force --deep --sign - "$APP"

STAGE=build/dmg
rm -rf "$STAGE" && mkdir -p "$STAGE" dist/release
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
DMG="dist/release/LocalDictation-$VERSION-mac-apple-silicon.dmg"
rm -f "$DMG"
hdiutil create -volname "Local Dictation" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
{ echo "APP=$APP"; echo "APP_BIN=$APP_BIN"; } >> "${GITHUB_ENV:-/dev/null}"
ls -lh dist/release
