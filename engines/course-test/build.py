#!/usr/bin/env python3
"""Build a 30-second conversation-course test video from <episode-dir>/episode.json.

  python3 -I build.py <episode-dir> [--plan] [--only step[,step]] [--redo step[,step]]

Steps (paid ones are cached on disk and never re-bought unless --redo):
  tts          Gemini TTS, one call per line            (key: video-generator/.env.local)
  layout       timeline.json, vo.wav, intro.wav, outro.wav
  atmee-intro  Atmee talking clip of the presenter       (Doppler ATMEE_API_KEY, ~1 credit)
  atmee-outro  "
  pika         Pika H3 Flex scene, 480p                  (Doppler PIKA_API_KEY, ~$0.01/s)
  james        copy James's clip from the clip library
  music        Mureka bed: approved music/mureka-0.mp3, or a new one via 302.AI when episode.json sets "music"
  html         index.html from engine/template.html
  mix          assets/mix.wav
  render       HyperFrames render (pinned 0.8.181)
  master       loudness to -14 LUFS / -1 dBTP -> renders/<slug>-final.mp4
  qc           video-qc + snapshot contact sheet
Keys are read into memory only, never printed."""
import hashlib, json, math, os, shutil, subprocess, sys, time, uuid
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
from engine.layout import layout          # noqa: E402
from engine.board import board            # noqa: E402
from engine.html import render_html       # noqa: E402
from engine.mix import mix_filter, line_chain, speech_edges, bursts   # noqa: E402
from engine.gate import mouth_values, speaking_share, MIN_SHARE   # noqa: E402

HF = "hyperframes@0.8.181"
CLIP_ROOT = Path("/Users/tomas/apps/englisch-lehrer/videos/_footage-library/clips")
TTS_MODEL = "gemini-3.8-flash-tts"
STEPS = ["tts", "layout", "atmee-intro", "atmee-outro", "pika", "james", "music", "mix", "html", "render", "master", "qc"]
DEFAULT_MUSIC = None  # see step_music
# Must say outright that she speaks: "talks warmly to the camera" came back as a silent smile in 9 of 9 clips (2026-11-11).
PRESENTER_PROMPT = ("A friendly English teacher explains something simple to a student. She speaks directly to the camera, "
                    "saying every word of the audio clearly, with clearly visible lip and jaw movement. "
                    "Natural small head movements, lively eyes, occasional nod and smile, relaxed shoulders. "
                    "Static camera, soft classroom light.")


# ---------- helpers ----------
def sh(*cmd, **kw):
    return subprocess.run([str(c) for c in cmd], check=True, **kw)


def dur(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]))


MAX_TAIL_CUT = 0.4   # seconds


def line_edges(f):
    import struct
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(f), "-f", "s16le", "-ac", "1", "-ar", "48000", "-"])
    x = struct.unpack(f"<{len(raw) // 2}h", raw); s, e = speech_edges(x, 48000)
    if len(x) / 48000 - e > MAX_TAIL_CUT:   # Gemini's end burst is under 0.2 s: a longer cut would take speech with it
        raise SystemExit(f"{Path(f).name}: the clean-up would cut {len(x) / 48000 - e:.2f} s off the end of the line; listen to it and redo the line")
    left = bursts(x[int(s * 48000):int(e * 48000)], 48000)
    if left:   # the clean-up could not fix this line: no film is built on a thump (redo the line: delete its wav, run tts)
        raise SystemExit(f"{Path(f).name}: noise burst left in the voice line at {[round(s + t, 2) for t in left[:3]]} s after clean-up")
    return s, e


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def all_lines(ep):
    return list(ep["intro"]) + list(ep["scene"]["lines"]) + list(ep["outro"])


def line_file(d, ep, line):
    h = hashlib.sha256((ep.get("voice", "Aoede") + "|" + line["say"]).encode()).hexdigest()[:8]
    return d / "assets" / "lines" / f"{line['id']}-{h}.wav"


def doppler(name):
    """A provider key: from the environment first (a server gets it injected), else the Doppler CLI on the Mac."""
    if os.environ.get(name, "").strip():
        return os.environ[name].strip()
    return subprocess.check_output(["doppler", "secrets", "get", name, "--plain", "-p", "englisch-lehrer", "-c", "prd"], text=True).strip()


def gemini_key():
    if os.environ.get("GEMINI_API_KEY", "").strip():
        return os.environ["GEMINI_API_KEY"].strip()
    for l in open("/Users/tomas/apps/video-generator/.env.local"):
        if l.startswith(("GEMINI_API_KEY=", "GOOGLE_GENERATIVE_AI_API_KEY=", "GOOGLE_API_KEY=")):
            return l.split("=", 1)[1].strip().strip("\"'")
    raise SystemExit("no Gemini key in video-generator/.env.local")


def curl_json(url, key_header, body=None, method=None, extra=(), timeout=600):
    """curl with the key as a config line on stdin: never on the command line, never in a file, never printed."""
    cmd = ["curl", "-s", "-m", str(timeout), "-K", "-", *extra]
    if method: cmd += ["-X", method]
    if body is not None: cmd += ["-H", "Content-Type: application/json", "-d", json.dumps(body)]
    r = subprocess.run(cmd + [url], capture_output=True, text=True, input=f'header = "{key_header}"\n')
    try:
        return json.loads(r.stdout) if r.stdout.strip() else {}
    except json.JSONDecodeError:                         # a gateway's HTML error page: the caller reports it, no traceback
        return {"message": r.stdout.strip()[:200]}


def cost(d, item, amount):
    f = d / "assets" / "costs.json"; c = json.loads(f.read_text()) if f.exists() else {}
    c[item] = amount; f.write_text(json.dumps(c, indent=1))


def load(d):
    return json.loads((d / "episode.json").read_text())


# ---------- plan ----------
def _atmee_done(d, seg):
    mp4, meta, wav = d / "assets" / f"atmee-{seg}.mp4", d / "assets" / f"atmee-{seg}.json", d / "assets" / f"{seg}.wav"
    if not mp4.exists(): return False
    if not meta.exists() or not wav.exists(): return True
    m = json.loads(meta.read_text())                     # metas from before the speaking check have no "tries"
    return m.get("audio") == sha(wav) and bool(m.get("passed", "tries" not in m))


def plan(d):
    d = Path(d); ep = load(d); a = d / "assets"
    done = {
        "tts": all(line_file(d, ep, l).exists() for l in all_lines(ep)) if all_lines(ep) else True,
        "atmee-intro": _atmee_done(d, "intro"), "atmee-outro": _atmee_done(d, "outro"),
        "pika": (a / "pika-scene.mp4").exists(),
        "james": "james" not in ep or (a / "james.mp4").exists(),
        "music": (a / "bgm" / "track.wav").exists(),
    }
    return [{"name": s, "done": done.get(s, False)} for s in STEPS]


# ---------- steps ----------
def tts_body(ep, text):
    """Gemini TTS request. "tts_language" (e.g. "en-GB") only for one-language films: mixed German/English lines send none."""
    speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": ep.get("voice", "Aoede")}}}
    if ep.get("tts_language"):
        speech["languageCode"] = ep["tts_language"]
    return {"contents": [{"parts": [{"text": text}]}], "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech}}


def step_tts(d, ep):
    key = gemini_key(); (d / "assets" / "lines").mkdir(parents=True, exist_ok=True)
    for line in all_lines(ep):
        out = line_file(d, ep, line)
        if out.exists(): continue
        body = tts_body(ep, line["say"])
        r = curl_json(f"https://generativelanguage.googleapis.com/v1beta/models/{TTS_MODEL}:generateContent", f"x-goog-api-key: {key}", body)
        if "error" in r: raise SystemExit(f"TTS {line['id']}: {r['error'].get('message', '')[:200]}")
        import base64
        part = r["candidates"][0]["content"]["parts"][0]["inlineData"]
        rate = next((t.split("=")[1] for t in part.get("mimeType", "").split(";") if t.strip().startswith("rate=")), "24000")
        raw = out.with_suffix(".pcm"); raw.write_bytes(base64.b64decode(part["data"]))
        trim = "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,atempo=1.1"
        sh("ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", rate, "-ac", "1", "-i", raw, "-af", trim, "-ar", "48000", "-ac", "1", out)
        raw.unlink(); print(f"  {line['id']} {dur(out):.2f}s  {line['say']}")


def step_layout(d, ep):
    a = d / "assets"; edges = {l["id"]: line_edges(line_file(d, ep, l)) for l in all_lines(ep)}
    durations = {l["id"]: dur(line_file(d, ep, l)) for l in all_lines(ep)}   # slots keep the full length: lip-sync stays valid
    tl = layout(ep, durations); (a / "timeline.json").write_text(json.dumps(tl, indent=1))
    inputs, filt = [], []
    for i, l in enumerate(all_lines(ep)):
        inputs += ["-i", line_file(d, ep, l)]; ms = int((tl["lines"][l["id"]]["s"] + edges[l["id"]][0]) * 1000)
        filt.append(f"[{i}:a]{line_chain(*edges[l['id']])},adelay={ms}|{ms}[a{i}]")   # no clicks at line edges
    n = len(inputs) // 2
    mix = "".join(f"[a{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0,apad=whole_dur={tl['total']},atrim=0:{tl['total']}"
    sh("ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filt) + ";" + mix, "-ar", "48000", "-ac", "1", a / "vo.wav")
    for seg in ("intro", "outro"):
        s, e = tl["segments"][seg]["s"], tl["segments"][seg]["e"]; L = round(e - s, 3)
        sh("ffmpeg", "-v", "error", "-y", "-i", a / "vo.wav", "-af", f"atrim={s}:{e},asetpts=N/SR/TB,apad=whole_dur={L},atrim=0:{L}",
           "-ar", "48000", "-ac", "1", a / f"{seg}.wav")
    print("  " + json.dumps(tl["segments"]), "total", tl["total"])


def _atmee_upload(key, kind, path, ctype):
    API = "https://api.atmanity.us/v1"
    r = curl_json(f"{API}/uploads", f"X-Api-Key: {key}", {"kind": kind, "contentType": ctype, "fileName": Path(path).name})
    if "uploadUrl" not in r: raise SystemExit(f"Atmee upload: {r.get('message', r)}")
    hdr = [x for k, v in (r.get("uploadHeaders") or {}).items() for x in ("-H", f"{k}: {v}")]
    sh("curl", "-sf", "-X", "PUT", *hdr, "--data-binary", f"@{path}", r["uploadUrl"], stdout=subprocess.DEVNULL)
    return f"upload:{r['uploadId']}"


def atmee_body(ep, image, audio, n, seed=None):
    """Atmee clip request. Episode settings: "presenter_px" (720 default; 480 costs about a third),
    "presenter_prompt" (a man needs "He speaks ..."). `seed` gives other motion on a retry."""
    px = ep.get("presenter_px", 720)
    body = {"image": image, "audio": audio, "durationSeconds": n, "resolution": {"width": px, "height": px},
            "prompt": ep.get("presenter_prompt", PRESENTER_PROMPT)}
    if seed is not None:
        body["seed"] = seed
    return body


def line_windows(tl, seg):
    """(start, end) of every spoken line inside one presenter clip, counted from the start of that clip."""
    s0, e0 = tl["segments"][seg]["s"], tl["segments"][seg]["e"]
    return [(round(v["s"] - s0, 3), round(v["e"] - s0, 3)) for v in tl["lines"].values() if s0 <= v["s"] < e0]


PRESENTER_MOUTH = (170, 110, 270, 265)   # w, h, x, y of the mouth area of static/presenter-portrait.jpg at 720 px
MAX_ATMEE_TRIES = 2                      # one retry with another seed when the clip comes back as a silent smile
ATMEE_WAIT = 1200                        # seconds to keep resending to a busy renderer, by the clock


def step_atmee(d, ep, seg):
    a = d / "assets"; key = doppler("ATMEE_API_KEY"); tl = json.loads((a / "timeline.json").read_text())
    n = int(round(tl["segments"][seg]["e"] - tl["segments"][seg]["s"]))
    portrait = d / ep["presenter"] if ep.get("presenter") else ENGINE / "static" / "presenter-portrait.jpg"
    box = ep.get("presenter_mouth") or (None if ep.get("presenter") else PRESENTER_MOUTH)
    meta_f = a / f"atmee-{seg}.json"; meta = json.loads(meta_f.read_text()) if meta_f.exists() else {}
    out, trial = a / f"atmee-{seg}.mp4", a / f"atmee-{seg}.try.mp4"
    if meta.get("audio") != sha(a / f"{seg}.wav"):
        meta = {"audio": sha(a / f"{seg}.wav"), "tries": 0}   # new audio -> new paid clip; the old clip fits no more
        out.unlink(missing_ok=True)
    max_tries = min(int(os.environ.get("ATMEE_MAX_TRIES") or MAX_ATMEE_TRIES), MAX_ATMEE_TRIES)   # a test run may lower it, nothing raises it
    while True:
        req = meta.get("pending")   # left by a crash or a timeout: resend it as it was (same key, same uploads), no second charge
        if not req:
            tries = meta.get("tries", 0)
            if tries >= max_tries:
                raise SystemExit(f"Atmee clip {seg}: still a silent smile after {tries} paid tries; not buying more")
            body = atmee_body(ep, _atmee_upload(key, "portrait", portrait, "image/jpeg"),
                              _atmee_upload(key, "voice", a / f"{seg}.wav", "audio/wav"), n, seed=tries or None)
            req = {"ikey": str(uuid.uuid4()), "body": body}
            meta.update(pending=req, tries=tries + 1, passed=False)
            meta_f.write_text(json.dumps(meta))   # the try is counted and the request saved BEFORE the money goes out
        deadline = time.monotonic() + ATMEE_WAIT
        while True:           # a cold renderer answers 409 request_in_progress: resend the same request, same key
            r = curl_json("https://api.atmanity.us/v1/generation/clips", f"X-Api-Key: {key}", req["body"],
                          extra=["-H", f"Idempotency-Key: {req['ikey']}"])
            if "request_in_progress" not in json.dumps(r) or time.monotonic() > deadline: break
            time.sleep(15)
        if not r.get("clip", {}).get("url"): raise SystemExit(f"Atmee clip {seg}: {r.get('message', r)}")
        sh("curl", "-sf", "-o", trial, r["clip"]["url"])
        cost(d, f"atmee-{seg}-try{meta['tries']}", f"{r.get('microcreditsCharged', 0) / 100} credits")
        share = None
        if box:
            vals = [v for s, e in line_windows(tl, seg) for v in mouth_values(trial, s, e, box)]
            if not vals:   # nothing measured is not a silent smile: stop here, do not buy a retry on a broken check
                raise SystemExit(f"Atmee clip {seg}: the speaking check found no frames to measure in {trial.name}")
            share = round(speaking_share(vals), 2)
        print(f"  atmee-{seg}: {n}s, {r.get('microcreditsCharged', 0) / 100} credits, try {meta['tries']}, speaking share {share}")
        del meta["pending"]; meta["share"] = share
        if share is None or share >= MIN_SHARE:
            trial.replace(out); meta["passed"] = True; meta_f.write_text(json.dumps(meta)); return
        meta_f.write_text(json.dumps(meta))   # silent smile: the loop buys one more with another seed, if a try is left


PIKA_WAIT = 1800                         # seconds to poll a job, by the clock, then give up: an unattended run must end


def step_pika(d, ep):
    a = d / "assets"; key = doppler("PIKA_API_KEY"); tl = json.loads((a / "timeline.json").read_text())
    s = tl["segments"]["scene"]; n = min(15, max(5, math.ceil(s["e"] - s["s"])))
    API = "https://api.dev.pika.art/v1"; job_f = a / "pika-job.json"
    body = {"prompt": ep["scene"]["pika_prompt"], "duration": n, "resolution": ep["scene"].get("resolution", "480p"), "aspect_ratio": "16:9"}
    job = json.loads(job_f.read_text()) if job_f.exists() else {}
    if job.get("body") != body:
        job = {"body": body, "ikey": str(uuid.uuid4())}
        job_f.write_text(json.dumps(job))              # the key is saved BEFORE paying: a rerun resends it, no second charge
    if not job.get("id"):                              # with an id the scene is already paid for: just fetch it again
        r = curl_json(f"{API}/media/pika/pika-h3-flex/text-to-video", f"X-API-Key: {key}", body, extra=["-H", f"Idempotency-Key: {job['ikey']}"])
        if "id" not in r: raise SystemExit(f"Pika: {r}")
        job["id"] = r["id"]; job_f.write_text(json.dumps(job))
    r = {"id": job["id"]}
    deadline = time.monotonic() + PIKA_WAIT
    while time.monotonic() < deadline:
        j = curl_json(f"{API}/media/jobs/{r['id']}", f"X-API-Key: {key}", timeout=30)
        if j.get("status") == "completed": break
        if j.get("status") in ("failed", "cancelled"):
            job_f.unlink()                             # a failed job never delivers: the next run may buy a new one
            raise SystemExit(f"Pika job {j.get('status')}: {j.get('error')}")
        time.sleep(5)
    else:
        raise SystemExit(f"Pika job {r['id']} not finished after {PIKA_WAIT // 60} minutes; a rerun fetches it without paying again")
    part = a / "pika-scene.mp4.part"                   # a download cut off halfway must not count as the finished scene
    sh("curl", "-sfL", "-o", part, j["output"]["video"]["url"]); part.replace(a / "pika-scene.mp4")
    time.sleep(3); j = curl_json(f"{API}/media/jobs/{r['id']}", f"X-API-Key: {key}")
    cost(d, "pika", f"${j.get('billing', {}).get('charge_micro_usd', 0) / 1e6:.3f} ({j.get('billing', {}).get('state')}) job {r['id']}")
    print(f"  pika: {n}s, job {r['id']}")


def clip_root():
    """Folder with James's clips: COURSE_TEST_CLIP_ROOT on a server, else the Mac's footage library."""
    return Path(os.environ.get("COURSE_TEST_CLIP_ROOT") or CLIP_ROOT)


def step_james(d, ep):
    src = clip_root() / f"{ep['james']['clip']}.mp4"
    if not src.exists(): raise SystemExit(f"James clip not found: {src}")
    shutil.copy(src, d / "assets" / "james.mp4")


MUSIC_LIBRARY = ENGINE / "music"   # approved beds; Lyria was dropped 2026-11-06 (its "finger snaps" came out as crackle)


def mureka_key():
    if os.environ.get("MUREKA_302_API_KEY", "").strip():
        return os.environ["MUREKA_302_API_KEY"].strip()
    return next(l.split("=", 1)[1].strip().strip("\"'") for l in open(Path.home() / "apps/music/.env.local") if l.startswith("MUREKA_302_API_KEY="))


def step_music(d, ep):
    """Default: reuse the approved Mureka bed (music/mureka-0.mp3). With "music": "<prompt>" in the episode,
    make a new Mureka instrumental through the 302.AI key in ~/apps/music/.env.local (a few cents)."""
    (d / "assets" / "bgm").mkdir(parents=True, exist_ok=True); out = d / "assets" / "bgm" / "track.wav"
    src = MUSIC_LIBRARY / ep.get("music_file", "mureka-0.mp3")
    if ep.get("music"):
        key = mureka_key()
        API = "https://api.302.ai/mureka/v1/instrumental"
        r = curl_json(f"{API}/generate", f"Authorization: Bearer {key}", {"model": "auto", "prompt": ep["music"]})
        if "id" not in r: raise SystemExit(f"Mureka: {r}")
        while True:
            q = curl_json(f"{API}/query/{r['id']}", f"Authorization: Bearer {key}")
            if q.get("status") == "succeeded": break
            if q.get("status") in ("failed", "timeouted", "cancelled"): raise SystemExit(f"Mureka task {q.get('status')}")
            time.sleep(10)
        src = MUSIC_LIBRARY / f"mureka-{r['id']}.mp3"; sh("curl", "-sfL", "-o", src, q["choices"][0]["url"])
        cost(d, "music", f"Mureka task {r['id']}")
    tl = json.loads((d / "assets" / "timeline.json").read_text())
    sh("ffmpeg", "-v", "error", "-y", "-i", src, "-t", math.ceil(tl["total"]) + 4, "-ar", "48000", "-ac", "2", out)


def step_html(d, ep):
    a = d / "assets"; tl = json.loads((a / "timeline.json").read_text()); b = board(ep, tl)
    (a / "board.json").write_text(json.dumps(b, indent=1))
    (d / "index.html").write_text(render_html(ep, tl, b))
    for f in ("gsap.min.js", "kalam-400.woff2", "kalam-700.woff2"): shutil.copy(ENGINE / "static" / f, a / f)
    (d / "meta.json").write_text(json.dumps({"id": ep["slug"], "name": ep.get("title", ep["slug"])}))
    (d / "hyperframes.json").write_text(json.dumps({"paths": {"assets": "assets"}, "media": {"autoProxy": True}}, indent=1))
    sh("npx", "--yes", HF, "check", cwd=d)   # lint + runtime + layout + contrast


def step_mix(d, ep):
    a = d / "assets"; tl = json.loads((a / "timeline.json").read_text())
    ins = ["-i", "vo.wav", "-i", "bgm/track.wav"] + (["-i", "james.mp4"] if "james" in tl["segments"] else [])
    sh("ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", mix_filter(ep, tl), "-ar", "48000", "-ac", "2", "mix.wav", cwd=a)


def step_render(d, ep):
    (d / "renders").mkdir(exist_ok=True)
    sh("npx", "--yes", HF, "render", "--quality", "delivery", "--fps", "30", "-o", f"renders/{ep['slug']}.mp4", cwd=d)


def step_master(d, ep):
    r = d / "renders"; src, out = r / f"{ep['slug']}.mp4", r / f"{ep['slug']}-final.mp4"
    for limit in (0.74, 0.68, 0.62):   # tighten the limiter until the true peak is under -1 dBTP
        sh("ffmpeg", "-v", "error", "-y", "-i", src, "-c:v", "copy", "-af",
           f"acompressor=threshold=-20dB:ratio=3:attack=5:release=120,loudnorm=I=-13.5:TP=-2:LRA=9,alimiter=limit={limit}:level=false",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", out)
        q = subprocess.run(["video-qc", out], capture_output=True, text=True).stdout
        if '"failures": []' in q: return
    print("  master: loudness still outside target, see qc")


def step_qc(d, ep):
    out = d / "renders" / f"{ep['slug']}-final.mp4"
    q = subprocess.run(["video-qc", out], capture_output=True, text=True).stdout
    (d / "renders" / "qc.json").write_text(q)
    fails = q.split('"failures":')[1][:300] if '"failures":' in q else q[-300:]
    print("  qc failures:", fails.split("]")[0].strip() + "]")
    tl = json.loads((d / "assets" / "timeline.json").read_text())
    at = ",".join(str(round(tl["lines"][l["id"]]["e"] - 0.2, 2)) for l in all_lines(ep))
    sh("npx", "--yes", HF, "snapshot", "--at", at, cwd=d, stdout=subprocess.DEVNULL)
    print(f"  final: {out}\n  costs: {(d / 'assets' / 'costs.json').read_text() if (d / 'assets' / 'costs.json').exists() else '{}'}")


RUN = {"tts": step_tts, "layout": step_layout, "atmee-intro": lambda d, e: step_atmee(d, e, "intro"),
       "atmee-outro": lambda d, e: step_atmee(d, e, "outro"), "pika": step_pika, "james": step_james, "music": step_music,
       "html": step_html, "mix": step_mix, "render": step_render, "master": step_master, "qc": step_qc}


def main(argv):
    if not argv or argv[0].startswith("-"): raise SystemExit(__doc__)
    d = Path(argv[0]).resolve(); opts = dict(zip(argv[1::2], argv[2::2])) if len(argv) > 2 else {}
    only = set(opts.get("--only", "").split(",")) - {""}; redo = set(opts.get("--redo", "").split(",")) - {""}
    (d / "assets").mkdir(exist_ok=True); ep = load(d)
    if "--plan" in argv:
        for s in plan(d): print(f"  {'done' if s['done'] else 'todo'}  {s['name']}")
        return
    for name in STEPS:
        if only and name not in only: continue
        if name == "james" and "james" not in ep: continue
        if next(s for s in plan(d) if s["name"] == name)["done"] and name not in redo:
            print(f"- {name}: cached"); continue
        print(f"- {name}"); RUN[name](d, ep)


if __name__ == "__main__":
    main(sys.argv[1:])
