# iOS FEX patches

`fh6-wine-fex/fex/` patches are against FEX 2610 as a Windows ARM64EC module.
They do not apply to Madeira's FEX 2607 iOS fork, and several are specific to
Windows:

- the L1 grow recommit fixes `VirtualFree(MEM_DECOMMIT)` on Windows; the iOS
  allocator uses `madvise`, so the grown range is still writable;
- the invalidation-tracker work duplicates Madeira's 16 KB host-page SMC traps;
- the JIT/code-buffer work depends on FEX 2610's shared code-buffer manager.

Add a patch here only when it is rebased on Madeira's FEX pin, applies after
`build/fex-patches/apply.sh`, and fixes a failure reproduced on Madeira iOS.
Name it `NNNN-short-description.patch` and document it in the README table.
