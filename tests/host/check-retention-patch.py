#!/usr/bin/env python3
"""Pin the load-bearing invariants of 0002 (retain pooled stubs across a rollover).

Doc 9.61/9.62: a code-buffer rollover abandons the old GuestToHostMap, so every
translation dies with the generation even though pooled stubs live in arenas that are
still mapped. 0002 hands those stubs to the new generation. Three properties make that
safe, and each one is a single line that a well-meaning cleanup would delete:

1. **Arena ownership moves with the entries.** Without the transfer the outgoing map
   frees arenas the new generation is executing from. Removing `Src.OwnedPoolArenas.clear()`
   turns a working build into a use-after-free that may not fault for minutes.
2. **BlockLinks are NOT moved.** They come from the outgoing map's PMR arena, so
   copying them dangles. A pooled stub needs no inbound links; it is found via the
   lookup cache.
3. **The live-arena counter is untouched.** The arenas never stopped being live, only
   their owner changed, so decrementing here would corrupt the budget and eventually
   make AddPoolArena refuse a genuine request.

Plus the two properties that make it an A/B rather than a rewrite: it is default-off
behind FEX_POOL_RETAIN, and the call site is iOS-gated so upstream builds are unchanged.

Validates the applied source if present, else the patch post-image, so it works both in
this repo (patch only) and in a FEX checkout with 0001+0002 applied.
"""
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
patch = root / "fex/0002-retain-pooled-stubs-across-rollover.patch"
header = root / "FEXCore/Source/Interface/Core/LookupCache.h"
core = root / "FEXCore/Source/Interface/Core/Core.cpp"

failures = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + (f" -- {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(name)


def patch_added_lines(text):
    """Only the '+' side of the diff: the code the patch actually introduces."""
    out = []
    for line in text.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            out.append(line[1:])
    return "\n".join(out)


if patch.exists():
    raw = patch.read_text()
    added = patch_added_lines(raw)
    src = "patch"
elif header.exists() and core.exists():
    added = header.read_text() + "\n" + core.read_text()
    src = "applied source"
else:
    print("no patch and no applied source; cannot verify")
    raise SystemExit(1)

print(f"verifying: {src}")
check("the patch introduces code at all", "AdoptPooledStubsFrom" in added, added[:200])

# --- 1. arena ownership transfers ---------------------------------------
check("arena ownership is transferred out of the source map",
      "Src.OwnedPoolArenas.clear()" in added, added[-400:])
check("and the adopted arenas are owned by the new map",
      "OwnedPoolArenas.push_back" in added, added[-400:])

# --- 2. BlockLinks are not migrated -------------------------------------
# The added code must never insert into or read the source's BlockLinks.
check("BlockLinks are not migrated",
      "BlockLinks" not in added.replace("BlockLinks are deliberately NOT moved", ""),
      "the added code references BlockLinks, which lives in the source map's PMR arena")

# --- 2b. the SMC stash is not migrated ----------------------------------
# Stash holds BlockEntries StashBlock() moved out of BlockList on an SMC
# invalidation. Their HostCode may point into the outgoing code buffer, and the
# new map starts with an empty Stash, so leaving them behind is what makes them
# correctly unreachable. Copying Stash would resurrect stale host pointers.
check("the SMC stash is not migrated",
      "Stash" not in added,
      "the added code references Stash; stashed entries can hold outgoing-code-buffer HostCode")

# --- 3. the live-arena counter is untouched -----------------------------
check("the live-arena counter is not adjusted",
      not re.search(r"GetGlobalLivePoolArenas\(\)\s*\.\s*fetch_", added),
      "migration must not change the budget: the arenas are still live")

# --- ordering: arenas before entries ------------------------------------
i_arena = added.find("PoolArenaBase[N].store")
i_slots = added.find("PoolSlots.insert_or_assign")
check("arena ranges are registered before any entry references them",
      0 <= i_arena < i_slots, f"arena@{i_arena} slots@{i_slots}")

# --- the entry is validated against an adopted arena --------------------
check("an entry is migrated only if its host code is inside an adopted arena",
      re.search(r"InPoolArena\(It->second\.HostCode\)", added) is not None,
      "without this a block that spilled into the code buffer would migrate and dangle")

# --- only pooled stubs: driven by PoolSlots -----------------------------
check("migration is driven by PoolSlots, so only pooled stubs move",
      "Src.PoolSlots" in added, added[-400:])

# --- default off --------------------------------------------------------
check("the switch exists and defaults to off",
      "FEX_POOL_RETAIN" in added and re.search(r"return false;", added) is not None,
      "the A/B must ship inert so an unmodified run is unchanged")
check("the call site is guarded by the switch",
      re.search(r"if\s*\(\s*GuestToHostMap::PoolRetainEnabled\(\)", added) is not None,
      added[-500:])

# --- iOS gate -----------------------------------------------------------
check("the call site is iOS-gated so upstream builds are untouched",
      "#ifdef FEX_IOS_HOST" in added, added[-600:])

# --- telemetry, off by default -----------------------------------------
check("a [pool-retain] line reports what was adopted",
      "[pool-retain]" in added and "GetRetainedStubs" in added, added[-400:])
check("the telemetry is printed only when the switch is on",
      re.search(r"if\s*\(\s*GuestToHostMap::PoolRetainEnabled\(\)\s*\)\s*\{\s*\n\s*LogMan", added)
      is not None, "an unconditional line would change every existing log")

# --- the source map's cursor must not keep carving ----------------------
check("the source stops carving adopted arenas",
      "Src.PoolArenaCursor = nullptr" in added, added[-500:])

# --- slot age stays monotonic across the handover -----------------------
# GetPoolSlot picks the reusable slot as the minimum Seq, so the adopted slots
# must all be *older* than anything the new map hands out. A reset counter gives
# a fresh slot Seq 1 while an adopted slot holds Seq 4000: the fresh copy is then
# read as the oldest and overwritten on its next hit, defeating the two-slot
# rotation that keeps the newest copy intact.
check("the slot sequence is carried over, never reset",
      re.search(r"Src\.PoolSlotSeq\s*>\s*PoolSlotSeq", added) is not None,
      "without the max() the adopted slots look newer than the new map's slots")

if failures:
    print(f"\n{len(failures)} check(s) failed")
    raise SystemExit(1)
print("\nall checks passed")
