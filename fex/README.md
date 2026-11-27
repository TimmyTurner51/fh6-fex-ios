# iOS FEX patches

`fh6-wine-fex/fex/` patches are against FEX 2610 as a Windows ARM64EC module.
They do not apply to Madeira's FEX 2607 iOS fork, and several are specific to
Windows:

- the L1 grow recommit fixes `VirtualFree(MEM_DECOMMIT)` on Windows; the iOS
  allocator uses `madvise`, so the grown range is still writable;
- the invalidation-tracker work duplicates Madeira's 16 KB host-page SMC traps;
- the JIT/code-buffer work depends on FEX 2610's shared code-buffer manager.

## 0001: the fh6-fex iOS body

`0001-fh6-live-code-buffers-stub-pools-smc-trampolines.patch` is the
self-contained iOS work that the shipped module is built from. It applies on
top of [willfaust/FEX](https://github.com/willfaust/FEX) `ios-port-2607`
(the commit Madeira's `FEX` submodule pins, `f199ce479`):

```sh
git checkout f199ce479
git apply 0001-fh6-live-code-buffers-stub-pools-smc-trampolines.patch
```

What it contains, briefly:

- **16 KB host-page SMC traps with a real dispatch trampoline** (LL/SC +
  store-log re-dispatch): when guest code rewrites a page the runtime already
  translated, the rewrite is caught on the host write and the affected blocks
  are invalidated and recompiled — the property that keeps Forza Horizon 6's
  self-modifying loader honest. Batched, epoch-guarded `EraseMappingsOnly`
  plus a `TryReuseAfterSMC` stash restore reuse the stale copy when the guest
  bytes come back.
- **Stub pools**: rewritten trampoline stubs are carved into rotating slots in
  4 MB arenas (`FEX_MAX_POOL_ARENAS` budgets them) so stub churn stops growing
  the CodeBuffer and wiping the translation cache.
- **Chained code-buffer growth** (16 → 32 → 64 → 128 MB) with a 32 MB
  per-generation ceiling, so one hot thread cannot hold a quarter of all code
  space (the ml1318 tail census).
- **CRC/epoch-tagged block entries** with CRC-validating L3 lookups under
  async invalidation.
- **Arm64EC debug registers (fh6-fex 0002's portable half)** and
  writable-range-gated checks, plus the plain-arm64 `clang.fpmath=soft`
  floating-point helper world for the shared artifact.

The same commit is on the `fh6-ports` branch of the FEX fork, so the patch is
a mirror for anyone building from a plain 2607 checkout. More patches land
here when a fix is found the 2607 base lacks: name them
`NNNN-short-description.patch`, rebase on the pin, apply after
Madeira's `build/fex-patches/apply.sh`, and document them here.
