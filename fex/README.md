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

## 0002: retain pooled stubs across a code-buffer rollover (A/B, off by default)

Applies **after** 0001, on the same `f199ce479` pin:

```sh
git apply 0001-fh6-live-code-buffers-stub-pools-smc-trampolines.patch
git apply 0002-retain-pooled-stubs-across-rollover.patch
```

**Why.** Doc 9.61: a rollover does not clear the old map, it *abandons* it — the new
generation's `CodeBuffer` constructs a brand-new empty `GuestToHostMap`, and
`ChangeGuestToHostMapping` only repoints `Shared`. So every translation dies with the
generation, including pooled stubs whose host code sits in arenas that are still mapped
and only freed in `~GuestToHostMap()`. Doc 9.60 measures compiling as the strongest
independent predictor of a slow window (partial correlation −0.85…−0.89 with draws held
fixed), and doc 9.62 sizes the recoverable excess at 20–45 % of all compile work.

**What it does.** `GuestToHostMap::AdoptPooledStubsFrom` moves the slot sets, their
block entries and *ownership of the arenas* from the outgoing map to the new one.
Only pooled stubs migrate: `LoadIntoPoolSlot`'s relocation whitelist already proves
they hold no code-buffer-relative host pointers (named symbol literals, context-scoped
`NAMED_THUNK_MOVE` thunks, guest-RIP values confined to the block, CRC constants).
An ordinary block can reference its own code buffer and must not migrate.

**It is bounded, and 9.68 is why.** The first version adopted the entire live set. On
device that froze the game: `FEX_POOL_RETAIN=0` presented 6603 frames with zero
`[jit-pool] EXHAUSTED`, `FEX_POOL_RETAIN=1` presented **10** and spent the image pool
(`tail CAP: refusing`). An adopted arena is never returned to region C — that is what
makes it worth keeping — and the image loader carves from the same region. So the patch
now adopts at most `GetRetainArenaBudget()` arenas (`FEX_POOL_RETAIN_ARENAS`, default
**16 = 64 MB**), always the *newest* ones, and declines when the budget is spent. The
arenas it does not adopt stay owned by the source map and its destructor frees them
exactly as before — the budget costs no new free path, no eviction and no locking.

Five details are load-bearing and must not be "simplified":

- **Arena ownership moves with the entries.** If it did not, the outgoing map's
  destructor would `VirtualFree` arenas the new generation is executing from.
- **Only the adopted prefix leaves the source** — `erase(begin(), begin() + First)`,
  never `clear()`. `clear()` is the 9.68 bug: it adopts everything, frees nothing, and
  region C never gets the space back.
- **The newest arenas are adopted**, `First = Candidates - Adopt`. A prefix keeps cold
  code and throws away the hot window.
- **`BlockLinks` are not moved.** They are allocated from the outgoing map's PMR arena
  and would dangle. A pooled stub is an entry point found via the lookup cache, so it
  needs no inbound links.
- **The live-arena counter is untouched.** The arenas never stopped being live; only
  their owner changed.

**It is a switch, not a default.** `FEX_POOL_RETAIN=1` enables it (env blocks in `.wcp`
packages are inert — set it in the guest container's `madeira.cfg`). Off, the patch is
inert: the call site is skipped and no new log line is printed, so an unmodified run's
log is byte-identical to today's.

**The one-run test that falsifies it** (doc 9.61/9.62, sharpened by 9.68/9.69), all from
one log: `[pool-retain] enabled=1 adopted=N arenas=A budget=B` with `A <= B` throughout,
**no** `[jit-pool] EXHAUSTED` lines, `presents` climbing as in 9.67's control arm,
`real_compiles` per window below the same run at `FEX_POOL_RETAIN=0`, the fresh-slot
fraction below 1.00, and the arena count no longer climbing. `adopted=0` means the
migration never fired. `A > B` means the bound is not being enforced. Pool exhaustion
anyway means 64 MB is still too much for this image set — lower the budget.

**Verified here:** applies cleanly on a fresh `f199ce479` clone after 0001; both touched
translation units compile with `-fsyntax-only` in *both* configurations
(`FEX_IOS_HOST=1` and the non-iOS default), so upstream builds are unaffected.
`check-retention-patch.py` pins 27 invariants across two modes; the three mutants that
matter (whole-set adoption, unbounded budget, oldest-first) each fail one named check.
**Not verified:** no run has executed the bounded code — it is a hypothesis with a
falsifiable test, not a measured fix.
