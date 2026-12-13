#!/usr/bin/env python3
"""Chart lesson film:  python3 build.py <episode-dir> [stage ...]

One episode.json (film.py's shape) -> the 16:9 film. Stages (default all, in this order):
  voice      Gemini TTS per line (host: German and English parts in their own language; Ben and Sarah: British English),
             each checked for noise bursts and levelled; a line is named after its voice and text, never spoken twice
Run unsandboxed (network, Doppler, npx). Keys are never printed.
"""
import hashlib
import json
import re
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import film  # noqa: E402

SONGFILM = Path.home() / "apps/music/.claude/worktrees/i18n/videos/_songfilm"   # Gemini voice, Atmee client, lip check
FF = ["ffmpeg", "-v", "error", "-y"]


def _h(*parts) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:10]


def line_file(d: Path, line: dict) -> Path:
    return d / "assets" / "lines" / f"{line['id']}-{_h(line['voice'], json.dumps(line['parts'], ensure_ascii=False))}.wav"


def _engine():
    sys.path.insert(0, str(SONGFILM))
    import atmee, make_long, make_presenter   # noqa: E401
    return atmee, make_long, make_presenter


def tts_parts(line: dict) -> list[dict]:
    """The parts as Gemini gets them: accent notes (never read aloud) in front of the English text."""
    return [{"text": p.get("notes", "") + p["text"], "language": p["language"]} for p in line["parts"]]


def gemini_speak(line: dict, out: Path) -> None:
    """One line in Gemini's voice, spoken part by part, again when a noise burst is found, then levelled (mono 48 kHz)."""
    _, _, mp = _engine()
    raw = out.with_suffix(".tts.wav")
    for _ in range(3):
        _, make_long, _ = _engine()
        speak_checked(line, raw, speak_part=make_long.speak, hear=fluid_hear, join=join_parts)
        if not mp.noise(raw):
            break
    else:
        sys.exit(f"voice {line['id']} still has a noise burst: {raw}")
    subprocess.run([*FF, "-i", str(raw), "-af", mp.LEVEL, "-ar", "48000", "-ac", "1", str(out)], check=True)
    raw.unlink()


def stage_voice(d: Path, ep: dict, speak=None) -> None:
    speak = speak or gemini_speak
    (d / "assets" / "lines").mkdir(parents=True, exist_ok=True)
    for line in film.spoken_lines(ep):
        out = line_file(d, line)
        if not out.exists():
            speak(line, out)


STAGES = ["voice"]
RUN = {"voice": stage_voice}


def main(argv: list[str]) -> None:
    if not argv or argv[0].startswith("-"):
        sys.exit(__doc__)
    d = Path(argv[0]).resolve()
    stages = argv[1:] or STAGES
    if unknown := [s for s in stages if s not in STAGES]:
        sys.exit(f"unknown stage: {', '.join(unknown)} (stages: {' '.join(STAGES)})")
    ep = json.loads((d / "episode.json").read_text())
    for s in STAGES:
        if s in stages:
            print(f"- {s}", flush=True)
            RUN[s](d, ep)



def mix_filter(placed: list, total: float) -> str:
    """ffmpeg filter: every voice file (input k) delayed to its start, all summed (no music), padded to the film's length."""
    parts = [f"[{k}:a]aformat=sample_rates=48000:channel_layouts=mono,adelay={round(t * 1000)}|{round(t * 1000)}[v{k}]" for k, (_, t) in enumerate(placed)]
    ins = "".join(f"[v{k}]" for k in range(len(placed)))
    return ";".join(parts) + f";{ins}amix=inputs={len(placed)}:normalize=0,apad=whole_dur={total},atrim=0:{total}[out]"


def seconds(f: Path) -> float:
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]))


def james_cut_fresh(out: Path, j: dict) -> bool:
    """True when out is already the cut of this source and span (its .cut.json says so): a changed from/to cuts again."""
    note = out.with_suffix(".cut.json")
    return out.exists() and note.exists() and json.loads(note.read_text()) == {k: j[k] for k in ("src", "from", "to")}


def james_cut_done(out: Path, j: dict) -> None:
    out.with_suffix(".cut.json").write_text(json.dumps({k: j[k] for k in ("src", "from", "to")}))


JAMES_LUFS = -19.0   # the presenter's lines measure about -19.3 LUFS; James was 1-3 dB quieter (Neon, 2026-11-22)
JAMES_EVEN = "highpass=f=80,acompressor=threshold=-26dB:ratio=2.5:attack=10:release=200:makeup=2"


def lufs(f: Path) -> float:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(f), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", out)[-1])


def james_sound(d: Path, ep: dict) -> dict:
    """James's own voice, cut from his clip (no music after his last word), evened out and brought to the presenter's
    loudness, as assets/james-<id>.wav per James beat."""
    out = {}
    for beat in ep["beats"]:
        if "james" in beat:
            j = beat["james"]
            wav = d / "assets" / f"james-{beat['id']}.wav"
            length = round(j["to"] - j["from"], 2)
            if not james_cut_fresh(wav, j):
                raw = wav.with_suffix(".even.wav")
                subprocess.run([*FF, "-ss", str(j["from"]), "-t", str(length), "-i", str(Path(j["src"]).expanduser()), "-vn", "-af", JAMES_EVEN,
                                "-ar", "48000", "-ac", "1", str(raw)], check=True)
                subprocess.run([*FF, "-i", str(raw), "-af", f"volume={JAMES_LUFS - lufs(raw):.2f}dB,afade=t=in:d=0.05,afade=t=out:st={length - 0.15}:d=0.15",
                                "-ar", "48000", "-ac", "1", str(wav)], check=True)
                raw.unlink()
                james_cut_done(wav, j)
            out[beat["id"]] = wav
    return out


def stage_layout(d: Path, ep: dict) -> None:
    """assets/timeline.json (beats, shots) from the measured voices, and assets/mix.wav: the whole film's sound."""
    a = d / "assets"
    lines = film.spoken_lines(ep)
    dur = {l["id"]: round(seconds(line_file(d, l)), 2) for l in lines}
    tl = film.timeline(ep, dur)
    shots = film.shots(ep, tl)
    (a / "timeline.json").write_text(json.dumps({**tl, "shots": shots}, indent=1))
    when = {b["id"]: b["speech"] for b in tl["beats"]}
    placed = [(line_file(d, l), when[l["id"]][0]) for l in lines] + [(w, when[bid][0]) for bid, w in james_sound(d, ep).items()]
    ins = [x for f, _ in placed for x in ("-i", str(f))]
    subprocess.run([*FF, *ins, "-filter_complex", mix_filter(placed, tl["total"]), "-map", "[out]", "-ar", "48000", "-ac", "2", str(a / "mix.wav")], check=True)
    (d / "captions.de.vtt").write_text(film.vtt(ep, tl))
    print(f"  total {tl['total']} s, {len(shots)} shots, problems: {film.number_problems(ep) or 'none'}")


STAGES.append("layout")
RUN["layout"] = stage_layout


TALK_MAX = 9.5       # Atmee froze (a silent smile) on talks of 9.5-13 s, 2026-11-21: shorten the text instead
PORTRAIT = "stills/host.jpg"


def talk_order(tid: str, voice: float) -> int:
    if voice > TALK_MAX:
        sys.exit(f"talk '{tid}' is {round(voice, 1)} s long: over {TALK_MAX} s Atmee freezes, shorten its text")
    return -(-int(voice * 100) // 100)


def stage_presenter(d: Path, ep: dict) -> None:
    """PAID: one Atmee clip (1280x720, 1.4 credits up to 10 s) per on-camera talk, of the presenter saying the line; kept by
    voice file, never bought twice; each one lip-checked."""
    atmee, _, mp = _engine()
    portrait = d / PORTRAIT
    w, h, prompt = mp.clip_request({"pronoun": "He", "clipSize": [1280, 720]})
    failed = []
    for line in film.spoken_lines(ep):
        beat = next(b for b in ep["beats"] if b["id"] == line["id"])
        if not beat.get("talk"):
            continue
        voice = line_file(d, line)
        stem = d / "assets" / "talk" / voice.stem
        stem.parent.mkdir(parents=True, exist_ok=True)
        clip, lip = Path(f"{stem}.mp4"), Path(f"{stem}.lip.json")
        secs = seconds(voice)
        if not clip.exists():
            print(f"  talk {line['id']}: {secs:.1f} s, ordering a clip", flush=True)
            atmee.clip(str(stem), str(portrait), str(voice), talk_order(line["id"], secs), prompt, w=w, h=h)
        if not lip.exists():
            lip.write_text(json.dumps(mp.lip_check(clip, voice, secs), indent=1) + "\n")
        m = json.loads(lip.read_text())
        bad = [c for c in m.get("codes", []) if c in ("corr", "face", "cut", "still")]
        print(f"  talk {line['id']}: corr {m.get('corr')}" + (f"  FAIL {bad}" if bad else ""), flush=True)
        if bad:
            failed.append(line["id"])
    if failed:
        sys.exit("talk clips that do not speak: " + ", ".join(failed) + " (move the clip and .lip.json aside and run presenter again)")


STAGES.append("presenter")
RUN["presenter"] = stage_presenter


PIKA = Path.home() / "apps/avatar-tests/pika.sh"


def pika_make(prompt: str, still: Path, out: Path) -> float:
    """PAID: one 7 s Pika H3 Flex image-to-video clip (768p) from our still; its sound is dropped. Returns the cost in USD."""
    r = subprocess.run([str(PIKA), prompt, str(still), "7", "768p", "16:9"], capture_output=True, text=True)
    saved = next((l.split()[1] for l in r.stdout.splitlines() if l.startswith("saved ")), None)
    if r.returncode or not saved:
        sys.exit(f"Pika clip {out.name} failed: {(r.stdout + r.stderr)[-400:]}")
    subprocess.run([*FF, "-i", saved, "-an", "-c:v", "copy", str(out)], check=True)
    return json.loads(Path(saved[:-4] + ".json").read_text()).get("cost_usd", 0)


def stage_clips(d: Path, ep: dict, make=None) -> None:
    make = make or pika_make
    a = d / "assets"
    a.mkdir(parents=True, exist_ok=True)
    for name, c in ep.get("clips", {}).items():
        out, rec = a / f"clip-{name}.mp4", a / f"clip-{name}.json"
        key = _h(c["prompt"], c["still"])
        if out.exists() and rec.exists() and json.loads(rec.read_text()).get("key") == key:
            continue
        cost = make(c["prompt"], d / c["still"], out)
        rec.write_text(json.dumps({"key": key, "prompt": c["prompt"], "cost_usd": cost}, indent=1))
        print(f"  clip {name}: $ {cost}", flush=True)


STAGES.append("clips")
RUN["clips"] = stage_clips


HF = "hyperframes@0.8.181"
YTM_FONTS = Path.home() / "apps/music/videos/you-told-me-atmee/landscape/assets"


def clip_source(a: Path, name: str) -> Path:
    """The meeting clip the film plays: the one with our chart on its wall screen when the screens stage made it."""
    screen = a / f"clip-{name}-screen.mp4"
    return screen if screen.exists() else a / f"clip-{name}.mp4"


def comp_media(ep: dict, talk_seconds: dict, clip_seconds: dict, talk_leads: dict | None = None) -> dict:
    """What page.page needs to know about the composition's files (paths inside comp/)."""
    james = next((b for b in ep["beats"] if "james" in b), None)
    clips = {n: {"src": f"assets/clip-{n}.mp4", "seconds": clip_seconds[n], "still": f"assets/still-{n}.jpg"} for n in ep.get("clips", {})}
    leads = talk_leads or {}
    return {"talk": {t: {"src": f"assets/talk-{t}.mp4", "media_start": leads.get(t, 0.0), "seconds": s} for t, s in talk_seconds.items()},
            "clips": clips, "james": {"src": f"assets/james-{james['id']}.mp4", "media_start": 0.0} if james else None,
            "james_clips": {b["id"]: {"src": f"assets/james-{b['id']}.mp4", "media_start": 0.0} for b in ep["beats"] if "james" in b},
            "james_last": {b["id"]: f"assets/james-{b['id']}-last.jpg" for b in ep["beats"] if "james" in b},
            "still": "assets/still-m-wide.jpg" if "m-wide" in ep.get("clips", {}) else "", "host": "assets/host.jpg"}


def _copy(src: Path, dst: Path) -> None:
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
        dst.write_bytes(src.read_bytes())


def stage_html(d: Path, ep: dict) -> None:
    """The HyperFrames composition comp/: every file it plays, index.html from page.py, then hyperframes check."""
    import page
    a, comp = d / "assets", d / "comp"
    ca = comp / "assets"
    ca.mkdir(parents=True, exist_ok=True)
    tl = json.loads((a / "timeline.json").read_text())
    for f in ("gsap.min.js", "Inter-400.woff2", "Inter-700.woff2"):
        _copy((YTM_FONTS / f) if f == "gsap.min.js" else (YTM_FONTS / "fonts" / f), ca / f)
    _copy(SONGFILM / "fonts" / "kalam-700.woff2", ca / "kalam-700.woff2")
    _copy(a / "mix.wav", ca / "mix.wav")
    _copy(d / PORTRAIT, ca / "host.jpg")
    talk_seconds, talk_leads = {}, {}
    for line in film.spoken_lines(ep):
        if next(b for b in ep["beats"] if b["id"] == line["id"]).get("talk"):
            stem = a / "talk" / line_file(d, line).stem
            clip, withlead, note = Path(f"{stem}.mp4"), Path(f"{stem}-withlead.mp4"), Path(f"{stem}.lead")
            if withlead.exists() and note.exists():   # the clip as Atmee sent it: he moves before his first word, no still in front
                clip = withlead
                talk_leads[line["id"]] = round(json.loads(note.read_text())["found"]["cut"], 3)
            subprocess.run([*FF, "-i", str(clip), "-filter_complex", idle_tail_filter(seconds(clip)), "-map", "[v]", "-an", "-c:v", "libx264", "-crf", "14",
                            "-pix_fmt", "yuv420p", str(ca / f"talk-{line['id']}.mp4")], check=True)
            talk_seconds[line["id"]] = round(seconds(ca / f"talk-{line['id']}.mp4"), 2)
    clip_seconds = {}
    for n, c in ep.get("clips", {}).items():
        dst, src = ca / f"clip-{n}.mp4", clip_source(a, n)
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
            subprocess.run([*FF, *clip_copy_args(src, dst, c.get("trim", 0.0))], check=True)
            (ca / f"still-{n}.jpg").unlink(missing_ok=True)
        clip_seconds[n] = round(seconds(ca / f"clip-{n}.mp4"), 2)
        still = ca / f"still-{n}.jpg"
        if not still.exists():
            subprocess.run([*FF, "-i", str(ca / f"clip-{n}.mp4"), "-frames:v", "1", "-q:v", "2", str(still)], check=True)
    for beat in ep["beats"]:
        if "james" in beat:
            j, out = beat["james"], ca / f"james-{beat['id']}.mp4"
            if not james_cut_fresh(out, j):
                subprocess.run([*FF, "-ss", str(j["from"]), "-t", str(round(j["to"] - j["from"], 2)), "-i", str(Path(j["src"]).expanduser()), "-an",
                                "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720", "-r", "30", "-c:v", "libx264", "-crf", "16",
                                "-pix_fmt", "yuv420p", str(out)], check=True)
                james_cut_done(out, j)
            last = ca / f"james-{beat['id']}-last.jpg"
            if not last.exists() or last.stat().st_mtime < out.stat().st_mtime:
                subprocess.run([*FF, "-sseof", "-0.1", "-i", str(out), "-frames:v", "1", "-q:v", "2", str(last)], check=True)
    media = comp_media(ep, talk_seconds, clip_seconds, talk_leads)
    (comp / "index.html").write_text(page.page(ep, tl, tl["shots"], media))
    (comp / "meta.json").write_text(json.dumps({"id": ep["slug"], "name": ep["title"]}))
    (comp / "hyperframes.json").write_text(json.dumps({"paths": {"assets": "assets"}, "media": {"autoProxy": True}}, indent=1))
    subprocess.run(["npx", "--yes", HF, "check"], cwd=comp, check=True)


STAGES.append("html")
RUN["html"] = stage_html


RENDER_LONG = SONGFILM / "factory" / "render-long.sh"


def stage_render(d: Path, ep: dict) -> None:
    """The composition rendered on a Hetzner factory server (created, used, deleted); CHART_LOCAL=1 renders on this Mac."""
    out = d / "renders" / f"{ep['slug']}.mp4"
    out.parent.mkdir(exist_ok=True)
    if os.environ.get("CHART_LOCAL"):
        subprocess.run(["npx", "--yes", HF, "render", "--quality", "delivery", "--fps", "30", "-o", str(out)], cwd=d / "comp", check=True)
        return
    for attempt in (1, 2):    # "render_cancelled_parent_exited" hit 3 of 8 renders on 2026-11-21; the second try always worked
        if subprocess.run([str(RENDER_LONG), str(d / "comp"), str(out)]).returncode == 0 and out.exists():
            return
        print(f"  render try {attempt} failed", flush=True)
    sys.exit("render failed twice")


def stage_master(d: Path, ep: dict) -> None:
    """-14 LUFS, true peak under -1 dBTP: renders/<slug>-final.mp4 (no music, so the voices carry the loudness)."""
    src, out = d / "renders" / f"{ep['slug']}.mp4", d / "renders" / f"{ep['slug']}-final.mp4"
    for limit in (0.74, 0.68, 0.62):
        subprocess.run([*FF, "-i", str(src), "-c:v", "copy", "-af",
                        f"acompressor=threshold=-20dB:ratio=3:attack=5:release=120,loudnorm=I=-13.5:TP=-2:LRA=9,alimiter=limit={limit}:level=false",
                        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(out)], check=True)
        q = subprocess.run(["video-qc", str(out)], capture_output=True, text=True).stdout
        if "true peak" not in q and "loudness" not in q.split('"failures"')[-1][:400]:
            break


def stage_qc(d: Path, ep: dict) -> None:
    out = d / "renders" / f"{ep['slug']}-final.mp4"
    q = subprocess.run(["video-qc", str(out)], capture_output=True, text=True).stdout
    (d / "renders" / "qc.json").write_text(q)
    print(q[-1500:])


STAGES += ["render", "master", "qc"]
RUN.update({"render": stage_render, "master": stage_master, "qc": stage_qc})


def short_audio_filter(segments: list, end: float) -> str:
    """ffmpeg filter on the final film (input 0): each cut's sound with a tiny fade at both ends, then the closing card's quiet."""
    parts = [f"[0:a]atrim={s['src']}:{round(s['src'] + s['dur'], 2)},asetpts=N/SR/TB,afade=t=in:d=0.04,afade=t=out:st={round(s['dur'] - 0.08, 2)}:d=0.08[s{k}]"
             for k, s in enumerate(segments)]
    return ";".join(parts) + ";" + "".join(f"[s{k}]" for k in range(len(segments))) + f"concat=n={len(segments)}:v=0:a=1,apad=pad_dur={end}[out]"


def stage_short(d: Path, ep: dict) -> None:
    """The 9:16 Short cut from the finished film (episode "short"): short/ composition, rendered on this Mac, mastered, checked."""
    import page
    tl = json.loads((d / "assets" / "timeline.json").read_text())
    plan = film.short_plan(ep, tl)
    sc = d / "short"
    ca = sc / "assets"
    ca.mkdir(parents=True, exist_ok=True)
    final = d / "renders" / f"{ep['slug']}-final.mp4"
    if not (ca / "film.mp4").exists() or (ca / "film.mp4").stat().st_mtime < final.stat().st_mtime:
        subprocess.run([*FF, *short_film_args(final, ca / "film.mp4")], check=True)
    for f in ("gsap.min.js", "Inter-400.woff2", "Inter-700.woff2"):
        _copy(d / "comp" / "assets" / f, ca / f)
    subprocess.run([*FF, "-i", str(final), "-filter_complex", short_audio_filter(plan["segments"], film.SHORT_END), "-map", "[out]",
                    "-ar", "48000", "-ac", "2", str(ca / "short.wav")], check=True)
    (sc / "index.html").write_text(page.short_page(ep, plan))
    (sc / "meta.json").write_text(json.dumps({"id": f"{ep['slug']}-short", "name": ep["title"] + " Short"}))
    (sc / "hyperframes.json").write_text(json.dumps({"paths": {"assets": "assets"}, "media": {"autoProxy": True}}, indent=1))
    subprocess.run(["npx", "--yes", HF, "check"], cwd=sc, check=True)
    raw, out = d / "renders" / f"{ep['slug']}-short.mp4", d / "renders" / f"{ep['slug']}-short-final.mp4"
    subprocess.run(["npx", "--yes", HF, "render", "--quality", "delivery", "--fps", "30", "-o", str(raw)], cwd=sc, check=True)
    subprocess.run([*FF, "-i", str(raw), "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-2:LRA=9,alimiter=limit=0.7:level=false",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(out)], check=True)
    q = subprocess.run(["video-qc", str(out)], capture_output=True, text=True).stdout
    (d / "renders" / "qc-short.json").write_text(q)
    print(q[-800:])


STAGES.append("short")
RUN["short"] = stage_short


def clip_copy_args(src, dst, trim: float = 0.0) -> list[str]:
    """ffmpeg arguments that copy a meeting clip into the composition, from `trim` seconds on (a Pika clip can open on
    the still's half-open mouth), without sound."""
    return [*(["-ss", str(trim)] if trim else []), "-i", str(src), "-an", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(dst)]


IDLE_TAIL = 0.5      # the presenter's last half second (silent, after his words) played back and forth once more


def idle_tail_filter(seconds: float, tail: float = IDLE_TAIL) -> str:
    """ffmpeg filter that ends a talk clip with its last `tail` seconds backwards and forwards again: he stays alive
    through the pause and the crossfade instead of freezing on the last frame (Neon saw 0.6-0.9 s freezes, 2026-11-21)."""
    s = round(seconds - tail, 3)
    return (f"[0:v]split=3[a][b][c];[b]trim=start={s},setpts=PTS-STARTPTS,reverse[r];[c]trim=start={s},setpts=PTS-STARTPTS[f];"
            f"[a][r][f]concat=n=3:v=1:a=0[v]")


def screen_quad(rgb):
    """The blank dark-blue wall screen in a meeting clip's first frame: its four corners (top-left, top-right,
    bottom-right, bottom-left) and its median colour. Light-blue shirts and glass are too bright to count. None: no screen."""
    import numpy as np
    r, g, b = (rgb[..., k].astype(int) for k in range(3))
    from scipy import ndimage
    m = (b > 70) & (b < 200) & (r < 80) & (b > r * 1.8) & (b > g * 1.3)
    labels, n = ndimage.label(m)
    best, best_area = None, 0
    for k, box in enumerate(ndimage.find_objects(labels), 1):    # the screen = the largest solid region (a jacket is ragged)
        area = int((labels[box] == k).sum())
        fill = area / ((box[0].stop - box[0].start) * (box[1].stop - box[1].start))
        if area >= 500 and fill >= 0.75 and area > best_area:
            best, best_area = k, area
    if best is None:
        return None, None
    m = labels == best
    ys, xs = np.nonzero(m)
    s, d = xs + ys, xs - ys
    corners = [(int(xs[i]), int(ys[i])) for i in (s.argmin(), d.argmax(), s.argmax(), d.argmin())]
    color = tuple(int(np.median(c[m])) for c in (r, g, b))
    return corners, color


SCREEN_PAD = 4


def screen_filter(quad: list, color: tuple, w: int, h: int) -> str:
    """ffmpeg filter (input 0 = meeting clip, input 1 = chart picture) that shows the chart on the clip's wall screen:
    the chart warped into the screen's corners, the screen's blue keyed out only inside the screen's box, so a hand in
    front of the screen stays in front and nothing else in the picture is touched."""
    (x0, y0), (x1, y1), (x3, y3), (x2, y2) = quad     # top-left, top-right, bottom-right, bottom-left
    bx, by = max(0, min(x0, x2) - SCREEN_PAD), max(0, min(y0, y1) - SCREEN_PAD)
    bw, bh = min(w, max(x1, x3) + SCREEN_PAD + 1) - bx, min(h, max(y2, y3) + SCREEN_PAD + 1) - by   # corners are pixels: inclusive
    hexc = "0x%02x%02x%02x" % color
    return (f"[0:v]split[base][src];[1:v]scale={w}:{h},setsar=1,perspective=x0={x0}:y0={y0}:x1={x1}:y1={y1}:x2={x2}:y2={y2}:x3={x3}:y3={y3}:sense=destination,"
            f"crop={bw}:{bh}:{bx}:{by}[c];[src]crop={bw}:{bh}:{bx}:{by},colorkey={hexc}:0.16:0.06[k];[c][k]overlay=format=auto[s];"
            f"[base][s]overlay={bx}:{by}:shortest=1[v]")


def stage_screens(d: Path, ep: dict) -> None:
    """Our chart on the meeting room's wall screen: each clip marked `screen: true` gets assets/clip-<name>-screen.mp4
    (the chart slide from page.screen_chart_page warped into the screen's corners, keyed only inside the screen)."""
    import numpy as np
    import page
    a, sc = d / "assets", d / "screen"
    (sc / "assets").mkdir(parents=True, exist_ok=True)
    for f in ("gsap.min.js", "Inter-700.woff2"):
        _copy((YTM_FONTS / f) if f == "gsap.min.js" else (YTM_FONTS / "fonts" / f), sc / "assets" / f)
    png = a / "screen-chart.png"
    html = page.screen_chart_page(ep)
    if not png.exists() or (sc / "index.html").read_text() != html if (sc / "index.html").exists() else True:
        (sc / "index.html").write_text(html)
        (sc / "meta.json").write_text(json.dumps({"id": "screen", "name": "screen"}))
        (sc / "hyperframes.json").write_text(json.dumps({"paths": {"assets": "assets"}}))
        shutil.rmtree(sc / "snap", ignore_errors=True)
        subprocess.run(["npx", "--yes", HF, "snapshot", "--at", "0.5", "--no-end", "--describe", "false", "-o", str(sc / "snap")], cwd=sc, check=True,
                       capture_output=True)
        shutil.copy(next((sc / "snap").glob("frame-*.png")), png)
    for n, c in ep.get("clips", {}).items():
        if not c.get("screen"):
            continue
        src, out = a / f"clip-{n}.mp4", a / f"clip-{n}-screen.mp4"
        if out.exists() and out.stat().st_mtime > max(src.stat().st_mtime, png.stat().st_mtime):
            continue
        w, h = (int(x) for x in subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                                          "-of", "csv=p=0", str(src)], text=True).strip().split(","))
        raw = subprocess.check_output([*FF, "-ss", str(c.get("trim", 0.0)), "-i", str(src), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        quad, color = screen_quad(np.frombuffer(raw, np.uint8).reshape(h, w, 3))
        if not quad:
            print(f"  {n}: no screen found, left as it is")
            continue
        subprocess.run([*FF, "-i", str(src), "-loop", "1", "-i", str(png), "-filter_complex", screen_filter(quad, color, w, h), "-map", "[v]", "-an",
                        "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(out)], check=True)
        print(f"  {n}: chart on the screen at {quad}")


STAGES.insert(STAGES.index("html"), "screens")
RUN["screens"] = stage_screens


PART_TRIES = 4


def fluid_hear(f: Path, language: str) -> str:
    """What fluidaudiocli hears in one spoken part (the part's own language: it keeps transcribing in the first one)."""
    js = f.with_suffix(".asr.json")
    subprocess.run(["fluidaudiocli", "transcribe", str(f), "--language", language[:2], "--output-json", str(js)], capture_output=True)
    try:
        return json.loads(js.read_text()).get("text", "")
    finally:
        js.unlink(missing_ok=True)


def speak_checked(line: dict, out: Path, speak_part, hear, join) -> None:
    """Every part spoken on its own and heard back; a part that does not say its text (words missing or invented) is
    spoken again, up to PART_TRIES times, then the build stops and names it."""
    pieces = []
    for k, p in enumerate(line["parts"]):
        piece = out.with_name(f"{out.stem}-part{k}.wav")
        # with the accent notes first; then without them (Gemini added "pounds" to "About 8,000" four times running, 2026-11-21)
        tries = [p.get("notes", "")] * PART_TRIES + ([""] * 2 if p.get("notes") else [])
        for notes in tries:
            speak_part(notes + p["text"], line["voice"], piece, p["language"])
            got = hear(piece, p["language"])
            if film.part_ok(p["text"], got):
                break
            print(f"  {line['id']} part {k}: heard {got!r} for {p['text']!r}, speaking it again", flush=True)
        else:
            sys.exit(f"{line['id']} part {k} never said {p['text']!r} (last heard: {got!r})")
        pieces.append(piece)
    join(pieces, out)


def join_filter(n: int, gap: float) -> str:
    """ffmpeg filter that joins n spoken parts with `gap` seconds of quiet between them (as make_presenter.say_parts)."""
    pads = "".join(f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo" + (f",apad=pad_dur={gap}" if k < n - 1 else "") + f"[p{k}];" for k in range(n))
    return pads + "".join(f"[p{k}]" for k in range(n)) + f"concat=n={n}:v=0:a=1"


def join_parts(pieces: list, out: Path) -> None:
    _, _, mp = _engine()
    ins = [x for p in pieces for x in ("-i", str(p))]
    subprocess.run([*FF, *ins, "-filter_complex", join_filter(len(pieces), mp.PART_GAP), "-ar", "48000", "-ac", "2", str(out)], check=True)
    for p in pieces:
        p.unlink()


def short_film_args(src, dst) -> list[str]:
    """ffmpeg arguments for the Short's copy of the film: a keyframe every 30 frames (the render seeks into it at every
    cut; HyperFrames warned that 8 s between keyframes causes seek failures and frozen frames)."""
    return ["-i", str(src), "-an", "-c:v", "libx264", "-crf", "16", "-r", "30", "-g", "30", "-keyint_min", "30", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(dst)]


if __name__ == "__main__":
    main(sys.argv[1:])
