# FH6 FEX for Madeira (iOS)

Forza Horizon 6's FEX environment and Madeira's iOS FEX module, packaged as a
`.wcp` component for Madeira.

This is the iOS counterpart of [TimmyTurner51/fh6-wine-fex](https://github.com/TimmyTurner51/fh6-wine-fex). That repository's DLL is built for Android/Linux and cannot run inside Madeira: Madeira's FEX is a Windows PE built with an iOS host layer (`FEX_IOS_HOST_BUILD`), using Madeira's JIT pool, allocator and `TPIDR` TEB transition.

## Install (Madeira)

1. Install Madeira (the `ios` branch build with `.wcp` component support) from [TimmyTurner51/Madeira](https://github.com/TimmyTurner51/Madeira).
2. Put `dist/<version>-fex.wcp` somewhere the Madeira app can reach, for example its Documents folder through the Files app, or AirDrop it and choose Madeira.
3. In Madeira: **Settings › Runtimes › Windows components (.wcp)**. Import the `.wcp` (or use **Import DLL or folder** and pick `bin/libarm64ecfex.dll`, then **FEX module**).
4. Leave it **Enabled** while playing Forza Horizon 6. It applies at the start of the next Windows session.
5. Launch the game and collect **Documents/madeira-log.txt** from Madeira's folder if it fails. The line starting with `[wcp]` says whether the links and environment were applied.

The package sets the FEX and Wine variables the game needs for every game while it is enabled. Disable it when playing something else, or copy the variables into that game's own environment.

## Status (2026-11-26)

Tested on iPhone 17 Pro (iOS 26) with Forza Horizon 6 installed through Steam. The game launches, world load completes, and live 3D driving is verified — full motion, 3D shading, working car physics at `fps_cap=60`, with the garage and menus rendering. The run logs and per-block trace (`madeira.log`, `fh6-x86leaves.txt`) are the basis for everything below.

Known gaps, all reproduced and documented in [Madeira's compatibility doc](https://github.com/TimmyTurner51/Madeira/blob/ios/docs/compatibility/forza-horizon-6-ios.md):

- **Performance**: the D3D12 worker is CPU-bound at roughly 122 ms/frame; frame times spike on events. The translation cache and stub pools are tuned for this game (see `fex/0001`), but the renderer-side cost is not solved yet.
- **Settings menu**: crashes with an access violation (`fh6.exe+0x360130`).
- **Start line**: occasional access violation on some events.
- **Memory**: the process sits at 5.2–5.5 GB against iOS's 6 GB limit, with swap on. Texture mip control is capped at `tex-drop-mip=1` until headroom exists.
- **Perf overlay**: reports zeros (telemetry gap, not a gameplay issue).

## What is different from the Android package

The four patches in `fh6-wine-fex/fex/` target FEX 2610 as a Windows ARM64EC module and Proton. Madeira's FEX is FEX 2607 plus its iOS host port, with its own SMC traps, allocator and JIT pool:

| Android fix | On Madeira iOS |
| --- | --- |
| L1 grow recommit | Windows-only hazard: madeira's iOS allocator uses madvise, not MEM_DECOMMIT, so the grown half stays writable. The shrink path already exists in 2607. |
| Per-block invalidation | Windows invalidation-tracker work; Madeira replaces this with its own 16 KB host-page SMC traps (now in `fex/0001`, with a real LL/SC dispatch trampoline). |
| Block-level SMC CRC (FEX_SMC_BLOCK) | A performance idea that could be ported to 2607. Madeira currently validates per instruction under FEX_SMCCHECKS=full. |
| JIT stability / live code buffers | Tied to FEX 2610's shared code-buffer manager. The iOS port is `fex/0001`: chained growth, stub pools, batched SMC erases, and CRC/epoch-tagged block entries. |

The 1.2 Android patches are kept for reference in `fh6-wine-fex`; do not import them here unchanged. `fex/0001` is this repository's own body of work on top of the 2607 pin — the module in `bin/` is built from it by [Madeira's windows-runtime workflow](https://github.com/TimmyTurner51/Madeira/actions/runs/45939516455) (run 45939516455 against FEX `63fe537b`, packaged as `dist/FH6-iOS-1.6-fex.wcp`).

## Environment

`tools/make-wcp.sh` carries the environment in the package (see its comments for provenance). The headline decisions:

- `FEX_TSOENABLED=1`, `FEX_HALFBARRIERTSOENABLED=1`, `FEX_VECTORTSOENABLED=0`, `FEX_MEMCPYSETTSOENABLED=0` — the reference's TSO model. The 2026-11-21 A/B runs on device ruled out the alternatives.
- `FEX_SMCCHECKS=full` is **opt-in** (`MADEIRA_FEX_SMCCHECKS=full tools/make-wcp.sh`), never the default: Steam's client refuses the launch with it (`launch-client-error=46`) until the 255-byte chunk CRC work is ported.
- `VKD3D_FEATURE_LEVEL=12_2` / `VKD3D_SHADER_MODEL=6_9` gate the game's own "GPU unsupported" dialog even on the DXMT route.

## Build

```sh
git clone --recurse-submodules https://github.com/TimmyTurner51/Madeira.git
cd Madeira
git checkout ios
./tools/build/setup-llvm-mingw.sh
./build/fex-arm64ec/build.sh
cp app/Madeira/arm64ec-windows/xtajit64.dll ../fh6-fex-ios/bin/libarm64ecfex.dll
cd ../fh6-fex-ios
./tools/make-wcp.sh
```

`build/fex-arm64ec/build.sh` applies Madeira's own `build/fex-patches` to the FEX checkout first; `fex/0001` applies on top of the pinned `ios-port-2607` commit (see `fex/README.md`). The resulting DLL is the same module the app bundles; the `.wcp` is how a custom one is delivered without rebuilding the app.

## About

Madeira iOS FEX module and environment for Forza Horizon 6 (.wcp)
