#!/usr/bin/env bash
# Builds build/Tuxie.app (universal: Apple silicon + Intel) and signs it ad hoc.
# Usage: scripts/build-app.sh [--native]   (--native builds only for this Mac's CPU, faster)
set -euo pipefail
cd "$(dirname "$0")/.."

APP="build/Tuxie.app"
ARCH_FLAGS=(--arch arm64 --arch x86_64)
if [[ "${1:-}" == "--native" ]]; then ARCH_FLAGS=(); fi

swift build -c release "${ARCH_FLAGS[@]+"${ARCH_FLAGS[@]}"}"
BIN_DIR="$(swift build -c release "${ARCH_FLAGS[@]+"${ARCH_FLAGS[@]}"}" --show-bin-path)"

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$BIN_DIR/Tuxie" "$APP/Contents/MacOS/Tuxie"
cp -R Sources/Tuxie/Resources/sprites "$APP/Contents/Resources/sprites"
cp Support/Info.plist "$APP/Contents/Info.plist"
codesign --force --sign - "$APP"

echo "Built $APP"
echo "Run it with: open $APP"
