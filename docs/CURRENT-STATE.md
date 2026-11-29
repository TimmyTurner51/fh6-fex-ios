# Current state

*Last verified on device: 2026-11-28 21:12 — Forza Horizon 6 boots from the
dock, Start Game is accepted, and the **intro cinematic** renders at a steady
60 fps (300 frames, `worst 17.0 ms`, 0 `NOEXEC`).*

**The world IS reached** (2026-11-28 22:05, campaign doc §9.48): dock → Start
Game → Local Save → Continue → main menu over a rendered world → **free roam at
60.0 fps** (16.7 ms, `gpu_ms 10.8`, footprint 2328 MB). It does not stay there:
texture streaming creates ~1.2 GB of Metal textures while `gpu` per frame stays
at 2–8 ms, fps collapses 49 → 24 → 12 → 0.9, and footprint climbs 2328 → 5286 MB
against a **6144 MB** hard ceiling (§9.48). An earlier claim of "live 3D world"
was withdrawn because its screenshots were the hangar intro; this one was
observed at the main menu and in free roam.

**The reported memory size is wrong on purpose right now.** The real ceiling is
6144 MB (`ml992: os_proc_available_memory=6061 MB + phys_footprint=82 MB`), but
`totalphys = 16384` is what reaches the title — 8192 and 6144 both stall at the
splash with `game presents +0 (STALLED)`. Do not "fix" that number without
reading §9.48.

Read this file first. Everything else in `docs/` is history: the campaign log
(`forza-horizon-6-ios.md`) records how each conclusion was reached, but this
file is the only list of what to install and which keys are load-bearing.

## Install this stack

All four are imported into Madeira's app `Documents/Import` (inside
LiveContainer), then enabled in Madeira's component list. Types matter — the
component type decides the install target.

| # | component | package | type | sha256 (first 16) |
|---|---|---|---|---|
| 1 | `ml1341-smccrc` | `ml1341-smccrc-fex.wcp` | `FEXCore` | `e6630508474f44d0` |
| 2 | `FH6-iOS-1.9` | `FH6-iOS-1.9-builtin.wcp` | `Wine-Builtin` | `f5c32a6b0c3cf16f` |
| 3 | `ml336-irmix` | `ml336-irmix-native.wcp` | `UnixHalf` | see release |
| 4 | `Madeira-D3D12-v1` | `Madeira-D3D12-v1-pe.wcp` | `Wine` | see release |

`Madeira-D3D12-v1-dxil-native.wcp` (`UnixHalf`) stays **disabled**: the
D3D12 PE path is what this stack was verified with.

### Which type can replace which DLL (measured, not assumed)

`FH6-iOS-1.9` is `Wine-Builtin` because it carries **ntdll**, and ntdll is the
only PE builtin a `Wine-Builtin` package can replace. `load_ntdll()` builds its
own path and calls `builtin_override_pe_file()` directly; every other DLL is
resolved out of `drive_c/windows/<farm>`, so a builtin package for one of them
is loaded by nobody. On device that looks like: `[builtin-override] using
.../ntdll.dll` appears twice and the `[builtin-any]` probe count stays at **0**.

For any other system DLL use **`Wine`** with a farm destination. The `[wcp]`
link pass runs after `WineProcessBridge.m` seeds the prefix from the app bundle,
so its link wins:

| face | token | resolves to (aarch64 session) |
|---|---|---|
| aarch64 | `${aarch64}` | `system32` |
| **arm64ec** (the game process) | `${sysarm64ec}` | **`sysx64`** |

A DLL built for arm64ec belongs on `${sysarm64ec}`. Staging it on `${aarch64}`
puts it in `sysaa64`, where nothing looks — that cost a whole session. Since
`tools/make-wine-wcp.sh` now defaults to `Wine` + `${sysarm64ec}`, and warns
when `--builtin` is asked for a non-ntdll name, either mistake is hard to make
twice.

**Hold the package install before the launch.** `state.json` is read when a
session starts; installing while a launch is already in flight leaves the app on
the previous list and the new link is never made. Confirm `[wcp] N enabled
package(s)` went up by one in the same run before drawing any conclusion.

**Then prove the file loaded**, not just that the game boots. Every bundled copy
has its own `SizeOfImage`, so `[jit-pool] image <base>+<size> (<dll>)` names the
image in use. For comctl32: `0x160000` aarch64 bundle, `0x180000` arm64ec bundle,
`0x190000` the TaskDialog build. "It boots" only proves the package is harmless.

Everything else in `dist/` is an experiment. Enabling any other `FEXCore`
component at the same time is the most common way to reproduce "it does not
boot" — the component list allows several, and the highest-priority enabled one
wins silently.

Config: `docs/fh6-madeira.cfg` for the global `madeira.cfg`, and
`docs/fh6-game.cfg` as the game's own config
(`GameConfigs/f19a86ea48b779e2.cfg` — per-game settings override the global
file).

## The key that decides whether it boots

```
exe-window-mb = 256
```

This is not a performance knob. At `192` the game cannot start at all.

The protection asks for 16 MB of `PAGE_EXECUTE_READWRITE` near the image and
executes a `rel32` jump stub from it, so the arena has to be within ±2 GB of
`0x140000000`. `exe-window-mb = 192` ends the executable window at
`0x14c000000`, and the JIT pool then occupies everything above it — every
near-image hint is refused, the hunt walks to `0x707…`, the stub's displacement
wraps, and the process dies at `0x70453ee737` with an unhandled execute
`NOEXEC` fault. That is the crash every release from `FH6-iOS-1.0` to
`FH6-iOS-1.9` hit; no FEX version was the differentiator
(`docs/forza-horizon-6-ios.md` §9.47).

At `256` the window is `[0x140000000, 0x150000000)`. It is released in full when
the fixed-base image claims its base, the JIT pool is placed above
`0x150000000`, and the ~76 MB above image end stays genuinely free. The arena
hunt now lands at `0x14d400000` and the displacement fits.

## Run tooling (offline, no device)

- `tools/analyze-run.py <log>` — boot geometry, phase-split fps (boot / steady /
  teardown), and every steady-state window below cap attributed to a storm, a
  compile rate, GPU-bound, CPU wait, or `unattributed`. Exit code 0 = healthy.
- `tools/overlay-read.py` — parses `iosdev see` OCR of the game's perf overlay
  into `fps,ms,gpu_pct,gpu_ms`. Use it while a session runs: AFC and log pulls
  block once the game is presenting, the overlay does not.
- `tools/live-monitor.sh <dir> [interval] [dip-fps]` — samples the overlay on an
  interval, writes `fps.csv`, and saves a screenshot plus 15 s of syslog for
  every sample below the dip threshold.
- `tools/fh6-run-verdict.py <log>` — **read this first after every run.** States
  PASS / FAIL / UNKNOWN for each open question (pool boot, resolved NOCOPY, the
  GPU-stall buffer, Reset submission age, HTTP status, frame rate) with the lines
  that decided it, and exits non-zero if any question is unanswerable — an absent
  instrument is never a pass. Copies live in Madeira `tools/local/`, where their
  regression checks are (`tests/host/check-run-verdict.py`,
  `check-window-draws.py`, `check-gpu-spike-split.py`, `check-cbmeta-table.py`).

## Verify a run in five log lines

1. `ml977: RELEASED the executable window to 0x140000000+0xb400000` — the
   window came back.
2. `[exec-alloc] NtAllocateVirtualMemory … req_addr=0x14d400000 … protect=0x40`
   — granted, not walked away from.
3. `[arena-progress] … largest anon RWX alias 0x14d400000+0x1004000` — the
   arena is the one just granted, adjacent to the image.
4. **zero** `NOEXEC` and zero unhandled execute faults.
5. `ml1108 5.0s: presents=… (60.0 fps)`. A link ticking with no presents is the
   stall, and `[l1-miss] … crc=` climbing means the SMC guard is broken.

## Still open

- **Settings menu AV** at `fh6.exe+0x3600130`, `x18=0` — guest code running on a
  thread with no FEX state. The object/vtable reasoning is retired; the question
  is which native entry path starts guest code without establishing state.
- **A single command buffer holds the GPU for seconds** — the current smoothness
  blocker (§9.53/§9.54). The worst frame in the world-reaching run is 4188.1 ms
  with 4181.8 ms on the GPU and `pso/tex/heap/ecl` at 0.0–0.3 ms, while only 4
  presents happened in that window. `ml1439` (in `Madeira-D3D12-v7`) now reports
  how each frame's GPU time is split and names any buffer over 100 ms with its
  list and command counts, which is what tells one hung submission from broad
  GPU slowness. Do not answer this with the frame mean: at equal D3D12 load the
  frame time swings 11–12×, so layer cost does not decide smoothness.
- **Texture streaming stalls the frame** — RETIRED (§9.53, §9.48): the D3D12
  layer's `pso+tex+heap+ecl` cost is 0.63 s of 147.4 s of hitch time and the
  heap measured 0.0 ms on all 704 hitch frames. Texture growth is real but it is
  not what gates the frame; it gates *booting* (pool exhaustion).
- **6.0 GB hard ceiling** vs `totalphys = 16384` reported. Meet it by wanting
  fewer bytes; reporting the true 6144 currently stalls the splash (§9.48).
- **Code-buffer guard pages never arm on iOS** (~1,088 `Failed to mprotect last
  page of code buffer` per session), so an overrun corrupts silently instead of
  faulting.

## Invariants

- Base Madeira is not modified. Every runtime fix ships as a `.wcp`.
- `tools/local/fh6-worldload.sh` is not edited. In landscape the FH6 cell and the
  Play button are at physical `(221,500)` and `(280,610)`.
- Nothing is pushed or released until the run that proves it has been read.

## Measured 2026-11-29: what the D3D12 layer actually costs, and why packages' env is a trap

Three findings from the 2026-11-29 session. All three contradict something this
repo previously assumed, so they are listed here rather than only in the
campaign log.

**1. The D3D12 layer is ~4 ms per frame, not ~122 ms.** Over 73 in-world report
windows with the current stack (`D3D12-v6`, `FEX_DYNAMICL1CACHE=0`):
`ExecuteCommandLists` **0.35 ms** caller-side, `Present` 0.01 ms, Metal encode
calls 2.19 ms plus encoder open+end 2.65 ms worker-side, at 235 encoders/frame
(~12 µs each). Total ≈ **4.2 ms of a 102 ms mean frame (4.1 %)**. Median frame
was 55.9 ms against a 102.2 ms mean, so the mean is dominated by the tail, and
the tail is guest code (88.2 %, §9.35) — not submission, not the heap, not
fences. A 122 ms/frame D3D12 worker would be 30× every encode in the frame; no
such number exists in this build.

This also contradicts the "texture streaming gates the frame" blocker above: if
texture creation were gating frames, it would appear in the D3D12 layer's own
timing (`pso+tex+heap+ecl`), which measured **0.63 s of 147.4 s** of hitch time.

**2. `FEX_DYNAMICL1CACHE=1` has two distinct failure modes.** Menus are reached,
then Wine exits with code 0 during the world load, with a peak L1-miss rate of
1.86 M/s — not the 10.9 M/s storm recorded on 2026-11-27. `0` remains the only
verified setting. That is a standing cost: the dynamic L1 table is FEX's own
cache-growth heuristic, so the working configuration runs a fixed-size L1.

**3. A `.wcp` `environment` block does not reach the process.** The loader prints
`4 enabled package(s): 4 links, 1 failed, 0 environment entries`. Every `FEX_*`
key in a package's `environment` object is inert; only `madeira.cfg`'s
`env.FEX_*` lines take effect. This was found by shipping `FEX_L1SHAPE=1` in a
package and watching the instrument stay silent through a whole in-world run
until the key was put in `madeira.cfg` directly. **Re-importing a package cannot
change a setting** — change `madeira.cfg`. Any earlier result attributed to a
package's environment block should be re-checked against what `madeira.cfg`
actually said at the time. The `1 failed` link is still open.

## Measured 2026-11-29 (second session): the layer does not set smoothness

**The D3D12 layer's median cost cannot explain a 60 fps session.** Every D3D12
figure recorded earlier came from `l1off`, a log with `FEX_DYNAMICL1CACHE=0` and
a **17.9 fps** median, whose layer median is 18.9 ms — which does not fit in a
16.7 ms frame at all. Three `FEX_DYNAMICL1CACHE=1` logs report 2.2–4.2 ms, but
their median window is **32 draws** against 1567, so that difference is
explained by scene content at least as well as by the flag. It is **not** a
controlled A/B of `FEX_DYNAMICL1CACHE` and must not be read as one.

**What does hold: at equal D3D12 load, frame time swings 11–12×.** Pairing each
window's fps with that same window's draw count and binning by doubling draw
count: `l1off` 2048–4095 draws ran 1.6–19.1 fps over 34 windows (12×), and
`run8-end` 128–255 draws ran 5.6–60.0 fps over 13 windows (11×). A 200-draw
frame runs at 60 fps or at 5.6 fps. Over the 704 hitch frames of the
world-reaching run the layer costs 0.63 s (0.42 %) against 129.9 s (88.2 %) in
guest code. **Making the layer cheaper cannot smooth this run**; the bad frames
are stalls.

Consequences, both now implemented rather than planned:

- "Recover ~9.5 ms/frame by giving Reset more backing" is **retired**. The
  bad frames are not the ones paying that wait, and the wait is 1.0–2.1 ms in
  every `L1=1` log.
- `tools/analyze-run.py`'s sibling `fh6-hitch-summary.py` now prints the per-band
  table with the heaviest band (gameplay) and widest band (outliers) assessed
  separately — collapsing them names the wrong target in whichever direction the
  collapse favours. `tests/host/check-hitch-regime.py` pins it.

**Packages are build output, not repo content.** This repo's `.gitignore` lists
`dist/`, so a `.wcp` is never committed: it is built locally by `tools/make-*.sh`
and imported by hand. A path like `dist/Madeira-D3D12-v7-pe.wcp` in these docs
means "build this", not "it is in the tree". The runtime work itself lives in the
Madeira/`ios` commits, and `dist/SHA256SUMS` is a local record.
