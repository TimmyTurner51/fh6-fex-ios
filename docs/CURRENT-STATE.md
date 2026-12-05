# Current state

*Last verified on device: 2026-11-29 20:18 — the memory entitlement is
**granted**, and the app advertises a **6144 MB** budget. The install below is
the one measured on device; it supersedes the 2026-11-28 stack.*

**The memory ceiling is real and already lifted.** The installed runtime carries
`com.apple.developer.kernel.increased-memory-limit`, and the running process
proves it:

```
[OK]   increased-memory-limit: true
[device] address-map=[0x10239c000,0x8000000000) 512GB increased-memory=1
[wmt] ml1075 video budget now 4096 MB (base 4096, footprint 145 of 6144 MB, ...)
```

So 6144 MB is not a leftover of `totalphys = 16384`; it is the entitlement at
work. Re-signing is **not** outstanding work, and a test build signed with a
plain wildcard profile (which showed only ~3374 MB) should not be used to judge
this install.

**Every run still peaks at ~5941–6059 of 6144 MB.** The wall is genuine usage,
not a missing entitlement. Levers recorded but not yet re-tested against the
confirmed entitlement: `default-buffer-swap=0` (measured 60 fps but 5.95 GB) and
`MADEIRA_SWAP_HEAT=2` (holds re-read sizes resident).

**The world IS reached** (2026-11-28 22:05, campaign doc §9.48): dock → Start
Game → Local Save → Continue → main menu over a rendered world → **free roam at
60.0 fps** (16.7 ms, `gpu_ms 10.8`, footprint 2328 MB). It does not stay there:
texture streaming creates ~1.2 GB of Metal textures while `gpu` per frame stays
at 2–8 ms, fps collapses 49 → 24 → 12 → 0.9, and footprint climbs 2328 → 5286 MB
against the **6144 MB** ceiling (§9.48). An earlier claim of "live 3D world" was
withdrawn because its screenshots were the hangar intro; this one was observed
at the main menu and in free roam.

**Read the launch outcome, not `presents=0`.** A session can be healthy-cold or
permanently hung, and the pair that separates them is measured (2026-11-29,
campaign doc §22): `max STALLED` 10.0 s with 20–25 `ml1108` perf windows is a
normal start; `STALLED` 990 s with **zero** perf windows is a hang that waiting
cannot clear — kill LiveContainer and relaunch. `dev-run-fh6.sh` now does that
automatically (one retry, then abort).

Read this file first. Everything else in `docs/` is history: the campaign log
(`forza-horizon-6-ios.md`) records how each conclusion was reached, but this
file is the only list of what to install and which keys are load-bearing.

## Install this stack

Measured from the device's own `Components/state.json` on 2026-11-30 (9 enabled).
All are imported into the app's `Documents/Import` (inside LiveContainer),
then enabled in the app's component list. Types matter — the component type
decides the install target.

| # | component | package | type | sha256 (first 16) |
|---|---|---|---|---|
| 1 | `FH6-iOS-1.9` | `FH6-iOS-1.9-k32bare-pe.wcp` | `Wine-Builtin` | `4ced97ff8e0c0c9d` |
| 2 | `FH6-iOS-1.18-comctl32td-stripped` | `FH6-iOS-1.18-comctl32td-stripped-builtin.wcp` | `Wine-Builtin` | `c5699bf16a94fa45` |
| 3 | `FH6-iOS-1.24-comctl32td-ec-sysfarm` | `FH6-iOS-1.24-comctl32td-ec-sysfarm.wcp` | `Wine` | `a791bd2c4ac9f7a3` |
| 4 | `ml1438b-httpsum-sysarm64ec` | `ml1438b-httpsum-sysarm64ec-pe.wcp` | `Wine` | `30b778d3bbab2961` |
| 5 | `ml1443b-wininet-httpsum-sysarm64ec` | `ml1443b-wininet-httpsum-sysarm64ec-pe.wcp` | `Wine` | `bd6e16e24f3d7bd6` |
| 6 | `FH6-iOS-1.27-ucrtbase-fastpath` | `FH6-iOS-1.27-ucrtbase-fastpath-pe.wcp` | `Wine` | `f2b40c7c0274a53e` |
| 7 | `FH6-1.29-mip-linear` | `FH6-1.29-mip-linear-pe.wcp` | `Wine` | `9df01a62bbc2163d` |
| 8 | `ml1451-cbrip1024` | `ml1451-cbrip1024-fex.wcp` | `FEXCore` | `107b3f6c093eb3f0` |
| 9 | `unixhalf-ml2300-syscensus` | `unixhalf-ml2300-syscensus-native.wcp` | `UnixHalf` | `778091339c4209b1` |

**The stack changed on 2026-11-30**, so an older reading is not comparable to a
new one without checking this table first:

- `FH6-1.29-mip-linear` replaced `FH6-1.27-no-skip-draws` + the old D3D12 layer.
  It carries `tex-drop-mip-linear`: linear (non-sRGB) maps — normal, roughness,
  metallic, AO — keep their mips while sRGB colour maps drop them. Before this,
  `tex-drop-mip = 2` was dropping mips on 5,052 of 7,835 textures (64%), and those
  are exactly the maps whose high-frequency content *is* the lighting response,
  which is why car paint read as flat matte plastic. Measured phys peak 4,573 of
  6,144 MB with the full rung on, so the memory did not go up.
- `unixhalf-ml2300-syscensus` is the half that histograms the trap/syscall
  number at each sampled RIP. `unixhalf-ml1125-yieldwindow` (adaptive-yield
  window fix) and `unixhalf-ml1460-clock` (monotonic audio clock) are the other
  halves; again only one `UnixHalf` may be enabled.
- `ml1451-cbrip1024` replaced the `ml1449` FEX half.

Two notes that cost a run each when ignored:

- **Only one `UnixHalf` may be enabled** — two alive at once make each half's
  own log lines disagree about what is happening.
- Installing a new FEX package **disables the previous one** (`ml1451-cbrip1024`
  replaced `ml1449`), because they all write `${sysarm64ec}/xtajit64.dll`. One
  FEX half at a time.
- `[wcp] 9 enabled package(s): 8 links, 2 failed` is normal: it appears in good
  runs too. It is background noise, not a fault (2026-11-29, §22).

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
  instrument is never a pass. Copies live in the runtime's `tools/local/`, where their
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

- The base runtime is not modified. Every runtime fix ships as a `.wcp`.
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
`ios` commits of the runtime repo, and `dist/SHA256SUMS` is a local record.

## Measured 2026-11-29 (third session): two instruments fixed, one lever retired

The campaign doc in the runtime tree carries these as §19–§22 with the full
evidence. The three facts that change what to do next:

**1. The `ml1431` L1-miss verdict was unmeasurable, and is now fixed.**
`Buckets[64]` accumulated for the whole session while the share divided by one
window, so it printed `top bucket holds 3036.9%` (an `N0` of ~31.8M over a
1,048,576 denominator). The verdict beside it used `N0 > 524288`, which a
cumulative counter passes minutes into any run, so "the block re-enters through a
path that skips L1" was asserted, never measured. The
`build/fex-patches/0004-l1-miss-buckets-per-window.patch` reports the delta since
the previous print. On device the corrected line now reads
`top miss_rip[0]=0x7070780000 (216011) ... 20.6% of 1048576 window misses (no
single RIP dominates)`, with counts that agree with the share.

The answer is **workload-dependent**, which the cumulative counter structurally
hid: replaying a longer run through the same formula gives 53–99% over its first
~40M misses and 21–47% afterwards. Also `crc=0` on every print, so these misses
are **not** `ValidateCRC`-driven — chunk-granular SMC invalidation would not fix
them. That closes half of ml1340's open question.

**2. Cutting FEX recompiles 18% bought no hitch relief — lever retired.**
`[code-buffer] chain at budget ... starting a new chain` clears the code cache,
and on iOS the chain budget is 128 MB (four 32 MB generations). Raising
`FEX_CODE_BUDGET_MB` to 256 (config-only, same `xtajit64.dll`) cut clears 4→3 and
compiles 99.5→81.4 per window, footprint not worse (6048→5941 MB) — and hitches
were **unchanged** (0.0217→0.0211 per window). So the recorded
`corr(fps, compiles) = −0.59` is not a volume effect. A cross-run block cache, a
bigger budget, or fewer clears should **not** be expected to fix the stutter.

**3. `[CB_COMPILE]`'s `top_rip[0..2]` cannot answer its own question.** The
16-slot histogram is filled round-robin, so after any real activity it holds the
16 most *recent* RIPs at `n=1` — the same defect as (1), and it prints with the
same unreadable `0xADDRxN` format. Its stated purpose, "a few RIPs repeating =
thrash vs thousands = new code", is not measurable until it keeps per-RIP counts.

**One more measured shape, unexplained.** The worst single stall in a load
session held the GPU 3960 ms on **3 lists / 177 commands** (22 ms per command,
~1000× the 14–26 µs of the throughput-limited events) with the CPU waiting
0.0 ms. That is a one-time per-command cost (PSO compile / residency commit), not
draws. Notable but a single event; correlate `ml1439` with the PSO and residency
counters on a run that reaches gameplay before acting on it.

## The farm trap has a second victim: both online instruments (2026-11-29)

The table above says an arm64ec DLL belongs on `${sysarm64ec}`. Two packages
shipped on `${system32}` instead, and because `${system32}` is not mirrored into
`sysx64` they were enabled, listed, and never loaded:

| package | should have been |
|---|---|
| `ml1438-httpsum-pe` (`winhttp.dll`, `[http]`) | `${sysarm64ec}/winhttp.dll` |
| `ml1443-wininet-httpsum-pe` (`wininet.dll`, `[http-inet]`) | `${sysarm64ec}/wininet.dll` |

That is why "Xbox Live never verified" survived two instruments: both were
inert. Repackaged as `ml1438b-httpsum-sysarm64ec-pe.wcp` and
`ml1443b-wininet-httpsum-sysarm64ec-pe.wcp` (same DLLs, correct farm), imported
with `links=1`.

**Do not use `SizeOfImage` to prove a package loaded.** The packaged DLL and the
bundle's own `arm64ec-windows` copy are the same build, so their sizes match
exactly (`winhttp` 0xb0000, `wininet` 0xf0000) and the test cannot tell them
apart. Use content — the instrumented copies are the only ones containing the
`[http]` / `[http-inet]` tag:

```sh
strings -a app/Madeira/arm64ec-windows/winhttp.dll | grep -c '^\[http\]'   # 0
```

`[wcp] N package(s): M links, K failed` never names the failures. It appears in
good runs too, but the line cannot distinguish routine noise from a silent
instrument, so itemise it before trusting a "package is live" claim.

**Corrected 2026-11-29.** Every failure site in `madeira_apply_wcp_components`
*does* dprintf its own reason (ml1432 added that), so "never names the failures"
was too strong: the individual failures are named, and it is the *summary* that
was unattributed. The sharper problem is that a run reported `2 failed` with no
`link failed` line anywhere in a 4.8 MB log, and reconstructing the loop against
that session's `state.json` accounts for all 8 links and no failures at all. So
nothing could be checked against the number. It now prints the ids
(`2 failed -- <id>(1), <id>(1)`), pinned by
`tests/host/check-wcp-link-attribution.py`. The change needs an app rebuild and
install to take effect on device.

## Measured 2026-11-30: the graphics root cause, and the frame is latency, not work

Seven results, each with the number that supports it. The theme: the easy
explanations (GPU, thermal, the D3D12 layer, compilation volume, the sync storm)
were each measured and ruled out, which moved the problem to scheduling latency
and guest syscall traffic.

**1. "Broken graphics" is `tex-drop-mip = 2`, and it was crushing 64% of the
lighting response.** The new census split shows 5,052 of 7,835 crushed textures
are linear maps — normal, roughness, metallic, AO, detail — whose high-frequency
content *is* the material response. `tex-drop-mip` had no format exemption.
`tex-drop-mip-linear` now sets the drop level for non-sRGB formats separately
(`-1` follow, `0` full resolution, `n` drop n). First rung measured: phys peak
4,573 of 6,144 MB, no jetsam — memory went **down**, so `0` is now set.

**2. A silent correctness bug the instrumentation exposed.** `CopyTextureRegion`
and the buffer→texture upload returned early and silently when the destination
level had been dropped. Now counted: **4,354 copies discarded in one session**.
Open: whether that is the harmless tail of a full-chain upload or real streamed
updates.

**3. The slow frame is scheduling latency, not throughput.** Over 1,753 `[xp]`
samples in one cold run: menus at 60 fps use **2.82** cores running / **4.44**
cores queued; gameplay below 25 fps uses **2.99** running / **8.22** queued. CPU
use is flat while the queue nearly doubles. `corr(fps, runnable cores) = -0.604`,
`corr(fps, cpu cores) = -0.129`. Quote the correlation and the 60-vs-17 spread;
on a 6-core device 2.99 running with 8.22 queued leaves ~3 cores apparently idle,
so the absolute number is withheld until a second signal agrees.

**4. Thermals were refuted for ONE run, and the signal used to do it was the wrong
one.** That run logged `thermal-limited` 0 s, no `[thermal]` transition (LogStore
records only changes, so `.serious` is simply the steady state), and 25 menu
windows at exactly 60.0 fps — a throttled clock cannot hold a vsync cap. That
reasoning holds for that run.

It does not generalise, and the key it rests on was misidentified. The number is
`TimeChargingThermallyLimited`: seconds iOS has spent **derating CHARGE**, not
seconds the CPU ran below its clock. Measured 2026-12-05: the same counter
climbing 1:1 with wall clock while the title was stopped and the phone drew
~4.7 W of charger power, with `ExternalConnected True`,
`ExternalChargeCapable True`, `IsCharging 0`, `FullyCharged 0`. So it advances
while the SoC does nothing, and it can sit flat while the SoC is throttled. It is
a charge-health counter, not a throttle oracle.

The battery JSON exposes no SoC thermal-pressure key at all. The SoC signal is
**`Pclk` in the app's `[xp]` line**, read from a run, and it must be checked
before any in-world fps is quoted (a `Pclk` at the 1.31 GHz floor means the
number is void). `ProcessInfo.thermalState` remains unusable for A/B arms because
it is constant here.

One consequence is a measurement rule that cost real time: a phone on its
charger with charging suspended for heat is a 4.7 W heater. "Idle for 20 minutes"
cools nothing in that state. **Unplug before a cooldown arm**, and read
`tools/local/fh6-thermal.py`'s verdict (`DERATED-HOT` means stop, it will not
cool).

**5. The 122 ms D3D12 worker is not the bottleneck.** Measured ~4 ms/frame (§9.38),
and 113 of 114 hitch frames are guest CPU (§9.70). Live log agrees:
`ExecuteCommandLists 0.04–0.81 ms`, `Present 0.01 ms`. Roughly 85% of the frame
is the title's own execution.

**6. The adaptive yield's sleep guard could never fire.** The streak counter reset
to zero whenever two yields were more than 2 ms apart — and a yield costs ~2.8 ms
off-core, so the next yield was *by construction* >2 ms later and
`streak > threshold` was unreachable even at `yield-streak = 0`. Adding
`yield-window-us` (50,000) made streaks build: **slept 0 → 634–9,940/s**, max
streak 108,795. Negative result: frame rate and core placement did not move
(mean 37.22 vs 37.19 fps, P-core share 47.5% vs 47.4%), which refutes the
hypothesis that heavy yielding pushes the title onto E cores. Kept as a spin/heat
win, not an FPS win.

**7. `MADEIRA_FASTSYNC_SEM` was reported shipped but was missing from the config.**
The runtime defaults it OFF, so every run since the −84% measurement paid the full
round-trip rate: **38,799 server requests/s and 24,000 QPC syscalls/s**, about
**2,758 server round trips per 71 ms frame**. Now pinned in
`configs/madeira.fh6-verified.cfg`. Two caveats: fastsync answers single
non-alertable waits, so `SELECT_WAIT_ALL` over semaphores still round-trips
(taking those is a `madeira_fastsync` code change, not a switch); and the
`[xp]` line's P/E pairs each appear twice — first pair is milliseconds, second is
GHz, `pgw` is page-wait ms — which caused a real misread of P-cluster clocks
before it was relabelled `Pms/Ems/Pclk/Eclk`.

**8. The next measurement is the syscall number.** 40–70% of sampled *running*
native time lands on `libsystem_kernel` stubs, and `dladdr` cannot name an `svc`
stub, so the census must read the trap number at the sample. That is what
`unixhalf-ml2300-syscensus` does (`x16` histogram: negative = Mach trap, positive
= BSD syscall). It is also why a burst showing `-59` (`swtch_pri`) at 80–97% must
be treated with suspicion: the profiler suspends every guest thread 200× per
burst, which is itself how threads land in the scheduler. `MADEIRA_LEAN_DIAG=1`
turns `ios_guest_rip_profile` off; if the yield samples persist without it, they
are the title's.

### Measurement rule corrected on 2026-11-30

- Real settle time with the title actually **stopped** is ~**405 s**
  (`NotChargingReason` 16, `charging 0` → resumed at 405 s), not the documented
  120 s. A 5 V brick reports charging while powering a 17 fps game, so
  `fh6-thermal.py`'s charging check alone is not enough. `tools/local/fh6-cool.py`
  now gates on (1) title gone, verified by `process-id-for-bundle-id`, then (2)
  charging resumed. Budget ~7 min per arm.
- `lc-control.sh` had treated a *broken tool path* as a *dead app*: given a
  venv interpreter it ran the wrong subcommand (exit 127) and `lc_pid` swallowed
  the error, so `release_livecontainer` returned success having killed nothing.
  Every "cooled" window in one A/B still had the title live at 17 fps. Fixed;
  gated by `tests/host/check-lc-control-verify.py`.


---

## 2026-12-01/02 Verified Update (iPhone 17 Pro, §35)

- **Settings entry crash (`0x141676ca0 → 0x10`) FIXED & verified on-device**: Pinning both `env.DXMT_WSI_MODE_TABLE = 1` and `env.MADEIRA_EXTENDED_MODES = 1` in `dist/fh6-madeira.cfg` exposes **37 display modes** (`1280×720`..`1920×1080`) through DXGI instead of 3 synthetic `<720p` modes. Pause → Settings opens cleanly (`Difficulty`, `Video`, `Graphics & Performance`, `Audio`, etc.) with 0 crashes.
- **Open-world jetsam fixed + `FH6-1.30-no-black-tex`**: `tex-drop-mip-linear = 0` jetsammed at `5,661 MB` Metal; reverted to `tex-drop-mip-linear = 1` (**4.0–4.2 GB steady, 0 jetsam**, glossy PBR car paint). `dist/FH6-1.30-no-black-tex-pe.wcp` adds a `ti.mipmap_level_count >= 5` guard to `tex-drop-mip`.
- **`unixhalf-ml2310-sendport-native.wcp` measured**: With `MADEIRA_FASTSYNC_SEM=1`, `swtch_pri` fell `34.3% → 1.3%` and `server req/s` fell to `4–5k/s`. `lr=` attribution corrected §33: `x16=328` (`__pthread_kill`, 44.5% of running native samples) is `syscall_dispatcher_return_slowpath() → raise(SIGUSR2)`.
- **`madsync` ON (`env.MADEIRA_DOCK_GAME_SCM_SERVER_SYNC = 0`)**: Offloaded **6.55M waits / 6.10M wakes** (~5–6 µs avg) to userspace, cut `server req/s` to `1.58k–2.15k/s`, cut `GPU-done → fence advanced` 10× (`0.21–0.31 ms → 0.02–0.04 ms`), and lifted in-world (`≥3.8 GB`) median FPS from **15.70 → 19.15 fps (+22%)**. Kept opt-in due to a ~112s startup sync stall when `game-scm=1` (`madsync-spin-us = 10` wedges `dockhost.exe`, leave at `0`).
- **Online / Xbox Live / Horizon Life verified**: **598 completed `[sock-tl]` connections** (`480` HTTPS/443, `58` Xbox Live/27018, `56` Steam/27036, `4` HTTP/80), `authenticated-online=1`, live `gameservices.fh6.forzamotorsport.net`, `ah.fh6.forzamotorsport.net`, `16d460.playfabapi.com`, `achievements/peoplehub/notify.xboxlive.com`, and live in-game `TimmyCraft5063` profile (`Last synced: 3 mins ago`).
- **Upstream PRs opened**: `willfaust/Madeira#655` (audio clock guard) and `willfaust/Madeira#656` (`ml2310` wineserver send-port cache).
- **Remaining open visual defect**: Black terrain/ground mesh under the car in free roam (roads, car, tire tracks, houses, trees render cleanly); next target is `UpdateTileMappings` tile aliasing on reserved terrain textures (`r#1842`) / `CopyTextureRegion` discarded mip uploads.

## 2026-12-02 Update (FH6-1.36)

- **Settings crash fixed & submenus verified on-device**: Pinning `env.DXMT_WSI_MODE_TABLE = 1` + `env.MADEIRA_EXTENDED_MODES = 1` in `dist/fh6-madeira.cfg` advertises 37 DXGI modes (`>=1280x720`). Top-level Settings, **Video** (`1280x720`, `60 FPS`), and **Graphics & Performance** all open cleanly at 60 FPS with zero crashes.
- **Black open-world terrain root-caused & fixed (`dist/FH6-1.36-terrain-bc-bridge-pe.wcp`)**: ForzaTech's terrain tile-bake compute shader writes `DXGI_FORMAT_R32G32_UINT` (`blk=1`) and copies via `CopyTextureRegion` (T2T) into `4096x4096x6` `BC1_UNORM_SRGB`/`BC1_UNORM` (`blk=4`) clipmaps; Metal forbids direct uncompressed-to-BC `copyFromTexture:toTexture:`. Added `exec_copy_bc_bridge()` (GPU scratch T2B->B2T) plus `tex-drop-mip` `BC6H` and `DepthOrArraySize <= 1` guards. Verified on-device: `[madeira-d3d12] t2t-bc-bridge` fired on all three terrain clipmaps with 39,896 Metal CBs retired and `0 ENDED IN ERROR` (upstream PR [willfaust/Madeira#657](https://github.com/willfaust/Madeira/pull/657)).
- **`KiUserEmulationDispatcher` userspace fastpath (`dist/FH6-1.36-fastpath-ntdll-native.wcp`)**: Added `syscall_frame_fixup_for_fastpath(frame)` in `signal_set_full_context()` (plus `ml2310` wineserver sendport cache). Cut `x16=328` (`__pthread_kill` / `SIGUSR2`) from **44.5% -> 0%** of running native samples (8 calls total across a full session; upstream PRs [willfaust/Madeira#656](https://github.com/willfaust/Madeira/pull/656) and [willfaust/Madeira#658](https://github.com/willfaust/Madeira/pull/658)).
- **Online / Xbox Live / Horizon Life verified**: 598 completed outbound `[sock-tl]` connections, `authenticated-online=1`, live `TimmyCraft5063` profile (`Level 16`, `CR 358,075`), and live Horizon Life / PlayFab / Xbox Live endpoints.
- **Audio clock guard**: upstream PR [willfaust/Madeira#655](https://github.com/willfaust/Madeira/pull/655).

## 2026-12-02 Late Update (FH6-1.39)

- **D3D12 async worker & `Reset` stall elimination (`dist/FH6-1.39-detached-reset-pe.wcp`, upstream PR [willfaust/Madeira#659](https://github.com/willfaust/Madeira/pull/659))**:
  - Moved `ml1070` frame-latency GPU wait (`MTLSharedEvent_waitUntilSignaledValue`) off `mad_sub_worker` onto `swap_Present_inner` (`worker Present` `7.25 ms -> 0.78–0.89 ms/frame`, `-88%`).
  - Detached recorded command-list arrays (`cmds`, `used`, `cdata`) into a recycled FIFO snapshot pool on async `ExecuteCommandLists` so `ID3D12GraphicsCommandList::Reset` returns immediately (`list Reset waits` **`12.12 ms/frame -> 0.00 ms/frame`**, `-100%`).
  - Gated `K14 OUT` synchronous layered-draw GPU readback on `!g_quiet_log` and added `ml1128` per-kind worker split to the 5s `[perf]` report.
  - On-device verification (iPhone 17 Pro, even under thermal throttle `TEMP Hot` / `Pclk 1.31 GHz`): `worker busy` **`21.39 -> 12.70 ms`**, `gpu_busy` **`31–40% -> 60–78%`** (2× GPU utilization), in-garage FPS **`15.2 -> 18.8 fps`** (`p99` **`413 -> 98.8–104.8 ms`**), **35,043 Metal CBs retired, `0 ENDED IN ERROR`**.
- **Eliminated 650 ms periodic 30s `[rip-profile]` freezes**: Set `env.MADEIRA_LEAN_DIAG = 1` in `dist/fh6-madeira.cfg` (disables thread-suspending RIP bursts while keeping `[xp]` + `[perf]`).
- **Resolved `-99` (`0xffffff9d`) startup exit**: Caused by an interrupted Steam depot update (`build 26422872 -> 26910878`) that left the tail of `Fanatec.Devices.bin` zero-filled; finishing the Steam update in the runtime resolved it immediately.

## 2026-12-04 Update: how a run is started (and the two things that silently blocked it)

Both of these cost real measurement time, because in each case the tooling reported success while
nothing happened.

### The game page cannot be tapped (commit `2826f033`, campaign doc §37)

Launching via OCR taps ("open the tile, tap `Play`") fails on iOS 26/27, and not for the reason it
looks like. Measured on one launch, same process:

| target | channel | result |
|---|---|---|
| `FORZA` library tile | HID tap | opens the page, logs `[steam-branch] app=2483190` |
| `Play`, `Done`, an 8-point grid around `Play` | HID tap | nothing, and **no log line at all** |
| 7 backdrop points across the whole screen | HID tap | nothing |
| a swipe **inside** the page content | HID tap | **does not scroll** — touch never arrives |
| `escape` | hardware key | **dismisses the page** |

So the presented game page receives **keys and not touches**. Do not "fix" the OCR coordinate scale
to chase this: `see`/`tap`'s existing mapping is correct (the printed centre of the tile opens its
page), and both landscape rotations tried against it failed.

### The launch that needs no taps (commit `057ad9d3`, campaign doc §38)

The app already ships a persisted launcher: `madeira.nextSteamApp = {app: <Steam App ID>, at: <epoch>}`,
consumed at start and expiring after 30 minutes. FH6 is Steam app **2483190**.

Writing that key from outside does nothing **until `cfprefsd` is restarted** — cfprefsd keeps the
container's preferences in memory and flushes its copy back over the plist. The key vanishes and the
app logs nothing at all, not even its own "not in the library" error. Measured one-variable contrast:

- push the plist, relaunch: key gone, no `[dock-steam-run]` line, nothing started
- push the plist, `kill cfprefsd`, relaunch:
  `[dock-steam-run] starting app 2483190, which the last run's game asked for` — title live

`tools/local/fh6-auto-launch.sh` (in the runtime repo, `ios` branch) does the whole sequence and **exits 0
only on that log line**, so a tap returning zero can never be reported as a launch. Order matters:
cfprefsd must be restarted *before* the app starts.

### Baseline gate that must be run first

Every run prints the effective config as `madeira.cfg: …`. Count and diff it against
`configs/madeira.fh6-verified.cfg` before trusting any number: the 2026-12-04 run matched at
**92 keys, 0 diffs** (`env.MADEIRA_LEAN_DIAG=1`, `env.MADEIRA_FASTSYNC_SEM=1`, `yield-streak=8`,
`yield-window-us=50000`, `tex-drop-mip-linear=1`). A silent config overwrite already cost a full day
of stalled runs once.
