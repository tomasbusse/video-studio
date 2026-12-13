#!/usr/bin/env python3
"""Chalkboard vocabulary film (Travel English series):  python3 build_vocab.py <episode-dir> [stage ...]

One episode.json (the shape of tests/test_vocab.py's EP) -> the 9:16 Short and the 16:9 film, as the first film of the
series (Airport English, 2026-11-06) was made by hand. Stages (default all, in this order):
  voice      Gemini TTS per line through make_long.speak (only the sound of Gemini's WAV: no click, no noise burst);
             the guest's sentences and the quiz answers in British English; each line checked for bursts again
  layout     assets/timeline.json (vocab.timeline), vo.wav and the presenter's two sound cuts hook.wav and outro.wav
  presenter  PAID: Atmee clips of the presenter for the hook and the outro, 9:16 (720x1280) and 16:9 (1280x720),
             1.4 credits up to 10 s, 2 up to 15 s; kept by sound and size, never bought twice; each one lip-checked
  clips      PAID: one Pika clip per word (text-to-video, 7 s, 768p, 16:9), about $0.14 each; kept by prompt
  assets     fonts, GSAP, James's clip, the presenter portrait and the music bed, all from the first film
  mix        assets/mix.wav: voices and James over the bed, the bed ducked under speech
  html       portrait/ and landscape/ pages (vocab.page) + hyperframes check
  render     both shapes (hyperframes 0.8.181)
  master     -14 LUFS, true peak under -1 dBTP: renders/<slug>-916-final.mp4, renders/<slug>-169-final.mp4
  qc         video-qc on both finals (renders/qc-<shape>.json)
Run unsandboxed (network, Doppler, npx). Keys are never printed.
"""
import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vocab  # noqa: E402

SONGFILM = Path.home() / "apps/music/.claude/worktrees/i18n/videos/_songfilm"   # voice reader, Atmee client, lip check
SERIES = Path.home() / "apps/video-generator/explainers/2026-11-06-airport-vocab-short"   # the first film's presenter, James, bed, fonts
HF = "hyperframes@0.8.181"
FF = ["ffmpeg", "-v", "error", "-y"]
STAGES = ["voice", "layout", "presenter", "clips", "assets", "mix", "html", "render", "master", "qc"]
VOICE = "Aoede"
SHAPES = {"portrait": (720, 1280, "", "916"), "landscape": (1280, 720, "-169", "169")}
# "speaks ... saying every word" or Atmee returns a silent smile and charges for it (2026-11-11)
PROMPT = ("One single continuous shot with no cuts and a static camera, framed exactly as in the image. She speaks directly to the camera, "
          "saying every word of the audio clearly, with clearly visible lip and jaw movement from the first word to the last, small natural head movements.")
BED = 0.16           # the music bed under the voices (the first film's bed, mixed lower than speech)


def lines(ep: dict) -> list[dict]:
    """Every spoken line in film order: id, text, language (None = German or mixed: Gemini picks; en-GB = a sentence in English)."""
    out = [{"id": f"h{i}", "text": t, "language": None} for i, t in enumerate(ep["hook"]["say"], 1)]
    for n, w in enumerate(ep["words"], 1):
        out += [{"id": f"w{n}a", "text": w["say_a"], "language": None, "parts": word_parts(w)},
                {"id": f"w{n}b", "text": w["say_b"], "language": "en-GB"}]
    out.append({"id": "q0", "text": ep["quiz"]["intro"], "language": None})
    out += [{"id": f"a{n}", "text": q["say"], "language": "en-GB"} for n, q in enumerate(ep["quiz"]["items"], 1)]
    out.append({"id": "qe", "text": ep["quiz"]["end"], "language": None})
    out += [{"id": f"o{i}", "text": t, "language": None} for i, t in enumerate(ep["outro"]["say"], 1)]
    return out


def word_parts(w: dict) -> list[dict]:
    """The word line in two calls: the English item in a British voice, then its German meaning in a German one. Spoken as
    one call, "Pay by card. Mit Karte zahlen." carried the English accent into the German half (2026-11-21)."""
    english, _, german = w["say_a"].partition(". ")
    if not german:
        english, german = w["say_a"], w["de"].removeprefix("= ")
    else:
        english += "."
    return [{"text": english, "language": "en-GB"}, {"text": german, "language": "de-DE"}]


PART_GAP = 0.3       # silence between the English item and its German meaning


def wide_from_tall(top: int) -> str:
    """ffmpeg filter that cuts a 16:9 picture out of a 720x1280 presenter clip, from `top` px down (head and shoulders)."""
    return f"crop=720:405:0:{top},scale=1280:720:flags=lanczos"


def tall_in_wide() -> str:
    """ffmpeg filter graph that puts a 720x1280 presenter clip into a 1280x720 picture: the whole clip in the middle, over a
    blurred, filled copy of itself (a 16:9 crop cut off her mouth or her head)."""
    return ("split[a][b];[a]scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,boxblur=24:2[bg];"
            "[b]scale=-2:720:flags=lanczos[fg];[bg][fg]overlay=(W-w)/2:0")


def _engine():
    sys.path.insert(0, str(SONGFILM))
    import atmee, make_long, make_presenter   # noqa: E401
    return atmee, make_long, make_presenter


def _h(*parts) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:10]


def _sec(f: Path) -> float:
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]))


def _line_file(d: Path, line: dict) -> Path:
    key = json.dumps(line["parts"]) if line.get("parts") else _h(VOICE, line["language"], line["text"])
    return d / "assets" / "lines" / f"{line['id']}-{_h(VOICE, key)}.wav"


def _speak(make_long, make_presenter, text: str, language, out: Path) -> None:
    for attempt in range(3):
        make_long.speak(text, VOICE, out, language)
        hits = make_presenter.noise(out)
        if not hits:
            return
        print(f"  {out.name}: noise burst at {hits[:3]} s, speaking it again")
    sys.exit(f"voice line still has a noise burst: {out}")


def _cost(d: Path, item: str, what: str) -> None:
    f = d / "assets" / "costs.json"
    c = json.loads(f.read_text()) if f.exists() else {}
    c[item] = what
    f.write_text(json.dumps(c, indent=1))


def stage_voice(d, ep):
    _, make_long, make_presenter = _engine()
    (d / "assets" / "lines").mkdir(parents=True, exist_ok=True)
    for line in lines(ep):
        out = _line_file(d, line)
        if out.exists():
            continue
        if line.get("parts"):
            pieces = []
            for k, p in enumerate(line["parts"]):
                piece = out.with_name(f"{out.stem}-p{k}.wav")
                _speak(make_long, make_presenter, p["text"], p["language"], piece)
                pieces.append(piece)
            ins = [x for p in pieces for x in ("-i", str(p))]
            joined = f"[0:a]apad=pad_dur={PART_GAP}[g];[g][1:a]concat=n=2:v=0:a=1"
            subprocess.run([*FF, *ins, "-filter_complex", joined, "-ar", "48000", "-ac", "2", str(out)], check=True)
            for p in pieces:
                p.unlink()
        else:
            _speak(make_long, make_presenter, line["text"], line["language"], out)
        print(f"  {line['id']} {_sec(out):.2f} s  {line['text']}")


def stage_layout(d, ep):
    a = d / "assets"
    ls = lines(ep)
    dur = {l["id"]: round(_sec(_line_file(d, l)), 2) for l in ls}
    tl = vocab.timeline(dur, n_words=len(ep["words"]), n_quiz=len(ep["quiz"]["items"]),
                        hook=[f"h{i}" for i in range(1, len(ep["hook"]["say"]) + 1)], outro=[f"o{i}" for i in range(1, len(ep["outro"]["say"]) + 1)])
    (a / "timeline.json").write_text(json.dumps(tl, indent=1))
    ins, filt = [], []
    for i, l in enumerate(ls):
        ins += ["-i", str(_line_file(d, l))]
        ms = int(round(tl["pos"][l["id"]] * 1000))
        filt.append(f"[{i}:a]aformat=channel_layouts=mono,adelay={ms}|{ms}[v{i}]")
    mix = "".join(f"[v{i}]" for i in range(len(ls))) + f"amix=inputs={len(ls)}:normalize=0,apad=whole_dur={tl['total']},atrim=0:{tl['total']}"
    subprocess.run([*FF, *ins, "-filter_complex", ";".join(filt) + ";" + mix, "-ar", "48000", "-ac", "1", str(a / "vo.wav")], check=True)
    for seg in ("hook", "outro"):
        s, e = tl["seg"][seg]
        subprocess.run([*FF, "-i", str(a / "vo.wav"), "-af", f"atrim={s}:{e},asetpts=N/SR/TB", "-ar", "48000", "-ac", "1", str(a / f"{seg}.wav")], check=True)
    print(f"  total {tl['total']} s, hook {tl['seg']['hook']}, outro {tl['seg']['outro']}")


def stage_presenter(d, ep):
    atmee, _, make_presenter = _engine()
    a = d / "assets"
    tl = json.loads((a / "timeline.json").read_text())
    portrait = SERIES / "assets" / "teacher.jpg"
    failed = []
    for seg in ("hook", "outro"):
        wav = a / f"{seg}.wav"
        s, e = tl["seg"][seg]
        seconds = int(round(e - s))
        for shape, (w, h, sfx, _) in SHAPES.items():
            stem = a / "atmee" / f"{seg}{sfx}-{_h(wav.read_bytes().hex()[:20000], w, h)}"
            stem.parent.mkdir(exist_ok=True)
            clip, lip = Path(f"{stem}.mp4"), Path(f"{stem}.lip.json")
            if shape == "landscape" and seg in ep.get("tall_in_wide", []):    # no paid clip: the tall one, set in a wide picture
                src = a / f"atmee-{seg}.mp4"
                subprocess.run([*FF, "-i", str(src), "-filter_complex", tall_in_wide(), "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-an",
                                str(a / f"atmee-{seg}{sfx}.mp4")], check=True)
                print(f"  {seg} {shape}: the 9:16 clip set in a wide picture, nothing bought")
                continue
            if not clip.exists():
                print(f"  {seg} {shape}: ordering a {seconds} s clip ({w}x{h})")
                atmee.clip(str(stem), str(portrait), str(wav), seconds, PROMPT, w=w, h=h)
                _cost(d, f"atmee-{seg}{sfx}", f"{seconds} s at {w}x{h}")
            if not lip.exists():
                lip.write_text(json.dumps(make_presenter.lip_check(clip, wav, seconds), indent=1) + "\n")
            m = json.loads(lip.read_text())
            bad = [c for c in m.get("codes", []) if c in ("corr", "face", "cut", "still")]
            print(f"  {seg} {shape}: corr {m.get('corr')}, still {m.get('still_share', 0):.0%}" + (f"  FAIL {m.get('fail')}" if bad else ""))
            if bad:
                failed.append(f"{seg} {shape} ({clip.name})")
            shutil.copy(clip, a / f"atmee-{seg}{sfx}.mp4")
    if failed:
        sys.exit("presenter clips that do not speak: " + ", ".join(failed) + " (move the clip and its .lip.json aside, write a take number into <stem>.take, run presenter again)")


def stage_clips(d, ep):
    a = d / "assets"
    for w in ep["words"]:
        out, rec = a / f"v-{w['id']}.mp4", a / f"v-{w['id']}.json"
        if out.exists() and rec.exists() and json.loads(rec.read_text()).get("prompt") == w["pika"]:
            continue
        r = subprocess.run([str(Path.home() / "apps/avatar-tests/pika.sh"), w["pika"], "", "7", "768p", "16:9"], capture_output=True, text=True)
        saved = next((l.split()[1] for l in r.stdout.splitlines() if l.startswith("saved ")), None)
        if r.returncode or not saved:
            sys.exit(f"Pika clip for {w['id']} failed: {(r.stdout + r.stderr)[-400:]}")
        shutil.move(saved, out)
        meta = json.loads(Path(saved[:-4] + ".json").read_text())
        rec.write_text(json.dumps({"prompt": w["pika"], "cost_usd": meta.get("cost_usd")}, indent=1))
        _cost(d, f"pika-{w['id']}", f"$ {meta.get('cost_usd')}")
        print(f"  clip {w['id']}: {out.name} (${meta.get('cost_usd')})")


def stage_assets(d, ep):
    a = d / "assets"
    for f in ("gsap.min.js", "kalam-400.woff2", "kalam-700.woff2", "james-sponge.mp4", "music.wav", "teacher.jpg"):
        if not (a / f).exists():
            shutil.copy(SERIES / "assets" / f, a / f)


def stage_html(d, ep):
    a = d / "assets"
    tl = json.loads((a / "timeline.json").read_text())
    for shape in SHAPES:
        p = d / shape
        (p / "assets").mkdir(parents=True, exist_ok=True)
        for f in a.iterdir():
            if f.is_file() and f.suffix in (".mp4", ".wav", ".js", ".woff2", ".jpg") and not f.name.startswith(("hook", "outro", "vo")):
                if not f.name.startswith("atmee-") or (f.name.endswith("-169.mp4") == (shape == "landscape")):
                    dst = p / "assets" / f.name
                    if not dst.exists() or dst.stat().st_mtime < f.stat().st_mtime:
                        shutil.copy(f, dst)
        (p / "index.html").write_text(vocab.page(ep, tl, shape))
        (p / "meta.json").write_text(json.dumps({"id": f"{ep['slug']}-{SHAPES[shape][3]}", "name": ep["header"]["left"]}))
        (p / "hyperframes.json").write_text(json.dumps({"paths": {"assets": "assets"}, "media": {"autoProxy": True}}, indent=1))
        subprocess.run(["npx", "--yes", HF, "check"], cwd=p, check=True)


def stage_mix(d, ep):
    a = d / "assets"
    tl = json.loads((a / "timeline.json").read_text())
    js = tl["seg"]["james"][0]
    ms = int(round(js * 1000))
    total = tl["total"]
    filt = (f"[2:a]atrim=1.9:7.37,asetpts=N/SR/TB,highpass=f=80,loudnorm=I=-16:TP=-2,aformat=channel_layouts=mono,adelay={ms}|{ms},apad=whole_dur={total}[j];"
            f"[0:a][j]amix=inputs=2:normalize=0,asplit=2[voice][key];"
            f"[1:a]atrim=0:{total},volume={BED},aformat=channel_layouts=stereo[bed];"
            f"[bed][key]sidechaincompress=threshold=0.03:ratio=4:attack=20:release=400[ducked];"
            f"[voice]aformat=channel_layouts=stereo[v2];[v2][ducked]amix=inputs=2:normalize=0,atrim=0:{total},afade=t=out:st={total - 1.2}:d=1.2")
    subprocess.run([*FF, "-i", str(a / "vo.wav"), "-i", str(a / "music.wav"), "-i", str(a / "james-sponge.mp4"),
                    "-filter_complex", filt, "-ar", "48000", "-ac", "2", str(a / "mix.wav")], check=True)
    for shape in SHAPES:
        (d / shape / "assets").mkdir(parents=True, exist_ok=True)
        shutil.copy(a / "mix.wav", d / shape / "assets" / "mix.wav")


def stage_render(d, ep):
    (d / "renders").mkdir(exist_ok=True)
    for shape, (*_, tag) in SHAPES.items():
        subprocess.run(["npx", "--yes", HF, "render", "--quality", "delivery", "--fps", "30", "-o", str(d / "renders" / f"{ep['slug']}-{tag}.mp4")],
                       cwd=d / shape, check=True)


def stage_master(d, ep):
    for shape, (*_, tag) in SHAPES.items():
        src, out = d / "renders" / f"{ep['slug']}-{tag}.mp4", d / "renders" / f"{ep['slug']}-{tag}-final.mp4"
        for limit in (0.74, 0.68, 0.62):   # tighten the limiter until the true peak is under -1 dBTP
            subprocess.run([*FF, "-i", str(src), "-c:v", "copy", "-af",
                            f"acompressor=threshold=-20dB:ratio=3:attack=5:release=120,loudnorm=I=-13.5:TP=-2:LRA=9,alimiter=limit={limit}:level=false",
                            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(out)], check=True)
            q = subprocess.run(["video-qc", str(out)], capture_output=True, text=True).stdout
            if '"failures": []' in q:
                break


def stage_qc(d, ep):
    bad = []
    for shape, (*_, tag) in SHAPES.items():
        out = d / "renders" / f"{ep['slug']}-{tag}-final.mp4"
        q = subprocess.run(["video-qc", str(out)], capture_output=True, text=True).stdout
        (d / "renders" / f"qc-{shape}.json").write_text(q)
        ok = '"failures": []' in q
        print(f"  qc {shape}: {'pass' if ok else 'FAIL'}  {out}")
        if not ok:
            bad.append(shape)
    if bad:
        sys.exit(f"qc failed: {', '.join(bad)} (renders/qc-<shape>.json)")


RUN = {"voice": stage_voice, "layout": stage_layout, "presenter": stage_presenter, "clips": stage_clips, "assets": stage_assets,
       "html": stage_html, "mix": stage_mix, "render": stage_render, "master": stage_master, "qc": stage_qc}


def main(argv: list[str]) -> None:
    if not argv or argv[0].startswith("-"):
        sys.exit(__doc__)
    d = Path(argv[0]).resolve()
    stages = argv[1:] or STAGES
    if unknown := [s for s in stages if s not in STAGES]:
        sys.exit(f"unknown stage: {', '.join(unknown)} (stages: {' '.join(STAGES)})")
    ep = json.loads((d / "episode.json").read_text())
    (d / "assets").mkdir(exist_ok=True)
    for s in STAGES:
        if s in stages:
            print(f"- {s}")
            RUN[s](d, ep)


if __name__ == "__main__":
    main(sys.argv[1:])
