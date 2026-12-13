#!/usr/bin/env python3
"""A live progress bar for the library upload, read from its log. Stops by itself when the upload is done.

  python3 tools/library_progress.py                      # watches ~/apps/video-studio/library-upload.log
  python3 tools/library_progress.py --once               # one line, then stop
  python3 tools/library_progress.py <log file>

Ctrl-C stops watching; the upload itself keeps running."""
import re, sys, time
from pathlib import Path

LINE = re.compile(r"(\d+)/(\d+) \S+ \d+ MB \| ([\d.]+) of ([\d.]+) GB \| ([\d.]+) MB/s \| about (\d+) min left")
WIDTH = 30


def bar(fraction, width=WIDTH):
    full = int(round(fraction * width))
    return "█" * full + "░" * (width - full)


def status(text):
    """(line to show, finished?) from the log text."""
    failed = text.count("\nFAILED ") + text.startswith("FAILED ")
    done = re.search(r"^done: .*$", text, re.M)
    last = None
    for last in LINE.finditer(text):
        pass
    if done:
        return f"[{bar(1)}] 100%  {done.group(0)[6:]}", True
    if not last:
        head = re.search(r"^manifest .*$", text, re.M)
        return (head.group(0) if head else "waiting for the upload to start..."), False
    n, m, gb, total, rate, left = last.groups()
    frac = float(gb) / float(total) if float(total) else 0
    h, mins = divmod(int(left), 60)
    eta = f"{h} h {mins} min" if h else f"{mins} min"
    warn = f" · {failed} failed" if failed else ""
    return (f"[{bar(frac)}] {frac:4.0%}  {float(gb):.1f} of {float(total):.1f} GB · {n}/{m} files · "
            f"{float(rate):.1f} MB/s · about {eta} left{warn}"), False


def main(argv):
    once = "--once" in argv
    args = [a for a in argv if a != "--once"]
    log = Path(args[0]) if args else Path.home() / "apps/video-studio/library-upload.log"
    try:
        while True:
            text = log.read_text(errors="replace") if log.exists() else ""
            line, finished = status(text)
            if once or finished:
                print(line)
                return 0
            print("\r" + line.ljust(110), end="", flush=True)
            time.sleep(3)
    except KeyboardInterrupt:
        print()
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
