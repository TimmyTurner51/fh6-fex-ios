# Open issue: the stock (reverted) Madeira build cannot launch the dock (2026-11-28 13:5x)

Madeira was reverted to stock (0 tracked changes, wine/FEX submodules clean, bundle and
dist restored) and a fresh IPA was built and installed. Since then the game does not
start: the Dock reports "Madeira Dock exited before a game window appeared".

## Ruled out by rotation/config, one variable at a time

| suspicion | test | result |
|---|---|---|
| my FEX component (`ml1401-guardpage-fex`) | disabled it | dock still fails |
| stale builtin/wine overrides (ucrtbase, ntdll, ml130x, ml1406) | disabled every `builtin` and `pe-wine` except the base wine half | dock still fails |
| stale UnixHalf (`ml336-irmix`, `libntdll_unix.dylib`) | disabled it, app falls back to its bundled half | dock still fails |
| JIT not attached | log shows `[jit-debugger] attached=1`, `JIT pool overridden to 896MB`, `Allocating 896MB JIT pool via debugger` | not the cause |
| `MADEIRA_X64_IMAGE_NOCOPY=1` (dockhost mapped "without a pool copy ... runs it at the PE VA") | set it to 0 in the guest cfg | dock still fails |

## The failure signature that remains

```
[13:51:51] [dock-report] session-authenticated-online=1      <- Steam client auth OK
[13:51:56] [dock-offline] Valve's client can log this account on offline: saved
E F0 NoExec instruction in entry block: 70453EE737
E F0 [iOS-noexec] status=NOEXEC BlockEntry=0x70453ee737 GuestRIP=0x70453ee737 repeat=1
[Wine child thread] child exited with code -1073741819
```

`BlockEntry == GuestRIP == 0x70453ee737`, an address that is not instruction-aligned, so
execution landed mid-instruction in a page marked non-executable. It happens after the
dock host has authenticated, i.e. when the game process is being brought up.

## What this implies

The dock path ran fine in the builds made earlier in this session, which differed from
this one only by the app-side edits that were then reverted (wineserver `fd_ios.c`, the
layer instrumentation) plus whatever the revert changed in the app build. So one of those
edits -- or a build-configuration difference -- is load-bearing for the dock launch on
this device, and reverting it removed that.

Options, needing a decision:
1. Find the minimum app-side change that the dock needs and carry it as a proper PR
   (import/rotation work is already sanctioned; anything else needs sign-off).
2. Reinstall a known-good app build/tag on the device and keep the WCP loop there.
3. Treat the device as needing a fresh prefix/install by hand.
