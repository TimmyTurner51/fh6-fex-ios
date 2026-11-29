#!/usr/bin/env python3
"""Parse `iosdev see` (OCR of the game's perf overlay) into one CSV line.

    iosdev see | tools/overlay-read.py     ->  60,16.7,35,5.8

The overlay prints a label and its value on separate OCR lines, each shaped
    259,   46  [  30x 21]  60
so the value belongs to the label on the line above it. Labels may contain
spaces (`GPU MS`, `1% LOW`), and values may carry a unit (`35%`).

Prints nothing when the overlay is not on screen.
"""
import re
import sys

WANT = {"fps": "FPS", "ms": "MS", "gpu_pct": "GPU", "gpu_ms": "GPU MS"}
ROW = re.compile(r"^\s*\d+,\s*\d+\s+\[\s*\d+x\s*\d+\]\s+(.*)$")
NUM = re.compile(r"-?\d+(?:\.\d+)?")


def main() -> int:
    pending = None
    out = {}
    for line in sys.stdin:
        m = ROW.match(line.rstrip("\n"))
        if not m:
            continue
        text = m.group(1).strip()
        n = NUM.search(text)
        if n and n.group(0) == text.rstrip("%"):
            if pending is not None:
                key, label = pending
                if key not in out:
                    out[key] = text.rstrip("%")
            pending = None
            continue
        for key, label in WANT.items():
            if text == label:
                pending = (key, label)
                break
        else:
            pending = None
    if "fps" not in out:
        return 1
    print(",".join(out.get(k, "") for k in ("fps", "ms", "gpu_pct", "gpu_ms")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
