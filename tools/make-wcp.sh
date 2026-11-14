#!/usr/bin/env bash
# Package Madeira's iOS FEX module, with Forza Horizon 6's environment, as a
# .wcp component for Madeira's Settings > Runtimes > Windows components.
#
#   tools/make-wcp.sh [version-name]
#   -> dist/fh6-fex-ios.wcp
#
# The module must be Madeira's iOS build: run build/fex-arm64ec/build.sh in a
# Madeira checkout and copy app/Madeira/arm64ec-windows/xtajit64.dll here as
# bin/libarm64ecfex.dll.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="${1:-FH6-iOS-1.0}"
DLL="$ROOT/bin/libarm64ecfex.dll"
[ -s "$DLL" ] || { echo "missing bin/libarm64ecfex.dll" >&2; exit 1; }
command -v zstd >/dev/null || { echo "zstd is required (brew install zstd)" >&2; exit 1; }

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/files/lib/wine/aarch64-windows"
cp "$DLL" "$WORK/files/lib/wine/aarch64-windows/libarm64ecfex.dll"

# The variables from fh6-wine-fex's preset. Madeira exports these into every
# Windows session while the component is enabled. VKD3D_* is harmless if the
# runtime does not use vkd3d; PROTON_NO_* and WINEDEBUG are Wine's.
cat > "$WORK/profile.json" <<EOF
{
  "type": "FEXCore",
  "versionName": "$VERSION",
  "versionCode": 1,
  "description": "Madeira's iOS FEX with Forza Horizon 6's environment.",
  "environment": {
    "FEX_SMCCHECKS": "full",
    "FEX_HIDEHYPERVISORBIT": "1",
    "FEX_MULTIBLOCK": "1",
    "FEX_X87REDUCEDPRECISION": "1",
    "FEX_TSOENABLED": "1",
    "FEX_HALFBARRIERTSOENABLED": "1",
    "FEX_VECTORTSOENABLED": "0",
    "FEX_MEMCPYSETTSOENABLED": "0",
    "FEX_DYNAMICL1CACHE": "0",
    "FEX_PROFILESTATS": "0",
    "PROTON_NO_NTSYNC": "1",
    "PROTON_NO_ESYNC": "1",
    "WINE_FAST_YIELD": "1",
    "VKD3D_FEATURE_LEVEL": "12_2",
    "VKD3D_SHADER_MODEL": "6_9"
  },
  "files": [
    {
      "source": "files/lib/wine/aarch64-windows/libarm64ecfex.dll",
      "target": "\${system32}/xtajit64.dll"
    }
  ]
}
EOF

OUT="$ROOT/dist/${VERSION}-fex.wcp"
( cd "$WORK" && tar -cf - profile.json files ) | zstd -f -q -19 -o "$OUT"
echo "dll  $(shasum -a 256 "$DLL" | cut -d' ' -f1)"
echo "wcp  $OUT ($(stat -f%z "$OUT") bytes)"
