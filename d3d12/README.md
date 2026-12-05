# d3d12/ -- generic D3D12 layer, shipped as a .wcp (never by editing the runtime)

`d3d12-layer-changes.patch` applies to the layer source in the runtime checkout
(`madeira-d3d12/src/pe/madeira_d3d12.c`). It only adds measurement and one scheduling
fix, and it carries no title-specific code:

* **ml1406** per-frame autopsy -- for any frame over `autopsy-ms` (default 60 ms), one
  line saying what that frame submitted: commands, draws, command buffers, barriers,
  fence waits/updates, residency adds/removes, typed-view copies. Bounded: 8 lines a
  run, 10 s apart.
* **ml1410 / ml1413** commit timing with the **true** payload and the set's member
  count. This is what proved commit cost tracks the resident set, not the payload
  (a 2 MB commit cost 57.9 ms at 748 members; `docs/forza-horizon-6-ios.md` 9.41).
* **ml1411 / ml1412 / ml1414** commit spreading and the `residency-commit-ms` rate
  limit (default 120; `0` restores one commit per command buffer).

## Build and package (the runtime stays stock)

The apply is transient -- it is reverted immediately after the build, so the checkout
is clean afterwards. This is the same shape as the wine patches under `wine/`.

```bash
# 1. apply, build, revert
cd /path/to/Madeira
git apply /path/to/fh6-fex-ios/d3d12/d3d12-layer-changes.patch
export PATH="$PWD/toolchains/llvm-mingw-20260421-ucrt-macos-universal/bin:$PATH"
./build/madeira-d3d12/build-pe.sh
git checkout -- madeira-d3d12/src/pe/madeira_d3d12.c

# 2. stage the built DLLs beside this README, then package
cp build/madeira-d3d12/out-pe/{d3d12.dll,d3d12core.dll,madeira_d3d12.dll} \
   /path/to/fh6-fex-ios/d3d12/build/
cd /path/to/fh6-fex-ios
./tools/make-d3d12-wcp.sh d3d12-<tag> d3d12/build
# -> dist/d3d12-<tag>-pe.wcp        (type Wine: d3d12 / d3d12core / madeira_d3d12)
# -> dist/d3d12-<tag>-dxil-native.wcp  when bin/libmadeira_ir_unix.dylib is present+signed
```

Verify the package actually carries the patch before importing:

```bash
zstd -dqc dist/d3d12-<tag>-pe.wcp | tar -xOf - files/lib/wine/arm64ec-windows/d3d12.dll \
  | LC_ALL=C grep -ac "ml1406 autopsy"      # must print 1
```

## Installing on device

Import through the runtime's WCP importer (it files `type: Wine` packages against
`${sysarm64ec}`). Rotation caveat: the prefix's `system32/d3d12.dll` is re-linked from
the wine half at every session start, so a D3D12 package can lose to it -- see
`docs/proposals-d3d12-precedence.md`. Until that precedence change lands, also place the
built DLLs where the wine half's copy lives (the component directory of the enabled
`*-wine-wine` package) so the layer is what actually loads; the banner
`madeira-d3d12 M2 <date>` in the log tells you which one won.
