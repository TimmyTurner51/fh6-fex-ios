#!/usr/bin/env bash
# Package Madeira's iOS FEX module, with Forza Horizon 6's environment, as a
# .wcp component for Madeira's Settings > Runtimes > Windows components.
#
#   tools/make-wcp.sh [version-name] [libarm64ecfex.dll]
#   -> dist/<version-name>-fex.wcp
#
# The module must be Madeira's iOS build: run build/fex-arm64ec/build.sh in a
# Madeira checkout and copy app/Madeira/arm64ec-windows/xtajit64.dll here as
# bin/libarm64ecfex.dll (or pass the DLL path).
#
# Environment provenance, per ~/Projects/fh6-wine-fex/README.md step 4 and the
# 2026-11-21 A/B runs on device. Only the keys this FEX fork actually declares
# are listed: the rest (`FEX_POOL_CLONE`, `FEX_DISKCACHEMAXFILESIZE`,
# `FEX_SKIP_SRA_FLUSH`, `FEX_FH6_*`) are options of the reference's own patched
# FEX that arrive with fh6-fex 0004, and setting an unknown FEX_* key is a
# silent no-op that reads in a log like a test that ran.
#
# `VKD3D_FEATURE_LEVEL` / `VKD3D_SHADER_MODEL` are included even though
# Madeira's default Direct3D 12 route is DXMT (Metal), not vkd3d: they are the
# pair the reference found to gate the game's own "GPU unsupported" dialog,
# they are inert when vkd3d is not the renderer, and a Vulkan-route run
# (MADEIRA_MOLTENVK=1) needs them.
# `FEX_DYNAMICL1CACHE = 1` (was 0): the dynamic FEX dispatch L1. Safe to grow
# only with the LookupCache recommit fix in the runtime (wine@201f3eff /
# FEX@63fe537b line, in every module built since). Measured on device
# 2026-11-27 (campaign doc 9.28): FH6 in-world 15.1-22.6 fps -> 53.0-60.2 fps,
# at the game's fps_cap=60. On a runtime without the recommit fix leave it 0.
set -euo pipefail

VERSION="${1:-FH6-iOS-1.5}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DLL="${2:-$ROOT/bin/libarm64ecfex.dll}"
[ -f "$ROOT/$DLL" ] && DLL="$ROOT/$DLL"
[ -s "$DLL" ] || { echo "missing bin/libarm64ecfex.dll (run build/fex-arm64ec/build.sh in a Madeira checkout)" >&2; exit 1; }
command -v zstd >/dev/null || { echo "zstd is required (brew install zstd)" >&2; exit 1; }

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/files/lib/wine/aarch64-windows"
cp "$DLL" "$WORK/files/lib/wine/aarch64-windows/libarm64ecfex.dll"

# FEX_SMCCHECKS=full is opt-in through MADEIRA_FEX_SMCCHECKS=full, never the
# default. The reference stack sets it ("Denuvo preset -- it turns on full code
# checks"), and matching the reference is the point, but measured on device
# 2026-11-21 (both before and after the writable-range gating): with "full",
# Steam's own client refuses the launch (launch-client-error=46); removing that
# one key from the same DLL gave launch-client-error=0 and
# launch-game-running=1. fh6-fex 0004 (255-byte chunk CRC for writable code) is
# the remaining candidate; until that is ported this stays opt-in and the
# default run is the 14-key set below.
SMC_LINE=""
if [ "${MADEIRA_FEX_SMCCHECKS:-}" = "full" ]; then
    SMC_LINE=',
    "FEX_SMCCHECKS": "full"'
fi

cat > "$WORK/profile.json" <<EOF
{
  "type": "FEXCore",
  "versionName": "$VERSION",
  "versionCode": 1,
  "description": "Madeira's iOS FEX with the fh6-fex iOS body (SMC traps, stub pools, live code buffers) and Forza Horizon 6's environment.",
  "files": [
    {
      "source": "files/lib/wine/aarch64-windows/libarm64ecfex.dll",
      "target": "\${system32}/xtajit64.dll"
    }
  ],
  "environment": {
    "FEX_TSOENABLED": "1",
    "FEX_HALFBARRIERTSOENABLED": "1",
    "FEX_VECTORTSOENABLED": "0",
    "FEX_MEMCPYSETTSOENABLED": "0",
    "FEX_DYNAMICL1CACHE": "1",
    "FEX_PROFILESTATS": "0",
    "FEX_SILENTLOG": "1",
    "FEX_HIDEHYPERVISORBIT": "1",
    "FEX_MULTIBLOCK": "1",
    "FEX_X87REDUCEDPRECISION": "1",
    "VKD3D_FEATURE_LEVEL": "12_2",
    "VKD3D_SHADER_MODEL": "6_9",
    "WINE_FAST_YIELD": "1",
    "WINEDEBUG": "-all"$SMC_LINE
  }
}
EOF

OUT="$ROOT/dist/${VERSION}-fex.wcp"
mkdir -p "$ROOT/dist"
# -f: a rebuilt package must replace the previous one, or the script silently
# ships yesterday's module under today's name.
( cd "$WORK" && COPYFILE_DISABLE=1 tar --disable-copyfile -cf - profile.json files ) | zstd -f -q -19 -o "$OUT"
echo "dll  $(shasum -a 256 "$DLL" | cut -d' ' -f1)"
echo "wcp  $OUT ($(stat -f%z "$OUT") bytes)"
python3 - "$OUT" <<'PY'
import json, subprocess, sys, tarfile, tempfile, os
d = sys.argv[1]
with tempfile.TemporaryDirectory() as t:
    raw = os.path.join(t, "a.tar")
    subprocess.run(["zstd", "-q", "-d", "-o", raw, d], check=True)
    with tarfile.open(raw) as tf:
        p = json.load(tf.extractfile("profile.json"))
print(f"  type={p['type']} version={p['versionName']} env={len(p['environment'])} keys")
PY
