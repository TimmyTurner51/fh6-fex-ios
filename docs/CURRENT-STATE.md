# Current state

*Last verified on device: 2026-11-28 21:12 — Forza Horizon 6 boots from the
dock, Start Game is accepted, and the **intro cinematic** renders at a steady
60 fps (300 frames, `worst 17.0 ms`, 0 `NOEXEC`).*

**The world load is NOT verified and currently fails**: going through the initial
setup, the loading screen stalls and the garage is rarely or never reached. An
earlier version of this file claimed "live 3D world" from the same run; the
screenshots were the hangar intro, so that claim was withdrawn (2026-11-28
21:30). Do not add an in-world claim to a release until a garage entry has been
observed.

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
- **World load / loading-screen stall** — the current blocker. Unknown whether
  it is memory, guest CPU, or the loader; see the campaign log and the run
  tooling below.
- **557 ms hitch** on heavy view transitions: synchronous texture-heap growth
  under `heap_lock`. Whether the `MTLDevice` call or `mad_resident` is the cost
  is undecided.
- **Code-buffer guard pages never arm on iOS** (~1,088 `Failed to mprotect last
  page of code buffer` per session), so an overrun corrupts silently instead of
  faulting.

## Invariants

- Base Madeira is not modified. Every runtime fix ships as a `.wcp`.
- `tools/local/fh6-worldload.sh` is not edited. In landscape the FH6 cell and the
  Play button are at physical `(221,500)` and `(280,610)`.
- Nothing is pushed or released until the run that proves it has been read.
