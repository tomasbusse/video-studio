#!/usr/bin/env python3
"""Music video: the parts made by tools/motion_film.py, cut together on the song, with lyric captions.

  python3 tools/music_video.py requests/music-video/<slug>.json --out out/<slug>

A music video longer than one video model clip (15 s) is made in parts, one motion-film request each. This joins them:
  1. each part's chosen take (its report's r2.film, from R2), only its picture, the seconds named in "use"
  2. cut on exact frames, so the joins stay on the song's beats (no drift from part to part)
  3. the song from R2 is the only sound ("song": start and end in song seconds), faded out at the end, -14 LUFS
  4. lyric captions (song seconds; the words in "highlight" in gold, e.g. the grammar of the lesson), a title and
     short cards, burnt in; the same lyrics as an .srt for YouTube
  5. the film, its poster and the .srt go to R2 ("out_r2"); the report (parts, takes, every cost, made with) is
     written to reports/music-video/<slug>.json
Free: only ffmpeg and R2. The costs in the report are the parts' own (from their reports), added up.
Keys (environment only, never printed): R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY."""
import json, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
REPORTS = REPO / "reports/music-video"
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
GOLD = "&H0032C8FF&"   # ASS colours are &HBBGGRR&


def ff(*args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("ffmpeg: " + r.stderr.strip()[-600:])


def seconds_of(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


# ---------------------------------------------------------------- timing

def frame_plan(parts, fps):
    """Where each part sits in the film, in whole frames: part k runs from round(start*fps) to round(end*fps) of the
    film, so rounding never adds up (the cuts stay within half a frame of the beat)."""
    plan, t = [], 0.0
    for p in parts:
        a, b = (float(x) for x in p["use"])
        f0, f1 = round(t * fps), round((t + b - a) * fps)
        plan.append({"from": a, "frames": f1 - f0, "film_start": f0 / fps})
        t += b - a
    return plan, t


# ---------------------------------------------------------------- captions

def ass_time(t):
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def srt_time(t):
    ms = int(round(max(0.0, t) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def ass_escape(text):
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def highlighted(text, highlight):
    """The line with the highlighted words in gold (first match, case kept)."""
    text = ass_escape(text)
    if highlight and highlight in text:
        a = text.index(highlight)
        return text[:a] + "{\\c" + GOLD + "}" + highlight + "{\\c&H00FFFFFF&}" + text[a + len(highlight):]
    return text


def captions_ass(req, offset, total, size):
    """The ASS file: lyrics at the bottom, the title in the middle, cards in a box. Times in the request are song
    seconds; offset is the song second where the film starts."""
    w, h = size
    k = h / 1080
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Lyric,DejaVu Sans,{round(52 * k)},&H00FFFFFF,&H00FFFFFF,&H00101010,&H64000000,1,0,0,0,100,100,0.5,0,1,{3 * k:.1f},{1.5 * k:.1f},2,{round(120 * k)},{round(120 * k)},{round(70 * k)},1
Style: Title,DejaVu Sans,{round(86 * k)},&H00FFFFFF,&H00FFFFFF,&H00101010,&H64000000,1,0,0,0,100,100,1,0,1,{3.5 * k:.1f},{2 * k:.1f},5,{round(120 * k)},{round(120 * k)},0,1
Style: Sub,DejaVu Sans,{round(40 * k)},&H00FFFFFF,&H00FFFFFF,&H00101010,&H64000000,0,0,0,0,100,100,1,0,1,{2.5 * k:.1f},{1.5 * k:.1f},5,{round(120 * k)},{round(120 * k)},0,1
Style: Card,DejaVu Sans,{round(44 * k)},&H00FFFFFF,&H00FFFFFF,&H00101010,&HA0000000,1,0,0,0,100,100,0.5,0,3,{14 * k:.1f},0,2,{round(160 * k)},{round(160 * k)},{round(80 * k)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []

    def add(style, a, b, text, fade=(180, 180), pos=None):
        a, b = a - offset, b - offset
        if b <= 0 or a >= total:
            return
        tag = "{\\fad(%d,%d)%s}" % (fade[0], fade[1], ("\\pos(%d,%d)" % pos) if pos else "")
        ev.append(f"Dialogue: 0,{ass_time(a)},{ass_time(min(b, total))},{style},,0,0,0,,{tag}{text}")

    t = req.get("title")
    if t:
        add("Title", t["from"], t["to"], ass_escape(t["text"]), (500, 500), (w // 2, round(h * 0.44)))
        if t.get("sub"):
            add("Sub", t["from"] + 0.4, t["to"], ass_escape(t["sub"]), (500, 500), (w // 2, round(h * 0.44 + 95 * k)))
    for c in req.get("captions", []):
        add("Lyric", c["from"], c["to"], highlighted(c["text"], c.get("highlight")))
    for c in req.get("cards", []):
        lines = [highlighted(x, c.get("highlight")) for x in c["lines"]]
        add("Card", c["from"], c["to"], "\\N".join(lines), (300, 300))
    return head + "\n".join(ev) + "\n"


def captions_srt(req, offset, total):
    out, n = [], 1
    for c in req.get("captions", []):
        a, b = c["from"] - offset, c["to"] - offset
        if b <= 0 or a >= total:
            continue
        out.append(f"{n}\n{srt_time(a)} --> {srt_time(min(b, total))}\n{c['text']}\n")
        n += 1
    return "\n".join(out)


# ---------------------------------------------------------------- the film

def part_source(part, r2mod, out, i):
    """The chosen take of a part: the film named in its report (or an R2 key / local file given directly)."""
    if part.get("file"):
        return Path(part["file"]), {}
    rep = {}
    if part.get("report"):
        rep = json.loads((REPO / part["report"]).read_text())
        key_ = (rep.get("r2") or {}).get("film")
        if not key_:
            raise SystemExit(f"{part['report']}: no film in the report (was the part made?)")
    else:
        key_ = part["r2"]
    local = out / f"part{i + 1}{Path(key_).suffix or '.mp4'}"
    if not local.exists():
        r2mod.get(key_, local)
    return local, rep


def render(sources, plan, total, song, ass, out_file, size, fps, fade_to_black, song_fade):
    w, h = size
    inputs, parts = [], []
    for i, (src, p) in enumerate(zip(sources, plan)):
        inputs += ["-i", src]
        # a part shorter than asked is held on its last frame (never pulled forward), so later cuts stay on the beat
        parts.append(f"[{i}:v]fps={fps},trim=start={p['from']:.4f},setpts=PTS-STARTPTS,"
                     f"tpad=stop_mode=clone:stop_duration=2,trim=end_frame={p['frames']},setpts=PTS-STARTPTS,"
                     f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h},setsar=1[v{i}]")
    n = len(sources)
    inputs += ["-i", song["local"]]
    vlabels = "".join(f"[v{i}]" for i in range(n))
    ass_path = str(ass).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    parts.append(f"{vlabels}concat=n={n}:v=1:a=0,format=yuv420p,"
                 f"subtitles=filename='{ass_path}':fontsdir={FONT_DIR},"
                 f"fade=t=out:st={total - fade_to_black:.3f}:d={fade_to_black}[v]")
    a, b = float(song["start"]), float(song["end"])
    parts.append(f"[{n}:a]atrim={a}:{b},asetpts=N/SR/TB,aresample=48000,aformat=channel_layouts=stereo,"
                 f"afade=t=in:d=0.02,afade=t=out:st={total - song_fade:.3f}:d={song_fade},"
                 f"apad=whole_dur={total:.3f},atrim=0:{total:.3f},loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    ff(*inputs, "-filter_complex", ";".join(parts), "-map", "[v]", "-map", "[a]",
       "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", fps, "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.3f}", "-movflags", "+faststart", out_file)
    return Path(out_file)


def run(request_path, out_dir, r2mod=None):
    req = json.loads(Path(request_path).read_text())
    slug = req["slug"]
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    out_r2 = req.get("out_r2", f"work/{slug}/final/").rstrip("/") + "/"
    fps, size = int(req.get("fps", 24)), tuple(req.get("size", [1920, 1080]))
    if r2mod is None:
        import r2 as r2mod
    song = dict(req["song"])
    plan, total = frame_plan(req["parts"], fps)
    if abs(total - (float(song["end"]) - float(song["start"]))) > 0.05:
        raise SystemExit(f"the parts last {total:.3f} s but the song cut lasts "
                         f"{float(song['end']) - float(song['start']):.3f} s")
    report = {"slug": slug, "request": str(request_path), "seconds": round(total, 3), "parts": [], "r2": {},
              "made_with": {"song": song.get("made_with", ""), "parts": [], "join": "tools/music_video.py (ffmpeg)"},
              "spent_usd": 0.0, "problems": []}

    song["local"] = str(out / ("song" + Path(song["r2"]).suffix))
    if not Path(song["local"]).exists():
        r2mod.get(song["r2"], song["local"])
    sources = []
    for i, part in enumerate(req["parts"]):
        src, rep = part_source(part, r2mod, out, i)
        sources.append(src)
        have = seconds_of(src)
        need = float(part["use"][1])
        if have + 0.02 < need:
            report["problems"].append(f"part {i + 1} is {have:.2f} s, {need:.2f} s asked: its last frame is held")
        spent = float(rep.get("spent_usd", 0) or 0)
        report["spent_usd"] += spent
        review = rep.get("astra_review") or {}
        report["parts"].append({"part": i + 1, "report": part.get("report"), "film": (rep.get("r2") or {}).get("film"),
                                "take": rep.get("chosen_take"), "use": part["use"],
                                "film_start": round(plan[i]["film_start"], 3), "spent_usd": round(spent, 4),
                                "overall": review.get("overall")})
        mw = (rep.get("made_with") or {}).get("video")
        if mw and mw not in report["made_with"]["parts"]:
            report["made_with"]["parts"].append(mw)
    report["spent_usd"] = round(report["spent_usd"], 4)

    offset = float(song["start"])
    ass = out / f"{slug}.ass"
    ass.write_text(captions_ass(req, offset, total, size))
    srt = out / f"{slug}.srt"
    srt.write_text(captions_srt(req, offset, total))
    film = render(sources, plan, total, song, ass, out / f"{slug}.mp4", size, fps,
                  float(req.get("fade_to_black", 1.2)), float(song.get("fade_out", 2.0)))
    poster = out / f"{slug}-poster.jpg"
    ff("-ss", req.get("poster_at", total / 2), "-i", film, "-frames:v", "1", "-q:v", "3", poster)

    for name, f, ctype in ((f"{slug}.mp4", film, "video/mp4"), (f"{slug}-poster.jpg", poster, "image/jpeg"),
                           (f"{slug}.srt", srt, "application/x-subrip")):
        r2mod.put(out_r2 + name, f, ctype)
        report["r2"][name.rsplit(".", 1)[-1] if name != f"{slug}-poster.jpg" else "poster"] = out_r2 + name
    report["seconds_out"] = round(seconds_of(film), 3)
    rpath = Path(os.environ.get("MUSIC_VIDEO_REPORTS", REPORTS)) / f"{slug}.json"
    rpath.parent.mkdir(parents=True, exist_ok=True)
    rpath.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: report[k] for k in ("seconds", "seconds_out", "spent_usd", "r2", "problems")}, indent=1))
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("request")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.request, a.out)
