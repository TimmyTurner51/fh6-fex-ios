# Building

The shipped `bin/libarm64ecfex.dll` is Madeira's iOS FEX module, built from
[`willfaust/FEX`](https://github.com/willfaust/FEX), branch `ios-port-2607`, at
the commit pinned by Madeira's `FEX` submodule, with
`build/fex-arm64ec/build.sh`'s flags:

```
MINGW_TRIPLE=arm64ec-w64-mingw32
FEX_IOS_HOST_BUILD=ON
FEX_IOS_HOST=1
ENABLE_LTO=OFF
ENABLE_FEX_ALLOCATOR=ON
ENABLE_JEMALLOC_GLIBC_ALLOC=ON
ENABLE_OFFLINE_RUNTIME=ON
```

## Requirements

- macOS with Xcode and the iOS SDK
- Homebrew `cmake`, `ninja`, `ccache`, `zstd`
- Madeira's llvm-mingw toolchain: `./tools/build/setup-llvm-mingw.sh`

## Steps

```sh
git clone --recurse-submodules https://github.com/TimmyTurner51/Madeira.git
cd Madeira
git checkout wcp-components
./tools/build/setup-llvm-mingw.sh
./build/fex-arm64ec/build.sh
cp app/Madeira/arm64ec-windows/xtajit64.dll ../fh6-fex-ios/bin/libarm64ecfex.dll
```

The build script applies Madeira's `build/fex-patches` series to the FEX
working tree before configuring. A patch in `fh6-fex-ios/fex/` belongs to this
repository only when it is rebased on that pin and does not duplicate a Madeira
patch; apply it after Madeira's series:

```sh
bash build/fex-patches/apply.sh
git -C FEX apply /path/to/fh6-fex-ios/fex/0001-....patch
./build/fex-arm64ec/build.sh
```

## Package

```sh
./tools/make-wcp.sh                 # dist/FH6-iOS-1.0-fex.wcp
./tools/make-wcp.sh FH6-iOS-1.1     # another version name
```

Edit the `environment` object in `tools/make-wcp.sh` to change the variables.
The package's `profile.json` is inside the `.wcp`; Madeira reads it at import
time and exports the environment at the start of every Windows session while
the component is enabled.

## Verifying the module

```sh
python3 - <<'PY'
import struct
d = open('bin/libarm64ecfex.dll', 'rb').read()
lf = struct.unpack_from('<I', d, 0x3c)[0]
print(hex(struct.unpack_from('<H', d, lf + 4)[0]), len(d))
PY
shasum -a 256 bin/libarm64ecfex.dll
```

A Madeira iOS build links `MadeiraMemoryHost`/the JIT entry points; a module
built for Linux or Android will build too but will crash before a game starts.
Build it only with the script above.
