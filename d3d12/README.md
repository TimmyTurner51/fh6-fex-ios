# d3d12/ -- generic D3D12 layer changes (no title-specific code)

`d3d12-layer-changes.patch` applies to the Madeira D3D12 PE layer source
(`madeira-d3d12/src/pe/madeira_d3d12.c`) and only adds measurement and one scheduling
fix. It is carried here because **Madeira stays stock**; the layer ships as a WCP.

* `ml1406` per-frame autopsy: for any frame over `autopsy-ms` (default 60), one line --
  commands, draws, command buffers, barriers, fence waits/updates, residency
  adds/removes, typed-view copies. Bounded: 8 lines a run, 10 s apart.
* `ml1410`/`ml1413` commit timing with the **true** payload and the set's member count.
  This is what proved the commit cost tracks the resident set, not the payload
  (a 2 MB commit cost 57.9 ms at 748 members).
* `ml1411`/`ml1412`/`ml1414` commit spreading and the `residency-commit-ms` rate limit
  (default 120; 0 restores one commit per command buffer).

Build: `build/madeira-d3d12/build-pe.sh` in a Madeira checkout, then package the DLLs as
a `*-pe.wcp`. Import through Madeira's WCP importer.

Known limitation: Madeira's `system32/d3d12.dll` is a symlink into the **wine** half, so a
D3D12 WCP imports and shows `enabled: true` but is not what loads (campaign doc 9.37).
Until Madeira's import/rotation covers D3D12, the built DLL has to be placed where the
wine half's copy lives.
