#!/usr/bin/env python3
"""Make one preview for each film style: the YouTube picture of one of its videos and, where YouTube lets the
runner fetch it, a short clip of that video. Tomas's own videos only (channel @simmondsonline).

    python3 tools/style_previews.py OUT_DIR [--seconds 15] [--plan-only]

Writes OUT_DIR/<style>.jpg (640x360), OUT_DIR/<style>.mp4 when the clip could be fetched, and OUT_DIR/previews.json
(what was made, from which video and second, and any error). Runs in GitHub Actions (workflow "Style previews"):
YouTube's hosts are closed to Claude's cloud sessions. No keys, no cost.

The video for a style is the first of its examples in catalog/styles.json, or else its most watched video in the
catalogue. The clip starts a quarter of the way in (at least 5 s in, at most 20 s before the end); a Short or a
video under 40 s starts at the beginning.
"""
import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def start_at(seconds, short, length):
    """The second the clip starts at."""
    if short or not seconds or seconds <= 40:
        return 0
    return int(round(min(max(5, seconds * 0.25), max(0, seconds - length - 5))))


def plan(styles, videos, length=15):
    """One entry per style that has a YouTube video: which video, from which second."""
    by_id = {v["youtube_id"]: v for v in videos if v.get("youtube_id")}
    out = []
    for s in styles:
        vid = next((e for e in s.get("examples") or [] if YT_ID.match(e)), None)
        if not vid:
            own = sorted((v for v in videos if v.get("style") == s["id"] and v.get("youtube_id")),
                         key=lambda v: -(v.get("views") or 0))
            vid = own[0]["youtube_id"] if own else None
        if not vid:
            continue
        v = by_id.get(vid, {})
        short = v.get("format") == "short-9x16"
        start = start_at(v.get("seconds") or 0, short, length)
        out.append({"style": s["id"], "youtube_id": vid, "title": v.get("title") or "", "short": short,
                    "start": start, "seconds": length})
    return out


def run(cmd, timeout=300):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def first_error(text):
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    errs = [l for l in lines if "ERROR" in l] or lines[-1:]
    return (errs[0] if errs else "unknown error")[:300]


def picture(entry, out):
    """The video's YouTube picture as a 640x360 JPEG. Returns the error, or None."""
    raw = out / f"{entry['style']}.src.jpg"
    for name in ("maxresdefault", "sddefault", "hqdefault"):
        url = f"https://i.ytimg.com/vi/{entry['youtube_id']}/{name}.jpg"
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                raw.write_bytes(r.read())
            break
        except urllib.error.HTTPError:
            continue
    else:
        return "no picture on YouTube"
    # sd and hq pictures are 4:3 with bars above and below a 16:9 frame: keep the middle 16:9.
    vf = "crop=iw:min(ih\\,iw*9/16),scale=640:360:force_original_aspect_ratio=increase,crop=640:360"
    p = run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-vf", vf, "-q:v", "4", str(out / f"{entry['style']}.jpg")])
    raw.unlink(missing_ok=True)
    return None if p.returncode == 0 else first_error(p.stderr)


def clip(entry, out):
    """A short clip with sound, small enough for the dashboard. Returns the error, or None."""
    a, b = entry["start"], entry["start"] + entry["seconds"]
    raw = out / f"{entry['style']}.src.mp4"
    p = run(["yt-dlp", "--no-playlist", "--quiet", "--no-warnings",
             "-f", "bv*[height<=720]+ba/b[height<=720]/b",
             "--download-sections", f"*{a}-{b}", "--force-keyframes-at-cuts",
             "--merge-output-format", "mp4", "-o", str(raw),
             f"https://www.youtube.com/watch?v={entry['youtube_id']}"], timeout=600)
    if p.returncode != 0 or not raw.exists():
        return first_error(p.stderr or p.stdout)
    scale = "scale=-2:640" if entry["short"] else "scale=854:-2"
    q = run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-t", str(entry["seconds"]), "-vf", scale,
             "-c:v", "libx264", "-preset", "medium", "-crf", "27", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "96k", "-ac", "2", "-movflags", "+faststart", str(out / f"{entry['style']}.mp4")])
    raw.unlink(missing_ok=True)
    return None if q.returncode == 0 else first_error(q.stderr)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--seconds", type=int, default=15)
    ap.add_argument("--plan-only", action="store_true")
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    styles = json.loads((ROOT / "catalog/styles.json").read_text(encoding="utf-8"))["styles"]
    videos = [json.loads(l) for l in (ROOT / "catalog/videos.jsonl").read_text(encoding="utf-8").splitlines() if l]
    entries = plan(styles, videos, args.seconds)
    for e in entries:
        if args.plan_only:
            continue
        e["picture_error"] = picture(e, out)
        e["picture"] = None if e["picture_error"] else f"{e['style']}.jpg"
        e["clip_error"] = clip(e, out)
        e["clip"] = None if e["clip_error"] else f"{e['style']}.mp4"
        print(f"{e['style']:24} {e['youtube_id']}  picture {'ok' if e['picture'] else e['picture_error']}  "
              f"clip {'ok' if e['clip'] else e['clip_error']}", flush=True)
    (out / "previews.json").write_text(json.dumps(entries, indent=1, ensure_ascii=False), encoding="utf-8")
    made = sum(1 for e in entries if e.get("picture"))
    print(f"{len(entries)} styles with a video, {made} pictures, {sum(1 for e in entries if e.get('clip'))} clips")
    return 0 if args.plan_only or made else 1


if __name__ == "__main__":
    sys.exit(main())
