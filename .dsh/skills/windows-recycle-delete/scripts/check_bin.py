"""Verify that an item is in the Windows Recycle Bin (restorable).

Scans C:\\$Recycle.Bin\\*\\$I* metadata files and searches the UTF-16LE-decoded
original path for each keyword. COM (Shell.Application) is blocked on this host,
so parsing $I files directly is the only reliable verification channel.

Usage:
    check_bin.py <keyword1> [keyword2 ...]
    (no args: dump a sample of all $I entries)
"""

import glob
import os
import sys


RB = r"C:\$Recycle.Bin"


def scan():
    found = {}
    if not os.path.isdir(RB):
        return found
    for meta in glob.glob(os.path.join(RB, "*", "$I*")):
        try:
            with open(meta, "rb") as f:
                raw = f.read()
        except OSError:
            continue
        if len(raw) < 24:
            continue
        try:
            txt = raw.decode("utf-16-le", errors="ignore")
        except Exception:
            continue
        found[os.path.basename(meta)] = txt
    return found


def main(keywords=None):
    if keywords is None:
        keywords = sys.argv[1:]
    data = scan()
    print("$I metadata files:", len(data))
    if not keywords:
        for n, t in sorted(data.items())[:20]:
            snippet = "".join(ch for ch in t if ch.isprintable())[:120]
            print(" ", n, "->", snippet)
        return
    for kw in keywords:
        hits = [n for n, t in data.items() if kw in t]
        if hits:
            print("In Recycle Bin [restorable]: %-40s ($I: %s)" % (kw, hits[0]))
        else:
            print("NOT in Recycle Bin [check]: %s" % kw)


if __name__ == "__main__":
    main()
