#!/usr/bin/env python3
"""Writes final_firmware/urns/stamptab.py: the table Reticulum 1.6 reads a
stamp's fractional cost with. Entry f is floor(2^33 * 2^(f/256)), f = 0..255,
five bytes each. tests/reference checks it against Reticulum's own table.
A board's floats are 32 bits: it can't work these out itself."""
import os
from fractions import Fraction

def entry(f):
    # floor(2^33 * 2^(f/256)), exactly: the largest n with n^256 <= 2^(33*256 + f).
    top = 1 << (33 * 256 + f)
    n = int(2 ** 33 * 2 ** (f / 256))
    while n ** 256 > top:
        n -= 1
    while (n + 1) ** 256 <= top:
        n += 1
    return n

tab = b"".join(entry(f).to_bytes(5, "big") for f in range(256))
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "final_firmware", "urns", "stamptab.py")
lines = ["# Made by scripts/make_stamptab.py: don't edit. Reticulum 1.6's cost table,",
         "# floor(2^33 * 2^(f/256)) for f = 0..255, five bytes each (urns/stamps.py).",
         "TAB = (b''"]
for i in range(0, len(tab), 30):
    lines.append("       " + repr(tab[i:i + 30]))
lines.append("       )")
open(out, "w").write("\n".join(lines) + "\n")
print("wrote", os.path.normpath(out), len(tab), "bytes")
