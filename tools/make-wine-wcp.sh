#!/usr/bin/env bash
# Package rebuilt Wine PE modules as .wcp components, the same format FEX/DXVK/VKD3D
# packages use.
#
#   tools/make-wine-wcp.sh <version-name> <name>=<dll> [<name>=<dll> ...]
#     e.g. tools/make-wine-wcp.sh wine-ml1409 ucrtbase=.../ucrtbase.dll
#
#     tools/make-wine-wcp.sh --builtin <version-name> <name>=<dll> [...]
#     e.g. tools/make-wine-wcp.sh --builtin wine-ntdll ntdll=.../ntdll.dll
#
# WHICH MODE — this used to be one mode and it was wrong for everything but ntdll.
#
#   default (Wine, ${sysarm64ec}/<name>.dll)
#       A real farm destination, linked by the [wcp] pass that runs over the prefix
#       AFTER WineProcessBridge.m seeds it from the app bundle. The link therefore
#       wins. Use this for any system DLL (comctl32, ucrtbase, kernelbase, ...).
#
#   --builtin (Wine-Builtin, pe/<arch>-windows/<name>.dll)
#       Staged for the loader's own resolver, which ONLY ntdll reaches:
#       load_ntdll() builds its path itself and calls builtin_override_pe_file()
#       directly. Every other DLL is resolved out of drive_c/windows/<farm>, so a
#       builtin package for anything else is loaded by nobody -- on device the
#       `[builtin-any]` probe count stays at 0 while `[builtin-override] using ...
#       ntdll.dll` appears. That was measured, not assumed: a builtin comctl32
#       carrying TaskDialog/TaskDialogIndirect installed, enabled, and never mapped.
#
# WHY ${sysarm64ec} AND NOT ${aarch64}:
#   ${aarch64} is the aarch64 face — system32 in an aarch64 session, sysaa64 in an
#   ARM64EC one. A game process that runs ARM64EC (FH6's does) resolves out of
#   ${sysarm64ec}: sysx64 in an aarch64 session, system32 in an ARM64EC one. A DLL
#   built for arm64ec must go there, and a package that used ${aarch64} landed in
#   sysaa64 and changed nothing.
#
# HOW TO PROVE IT WORKED — every bundled copy has a distinct SizeOfImage, so the log
# line `[jit-pool] image <base>+<SizeOfImage> (comctl32.dll)` names the file that
# actually loaded. For comctl32: 0x160000 = aarch64 bundle, 0x180000 = arm64ec
# bundle, 0x190000 = the patched arm64ec build. Confirm `[wcp] N enabled package(s)`
# went up by one in the SAME session, because state.json is read at session start —
# installing while a launch is in flight leaves the app on the previous list.
set -euo pipefail

MODE=wine
if [ "${1:-}" = "--builtin" ]; then MODE=builtin; shift; fi

VERSION="${1:-wine-builtin}"; shift || true
[ $# -ge 1 ] || { echo "usage: $0 [--builtin] <version-name> <name>=<dll> [...]" >&2; exit 1; }
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; OUT="$ROOT/dist"; mkdir -p "$OUT"
command -v zstd >/dev/null || { echo "zstd is required" >&2; exit 1; }
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT

if [ "$MODE" = builtin ]; then
    STAGE="files/lib/wine/arm64ec-windows"; TYPE="Wine-Builtin"
    DESC="Madeira ARM64EC builtin override. Wine-Builtin can only replace ntdll: load_ntdll() consults the override resolver directly, every other DLL is resolved from the prefix farm. Use the default mode for those."
else
    STAGE="files/lib/wine/arm64ec-windows"; TYPE="Wine"
    DESC="Madeira Wine PE override, linked into the ARM64EC farm the guest resolves through."
fi
mkdir -p "$WORK/$STAGE"

FILES=""; SEP=""
for spec in "$@"; do
    name="${spec%%=*}"; dll="${spec#*=}"
    [ -s "$dll" ] || { echo "missing $dll" >&2; exit 1; }
    cp "$dll" "$WORK/$STAGE/$name.dll"
    if [ "$MODE" = builtin ]; then
        target="pe/arm64ec-windows/$name.dll"
        if [ "$name" != "ntdll" ]; then
            echo "WARNING: --builtin with '$name' cannot reach the loader (only ntdll uses the" >&2
            echo "         builtin resolver). Drop --builtin, or this package will install," >&2
            echo "         enable, and map nothing." >&2
        fi
    else
        target="\${sysarm64ec}/$name.dll"
    fi
    FILES="$FILES$SEP    { \"source\": \"$STAGE/$name.dll\", \"target\": \"$target\" }"
    SEP=$',\n'
done

cat > "$WORK/profile.json" <<EOF
{
  "type": "$TYPE",
  "versionName": "$VERSION",
  "versionCode": 1,
  "description": "$DESC",
  "files": [
$FILES
  ]
}
EOF

SUFFIX=pe; [ "$MODE" = builtin ] && SUFFIX=builtin
DEST="$OUT/$VERSION-$SUFFIX.wcp"
( cd "$WORK" && COPYFILE_DISABLE=1 tar --disable-copyfile -cf - profile.json files ) | zstd -q -f -19 -o "$DEST"
printf '%s  (%s)\n' "$DEST" "$(du -h "$DEST" | cut -f1)"
python3 - "$DEST" <<'PY'
import json, subprocess, sys, tarfile, tempfile, os
d = sys.argv[1]
with tempfile.TemporaryDirectory() as t:
    raw = os.path.join(t, "a.tar")
    subprocess.run(["zstd","-q","-d","-o",raw,d], check=True)
    with tarfile.open(raw) as tf:
        p = json.load(tf.extractfile("profile.json"))
    print(f"  type={p['type']}")
    for f in p["files"]:
        print(f"  {f['source']} -> {f['target']}")
PY
