#!/usr/bin/env python3
"""Mark rows of proofreading/italics.md, after checking them on the scan.

    python3 scripts/italics_mark.py PDF drop "phrase" [PDF keep "phrase" ...]
"""
import re
import sys
from pathlib import Path

LIST = Path(__file__).resolve().parent.parent / "proofreading" / "italics.md"


def main(args):
    s = LIST.read_text(encoding="utf-8")
    for pdf, mark, phrase in zip(args[0::3], args[1::3], args[2::3]):
        rx = re.compile(rf"^\| {pdf} \| {re.escape(phrase)} \|[^|\n]*\|[^|\n]*\|$", re.M)
        if rx.search(s):
            s = rx.sub(f"| {pdf} | {phrase} |  | {mark} |", s)
        elif mark == "keep":
            s += f"| {pdf} | {phrase} |  | keep |\n"
        else:
            sys.exit(f"no row {pdf} {phrase!r}")
    LIST.write_text(s, encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
