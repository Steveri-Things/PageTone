"""PageTone command line.

  python pagetone.py BOOK [--voice af_heart] [--speed 1.0] [--out DIR] [--all] [--list] [--cpu]
  python pagetone.py --selftest
"""
from __future__ import annotations

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pagetone", description="Turn a book into an .m4b audiobook.")
    ap.add_argument("book", nargs="?")
    import json
    from pt_engine import data_dir
    try:
        saved = json.loads((data_dir() / "settings.json").read_text())
    except (OSError, ValueError):
        saved = {}
    ap.add_argument("--voice", default=saved.get("voice", "af_heart"))
    ap.add_argument("--speed", type=float, default=float(saved.get("speed", 1.0)))
    ap.add_argument("--out", default=saved.get("out_dir", ""))
    ap.add_argument("--all", action="store_true", help="include chapters that are off by default")
    ap.add_argument("--chapters", default="", help="e.g. 1-3,7 (numbers from --list)")
    ap.add_argument("--list", action="store_true", help="show chapters and exit")
    ap.add_argument("--cpu", action="store_true", help="don't use the GPU")
    ap.add_argument("--selftest", action="store_true")
    from pt_engine import APP_VERSION
    ap.add_argument("--version", action="version", version=f"PageTone {APP_VERSION}")
    a = ap.parse_args(argv)

    from pt_engine import Engine, Options, convert, estimate_seconds, _fmt
    if a.selftest:
        t = time.time()
        eng = Engine(prefer_gpu=not a.cpu)
        print(f"Engine loaded on: {eng.device}  ({time.time() - t:.1f}s)")
        text = ("It was 7:30 p.m. on March 3rd when Dr. Watson paid $4.50 for the paper. "
                "\u201cRemarkable,\u201d said Holmes, reading it twice. Chapter IV of the report "
                "covered Henry VIII and the years 1509\u20131547 in some detail.")
        eng.speak(text, a.voice)          # warm-up
        t = time.time()
        audio = eng.speak(text * 3, a.voice)
        el = time.time() - t
        print(f"Speed: {len(audio) / 24000 / el:.1f}x real time "
              f"(a 10-hour book takes about {_fmt(36000 / (len(audio) / 24000 / el))})")
        return 0

    if not a.book:
        ap.error("give a book file")
    from pt_extract import load_book
    book = load_book(a.book)
    if a.chapters:
        want = set()
        for part in a.chapters.split(","):
            lo, _, hi = part.partition("-")
            want.update(range(int(lo), int(hi or lo) + 1))
        for i, c in enumerate(book.chapters, 1):
            c.include = i in want
    elif a.all:
        for c in book.chapters:
            c.include = True
    print(f"{book.title}  \u2014  {book.author or 'unknown author'}")
    for i, c in enumerate(book.chapters, 1):
        print(f"  {i:3d} [{'x' if c.include else ' '}] {c.title[:60]:60s} {c.words:6d} words  {c.reason}")
    print(f"Selected: {book.words} words, about {_fmt(estimate_seconds(book.words, a.speed))} of audio")
    if a.list:
        return 0
    eng = Engine(prefer_gpu=not a.cpu)
    print(f"Engine: {eng.device}")
    last = [0.0]

    def prog(f, s):
        if time.time() - last[0] > 2 or f >= 1:
            last[0] = time.time()
            print(f"\r{f * 100:5.1f}%  {s}".ljust(90), end="", flush=True)
    out = convert(book, eng, Options(voice=a.voice, speed=a.speed, out_dir=a.out), progress=prog,
                  log=lambda m: print("\n" + m))
    print(f"\nSaved: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
