#!/usr/bin/env python3
"""Summarise a Madeira/FH6 run log into one screen of verdicts.

    tools/analyze-run.py run7.log              # report
    tools/analyze-run.py --worst 12 run7.log   # more low-fps windows

The log is read once, in file order. Each `[perf] ml1108 5.0s:` window is
attributed with the counters that were logged *between* it and the previous
one, so the numbers describe the window they are printed in.

Exit code is 0 when the run looks healthy (booted, no NOEXEC, no storm, fps
cap reached in the majority of windows), 1 otherwise -- usable in a loop.
"""
import argparse
import re
import sys

PERF = re.compile(
    r"\[perf\] ml1108 5\.0s: presents=(\d+) \(([\d.]+) fps\).*?"
    r"cpu_blocked_in_retire=(\d+)ms.*?per-frame: gpu ([\d.]+)ms wait ([\d.]+)ms")
L1 = re.compile(r"\[l1-miss\].*?(\d+) L1 misses total, (\d+)/s .*?crc=(\d+)")
COMP = re.compile(r"\[CB_COMPILE\] dcompiles=(\d+) cumulative=(\d+)")
WAIT = re.compile(r"\[waiters\].*?age=(\d+)s")
EXEC = re.compile(r"\[exec-alloc\].*?req_addr=(0x[0-9a-f]+).*?size=(0x[0-9a-f]+)")
GRANT = re.compile(r"\[exec-alloc\]\s*#?\w*\s*granted|grant", re.I)
ARENA = re.compile(r"\[arena-progress\].*?(0x[0-9a-f]+)\+0x([0-9a-f]+)")
METAL = re.compile(r"metal-gap: Metal (\d+) MB")
RELEASE = re.compile(r"ml977: RELEASED the executable window to (0x[0-9a-f]+)\+0x([0-9a-f]+)")
STUCK = re.compile(r"\[srv-stuck\]")
NOEXEC = ("NOEXEC", "unhandled execute", "Unhandled exception", "AccessViolation")

CAP = 58.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--worst", type=int, default=8)
    a = ap.parse_args()

    wins = []
    cur = dict(l1=0, crc=0, cum=None, metal=0,
               park=0, noexec=0, stuck=0, alloc_fail=0)
    release = arena = None
    allocs = []          # (addr, size)
    grants = 0
    fails = 0

    def flush(w):
        w = dict(w)
        # compiles during this window, from the cumulative counter the module
        # prints (12 x the per-window delta = per minute)
        if wins and w.get("cum") is not None and wins[-1].get("cum") is not None \
                and w["cum"] >= wins[-1]["cum"]:
            w["comp"] = (w["cum"] - wins[-1]["cum"]) * 12.0
        else:
            w["comp"] = 0.0
        wins.append(w)

    with open(a.log, "r", errors="replace") as f:
        for line in f:
            m = PERF.search(line)
            if m:
                if "fps" in cur:
                    flush(cur)
                cur = dict(fps=float(m.group(2)), gpu=float(m.group(4)),
                           wait=float(m.group(5)), wait_ms=int(m.group(3)),
                           l1=0, crc=0, cum=None, metal=0, park=0,
                           noexec=0, stuck=0, alloc_fail=0)
                continue
            m = L1.search(line)
            if m:
                cur["l1"] = max(cur["l1"], int(m.group(2)))
                cur["crc"] = max(cur["crc"], int(m.group(3)))
                continue
            m = COMP.search(line)
            if m:
                cur["cum"] = int(m.group(2))   # last cumulative seen in window
                continue
            m = WAIT.search(line)
            if m:
                cur["park"] = max(cur["park"], int(m.group(1)))
                continue
            m = METAL.search(line)
            if m:
                cur["metal"] = max(cur["metal"], int(m.group(1)))
                continue
            m = RELEASE.search(line)
            if m:
                release = (int(m.group(1), 16), int(m.group(2), 16))
            m = ARENA.search(line)
            if m:
                arena = (int(m.group(1), 16), int(m.group(2), 16))
            m = EXEC.search(line)
            if m:
                allocs.append((int(m.group(1), 16), int(m.group(2), 16)))
                if line.rstrip().endswith("protect=0x40") or "grant" in line.lower():
                    grants += 1
            if "alloc-fail" in line or "STATUS_CONFLICTING_ADDRESSES" in line:
                fails += 1
                cur["alloc_fail"] += 1
            if STUCK.search(line):
                cur["stuck"] += 1
            if any(k in line for k in NOEXEC):
                cur["noexec"] += 1
    if "fps" in cur:
        flush(cur)

    # ---- boot -------------------------------------------------------------
    print("BOOT")
    if release:
        print(f"  window released      {release[0]:#x}+{release[1]:#x}")
    else:
        print("  window released      NOT SEEN  <-- the window never came back")
    if arena:
        print(f"  arena                {arena[0]:#x}+{arena[1]:#x}")
        near = abs(arena[0] - 0x140000000) < 0x80000000
        print(f"  within rel32 of image {'yes' if near else 'NO  <-- stub will wrap'}")
    ex = [x for x in allocs if x[1] >= 0x1000000 and x[0]]
    if ex:
        print(f"  16MB RWX requests    {len(ex)} hinted, first {ex[0][0]:#x}, granted {ex[-1][0]:#x}")
    if fails:
        print(f"  alloc refusals       {fails}")
    noexec = sum(w["noexec"] for w in wins)
    print(f"  NOEXEC / AV          {noexec}  {'<-- crash' if noexec else '(clean)'}")

    # ---- fps --------------------------------------------------------------
    if not wins:
        print("\nNo [perf] windows in this log: the run never presented.")
        return 1
    fps = [w["fps"] for w in wins]
    at_cap = sum(1 for x in fps if x >= CAP)
    # The first and last cap windows bound the steady state: everything before
    # the first is boot/load (the title, the world streaming in), everything
    # after the last is the teardown.
    caps = [i for i, x in enumerate(fps) if x >= CAP]
    lo, hi = (caps[0], caps[-1]) if caps else (0, len(fps) - 1)
    steady = wins[lo:hi + 1]
    boot = wins[:lo]
    if boot:
        print(f"  boot/load phase    {len(boot)} windows, min {min(w['fps'] for w in boot):.1f} fps"
              f" (expected: title + streaming)")
    at_cap_s = sum(1 for w in steady if w["fps"] >= CAP)
    print(f"  steady state       {len(steady)} windows, cap {at_cap_s}/{len(steady)}"
          f", min {min(w['fps'] for w in steady):.1f} fps")
    print("\nFPS  %d windows (5.0 s each, ~%.0f s of wall)" % (len(fps), len(fps) * 5))
    print(f"  at cap (>={CAP:.0f})       {at_cap}/{len(fps)}  ({100*at_cap/len(fps):.0f}%)")
    print(f"  median / min       {sorted(fps)[len(fps)//2]:.1f} / {min(fps):.1f}")

    def why(w):
        if w["fps"] >= CAP:
            return "cap"
        if w.get("crc"):
            return "SMC CRC GUARD BROKEN"
        if w["l1"] >= 1_000_000:
            return f"translation storm ({w['l1']/1e6:.1f}M L1 misses/s)"
        if w["comp"] >= 100_000:
            return f"translation ({w['comp']/1000:.0f}K compiles/min)"
        if w["gpu"] >= 13.0:
            return f"GPU-bound ({w['gpu']:.1f} ms/frame)"
        if w["wait"] >= 3.0:
            return f"CPU wait ({w['wait']:.1f} ms/frame)"
        if w["wait_ms"] >= 100:
            return f"retire blocked {w['wait_ms']} ms"
        return "unattributed -- needs the frame census"

    bad = sorted((w for w in steady if w["fps"] < CAP), key=lambda w: w["fps"])
    if bad:
        print(f"\nWORST {min(a.worst, len(bad))} STEADY-STATE WINDOWS BELOW CAP")
        for w in bad[: a.worst]:
            print(f"  {w['fps']:5.1f} fps  gpu {w['gpu']:5.1f}ms wait {w['wait']:4.1f}ms "
                  f"-> {why(w)}")

    storm = max(w["l1"] for w in steady)
    crc = max(w["crc"] for w in wins)
    print(f"\nL1 misses  peak {storm/1e6:.2f}M/s  crc={crc} "
          f"{'(storm)' if storm > 1e6 else '(baseline)'}")
    comps = max(w["comp"] for w in wins)
    print(f"compiles   peak {comps/1000:.0f}K/min   metal {max(w['metal'] for w in wins)} MB")

    parks = max(w["park"] for w in wins)
    print(f"waiters    longest park {parks}s   srv-stuck {sum(w['stuck'] for w in wins)}")

    healthy = (noexec == 0 and crc == 0 and storm < 1_000_000
               and at_cap_s * 2 >= len(steady))
    print("\nVERDICT", "healthy" if healthy else "NOT healthy")
    return 0 if healthy else 1


if __name__ == "__main__":
    sys.exit(main())
