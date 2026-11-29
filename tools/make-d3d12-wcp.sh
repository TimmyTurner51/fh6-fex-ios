#!/usr/bin/env bash
# Package the D3D12 layer as .wcp components, the same way FEX / DXVK / VKD3D
# ship: a zstd tar of profile.json + files, imported through Madeira's WCP
# importer. Nothing in Madeira is modified by this script.
#
#   tools/make-d3d12-wcp.sh [version-name] [dll-dir] [ir-dylib]
#     dll-dir  default ./d3d12/build          (d3d12.dll, d3d12core.dll,
#                                              madeira_d3d12.dll built from the
#                                              patched layer -- see d3d12/README.md)
#     ir-dylib default ./bin/libmadeira_ir_unix.dylib   (optional: only packaged
#                                              when present and signed)
#   -> dist/<version>-pe.wcp            (type Wine:   d3d12 / d3d12core / madeira_d3d12)
#   -> dist/<version>-dxil-native.wcp   (type UnixHalf: libmadeira_ir_unix.dylib)
#
# Madeira files a "Wine" package against ${sysarm64ec}, i.e. drive_c/windows/system32
# in an ARM64EC session. Precedence over the wine half's own d3d12.dll is the
# importer/rotation issue tracked in docs/proposals-d3d12-precedence.md; until that
# lands, the DLL also has to reach the wine half's directory (see d3d12/README.md).
set -euo pipefail

VERSION="${1:-d3d12-$(date +%m%d)}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DLLDIR="${2:-$ROOT/d3d12/build}"
IR_DYLIB="${3:-$ROOT/bin/libmadeira_ir_unix.dylib}"
OUT="$ROOT/dist"
mkdir -p "$OUT"
command -v zstd >/dev/null || { echo "zstd is required (brew install zstd)" >&2; exit 1; }
for f in d3d12.dll d3d12core.dll madeira_d3d12.dll; do
    [ -s "$DLLDIR/$f" ] || { echo "missing $DLLDIR/$f (build the patched layer first: d3d12/README.md)" >&2; exit 1; }
done

WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
PE="$WORK/pe"; mkdir -p "$PE/files/lib/wine/arm64ec-windows"
for f in d3d12.dll d3d12core.dll madeira_d3d12.dll; do cp "$DLLDIR/$f" "$PE/files/lib/wine/arm64ec-windows/$f"; done

cat > "$PE/profile.json" <<EOF
{
  "type": "Wine",
  "versionName": "$VERSION",
  "versionCode": 1,
  "description": "Madeira D3D12 PE override (d3d12.dll + d3d12core.dll + madeira_d3d12.dll): per-frame autopsy (ml1406), residency-commit instrumentation/rate limit (ml1410-ml1414) and spare placement-heap prefetch (ml1415: the kernel heap allocation moves off the thread that gates the frame). Generic: no title-specific code.",
  "files": [
    { "source": "files/lib/wine/arm64ec-windows/d3d12.dll",         "target": "\${sysarm64ec}/d3d12.dll" },
    { "source": "files/lib/wine/arm64ec-windows/d3d12core.dll",     "target": "\${sysarm64ec}/d3d12core.dll" },
    { "source": "files/lib/wine/arm64ec-windows/madeira_d3d12.dll", "target": "\${sysarm64ec}/madeira_d3d12.dll" }
  ]
}
EOF
( cd "$PE" && COPYFILE_DISABLE=1 tar --disable-copyfile -cf - profile.json files ) | zstd -q -f -19 -o "$OUT/$VERSION-pe.wcp"
printf '%s  (%s)\n' "$OUT/$VERSION-pe.wcp" "$(du -h "$OUT/$VERSION-pe.wcp" | cut -f1)"

if [ -s "$IR_DYLIB" ]; then
    IR="$WORK/ir"; mkdir -p "$IR/files"
    cp "$IR_DYLIB" "$IR/files/libmadeira_ir_unix.dylib"
    TEAM="$(codesign -dvvv "$IR/files/libmadeira_ir_unix.dylib" 2>&1 | sed -n 's/^TeamIdentifier=//p' || true)"
    if [ -n "${TEAM:-}" ]; then
        cat > "$IR/profile.json" <<EOF
{
  "type": "UnixHalf",
  "versionName": "$VERSION-dxil",
  "versionCode": 1,
  "description": "Madeira DXIL/Metal IR converter native override, signed $TEAM.",
  "files": [ { "source": "files/libmadeira_ir_unix.dylib", "target": "files/libmadeira_ir_unix.dylib" } ]
}
EOF
        ( cd "$IR" && COPYFILE_DISABLE=1 tar --disable-copyfile -cf - profile.json files ) | zstd -q -f -19 -o "$OUT/$VERSION-dxil-native.wcp"
        printf '%s  (%s)  team=%s\n' "$OUT/$VERSION-dxil-native.wcp" "$(du -h "$OUT/$VERSION-dxil-native.wcp" | cut -f1)" "$TEAM"
    else
        echo "note: $IR_DYLIB is unsigned (no TeamIdentifier); skipping the UnixHalf package" >&2
    fi
fi
