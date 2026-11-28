# wine/ -- patches for the Wine tree that builds the ucrtbase/ntdll WCPs

These are generic (no title-specific code). Each was measured on device with the
`[xp-api-top]` sampler before and after; numbers are in the campaign doc.

| patch | what it changes | measured |
|---|---|---|
| `0003-msvcrt-word-at-a-time-strlen.patch` | word-at-a-time `strlen`/`strnlen`/`strchr`/`strcat` for AArch64/ARM64EC | `ucrtbase` CPU share 50% -> 16%, `memcmp` 14.5% -> 2.7% |
| `0004-msvcrt-ascii-ctype-fastpath.patch` | `_tolower_l`/`_toupper_l` map ASCII before the locale lookup | `ucrtbase!tolower` 71,014 -> 16,225 samples/s |
| `0005-ntdll-sync-lean-default.patch` | `ios_sync_lean` defaults TRUE (SRW history ring + WaitOnAddress counters off); `MADEIRA_SRW_RING=1` restores them | SRW ring leaves the sampled top list |
| `0006-msvcrt-strtoui64-ascii-fold.patch` | `_strtoui64_l` folds case inline instead of one `_tolower_l` call per character | symbol disappears from the sampled profile |

Build: apply with `git apply` in the Wine tree, rebuild `dlls/ucrtbase/all` and/or
`dlls/ntdll/arm64ec-windows/ntdll.dll`, package with `tools/make-wcp.sh`.
