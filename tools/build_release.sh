#!/usr/bin/env bash
# Build an installable release ZIP of Moonrise with all images packed into media/Textures.xbt.
#
# Kodi loads one packed, LZO-compressed texture bundle much faster than ~400 loose PNGs (one file
# open instead of hundreds, less I/O on SD cards / USB sticks / NAS-based installs).
# The repository keeps the loose PNGs (easy to edit); only the release ZIP carries the bundle.
#
# Needs Kodi's TexturePacker: Debian/Ubuntu `apt install kodi-tools-texturepacker`
# (binary kodi-TexturePacker), or TexturePacker built from the Kodi sources.
#
# Usage: tools/build_release.sh [output-dir]      (default: ./dist)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$(mkdir -p "${1:-$ROOT/dist}" && cd "${1:-$ROOT/dist}" && pwd)"
ID="skin.moonrise"
VERSION="$(sed -n 's/.*<addon[^>]*version="\([^"]*\)".*/\1/p' "$ROOT/addon.xml" | head -n1)"

PACKER="${TEXTUREPACKER:-}"
if [ -z "$PACKER" ]; then
	for candidate in kodi-TexturePacker TexturePacker; do
		if command -v "$candidate" >/dev/null 2>&1; then PACKER="$candidate"; break; fi
	done
fi
if [ -z "$PACKER" ]; then
	echo "TexturePacker not found (apt install kodi-tools-texturepacker, or set TEXTUREPACKER=...)" >&2
	exit 1
fi

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
STAGE="$WORK/$ID"
mkdir -p "$STAGE"

# copy the add-on without development files
tar -C "$ROOT" \
	--exclude=.git --exclude=.github --exclude=.gitignore --exclude=tools --exclude=dist \
	--exclude='__pycache__' --exclude='*.pyc' \
	-cf - . | tar -C "$STAGE" -xf -

# pack every image of media/ into media/Textures.xbt and drop the loose copies
"$PACKER" -dupecheck -input "$ROOT/media" -output "$WORK/Textures.xbt" >/dev/null
rm -rf "$STAGE/media"
mkdir -p "$STAGE/media"
mv "$WORK/Textures.xbt" "$STAGE/media/Textures.xbt"

ZIP="$OUT/$ID-$VERSION.zip"
rm -f "$ZIP"
(cd "$WORK" && zip -qr -9 "$ZIP" "$ID")
echo "$ZIP"
