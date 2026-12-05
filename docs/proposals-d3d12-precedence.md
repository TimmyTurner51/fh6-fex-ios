# Proposed runtime change: D3D12/Wine component precedence (one file, no Wine/FEX/D3D source)

Status: **proposal only** -- not applied. The runtime is stock.

## The defect (evidence)

The runtime's WCP importer accepts a D3D12/Wine package correctly
(`app/Madeira/WCPComponents.swift:352-368` files any package with `wine`/`proton`/plain
DLLs as `.wine`), and `madeira_apply_wcp_components()` links every enabled component's
`layout` entries into the prefix (`app/Madeira/WineProcessBridge.m:910-950`). A package
therefore imports, shows `enabled: true`, and creates its links.

But the links are created in `state.json` order and each one **overwrites** the previous
target for the same `dest`. The wine-half package also ships `d3d12.dll`, so it wins
whenever it is processed after the D3D12 package. Measured consequence (campaign doc
9.37): `drive_c/windows/system32/d3d12.dll` resolved to
`Components/madeira-wine-wine/files/lib/wine/arm64ec-windows/d3d12.dll`, banner
`madeira-d3d12 M2 Nov 26 2026 10:33:59`, while the enabled `ml1406-autopsy-pe-wine`
package had `enabled: true` and its links created. Every D3D12 package imported in that
session was inert.

## Proposed change (single function)

In `madeira_apply_wcp_components()`, keep a `NSMutableSet` of `dest`s claimed in this
pass and, when a `dest` is already claimed by a different enabled component, **skip it
instead of overwriting** -- i.e. first enabled component wins per file. To make the
outcome deterministic and useful, process components in a fixed precedence order:

1. `builtin`  (ntdll, ucrtbase and friends -- never shadowed by the wine half)
2. `wine` packages that are *not* the base wine half (i.e. a package whose id is not the
   base `*-wine-wine` component)
3. the base wine half last

That is a ~20-line change: order the loop, add a claimed-set, log
`[wcp] %@ keeps %@ from %@` for every skipped duplicate so the rotation is visible in
the log rather than silent.

## Why this is the right layer for it

* It is import/rotation policy, which is the part of the runtime you asked to keep.
* It touches no Wine, FEX or D3D source; it only decides which already-built package's
  DLL the prefix links against.
* Rotation falls out naturally: enabling a different D3D12 package changes the winner.

## How it would be verified (same loop as the rest)

1. Enable `ml1406-autopsy-pe-wine`, launch, read the `[madeira-d3d12] device created:`
   banner -- it must say the package's build date instead of the wine half's.
2. Run `tools/dev-run-fh6.sh` and confirm `ml1406 autopsy` / `ml1410` lines appear
   (they only exist in the package's layer).
3. Rotate back to stock by disabling the package; the banner must return to the wine
   half's and the log must say which component won.
