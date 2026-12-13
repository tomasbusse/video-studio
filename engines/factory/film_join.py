#!/usr/bin/env python3
"""Join the chapters of one language into one film: the chapters' unmastered renders in the order given,
one loudness master (-14 LUFS / -1 dBTP, same chain as the engine's master step) and one QC for the whole film.

  python3 -I film_join.py <out.mp4> <chapter-dir> [<chapter-dir> ...]      writes <out>.mp4 and <out>.qc.json

Known limits of joining finished chapters: each chapter ends in its own 3-2-1 countdown and the music bed restarts."""
import json, subprocess, sys
from pathlib import Path

MASTER = "acompressor=threshold=-20dB:ratio=3:attack=5:release=120,loudnorm=I=-13.5:TP=-2:LRA=9,alimiter=limit={limit}:level=false"


def chapter_renders(dirs):
    """The unmastered render of every chapter, in the order given. A missing chapter is an error, not a shorter film."""
    dirs = [Path(d).resolve() for d in dirs]             # absolute: ffmpeg reads list entries relative to the list file
    files = [d / "renders" / f"{json.loads((d / 'episode.json').read_text())['slug']}.mp4" for d in dirs]
    missing = [str(f) for f in files if not f.exists()]
    if missing: raise SystemExit("chapters not rendered: " + ", ".join(missing))
    return files


def concat_list(files):
    return "".join("file '" + str(f).replace("'", "'\\''") + "'\n" for f in files)


def join(out, dirs):
    out = Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    lst = out.with_suffix(".txt"); lst.write_text(concat_list(chapter_renders(dirs)))
    q = ""
    for limit in (0.74, 0.68, 0.62):   # tighten the limiter until the true peak is under -1 dBTP
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "copy",
                        "-af", MASTER.format(limit=limit), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-movflags", "+faststart", str(out)], check=True)
        q = subprocess.run(["video-qc", str(out)], capture_output=True, text=True).stdout
        if '"failures": []' in q: break
    out.with_suffix(".qc.json").write_text(q)
    fails = q.split('"failures":')[1].split("]")[0].strip() + "]" if '"failures":' in q else "no QC output"
    print(f"{out.name}: {len(dirs)} chapters, qc failures: {fails}")
    return fails == "[]"


if __name__ == "__main__":
    if len(sys.argv) < 3: raise SystemExit(__doc__)
    sys.exit(0 if join(sys.argv[1], sys.argv[2:]) else 1)
