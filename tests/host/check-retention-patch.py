#!/usr/bin/env python3
"""Pin the load-bearing invariants of 0002 (retain pooled stubs across a rollover).

Doc 9.61/9.62: a code-buffer rollover abandons the old GuestToHostMap, so every
translation dies with the generation even though pooled stubs live in arenas that are
still mapped. 0002 hands those stubs to the new generation.

Doc 9.68 is why this patch is BOUNDED. The first version adopted the whole live set and
that is what it measured:

    FEX_POOL_RETAIN=0 -> 6603 presented frames, 0 [jit-pool] EXHAUSTED
    FEX_POOL_RETAIN=1 ->   10 presented frames, 2 [jit-pool] EXHAUSTED, tail CAP refusing

An adopted arena is never returned to region C -- that is what makes it worth keeping --
and the image loader carves from the same region, so retaining everything starves image
loads. The fix keeps a fixed arena budget and adopts only the NEWEST arenas that fit;
whatever is left stays owned by the source map and its destructor frees it exactly as it
would without the patch. No free path is added, and the retained total cannot grow.

Safe properties, each one a single line a well-meaning cleanup would delete:

1. **Arena ownership moves with the entries.** Without the transfer the outgoing map
   frees arenas the new generation is executing from. A use-after-free that may not
   fault for minutes.
2. **Only the adopted prefix leaves the source.** `Src.OwnedPoolArenas.clear()` is the
   9.68 bug: it hands every arena to the new map and frees nothing, so region C never
   gets the space back. The bound below is enforced precisely by leaving the rest.
3. **BlockLinks are NOT moved.** They come from the outgoing map's PMR arena, so
   copying them dangles. A pooled stub needs no inbound links; it is found via the
   lookup cache.
4. **The SMC stash is NOT moved.** StashBlock() moves entries out of BlockList on an
   invalidation, and their HostCode may point into the outgoing code buffer.
5. **The live-arena counter is untouched.** The arenas never stopped being live, only
   their owner changed, so decrementing here would corrupt the budget and eventually
   make AddPoolArena refuse a genuine request.

Plus the properties that make it an A/B rather than a rewrite: default-off behind
FEX_POOL_RETAIN, and the call site is iOS-gated so upstream builds are unchanged.

Validates the applied source if present, else the patch post-image, so it works both in
this repo (patch only) and in a FEX checkout with 0001+0002 applied.

Every check below has a named mutant that must fail. The mutants were run by hand; the
two that matter most for 9.68 are `clear()` instead of the prefix erase, and dropping
the budget term from `Room`.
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
    # Applied-source mode. The whole files must NOT be searched: LookupCache.h
    # legitimately mentions BlockLinks, Stash and GetGlobalLivePoolArenas().fetch_
    # in the code that predates this patch, and grepping the file would flag the
    # pre-existing code as if the patch had added it. Slice out only the regions
    # 0002 introduces, so this mode checks the same thing the patch mode checks.
    def region(text, start_marker, end_marker):
        i = text.find(start_marker)
        if i < 0:
            return ""
        j = text.find(end_marker, i)
        return text[i:] if j < 0 else text[i:j]

    hdr = header.read_text()
    cr = core.read_text()
    added = "\n".join([
        region(hdr, "ml#### 9.61 A/B switch", "bool AddPoolArena("),
        region(hdr, "void ChangeGuestToHostMapping", "Shared = &NewMap;"),
        region(cr, "ml#### 9.61: only when the A/B switch", "uint64_t PoolKey("),
    ])
    src = "applied source"
else:
    print("no patch and no applied source; cannot verify")
    raise SystemExit(1)

print(f"verifying: {src}")
check("the patch introduces code at all", "AdoptPooledStubsFrom" in added, added[:200])

# --- 1. arena ownership transfers ---------------------------------------
check("and the adopted arenas are owned by the new map",
      "OwnedPoolArenas.push_back" in added, added[-400:])

# --- 2. only the adopted prefix leaves the source (9.68) ----------------
# clear() == adopt everything == region C never gets the space back. This is the
# exact regression 9.68 measured, so it must be impossible to reintroduce silently.
check("the source gives up ONLY the adopted prefix, not its whole vector",
      re.search(r"Src\.OwnedPoolArenas\.erase\(", added) is not None,
      "the adopted arenas must be removed by prefix erase")
check("the source does NOT clear its whole arena vector",
      "Src.OwnedPoolArenas.clear()" not in added,
      "clear() adopts the entire live set; that is the 9.68 image-pool starvation")
check("the non-adopted arenas stay with the source so its destructor frees them",
      re.search(r"Src\.OwnedPoolArenas\.begin\(\)\s*\+\s*First", added) is not None,
      "without the First term every arena is erased and none are freed")

# --- the bound itself ---------------------------------------------------
check("there is an arena budget, not just the switch",
      "GetRetainArenaBudget" in added and "FEX_POOL_RETAIN_ARENAS" in added,
      "the unbounded version is what froze the game at 10 presents")
check("the budget defaults to a nonzero, finite number of arenas",
      re.search(r"return\s+16\s*;", added) is not None,
      "a default of 0 disables retention; a huge default re-creates 9.68")
check("the budget is clamped to MaxPoolArenas",
      re.search(r"V\s*<=\s*MaxPoolArenas", added) is not None,
      "a budget past MaxPoolArenas cannot be honoured by PoolArenaBase")
check("adoption is capped by the remaining budget",
      re.search(r"Budget\s*-\s*OwnedPoolArenas\.size\(\)", added) is not None,
      "without this term the retained set grows with every generation")
check("adoption is capped by the arena index space too",
      re.search(r"MaxPoolArenas\s*-\s*Count", added) is not None,
      "writing past PoolArenaBase[MaxPoolArenas] overruns the array")
check("the NEWEST arenas are adopted, not the oldest",
      re.search(r"First\s*=\s*Candidates\s*-\s*Adopt", added) is not None,
      "a prefix keeps cold code and throws away the hot window")
check("a spent budget declines instead of adopting",
      re.search(r"if\s*\(\s*Adopt\s*==\s*0\s*\)", added) is not None and
      "return 0;" in added,
      "adopting past the budget is how region C starves")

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

# --- the cursor must never resume in an abandoned arena -----------------
# The adopted set is a suffix, so the source's cursor normally lands inside it. If
# it does not, resuming would carve into memory the source is about to free.
check("the carving cursor is only resumed inside an adopted arena",
      re.search(r"InPoolArena\(reinterpret_cast<uintptr_t>\(Src\.PoolArenaCursor\)\)", added) is not None,
      "resuming into the abandoned prefix writes into an arena about to be freed")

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
# 9.68: adoption alone looked like a pass while the game was starving. The line has
# to carry the bound beside the total, or the next run can repeat that mistake.
check("the telemetry also reports the arena count and the budget",
      "GetRetainedArenas" in added and re.search(r"budget=\{\}", added) is not None,
      "arenas= and budget= are what distinguish a healthy bounded run from 9.68")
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

# --- 9.73: adoption must NOT change the live-arena accounting -----------
# Every arena is counted once by AddPoolArena(Arena, true) when it is allocated,
# and once by ~GuestToHostMap() when it is finally freed. Adoption only moves
# ownership between maps, so the arena is exactly as live afterwards. An
# increment in the adoption loop would count it twice and make the ArenaCap check
# in Core.cpp refuse real allocations -- the opposite of the retained set being
# invisible. This check exists because that mistake was made and caught here.
check("adoption does not double-count the live-arena gauge",
      re.search(r"OwnedPoolArenas\.push_back\(Arena\);((?:(?!\n\s*\}).)*)",
                added, re.S) is not None
      and "GetGlobalLivePoolArenas().fetch_add" not in
          re.search(r"OwnedPoolArenas\.push_back\(Arena\);((?:(?!\n\s*\}).)*)",
                    added, re.S).group(1),
      "adoption must not re-add an arena the allocator already counted")
# The bound itself must still come from the env-tunable budget.
check("the whole budget is still bounded by FEX_POOL_RETAIN_ARENAS",
      "GetRetainArenaBudget()" in added, "the budget itself disappeared")
# 9.73: the telemetry must carry the LIVE gauge, not only the session sum.
check("the telemetry reports the live arena gauge",
      re.search(r"live=\{\}", added) is not None,
      "without live= the bound cannot be observed at all (9.73)")

if failures:
    print(f"\n{len(failures)} check(s) failed")
    raise SystemExit(1)
print("\nall checks passed")
