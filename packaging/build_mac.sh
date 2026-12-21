#!/usr/bin/env bash
# Builds "Local Dictation.app" and a .dmg into dist/release. Runs on an Apple Silicon Mac
# (GitHub's macOS runners do this; see .github/workflows/build-mac.yml).
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m venv .venv-mac
source .venv-mac/bin/activate
pip install --upgrade pip
pip install -r requirements-mac.txt pyinstaller pillow

VERSION=$(python -c "import localdictation; print(localdictation.__version__)")
python packaging/make_icon.py
pyinstaller --noconfirm --clean --distpath dist/mac --workpath build/mac packaging/LocalDictation-mac.spec

# The app isn't signed by an Apple developer account, so give it an ad-hoc signature
# (needed to run on Apple Silicon at all); Gatekeeper will still ask the first time.
codesign --force --deep --sign - "dist/mac/Local Dictation.app"

# Where the app and its program are, for the checks that run after this (GitHub Actions).
if [ -n "${GITHUB_ENV:-}" ]; then
  echo "APP=$PWD/dist/mac/Local Dictation.app" >> "$GITHUB_ENV"
  echo "APP_BIN=$PWD/dist/mac/Local Dictation.app/Contents/MacOS/LocalDictation" >> "$GITHUB_ENV"
fi

STAGE=build/dmg
rm -rf "$STAGE" && mkdir -p "$STAGE" dist/release
cp -R "dist/mac/Local Dictation.app" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
DMG="dist/release/LocalDictation-$VERSION-mac-apple-silicon.dmg"
rm -f "$DMG"
hdiutil create -volname "Local Dictation" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
ls -lh dist/release
