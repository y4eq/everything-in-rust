#!/usr/bin/env python3
"""Compare two folders of PNG captures. Needs Pillow (pip install pillow).

  visual_diff.py <original-dir> <port-dir> [--out DIR] [--max-percent 0] [--channel-tolerance 0]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageChops


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("original", type=Path)
    parser.add_argument("port", type=Path)
    parser.add_argument("--out", type=Path, default=Path("parity/ui/diff"))
    parser.add_argument("--max-percent", type=float, default=0.0)
    parser.add_argument("--channel-tolerance", type=int, default=0)
    args = parser.parse_args()

    shots = sorted(args.original.glob("*.png"))
    if not shots:
        print(f"[FAIL] no PNG captures in {args.original}")
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    failed = False
    for shot in shots:
        other = args.port / shot.name
        if not other.is_file():
            print(f"[FAIL] {shot.name}: missing in port")
            failed = True
            continue
        with Image.open(shot) as a_file, Image.open(other) as b_file:
            a, b = a_file.convert("RGBA"), b_file.convert("RGBA")
        if a.size != b.size:
            print(f"[FAIL] {shot.name}: size {a.size} vs {b.size}")
            failed = True
            continue
        bands = ImageChops.difference(a, b).split()
        worst = bands[0]
        for band in bands[1:]:
            worst = ImageChops.lighter(worst, band)
        mask = worst.point(lambda v: 255 if v > args.channel_tolerance else 0)
        changed = mask.histogram()[255]
        percent = 100 * changed / (a.width * a.height)
        ok = percent <= args.max_percent
        print(f"[{'OK' if ok else 'FAIL'}] {shot.name}: {changed} px ({percent:.3f}%)")
        if changed:
            Image.composite(Image.new("RGBA", a.size, (255, 0, 255, 255)), a, mask).save(args.out / shot.name)
        failed |= not ok
    for extra in sorted({p.name for p in args.port.glob("*.png")} - {p.name for p in shots}):
        print(f"[FAIL] {extra}: has no original capture")
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
