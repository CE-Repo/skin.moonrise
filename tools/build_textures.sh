#!/usr/bin/env bash
# Rebuild media/Textures.xbt from the source images in src/media/.
#
# Kodi reads the skin's images from this one packed, LZO-compressed file instead of ~400 loose PNGs
# (one file open, less I/O). After changing or adding an image in src/media/, run this script and
# commit the new media/Textures.xbt together with the image. Image names in the skin XML stay the
# same (e.g. moonrise/glow_soft.png).
#
# Needs Kodi's TexturePacker: Debian/Ubuntu `apt install kodi-tools-texturepacker`
# (binary kodi-TexturePacker), or TexturePacker built from the Kodi sources (set TEXTUREPACKER=...).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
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

mkdir -p "$ROOT/media"
"$PACKER" -dupecheck -input "$ROOT/src/media" -output "$ROOT/media/Textures.xbt" >/dev/null
echo "$ROOT/media/Textures.xbt"
