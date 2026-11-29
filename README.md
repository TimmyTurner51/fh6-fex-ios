# FH6 FEX for Madeira (iOS)

Forza Horizon 6's FEX environment and Madeira's iOS FEX module, packaged as a
`.wcp` component for Madeira.

> **Current state: [`docs/CURRENT-STATE.md`](docs/CURRENT-STATE.md).** With
> [release `FH6-iOS-2.0`](https://github.com/TimmyTurner51/fh6-fex-ios/releases/tag/FH6-iOS-2.0)
> (four packages plus two configs) the game **boots** — dock, Start Game, intro
> cinematic at 60 fps, 0 `NOEXEC`. It does **not** yet reach the world: the
> loading screen during initial setup stalls. If it does not boot at all, read
> `exe-window-mb` first: it must be `256`. Every release before 2.0 crashed on
> a 192 MB executable window, and no FEX version could fix that (campaign doc
> §9.47).

This is the iOS counterpart of [TimmyTurner51/fh6-wine-fex](https://github.com/TimmyTurner51/fh6-wine-fex). That repository's DLL is built for Android/Linux and cannot run inside Madeira: Madeira's FEX is a Windows PE built with an iOS host layer (`FEX_IOS_HOST_BUILD`), using Madeira's JIT pool, allocator and `TPIDR` TEB transition.

## Install (Madeira)

1. Install Madeira (the `ios` branch build with `.wcp` component support) from [TimmyTurner51/Madeira](https://github.com/TimmyTurner51/Madeira).
2. Import the four packages of the current stack (`docs/CURRENT-STATE.md`): `ml1341-smccrc-fex.wcp` (`FEXCore`), `FH6-iOS-1.9-builtin.wcp` (`Wine-Builtin`), `ml336-irmix-native.wcp` (`UnixHalf`) and `Madeira-D3D12-v1-pe.wcp` (`Wine`). The component **type** decides where each one installs, so import each with the right type; a `.wcp` whose type is wrong installs into the wrong DLL folder and looks like "it does not boot".
3. In Madeira: **Settings › Runtimes › Windows components (.wcp)**. Import the `.wcp` (or use **Import DLL or folder** and pick `bin/libarm64ecfex.dll`, then **FEX module**).
4. Leave it **Enabled** while playing Forza Horizon 6. It applies at the start of the next Windows session.
5. Launch the game and collect **Documents/madeira-log.txt** from Madeira's folder if it fails. The line starting with `[wcp]` says whether the links and environment were applied.

The package sets the FEX and Wine variables the game needs for every game while it is enabled. Disable it when playing something else, or copy the variables into that game's own environment.

## Status (2026-11-28)

Tested on iPhone 17 Pro (iOS 27) with Forza Horizon 6 installed through Steam.
**Current limit: the game boots and the intro cinematic runs at 60 fps, but the
world load stalls**, so the garage and driving are not reachable. Claims in the
sub-sections below describe earlier runs on earlier stacks and are dated; the
authoritative summary is [`docs/CURRENT-STATE.md`](docs/CURRENT-STATE.md). The
per-block trace (`fh6-x86leaves.txt`) and the run logs are the basis for
everything here.

Verified on-device, most recent first:

- **Boot** (`2026-11-28`, campaign doc §9.47): the `0x70453ee737` `NOEXEC` crash and the "L1-miss storm at `0x707…`" stall behind it were the same thing — the executable window ended at `0x14c000000`, the JIT pool owned the band above it, and the protection's 16 MB RWX arena hunt walked out of `rel32` range. `exe-window-mb = 256` in the game's own config is the fix; the window is released in full when the image claims its base, so it costs no address space. A backtrack across `FH6-iOS-1.0`, `1.5`, `1.7`, `ml1338` and `ml1341` reproduced both failure modes with every FEX, which is how the FEX-version hypothesis was retired.

- **Frame rate**: **53–60 FPS sustained in-world, at the game's `fps_cap=60`** (59.6–60.2 fps steady-state windows, GPU 2.4–12.5 ms per frame; the heaviest views reach 75 % GPU busy). One config line did it: `env.FEX_DYNAMICL1CACHE = 1` (the dynamic FEX dispatch L1, made safe by the LookupCache recommit fix already in the runtime pin). See §9.28 for the before/after A/B (15.1–22.6 fps → 53–60.2). The 122 ms/frame D3D12 worker CPU cost is also gone (the replay is 2–7 ms with same-state draw argument-table re-use). The full recommended config is [`docs/fh6-madeira.cfg`](docs/fh6-madeira.cfg) (requires the runtime pin below — the LookupCache recommit fix).
- **The `[l1-miss]` storm / "0 fps" stall** (`dist/ml1341-smccrc-fex.wcp`, campaign doc §9.30): a duplicated `sub` in the SMC CRC guard made the "guest bytes unchanged" compare unreachable, so every entry to a hot block re-invalidated it and ran a CRC32 over the guest bytes on the one path that bypasses both L1 and L2. Measured 7.6–9.2M L1 misses/s with 99.9999% on that path, one core at 3.2 GHz and the GPU idle (nothing presented for minutes); after the fix 47–91K misses/s, `crc=0`, and 60.0 Hz with presents advancing. Also retires the objection to `FEX_SMCCHECKS=full` (see Environment).
- **Settings menu**: the `fh6.exe+0x3600130` access violation is **not** cleared. It was reproduced three times on 2026-11-27 (`addr=0x10`, `rip` = base + `0x3600130`), including inside the SMC-CRC storm windows described above, so the earlier "cleared with the runtime line" claim in this section was withdrawn (Madeira campaign doc §9.29). Its register dumps are unreliable at fault time (`x18=0`, and the two dumps disagree), so the open question is which entry path runs guest code with no FEX state — not the object's type. **Still unreproduced on the current stack**: the 2026-11-28 boot run was user-driven and never opened Settings. It is the first thing to test on the next run.
- **X64 inline fastpaths** (`dist/FH6-iOS-1.8-builtin.wcp`, campaign doc §9.29): critical sections, TLS, SRW acquires **and releases**, and small `memcpy`/`memset` now retire inside the x64 JIT instead of paying the ARM64EC thunk per call. Steady-state x64→EC transitions fall from 0.5–3.5 M/s (with 300 K+/s SRW-release bursts in every streaming load) to **2–3 K/s flat**; contended CS wait collapses 184–592 ms/s → 7–19 ms/s. The SRW releases needed a lock-word protocol change (shared-waiter marker, `wine@9010a820`) so a release can skip its native wake when nobody is parked — verified against deadlocks on-device (zero lock errors, waiter census unchanged from baseline).
- **Online**: **Xbox Live sign-in is verified on-device** — `PopupRemoteConnect` renders the live QR code, the QR sign-in completes on iPhone 17 Pro, and credentials persist across launches (`ml322-cred`, §9.13). The full service surface is *attempted*: the title resolves `xsts.auth.xboxlive.com`, `achievements.xboxlive.com`, `userpresence.xboxlive.com`, `peoplehub.xboxlive.com`, `rta.xboxlive.com`, `title.mgt.xboxlive.com`, `gameservices.fh6.forzamotorsport.net` and `*.playfabapi.com`, with `winhttp.dll`, `libHttpClient.dll`, `XCurl.dll` and the `PlayFab*` set loaded. **Horizon Life / in-session multiplayer is NOT verified**: no run has reached an online freeroam session, and the log could not have shown it, because only `[dns]` lines exist at that layer — DNS proves intent, not a completed exchange. `dist/ml1438-httpsum-pe.wcp` adds one `[http] <verb> <host><path> -> <status>` line per completed response (query strings stripped, so no token ever reaches the log), which is what settles presence, achievements and Horizon Life in a single ordinary `WINEDEBUG=-all` run.
- **Note on the `MISSING TITLE UPDATE` gate** (§9.12): this account's cloud save requires a newer FH6 build than the installed `461.691`. Until the title is updated, an online session may be refused by the service regardless of the Wine/FEX stack, so read any Horizon Life failure against that gate first.
- **The 0.2 FPS world regression** (GPU 4–5.4 s per frame) is root-caused and fixed; it lived in the runtime line (`TimmyTurner51/wine` `fh6-ios` = the ml1317 import-thunk hotpatch reverted plus the in-tree pool/loop-guard/canary work, `wine@201f3eff`, `FEX@63fe537b`), not in the swap config. See §9.27 for the A/B that separates the two.

Known gaps:

- **Attribution inside the fix**: the settings AV and the GPU runaway clear together with the six changed runtime files; which file carries the fix needs one bisect build before anything is proposed upstream.
- **Online multiplayer**: Xbox Live sign-in is proven, but **Horizon Life is unverified** — no run has held an online freeroam session, and `gameservices`/PlayFab success was never observed, only the hostname resolution. Two independent blockers to read in order: the account's `MISSING TITLE UPDATE` gate (installed `461.691` is older than the cloud save requires), then the absence of HTTP-level logging, which `ml1438-httpsum` now closes.
- **Hitches and heavy views**: steady state is 59.6–60.2 fps, but the heaviest views sit at 75 % GPU busy (12.5 ms) and transition windows dip to 49–53 fps. The dynamic L1 ate the guest-CPU wall (~22 ms → the 60 fps cap); what's left is GPU budget in dense scenes.
- **Thermal**: sustained runs reach `Hot` and the device throttles; fine for play sessions, noisy for benchmarks.
- **Perf overlay**: now reads live values (FPS / MS / GPU MS / 1 % lows / SWAP); the frame graph field is available in the overlay settings.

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
- `FEX_SMCCHECKS=full` is **opt-in** (`MADEIRA_FEX_SMCCHECKS=full tools/make-wcp.sh`). The historical objection was that Steam's client refused the launch with it (`launch-client-error=46`) before the per-block invalidation work landed. That objection is **retired as of 2026-11-27**: with `fex/0001`'s per-block invalidation and the SMC CRC guard fix (`dist/ml1341-smccrc-fex.wcp`, §9.30) the run logs `launch-client-error=0`, reaches the title, and holds 60.0 Hz with `full` active — so it is now safe to enable and is what `docs/fh6-madeira.cfg` ships. Keep it opt-in in the *packaging default* only so an unpatched module is never paired with it.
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
