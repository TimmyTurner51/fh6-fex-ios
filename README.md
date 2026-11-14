# FH6 FEX for Madeira (iOS)

Forza Horizon 6's FEX environment and Madeira's iOS FEX module, packaged as a
`.wcp` component for Madeira.

This is the iOS counterpart of
[`TimmyTurner51/fh6-wine-fex`](https://github.com/TimmyTurner51/fh6-wine-fex).
That repository's DLL is built for Android/Linux and cannot run inside Madeira:
Madeira's FEX is a Windows PE built with an iOS host layer
(`FEX_IOS_HOST_BUILD`), using Madeira's JIT pool, allocator and `TPIDR` TEB
transition.

## Install (Madeira)

1. Install Madeira 0.2.0 (build 5) or later from
   [`TimmyTurner51/Madeira`](https://github.com/TimmyTurner51/Madeira/releases)
   with the `.wcp` component support.
2. Put `dist/FH6-iOS-1.0-fex.wcp` somewhere the Madeira app can reach, for
   example its Documents folder through the Files app, or AirDrop it and choose
   Madeira.
3. In Madeira: **Settings › Runtimes › Windows components (.wcp)**. Import the
   `.wcp` (or use **Import DLL or folder** and pick
   `bin/libarm64ecfex.dll`, then **FEX module**).
4. Leave it **Enabled** while playing Forza Horizon 6. It applies at the start
   of the next Windows session.
5. Launch the game and collect **Documents/madeira-log.txt** from Madeira's
   folder if it fails. The line starting with `[wcp]` says whether the links and
   environment were applied.

The package sets the FEX and Wine variables that `fh6-wine-fex`'s README
requires (`FEX_SMCCHECKS=full`, `FEX_DYNAMICL1CACHE=0`, TSO, `WINEDEBUG=-all`,
`VKD3D_*`, ...) for every game while it is enabled. Disable it when playing
something else, or copy the variables into that game's own environment.

## What is different from the Android package

The four patches in `fh6-wine-fex/fex/` target FEX 2610 as a Windows ARM64EC
module and Proton. Madeira's FEX is FEX 2607 plus its iOS host port, with its
own SMC traps, allocator and JIT pool:

| Android fix | On Madeira iOS |
|---|---|
| L1 grow recommit | Windows-only hazard: madeira's iOS allocator uses `madvise`, not `MEM_DECOMMIT`, so the grown half stays writable. The shrink path already exists in 2607. |
| Per-block invalidation | Windows invalidation-tracker work; Madeira replaces this with its own 16 KB host-page SMC traps. |
| Block-level SMC CRC (`FEX_SMC_BLOCK`) | A performance idea that could be ported to 2607. Madeira currently validates per instruction under `FEX_SMCCHECKS=full`. |
| JIT stability / live code buffers | Tied to FEX 2610's shared code-buffer manager. A straight cherry-pick conflicts with the iOS JIT pool and must be reworked, not copied. |

So this repository ships Madeira's iOS module and the game environment, not the
Android DLL. `fex/` is where iOS-specific patches will live once a fix is found
that 2607 lacks. The 1.2 Android patches are kept for reference in
`fh6-wine-fex`; do not import them here unchanged.

## Build

```sh
git clone --recurse-submodules https://github.com/TimmyTurner51/Madeira.git
cd Madeira
git checkout wcp-components
./tools/build/setup-llvm-mingw.sh
./build/fex-arm64ec/build.sh
cp app/Madeira/arm64ec-windows/xtajit64.dll ../fh6-fex-ios/bin/libarm64ecfex.dll
cd ../fh6-fex-ios
./tools/make-wcp.sh
```

`build/fex-arm64ec/build.sh` applies Madeira's own `build/fex-patches` to the
FEX checkout first. The resulting DLL is the same module the app bundles; the
`.wcp` is how a custom one is delivered without rebuilding the app.

## Status

Not yet tested on a device with Forza Horizon 6 installed. The package imports
and links on iOS; whether the game reaches the world with Madeira's D3D12 stack
is the open question. Send the launch log.
