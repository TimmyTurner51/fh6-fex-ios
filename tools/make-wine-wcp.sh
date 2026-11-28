#!/usr/bin/env bash
# Package rebuilt Wine *builtin* PE modules (ucrtbase / ntdll / ...) as .wcp
# components, the same format FEX/DXVK/VKD3D packages use.
#
#   tools/make-wine-wcp.sh <version-name> <name>=<dll> [<name>=<dll> ...]
#     e.g. tools/make-wine-wcp.sh wine-ml1409 ucrtbase=.../ucrtbase.dll
#
# The profile type contains "builtin" so Madeira files it as the builtin overlay
# (pe/arm64ec-windows/<name>.dll), which is where it must land for Wine's loader
# to prefer it over the bundle copy.
set -euo pipefail
VERSION="${1:-wine-builtin}"; shift || true
[ $# -ge 1 ] || { echo "usage: $0 <version-name> <name>=<dll> [...]" >&2; exit 1; }
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; OUT="$ROOT/dist"; mkdir -p "$OUT"
command -v zstd >/dev/null || { echo "zstd is required" >&2; exit 1; }
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/files/lib/wine/arm64ec-windows"
FILES=""; SEP=""
for spec in "$@"; do
    name="${spec%%=*}"; dll="${spec#*=}"
    [ -s "$dll" ] || { echo "missing $dll" >&2; exit 1; }
    cp "$dll" "$WORK/files/lib/wine/arm64ec-windows/$name.dll"
    FILES="$FILES$SEP    { \"source\": \"files/lib/wine/arm64ec-windows/$name.dll\", \"target\": \"pe/arm64ec-windows/$name.dll\" }"
    SEP=$',\n'
done
cat > "$WORK/profile.json" <<EOF
{
  "type": "Wine-Builtin",
  "versionName": "$VERSION",
  "versionCode": 1,
  "description": "Madeira ARM64EC builtin override (generic Wine patches: word-at-a-time strlen, ASCII ctype fast path, strtoui64 case fold, lean sync default). No title-specific code.",
  "files": [
$FILES
  ]
}
EOF
DEST="$OUT/$VERSION-builtin.wcp"
( cd "$WORK" && COPYFILE_DISABLE=1 tar --disable-copyfile -cf - profile.json files ) | zstd -q -f -19 -o "$DEST"
printf '%s  (%s)\n' "$DEST" "$(du -h "$DEST" | cut -f1)"
