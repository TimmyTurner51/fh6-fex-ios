# Docs index

Read in this order. `CURRENT-STATE.md` is normative; the rest is evidence.

| file | what it is |
|---|---|
| `CURRENT-STATE.md` | **Start here.** The verified stack, the load-bearing config keys, the five log lines that prove a run, and the invariants. |
| `forza-horizon-6-ios.md` | The campaign log (§1 – §9.47). Numbered sections, chronological. Cite section numbers, not "the doc". |
| `fh6-madeira.cfg` | Global `madeira.cfg` recommendation. |
| `fh6-game.cfg` | The game's own config. `exe-window-mb = 256` lives here and is load-bearing. |
| `noexec-dock-after-stock-rebuild.md` | The original `0x70453ee737` issue as filed. §9.47 is its resolution. |
| `proposals-d3d12-precedence.md` | Proposal for component precedence. Not implemented. |
| `evidence/` | Screenshots referenced by the log. |

## Naming

- **`FH6-iOS-<n>`** — a released configuration (a set of packages + config).
  Never re-use a number; never move a published asset.
- **`ml<number>-<slug>`** — a single instrumented or experimental package built
  from FEX/Wine commit `ml<number>`. `ml` packages are *components*, not
  releases: they can appear in a released configuration (for example
  `ml1341-smccrc` inside `FH6-iOS-1.9`) but they are never the thing a user is
  told to install on their own.
- `dist/` is git-ignored. Released assets live on the GitHub release; everything
  else in `dist/` is scratch and may be deleted. Do not leave a package that a
  release depends on only in `dist/`.

## Release history

| release | assets | status |
|---|---|---|
| `FH6-iOS-1.0` | `FH6-iOS-fex.wcp`, `FH6-iOS-ntdll.wcp` | superseded. Booted only with the guard code that was later lost. |
| `FH6-iOS-1.5` | `FH6-iOS-1.5-fex.wcp` | superseded. Crashed at the trampoline. |
| `FH6-iOS-1.6` | *none* | built, never released. |
| `FH6-iOS-1.7` | `FH6-iOS-1.7-fex.wcp` | superseded. Crashed at the trampoline; the dynamic L1 cache in it is still part of the stack. |
| `FH6-iOS-1.8` | `FH6-iOS-1.8-builtin.wcp` | superseded. Fixes the x64→EC thunk wall; its builtin is the base of 1.9. |
| `FH6-iOS-1.9` | `ml1341-smccrc-fex.wcp`, `ml1338-compilstorm-fex.wcp` | FEX-only asset set: the 0-fps SMC CRC fix. Still the right FEX. Could not boot on its own because of the 192 MB window. |
| `FH6-iOS-2.0` | complete four-package stack + both cfgs | **first configuration that boots and plays.** See `CURRENT-STATE.md`. |

Releases 1.0 – 1.9 were published before this index existed, so several of them
are partial: 1.7/1.8/1.9 shipped only the package that changed, and the D3D12 and
UnixHalf components the stack needs were never attached to anything. `2.0` closes
that: one release, every asset the verified stack needs, no component left
recoverable only from a git-ignored `dist/`.
