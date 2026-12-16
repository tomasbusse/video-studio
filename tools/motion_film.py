#!/usr/bin/env python3
"""Motion-guide film: a C++ grey-box guide + reference pictures -> a reference-to-video model -> Astra's review.

  python3 tools/motion_film.py requests/motion-film/<slug>.json --out out/<slug> [--dry-run]

The workflow (idea from Chase AI's "GPT 6.3 Astra + C++" video, 14 Dec 2026; no Higgsfield, our own providers):
  1. render the film's motion guide from engines/motion-guide/films/<film>.cpp (free, deterministic)
  2. gather the reference pictures (from R2: a picture, or a frame of a video, optionally cropped)
  3. Astra watches the guide, looks at the pictures and the shot list, and writes the HappyWan prompt
  4. a reference-to-video model makes the film: HappyWan (WaveSpeed or Pika) or Pika H3 Flex (Pika, the cheapest);
     Video 1 = the guide, Image N = the pictures. "generate_audio": false gives a silent film (H3 Flex always makes
     sound, so it is taken off after the download)
  5. sound (optional): the spoken lines (Gemini TTS, a British voice, or a checked line from R2) are placed on their
     times, the music (an ACE Music cue from R2) goes under them, ducked; the result is the film's only sound.
     "voice_to_video": true also gives the timed lines to the video model (@Audio1), so the lips move with them.
     A music video uses "sing" instead: the singer's own vocal stem, silent outside the close-ups where he sings,
     goes to the video model only (the lips follow it there); the song itself is the film's sound ("music")
  6. a side-by-side (guide | film) is made, and Astra (or Gemini, "review_with") watches it and reviews every shot,
     lips included (Tomas, 14 Dec 2026: "there was extra lip movement and none at the end ... Astra should see that
     and check each scene")
Per-shot mode ("per_shot": true, the request gives "prompt_header" and a "prompt" per shot): every shot is its own
clip (at least video.shortest_clip seconds), only a shot with a line (or a sung window) gets it as @Audio1, every
other shot is told that nobody speaks; with astra.check_shots (true, or a list of shots such as ["S2"]) Astra watches each
(listed) shot at half speed with its own line, and a shot that fails gets a fresh take (astra.max_takes). The clips are cut to length and joined exactly on the guide's cuts.
"takes_from" + "use_takes" ({"S2": 2}) use an earlier run's takes and checks again (nothing paid twice); "lipsync"
({"model": "sync/sync-3/avatar", "shots": ["S2"]}) has Sync 3 redo the lips of those shots to our line, then Astra
checks them. A retake or lip sync only starts if it fits the cap with every shot still running counted.
Everything goes to R2 under the request's "out_r2"; the report (costs, prompt, review, view links) is written to
reports/motion-film/<slug>.json and every paid call to reports/motion-film/ledger.jsonl.

Money: the request's cap_usd is the most a run may spend. The estimate is checked before the first paid call and
again before HappyWan; the WaveSpeed balance is read first (free). The HappyWan job id is saved in R2 before the
wait, so running again after a failure waits for the same job and pays nothing twice. --dry-run (or
"dry_run": true) renders the guide, gathers the pictures, lists the R2 keys asked for in "find_r2", gives the
estimate and stops before anything is paid.

Video hosts: WaveSpeed or Pika's developer API (the request's video.host); all of them bill the guide's seconds too.
Keys (environment only, never printed): WAVESPEED_API_KEY or PIKA_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY (spoken lines),
R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY. No link with a signature is printed or written to the report."""
import base64, json, math, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
MODELS = json.loads((REPO / "models.json").read_text())["models"]
WS_API = "https://api.wavespeed.ai/api/v3/"
REPORTS = REPO / "reports/motion-film"


# ---------------------------------------------------------------- web calls (no key or signed link is printed)

def redact(text):
    """Cut the query off every web address, so a provider's error never prints a signed link."""
    return re.sub(r"https?://[^\s\"'<>]+", lambda m: m.group(0).split("?")[0], str(text))


def key(name):
    v = os.environ.get(name, "").strip()
    if not v:
        raise SystemExit(f"{name} is not set (Tomas runs scripts/github-secrets.sh on the Mac)")
    return v


def http(method, url, body=None, headers=None, timeout=300):
    h = dict(headers or {})
    data = None
    if body is not None:
        data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            text = redact(e.read()[:600].decode(errors="replace"))[:400]
            if e.code in (429, 500, 502, 503, 504) and attempt < 3 and method == "GET":
                time.sleep(5 * (attempt + 1)); continue
            raise RuntimeError(f"{method} {url.split('?')[0]}: {e.code} {text}")
        except urllib.error.URLError as e:
            if attempt < 3 and method == "GET":
                time.sleep(5 * (attempt + 1)); continue
            raise RuntimeError(f"{method} {url.split('?')[0]}: {redact(e.reason)}")


def download(url, path):
    with urllib.request.urlopen(urllib.request.Request(url), timeout=600) as r, open(path, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    return Path(path)


def ws_auth():
    return {"Authorization": "Bearer " + key("WAVESPEED_API_KEY")}


def ws_upload(path):
    """Put a file on WaveSpeed's media store; returns its download address (what the model fetches)."""
    t = http("POST", WS_API + "media/uploads", {"filename": Path(path).name, "size": Path(path).stat().st_size},
             ws_auth())["data"]
    req = urllib.request.Request(t["upload"]["url"], data=Path(path).read_bytes(), method="PUT",
                                 headers=t["upload"].get("headers") or {})
    urllib.request.urlopen(req, timeout=300).read()
    return t["download_url"]


def ws_submit(model_path, body):
    return http("POST", WS_API + model_path, body, ws_auth())["data"]["id"]


def ws_wait(job_id, minutes=40):
    for _ in range(minutes * 6):
        d = http("GET", WS_API + f"predictions/{job_id}/result", headers=ws_auth())["data"]
        if d["status"] == "completed":
            return d["outputs"][0]
        if d["status"] in ("failed", "cancelled", "timeout", "deleted"):
            raise RuntimeError(f"WaveSpeed job {job_id} {d['status']}: {redact(d.get('error'))[:300]}")
        time.sleep(10)
    raise RuntimeError(f"WaveSpeed job {job_id} not finished after {minutes} min; run again to keep waiting")


def ws_balance():
    """Dollars left on WaveSpeed, or None if it won't say. Free to ask."""
    try:
        d = http("GET", WS_API + "balance", headers=ws_auth())
        v = (d.get("data") or {}).get("balance")
        return float(v) if isinstance(v, (int, float)) else None
    except (Exception, SystemExit):
        return None


PIKA_API = "https://api.dev.pika.art/"


def pika_auth():
    return {"X-API-Key": key("PIKA_API_KEY")}


def pika_upload(path):
    """Put a file on Pika's media store; returns its permanent address."""
    path = Path(path)
    kind = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".png": "image/png", ".wav": "audio/wav"}[path.suffix]
    t = http("POST", PIKA_API + "v1/media/uploads", {"content_type": kind, "size_bytes": path.stat().st_size}, pika_auth())
    req = urllib.request.Request(t["upload_url"], data=path.read_bytes(), method="PUT", headers=t.get("headers") or {})
    urllib.request.urlopen(req, timeout=300).read()
    return t["url"]


def pika_submit(model_path, body):
    return http("POST", PIKA_API + "v1/media/" + model_path, body, pika_auth())["id"]


def pika_wait(job_id, minutes=40):
    """Wait for a Pika job; returns (video address, dollars charged or None)."""
    for _ in range(minutes * 6):
        j = http("GET", PIKA_API + f"v1/media/jobs/{job_id}", headers=pika_auth())
        if j.get("status") == "completed":
            out = j.get("output") or {}
            url = (out.get("video") or {}).get("url") or out.get("url")
            if not url:
                url = http("GET", PIKA_API + f"v1/media/jobs/{job_id}/content", headers=pika_auth())["url"]
            bill = j.get("billing") or {}
            charged = bill.get("charge_micro_usd") if bill.get("state") == "settled" else None
            return url, (charged / 1e6 if isinstance(charged, (int, float)) else None)
        if j.get("status") in ("failed", "cancelled"):
            raise RuntimeError(f"Pika job {job_id} {j['status']}: {redact(j.get('error'))[:300]}")
        time.sleep(10)
    raise RuntimeError(f"Pika job {job_id} not finished after {minutes} min; run again to keep waiting")


def model_tag(model):
    """A short name for the model: alibaba/happywan/reference-to-video -> happywan."""
    parts = model.strip("/").split("/")
    return parts[-2] if len(parts) >= 2 else parts[0]


def pika_bodies(model, prompt, guide_url, image_urls, v, duration, audio_urls=()):
    """The request bodies to try for a Pika model, best first; a later one is only sent if Pika refuses the one
    before (a refused request is not charged). audio_urls: our own timed voice track(s), synthetic voices made by us."""
    res, ratio = v.get("resolution", "480p"), v.get("aspect_ratio", "16:9")
    audio_urls = list(audio_urls)
    if "pika-h3-flex" in model:
        common = {"prompt": prompt, "duration": duration, "resolution": res, "aspect_ratio": ratio,
                  "rewrite": bool(v.get("rewrite", False))}
        if audio_urls:
            common["voice_consent_attested"] = True   # the voice is our own Gemini TTS, not a real person's
        refs = ([{"type": "video", "url": guide_url}] + [{"type": "image", "url": u} for u in image_urls] +
                [{"type": "audio", "url": u} for u in audio_urls])
        flat = {"video_urls": [guide_url], "image_urls": list(image_urls), **({"audio_urls": audio_urls} if audio_urls else {})}
        return [{**common, "references": refs}, {**common, **flat}]   # Pika took the references form (2026-12-14)
    body = {"prompt": prompt, "reference_video_urls": [guide_url], "reference_image_urls": list(image_urls),
            "resolution": res, "ratio": ratio, "duration": duration,
            "audio": bool(v.get("generate_audio", True)), "watermark": False}
    if audio_urls:
        body["reference_audio_urls"] = audio_urls
    return [body]


def pika_submit_first(model, bodies, problems):
    """Send the bodies in turn until Pika takes one; returns the job id."""
    for i, body in enumerate(bodies):
        try:
            return pika_submit(model, body)
        except RuntimeError as e:
            refused = any(f": {c} " in str(e) for c in (400, 422))
            if not refused or i == len(bodies) - 1:
                raise
            problems.append(f"Pika refused request form {i + 1} ({str(e)[:160]}); tried the next form")


def pika_balance():
    try:
        d = http("GET", PIKA_API + "billing/balance", headers=pika_auth())
        micro = d.get("balance_micro_usd")
        if micro is None:
            micro = ((d.get("postpaid") or {}).get("cycle") or {}).get("remaining_micro_usd")
        return round(micro / 1e6, 4) if isinstance(micro, (int, float)) else None
    except (Exception, SystemExit):
        return None


def balances():
    """Dollars left at each video host whose key we have (free to ask)."""
    out = {}
    if os.environ.get("WAVESPEED_API_KEY"):
        out["wavespeed"] = ws_balance()
    if os.environ.get("PIKA_API_KEY"):
        out["pika"] = pika_balance()
    return out


# ---------------------------------------------------------------- ffmpeg

def ff(*args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("ffmpeg: " + r.stderr.strip()[-400:])


def seconds_of(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


FONT = next((f for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                         "/System/Library/Fonts/Supplemental/Arial Bold.ttf") if Path(f).exists()), None)


def render_guide(film_cpp, out_mp4, width=854, height=480, fps=24):
    """Compile the film's C++ file and pipe its frames into ffmpeg (H.264, silent)."""
    out_mp4 = Path(out_mp4)
    exe = out_mp4.with_suffix(".bin")
    r = subprocess.run(["g++", "-O2", "-std=c++17", "-o", str(exe), str(film_cpp)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("g++: " + r.stderr.strip()[-800:])
    shots = [l.split("\t") for l in subprocess.run([str(exe), "--list"], capture_output=True, text=True,
                                                   check=True).stdout.strip().splitlines()]
    gen = subprocess.Popen([str(exe), "--width", str(width), "--height", str(height), "--fps", str(fps)],
                           stdout=subprocess.PIPE)
    enc = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "18",
                          "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4)], stdin=gen.stdout,
                         capture_output=True, text=True)
    gen.wait()
    if gen.returncode or enc.returncode:
        raise RuntimeError(f"guide render failed: {enc.stderr.strip()[-400:]}")
    return [{"shot": int(n), "start": float(a), "end": float(b), "name": name} for n, a, b, name in shots]


def side_by_side(guide, film, out, shots, label="HappyWan 480p"):
    """Guide on the left, the film on the right (its sound), labels on top, the shot name at the bottom."""
    h = 480
    lab = ""
    if FONT:
        style = f"fontfile='{FONT}':fontcolor=white:fontsize=22:box=1:boxcolor=black@0.55:boxborderw=8"
        lab = (f",drawtext={style}:text='Motion guide (C++)':x=16:y=14"
               f",drawtext={style}:text='{label}':x=w/2+16:y=14")
        for s in shots:
            name = s["name"].split(":")[0].replace("'", "")
            lab += (f",drawtext={style}:text='{name}':x=16:y=h-44:"
                    f"enable='between(t\\,{s['start']:.3f}\\,{s['end'] - 0.001:.3f})'")
    ff("-i", guide, "-i", film, "-filter_complex",
       f"[0:v]scale=-2:{h},setsar=1,fps=24[a];[1:v]scale=-2:{h},setsar=1,fps=24[b];[a][b]hstack=inputs=2{lab}[v]",
       "-map", "[v]", "-map", "1:a?", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac",
       "-shortest", "-movflags", "+faststart", out)
    return Path(out)


def shot_guide(guide, start, end, seconds, out, fps=24):
    """One shot of the guide as a clip of its own: [start, end], its last frame held up to `seconds` (a model's
    shortest clip is longer than some shots; the held part is cut off again in join_shots)."""
    ff("-i", guide, "-vf", f"trim=start={start}:end={end},setpts=PTS-STARTPTS,fps={fps},"
       f"tpad=stop_mode=clone:stop_duration={seconds},trim=end_frame={int(round(seconds * fps))}",
       "-an", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", out)
    return Path(out)


def audio_slice(track, start, seconds, out):
    """[start, start + seconds] of a sound track, padded with silence to the full length."""
    ff("-ss", start, "-t", seconds, "-i", track, "-af", f"apad=whole_dur={seconds}", "-c:a", "pcm_s16le", out)
    return Path(out)


def frame_size(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    w, h = r.stdout.strip().split(",")[:2]
    return int(w), int(h)


def join_shots(clips, out, fps=24):
    """clips: [(file, seconds)]. Each shot's clip is cut to its own length and the shots are joined in order, so every
    cut lands exactly where the guide has it (a model asked for four shots in one clip moved them by up to 1.3 s)."""
    w, h = frame_size(clips[0][0])
    inputs, chains = [], []
    for i, (path, sec) in enumerate(clips):
        inputs += ["-i", path]
        chains.append(f"[{i}:v]fps={fps},trim=end_frame={int(round(sec * fps))},setpts=PTS-STARTPTS,"
                      f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1[v{i}]")
    n = len(clips)
    ff(*inputs, "-filter_complex", ";".join(chains) + ";" + "".join(f"[v{i}]" for i in range(n)) +
       f"concat=n={n}:v=1:a=0[v]", "-map", "[v]", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
       "-movflags", "+faststart", out)
    return Path(out)


def shot_check_clip(clip, seconds, audio, out, speed=0.5, fps=24):
    """One shot cut to its length with only its own line (or silence), slowed down so Astra (2 frames a second)
    sees the lips often enough."""
    sound = ["-i", audio] if audio else ["-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={seconds}"]
    ff("-i", clip, *sound, "-filter_complex",
       f"[0:v]fps={fps},trim=end_frame={int(round(seconds * fps))},setpts=(PTS-STARTPTS)/{speed},scale=-2:480,setsar=1[v];"
       f"[1:a]atrim=0:{seconds},asetpts=PTS-STARTPTS,aresample=48000,atempo={speed}[a]",
       "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", out)
    return Path(out)


def shot_passes(verdict, spoken):
    if not verdict:
        return True
    floor = min(verdict["follows_shot"], verdict["looks_like_reference"], verdict["looks_real"])
    return bool(verdict["good_enough"]) and verdict["lips"] >= 4 and floor >= 3


def take_score(t):
    v = t.get("check")
    if not v:
        return (0, 0, 0)
    return (int(t["passed"]), v["lips"], v["follows_shot"] + v["looks_like_reference"] + v["looks_real"])


SILENT_SHOT = "Nobody speaks in this shot: every mouth stays closed the whole time."
SUNG_SHOT = ('From {a:.1f} s to {b:.1f} s he sings the words of @Audio1, the only voice in this shot: "{text}" '
             "His lips move with these sung words only then; before and after them his mouth stays closed. He looks "
             "past the lens, never into it.")
SPOKEN_SHOT = ('From {a:.1f} s to {b:.1f} s the speaker says the words of @Audio1, the only speech in this shot: "{text}" '
               "The lips move with these words only then, and the mouth stays closed before and after them.")


def shot_prompts(req, lines, sung=False):
    """Per-shot mode: one prompt per shot = the request's prompt_header + the shot's own prompt + when anyone speaks
    (Tomas, 14 Dec: v4 had "extra lip movement and none at the end"). Returns [(shot, prompt, its lines)]."""
    out = []
    for s in req["shot_list"]:
        st, en = float(s["start"]), float(s["end"])
        mine = [ln for ln in lines if st <= float(ln["at"]) < en]
        if mine and not (req.get("voice_to_video") or sung):
            mine_note = SILENT_SHOT if all(ln.get("off_screen") for ln in mine) else ""
        elif mine:
            a = min(float(ln["at"]) for ln in mine) - st
            b = max(float(ln["at"]) + float(ln.get("seconds", 0)) for ln in mine) - st
            mine_note = (SUNG_SHOT if sung else SPOKEN_SHOT).format(a=a, b=b, text=" ".join(ln.get("text", "") for ln in mine).strip())
        else:
            mine_note = SILENT_SHOT
        body = "\n\n".join(x for x in (req["prompt_header"].strip(), s["prompt"].strip(), mine_note) if x)
        out.append((s, body, mine))
    return out


# ---------------------------------------------------------------- sound: Gemini voice lines, ACE music, the mix

GEMINI_API = "https://generativelanguage.googleapis.com/v1beta/models/"
TTS_MODEL = "gemini-3.8-flash-tts"
TTS_USD_PER_LINE = 0.003   # about: Gemini TTS bills audio tokens; a short line is a fraction of a cent


def _course_mix():
    sys.path.insert(0, str(REPO / "engines/course-test/engine"))
    import mix   # speech_edges() and bursts(): Gemini's start spike and end burst (Tomas, 2026-11-06)
    return mix


def tts_pcm(data, mime, workdir):
    """Gemini's answer as (16-bit mono PCM bytes, rate). Raw L16 PCM is little-endian 16-bit; a WAV, MP3 or any other
    container is decoded by ffmpeg, so its header or sample format is never read as speech."""
    if data[:4] != b"RIFF" and ("l16" in mime.lower() or "pcm" in mime.lower() or not mime):
        return data, int((re.search(r"rate=(\d+)", mime) or [None, 24000])[1])
    src = Path(workdir) / "tts-answer.bin"; src.write_bytes(data)
    rate = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                               "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout.strip() or 24000)
    pcm = Path(workdir) / "tts-answer.pcm"
    ff("-i", src, "-f", "s16le", "-acodec", "pcm_s16le", "-ac", 1, "-ar", rate, pcm)
    return pcm.read_bytes(), rate


def gemini_tts(text, voice, language, out, tries=3, calls=None):
    """One line in a prebuilt Gemini voice (language en-GB = British English) as a 48 kHz stereo WAV with only the
    speech: the start spike and end burst cut off, said again if a burst sits inside the speech. The text goes in
    bare: a style sentence makes the voice change the words. Returns the number of paid calls; `calls` (a list)
    gets one entry per call as it is made, so a line that fails is still booked."""
    import array
    mix = _course_mix()
    speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}
    if language:
        speech["languageCode"] = language
    body = {"contents": [{"parts": [{"text": text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech}}
    seen = []
    for attempt in range(1, tries + 1):
        ans = http("POST", GEMINI_API + TTS_MODEL + ":generateContent", body, {"x-goog-api-key": key("GEMINI_API_KEY")})
        if calls is not None:
            calls.append(1)
        part = ans["candidates"][0]["content"]["parts"][0]["inlineData"]
        mime = part.get("mimeType", "")
        pcm, rate = tts_pcm(base64.b64decode(part["data"]), mime, Path(out).parent)
        x = array.array("h"); x.frombytes(pcm[: len(pcm) // 2 * 2]); x = x.tolist()
        start, end = mix.speech_edges(x, rate)
        hits = mix.bursts(x[int(start * rate):int(end * rate)], rate)
        seen.append(f"{mime or 'no type'}, {rate} Hz, {len(x) / rate:.2f} s, kept {start}-{end} s, "
                    f"peak {max(map(abs, x), default=0)}, bursts at {hits[:5]}")
        if not hits:
            break
    else:
        raise RuntimeError(f"{Path(out).name}: noise burst inside the speech after {tries} tries: " + " | ".join(seen))
    raw = Path(out).with_suffix(".pcm"); raw.write_bytes(pcm)
    ff("-f", "s16le", "-ar", rate, "-ac", 1, "-i", raw, "-af",
       f"atrim={start}:{end},asetpts=N/SR/TB,afade=t=in:d=0.02,areverse,afade=t=in:d=0.05,areverse",
       "-ar", 48000, "-ac", 2, out)
    raw.unlink()
    return attempt


def line_problems(lines, shot_list):
    """Lines the lips cannot follow: a video model moves the lips with our voice only in a close-up (Tomas,
    2026-12-14: "lip sync this way only works close up"), and a line must end before its shot's cut.
    A line marked "off_screen" (speaker not seen, turned away, behind the phone) is only checked for the cut."""
    out = []
    for ln in lines:
        at = float(ln["at"]); end = at + float(ln.get("seconds", 0))
        shot = next((s for s in shot_list if float(s["start"]) <= at < float(s["end"])), None)
        if not shot:
            out.append(f"line {ln['id']} at {at} s is in no shot of the shot list")
            continue
        if not ln.get("off_screen") and "close" not in str(shot.get("frame", "")).lower():
            out.append(f"line {ln['id']} at {at} s is in {shot['shot']} ({shot.get('frame')}): lips only follow our voice "
                       "in a close-up; make the shot a close-up or mark the line off_screen")
        if end > float(shot["end"]) + 0.05:
            out.append(f"line {ln['id']} ends at {end:.2f} s, after {shot['shot']}'s cut at {shot['end']} s")
    return out


def dialogue_track(lines, total, out):
    """Every line on its own time ("at", seconds) in one silent 48 kHz stereo track of the film's length."""
    args, chains = [], []
    for i, ln in enumerate(lines):
        ms = int(round(float(ln["at"]) * 1000))
        args += ["-i", ln["local"]]
        chains.append(f"[{i + 1}:a]aresample=48000,aformat=channel_layouts=stereo,"
                      f"volume={ln.get('db', 0)}dB,adelay={ms}|{ms}[l{i}]")
    mixin = "".join(f"[l{i}]" for i in range(len(lines)))
    ff("-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={total}", *args, "-filter_complex",
       ";".join(chains) + f";[0:a]{mixin}amix=inputs={len(lines) + 1}:normalize=0:duration=first,atrim=0:{total}[a]",
       "-map", "[a]", "-c:a", "pcm_s16le", out)
    return Path(out)


def sing_track(vocal, start, windows, total, out):
    """The singer's own voice for the video model only (it is never mixed into the film): the vocal stem from `start`
    (seconds into the song) for `total` seconds, silent outside the windows (film seconds), so the model has a voice
    for the lips only where he sings on screen."""
    gate = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in windows) or "0"
    ff("-ss", start, "-t", total, "-i", vocal, "-af",
       f"aresample=48000,aformat=channel_layouts=stereo,volume='if({gate},1,0)':eval=frame,"
       f"apad=whole_dur={total},atrim=0:{total}", "-c:a", "pcm_s16le", out)
    return Path(out)


def sing_problems(windows, shot_list):
    """Sung windows the lips cannot follow: each must sit inside one close-up shot (see line_problems)."""
    out = []
    for w in windows:
        a, b = float(w["from"]), float(w["to"])
        shot = next((s for s in shot_list if float(s["start"]) <= a < float(s["end"])), None)
        if not shot:
            out.append(f"sung window {a}-{b} s is in no shot of the shot list")
            continue
        if "close" not in str(shot.get("frame", "")).lower():
            out.append(f"sung window {a}-{b} s is in {shot['shot']} ({shot.get('frame')}): lips only follow in a close-up")
        if b > float(shot["end"]) + 0.05:
            out.append(f"sung window {a}-{b} s runs past {shot['shot']}'s cut at {shot['end']} s")
    return out


def mix_film(film, out, total, dialogue=None, music=None, ambience=None):
    """The film's picture with our sound only: the dialogue track, the music bed under it (ducked while someone
    speaks, faded in and out) and an optional ambience bed (the place: rain, footsteps, a hall; never words),
    at -14 LUFS like the lesson films."""
    m = music or {}
    inputs, parts, n = ["-i", film], [], 1
    if dialogue:
        inputs += ["-i", dialogue]; parts.append(f"[{n}:a]aresample=48000,asplit=2[voice][key]"); n += 1
    if m.get("local"):
        inputs += ["-i", m["local"]]
        st = float(m.get("start", 0))
        parts.append(f"[{n}:a]atrim={st}:{st + total},asetpts=N/SR/TB,aresample=48000,aformat=channel_layouts=stereo,"
                     f"volume={m.get('db', -12)}dB,afade=t=in:d={m.get('fade_in', 0.5)},"
                     f"afade=t=out:st={round(total - m.get('fade_out', 1.2), 3)}:d={m.get('fade_out', 1.2)}[m]")
        if dialogue:
            parts.append("[m][key]sidechaincompress=threshold=0.05:ratio=2.5:attack=20:release=500[md]")
            parts.append("[voice][md]amix=inputs=2:normalize=0:duration=longest[mx]")
        else:
            parts.append("[m]anull[mx]")
    elif dialogue:
        parts.append("[key]anullsink;[voice]anull[mx]")
    elif not (ambience or {}).get("local"):
        raise ValueError("nothing to mix")
    a = ambience or {}
    if a.get("local"):
        inputs += ["-i", a["local"]]
        st = float(a.get("start", 0))
        parts.append(f"[{n}:a]atrim={st}:{st + total},asetpts=N/SR/TB,aresample=48000,aformat=channel_layouts=stereo,"
                     f"volume={a.get('db', -18)}dB,afade=t=in:d=0.3,afade=t=out:st={round(total - 0.6, 3)}:d=0.6[amb]")
        n += 1
        if parts and any(x.endswith("[mx]") for x in parts):
            parts.append("[mx][amb]amix=inputs=2:normalize=0:duration=longest[mx2]")
        else:
            parts.append("[amb]anull[mx2]")
        parts.append("[mx2]anull[mixed]")
    else:
        parts.append("[mx]anull[mixed]")
    parts.append(f"[mixed]apad=whole_dur={total},atrim=0:{total},loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    ff(*inputs, "-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[a]", "-c:v", "copy",
       "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out)
    return Path(out)


# ---------------------------------------------------------------- references

def gather_reference(ref, workdir, r2mod):
    """One reference picture as a local JPEG: an R2 picture, or a frame of an R2 video (optionally cropped)."""
    out = Path(workdir) / f"ref-{ref['id']}.jpg"
    src = ref["source"]
    if "r2" in src:
        raw = Path(workdir) / ("src-" + Path(src["r2"]).name)
        r2mod.get(src["r2"], raw)
        ff("-i", raw, "-frames:v", "1", "-q:v", "2", out)
    elif "r2_frame" in src:
        raw = Path(workdir) / ("src-" + Path(src["r2_frame"]).name)
        if not raw.exists():
            r2mod.get(src["r2_frame"], raw)
        vf = f"crop={src['crop']}" if src.get("crop") else "null"
        ff("-ss", src.get("at", 0), "-i", raw, "-frames:v", "1", "-vf", vf, "-q:v", "2", out)
    else:
        raise ValueError(f"reference {ref['id']}: give source.r2 or source.r2_frame")
    return out


def find_keys(r2mod, needles, skip=("library/",)):
    """Keys in the bucket whose name contains any of the needles (for picking references in a dry run)."""
    keys = r2mod.list_keys("")
    low = [n.lower() for n in needles]
    return sorted(k for k in keys if not k.startswith(skip) and any(n in k.lower() for n in low))


# ---------------------------------------------------------------- money

def video_price_per_second(model_key, resolution):
    return float(MODELS[model_key]["usd_per_second"][resolution])


def video_estimate(duration, guide_seconds, model_key, resolution):
    """WaveSpeed bills the output seconds plus the reference video's seconds (rounded up, at most 45)."""
    billed_ref = min(45, math.ceil(guide_seconds - 1e-6)) if guide_seconds else 0
    return round((math.ceil(duration) + billed_ref) * video_price_per_second(model_key, resolution), 4)


def astra_estimate(video_seconds, astra_model="gpt-6.3-astra"):
    """Astra watching a video of this length, plus room for the text and pictures."""
    per_min = float(MODELS[astra_model]["usd_per_minute_of_video_watched"])
    return round(video_seconds / 60 * per_min + 0.06, 4)


def ledger(entry, path=None):
    path = Path(path or Path(os.environ.get("MOTION_REPORTS", REPORTS)) / "ledger.jsonl")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **entry}) + "\n")


# ---------------------------------------------------------------- Astra

PROMPT_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["prompt", "guide_reading", "risks"],
    "properties": {
        "prompt": {"type": "string", "description": "The finished HappyWan prompt, ready to send."},
        "guide_reading": {"type": "array", "description": "What you see in the guide, shot by shot.", "items": {
            "type": "object", "additionalProperties": False, "required": ["shot", "start", "end", "camera", "action"],
            "properties": {"shot": {"type": "string"}, "start": {"type": "number"}, "end": {"type": "number"},
                           "camera": {"type": "string"}, "action": {"type": "string"}}}},
        "risks": {"type": "array", "items": {"type": "string"},
                  "description": "What HappyWan is likely to get wrong, and how the prompt guards against it."},
    },
}

WRITE_PROMPT = """You are the director's assistant for Simmonds, an English school for adult learners. We make story
scenes for lesson films with HappyWan (Alibaba) reference-to-video. You get:
- Video 1: our motion guide, a rough grey-box 3D render made in C++. It gives the cuts, framing, lens, camera moves,
  where each person is and walks, and the timing. Its blocky shapes and flat colours are NOT the look.
- Image 1 to Image {n_images}: reference pictures (listed below), in this order.
- The shot list and our draft prompt.

Watch Video 1 closely, check it against the shot list, then write the final HappyWan prompt. Rules for the prompt:
- Refer to the references exactly as Video 1, Image 1, Image 2 ... (HappyWan's own tags).
- Say what Video 1 is for (cuts, framing, camera, positions, timing) and that HappyWan must not copy its grey shapes,
  blocky bodies or flat colours, and should replace the stiff movement with natural movement.
- Give each shot with its exact time range, camera and action, and the hard cuts at the shot boundaries.
- Say who each image defines. Keep the character's face, hair and clothes exactly as the image shows.
- Sound: only what the draft asks for. Nobody speaks unless the shot list gives a line. No music.
- No readable text anywhere: no signs, boards, screens or logos with words.
- At most 4,500 characters. Plain English, no markdown headings.

References:
{refs}

Shot list:
{shots}

Our draft prompt:
{draft}
"""

REVIEW_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["shots", "character_consistency", "follows_guide", "looks_real", "sound", "text_or_logos",
                 "overall", "good_enough_for_a_paying_learner", "fix_first", "summary"],
    "properties": {
        "shots": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["shot", "start", "end", "follows_guide", "looks_real", "lips", "lips_ok", "problems", "redo"],
            "properties": {"shot": {"type": "string"}, "start": {"type": "number"}, "end": {"type": "number"},
                           "lips": {"type": "string", "description": "Whose mouth moves in this shot, and from when to when; or that no mouth moves, or no face is seen."},
                           "lips_ok": {"type": "boolean", "description": "False if a mouth moves where nobody should speak or sing, or stays shut where a line is sung or said."},
                           "follows_guide": {"type": "integer", "minimum": 1, "maximum": 5, "description": "1 = unusable, 2 = poor, 3 = usable with fixes, 4 = good, 5 = excellent"},
                           "looks_real": {"type": "integer", "minimum": 1, "maximum": 5, "description": "1 = unusable, 2 = poor, 3 = usable with fixes, 4 = good, 5 = excellent"},
                           "problems": {"type": "array", "items": {"type": "string"}},
                           "redo": {"type": "boolean"}}}},
        "character_consistency": {"type": "integer", "minimum": 1, "maximum": 5,
                                  "description": "Is the main character the same person, in the same clothes, in every shot? 1 = unusable, 2 = poor, 3 = usable with fixes, 4 = good, 5 = excellent"},
        "follows_guide": {"type": "integer", "minimum": 1, "maximum": 5, "description": "1 = unusable, 2 = poor, 3 = usable with fixes, 4 = good, 5 = excellent"},
        "looks_real": {"type": "integer", "minimum": 1, "maximum": 5, "description": "1 = unusable, 2 = poor, 3 = usable with fixes, 4 = good, 5 = excellent"},
        "sound": {"type": "string", "description": "What you hear, and whether anyone speaks or music plays."},
        "text_or_logos": {"type": "string", "description": "Any readable text, sign or logo, with its time; or none."},
        "overall": {"type": "integer", "minimum": 1, "maximum": 5, "description": "1 = unusable, 2 = poor, 3 = usable with fixes, 4 = good, 5 = excellent"},
        "good_enough_for_a_paying_learner": {"type": "boolean"},
        "fix_first": {"type": "array", "items": {"type": "string"},
                      "description": "The most useful fixes, in order, each with the shot and what to change."},
        "summary": {"type": "string", "description": "Three plain sentences for Tomas, who reads on his phone."},
    },
}

REVIEW_PROMPT = """You are the film editor for Simmonds, an English school for adult learners. This video shows our
motion guide (left, a grey-box C++ render) next to the film the video model made from it (right), with the film's sound.
The reference pictures it was given are attached (in order: {refs}).

Shot list:
{shots}

Judge the RIGHT side strictly, shot by shot: does it follow the guide (cuts at the right times, framing, camera move,
where people are and which way they walk), does it look like real film, is the main character the same person in
every shot and like the reference picture, is there any readable text or logo, does anyone speak, is there music,
and, shot by shot, does any mouth move (a mouth that moves when nobody should talk or sing is as wrong as one that
stays shut on a line).
Times are seconds from the start. Scores: 1 = unusable, 2 = poor, 3 = usable with fixes, 4 = good, 5 = excellent; a score must agree with your notes
(the first sample's review gave 1 everywhere while its notes praised the same shots). We only use what is good enough
for a paying learner. Invented background speech counts as a problem: learners must not hear made-up English.{lines}"""

LINES_CHECK = """

The film's only sound is ours: these spoken lines (British English voice) and a music cue under them.
{lines}
In "sound", write exactly the words you hear and when, and say whether they are exactly these lines. For every shot,
say in "lips" whether the speaker's lips move with the words; a mouth that stays shut on a line, or moves at another
time, sets lips_ok to false and redo to true. The lines are meant as written, mistakes included: a lesson is built on them."""

SING_CHECK = """

This is a music video. The film's sound is our song: a man's voice singing over a band. The lead sings ON SCREEN only
here (film seconds), and only these words:
{windows}
Check every shot, one by one. In "lips" say whether his mouth moves, and from when to when. Inside those times his
lips must move with the sung words; everywhere else his mouth stays still (closed or relaxed: no singing, no talking,
no chewing), and so do everyone else's. Extra mouth movement outside those times, or a shut mouth inside them, sets
lips_ok to false and redo to true for that shot. A shot with no face in view has lips_ok true."""


def review_passes(review):
    """A take passes when no shot needs a redo, every shot's lips are right, and the whole is usable."""
    shots = (review or {}).get("shots") or []
    return bool(review) and all(not s.get("redo") and s.get("lips_ok", True) for s in shots) and \
        int(review.get("overall", 0)) >= 3


SHOT_CHECK_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["lips", "lips_notes", "words_heard", "follows_shot", "looks_like_reference", "looks_real",
                 "text_or_logos", "problems", "good_enough"],
    "properties": {
        "lips": {"type": "integer", "minimum": 1, "maximum": 5, "description":
                 "5 = the mouth moves exactly with our words and is closed whenever no words are heard; 3 = roughly; "
                 "1 = shut during the words, or talking when no words are heard"},
        "lips_notes": {"type": "string", "description": "When the mouth moves and when it is closed, with times"},
        "words_heard": {"type": "string", "description": "Exactly the words you hear, or none"},
        "follows_shot": {"type": "integer", "minimum": 1, "maximum": 5, "description": "framing, camera move, action"},
        "looks_like_reference": {"type": "integer", "minimum": 1, "maximum": 5,
                                 "description": "the main character is the person, clothes and bag of her reference picture"},
        "looks_real": {"type": "integer", "minimum": 1, "maximum": 5},
        "text_or_logos": {"type": "string"},
        "problems": {"type": "array", "items": {"type": "string"}},
        "good_enough": {"type": "boolean", "description": "Good enough for a paying learner as it is"},
    },
}

SHOT_CHECK_PROMPT = """You are the film editor for Simmonds, an English school for adult learners. Watch and listen to
ONE shot of our film, before it goes into the cut: {name}. It plays at {speed_word} speed, the sound too, so you can
follow the lips; every time below is in this clip's own seconds (0 to {clip_len:.1f}).
What the shot must show: {frame} | camera: {camera} | action: {action}
The reference pictures it was given are attached (in order: {refs}).
{speech}
Judge strictly, like Tomas, who saw "extra lip movement and none at the end" in the last version: lips that do not move
while our words are heard, or that move as if talking while no words are heard, are faults; so is anything that does
not match the shot, the character's look, readable text, or anything that does not look like real film. Scores: 1 =
unusable, 2 = poor, 3 = usable with fixes, 4 = good, 5 = excellent; a score must agree with your notes."""

SHOT_SPEECH = ("Its only sound is our voice line, {words}, heard from {a:.1f} s to {b:.1f} s. The speaker's lips must "
               "move with these words while they are heard, and be closed before and after them.")
ASTRA_SHOT_CHECK_USD = 0.17   # Astra on one shot at half speed with 3 pictures: 13-17 cents on 14 Dec 2026
SHOT_SILENT = "This shot has no sound and nobody in it speaks: any mouth movement that looks like talking is a fault."
RETAKE_LIPS = "The mouth visibly forms every word of @Audio1 while it is heard, and is closed before and after."
RETAKE_SILENT = "Nobody talks in this shot: every mouth stays closed the whole time."


GEMINI_REVIEW_MODEL = "gemini-3.8-flash"
GEMINI_REVIEW_USD = {"input": 0.5e-6, "output": 3.0e-6}   # about, per token (video and audio input, text output)


def gemini_review(video, images, text, schema, name, model=GEMINI_REVIEW_MODEL):
    """The same review as Astra's, by Gemini Flash: a cent or two instead of about $0.20. Returns (answer, usage, usd)."""
    def part(path, mime):
        return {"inlineData": {"mimeType": mime, "data": base64.b64encode(Path(path).read_bytes()).decode()}}
    parts = [part(video, "video/mp4")] + [part(i, "image/jpeg") for i in images]
    parts.append({"text": text + "\n\nAnswer only with JSON that matches this JSON schema:\n" + json.dumps(schema)})
    body = {"contents": [{"parts": parts}], "generationConfig": {"responseMimeType": "application/json"}}
    ans = http("POST", GEMINI_API + model + ":generateContent", body, {"x-goog-api-key": key("GEMINI_API_KEY")})
    raw = "".join(p.get("text", "") for p in ans["candidates"][0]["content"]["parts"])
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip()).strip()
    meta = ans.get("usageMetadata", {})
    usage = {"input_tokens": meta.get("promptTokenCount", 0), "output_tokens": meta.get("candidatesTokenCount", 0) +
             meta.get("thoughtsTokenCount", 0)}
    usd = usage["input_tokens"] * GEMINI_REVIEW_USD["input"] + usage["output_tokens"] * GEMINI_REVIEW_USD["output"]
    return json.loads(raw), usage, round(usd, 4)


def _image_part(path):
    return {"type": "input_image", "image_url": "data:image/jpeg;base64," + base64.b64encode(Path(path).read_bytes()).decode()}


def astra_call(video, images, text, schema, name, model):
    import astra_cards as ac
    file_id = ac.upload(video)
    try:
        body = {"model": model, "tools": [{"type": "video_read", "execution": "server"}],
                "input": [{"role": "user", "content": [
                    {"type": "input_video_reference", "execution": "server", "file_id": file_id},
                    *[_image_part(p) for p in images], {"type": "input_text", "text": text}]}],
                "text": {"format": {"type": "json_schema", "name": name, "strict": True, "schema": schema}}}
        resp = ac._call("POST", "/responses", body)
        usage = resp.get("usage", {})
        return json.loads(ac.output_text(resp)), usage, ac.usd(usage, model)
    finally:
        try:
            ac._call("DELETE", f"/files/{file_id}")
        except Exception:
            pass


def prompt_is_usable(prompt, n_images):
    """Astra's prompt must name the guide and every picture by HappyWan's tags, and fit the limit."""
    if not prompt or len(prompt) > 5000 or "Video 1" not in prompt:
        return False
    return all(f"Image {i}" in prompt for i in range(1, n_images + 1))


# ---------------------------------------------------------------- state in R2 (so nothing is paid twice)

class State:
    def __init__(self, r2mod, key_, local, seed_key=None):
        """seed_key: an earlier run's state.json, read when this run has none yet (its finished takes and checks are
        used again, so they are not paid twice)."""
        self.r2, self.key, self.local = r2mod, key_, Path(local)
        self.data = {}
        for k in (key_, seed_key):
            try:
                if k and r2mod.exists(k):
                    r2mod.get(k, self.local)
                    self.data = json.loads(self.local.read_text())
                    break
            except Exception:
                self.data = {}

    def get(self, name):
        return self.data.get(name)

    def set(self, name, value):
        self.data[name] = value
        self.local.write_text(json.dumps(self.data, indent=1))
        self.r2.put(self.key, self.local, "application/json")


# ---------------------------------------------------------------- the run

def fmt_shots(shots):
    return "\n".join(f"- {s['shot']} {s['start']:.1f}-{s['end']:.1f} s | {s.get('frame', '')} | camera: {s['camera']} | "
                     f"action: {s['action']}" for s in shots)


def run(request_path, out_dir, dry_run=False, r2mod=None, astra=None, video_maker=None, balance=None, lip_maker=None):
    req = json.loads(Path(request_path).read_text())
    slug, cap = req["slug"], float(req["cap_usd"])
    dry_run = dry_run or bool(req.get("dry_run"))
    out_r2 = req.get("out_r2", f"work/{slug}/").rstrip("/") + "/"
    v = req["video"]
    model_key, res = v.get("price_key", "happywan-wavespeed"), v.get("resolution", "480p")
    astra_model = req.get("astra", {}).get("model", "gpt-6.3-astra")
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    if r2mod is None:
        import r2 as r2mod
    report = {"slug": slug, "request": str(request_path), "dry_run": dry_run, "cap_usd": cap,
              "made_with": {"guide": "engines/motion-guide (C++, our own)", "video": f"{v['model']} on {v.get('host', 'wavespeed')} {res}",
                            "astra": astra_model}, "spent_usd": 0.0, "costs": [], "r2": {}, "problems": []}
    rpath = Path(os.environ.get("MOTION_REPORTS", REPORTS)) / f"{slug}.json"
    # A run again after a stop (v6: Pika refused the lip sync) keeps the earlier run's costs, so the cap counts them
    # all; a dry run never writes over a paid run's report.
    try:
        prev = json.loads(rpath.read_text()) if rpath.exists() else None
    except ValueError:
        prev = None
    if prev and not prev.get("dry_run"):
        if dry_run:
            rpath = rpath.with_name(f"{slug}-dry-run.json")
        else:
            report["costs"] = [{**c, "earlier_run": True} for c in prev.get("costs", []) if c.get("usd")]

    def save():
        rpath.parent.mkdir(parents=True, exist_ok=True)
        report["spent_usd"] = round(sum(c["usd"] for c in report["costs"]), 4)
        rpath.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")

    def paid(what, usd, **extra):
        report["costs"].append({"what": what, "usd": round(usd, 4), **extra})
        ledger({"film": slug, "what": what, "usd": round(usd, 4), **extra})
        save()

    # 1. the guide (free)
    guide = out / "guide.mp4"
    g = req.get("guide", {})
    shots_rendered = render_guide(REPO / req["film"], guide, g.get("width", 854), g.get("height", 480), g.get("fps", 24))
    gsec = seconds_of(guide)
    report["guide"] = {"seconds": round(gsec, 3), "shots": shots_rendered}
    r2mod.put(out_r2 + "guide.mp4", guide, "video/mp4"); report["r2"]["guide"] = out_r2 + "guide.mp4"
    duration = int(v.get("duration") or math.ceil(gsec))

    # 2. references (free)
    if req.get("find_r2"):
        report["found_in_r2"] = find_keys(r2mod, req["find_r2"])[:400]
    refs = []
    for ref in req.get("references", []):
        try:
            p = gather_reference(ref, out, r2mod)
            r2mod.put(out_r2 + f"refs/{p.name}", p, "image/jpeg")
            refs.append({**ref, "local": str(p), "r2": out_r2 + f"refs/{p.name}"})
        except Exception as e:
            report["problems"].append(f"reference {ref.get('id')}: {redact(e)}")
    report["references"] = [{k: r[k] for k in ("id", "defines", "r2") if k in r} for r in refs]

    # 3. estimate
    per_shot = bool(req.get("per_shot"))
    use_takes = req.get("use_takes") or {}          # {"S2": 2}: that take from the earlier run in "takes_from"
    lips_cfg = req.get("lipsync") or {}
    if per_shot:   # every shot is its own clip of at least the model's shortest length; each clip's guide is billed too
        shortest = int(v.get("shortest_clip", 4))
        clip_secs = [max(shortest, math.ceil(float(x["end"]) - float(x["start"]) - 1e-6)) for x in req["shot_list"]]
        est_video = round(sum(video_estimate(c, c, model_key, res) for x, c in zip(req["shot_list"], clip_secs)
                              if x["shot"] not in use_takes), 4)
        lip_shots = [x for x in req["shot_list"] if x["shot"] in lips_cfg.get("shots", [])]
        est_video += round(sum(math.ceil(float(x["end"]) - float(x["start"]) - 1e-6) for x in lip_shots) *
                           float(MODELS[lips_cfg.get("price_key", "pika-sync-3")]["usd_per_second"]["default"]), 4)
    else:
        est_video = video_estimate(duration, gsec, model_key, res)
    review_with = req.get("astra", {}).get("review_with", "astra")
    est_review = (0.02 if review_with == "gemini" else astra_estimate(duration, astra_model))
    est_checks = 0   # Astra's check of each new shot and of each synced shot (paid whether or not the film is reviewed)
    cs = req.get("astra", {}).get("check_shots")

    def checks(shot):   # check_shots: true = Astra checks every shot, or a list of the shots it checks (["S2"])
        return shot in cs if isinstance(cs, list) else bool(cs)

    if per_shot and cs:
        unchecked = set(lips_cfg.get("shots", [])) if not req["astra"].get("check_before_sync", True) else set()
        est_checks = ASTRA_SHOT_CHECK_USD * (len([x for x in req["shot_list"] if x["shot"] not in use_takes
                                                  and x["shot"] not in unchecked and checks(x["shot"])]) +
                                             len([x for x in lips_cfg.get("shots", []) if checks(x)]))
    est_astra = (astra_estimate(gsec, astra_model) if req.get("astra", {}).get("write_prompt", True) and not per_shot else 0) + \
                (est_review if req.get("astra", {}).get("review", True) else 0) + est_checks
    est_voice = TTS_USD_PER_LINE * sum(1 for ln in req.get("voices", []) if "text" in ln and "r2" not in ln)
    est_astra += est_voice   # small; kept with the other non-video costs so the cap check stays one sum
    report["estimate_usd"] = {"video": est_video, "astra": round(est_astra - est_voice, 4), "voice": round(est_voice, 4),
                              "total": round(est_video + est_astra, 4)}
    host = v.get("host", "wavespeed")
    report["balances_usd"] = balance() if balance else balances()
    bal = report["balances_usd"].get(host)
    save()
    if dry_run:
        print(json.dumps({k: report[k] for k in ("estimate_usd", "balances_usd", "problems")}, indent=1))
        return report
    if len(refs) != len(req.get("references", [])):
        raise SystemExit("a reference picture is missing (see problems); nothing paid")
    if est_video + est_astra > cap:
        raise SystemExit(f"estimate ${est_video + est_astra:.2f} is over the cap ${cap:.2f}; nothing paid")
    if bal is not None and bal < est_video:
        report["problems"].append(f"{host} balance ${bal:.2f} is below the film's ${est_video:.2f}: top up; nothing paid")
        save()
        raise SystemExit(report["problems"][-1])

    seed = req.get("takes_from")
    state = State(r2mod, out_r2 + "state.json", out / "state.json",
                  (seed.rstrip("/") + "/state.json") if seed else None)
    images = [r["local"] for r in refs]

    # 3b. sound: the spoken lines (from R2, or made now in a Gemini voice) and the music, all before the video
    lines = []
    for ln in req.get("voices", []):
        wav = out / f"voice-{ln['id']}.wav"
        key_r2 = ln.get("r2") or out_r2 + f"voice/{ln['id']}.wav"
        if ln.get("r2") or r2mod.exists(key_r2):
            r2mod.get(key_r2, wav)
        else:
            calls = []
            try:
                gemini_tts(ln["text"], ln.get("voice", "Kore"), ln.get("language", "en-GB"), wav, calls=calls)
            finally:   # every call is booked, also when the line fails its check
                if calls:
                    paid(f"gemini voice: {ln['id']}", TTS_USD_PER_LINE * len(calls), model=TTS_MODEL,
                         voice=ln.get("voice", "Kore"), language=ln.get("language", "en-GB"), calls=len(calls))
            r2mod.put(key_r2, wav, "audio/wav")
        lines.append({**ln, "local": str(wav), "r2": key_r2, "seconds": round(seconds_of(wav), 2)})
    report["voices"] = [{k: ln[k] for k in ("id", "text", "voice", "language", "at", "r2", "seconds") if k in ln} for ln in lines]
    report["problems"] += line_problems(lines, req.get("shot_list", []))
    dialogue = None
    if lines:
        dialogue = dialogue_track(lines, duration, out / "dialogue.wav")
        r2mod.put(out_r2 + "dialogue.wav", dialogue, "audio/wav"); report["r2"]["dialogue"] = out_r2 + "dialogue.wav"
    ambience = None   # the place's own sound (rain, footsteps, a hall), under everything, never words
    if req.get("ambience"):
        ambience = dict(req["ambience"])
        ambience["local"] = str(out / ("ambience" + Path(ambience["r2"]).suffix))
        r2mod.get(ambience["r2"], ambience["local"])
    music = None
    if req.get("music"):
        music = dict(req["music"])
        music["local"] = str(out / ("music" + Path(music["r2"]).suffix))
        r2mod.get(music["r2"], music["local"])
    sing, sung_lines = None, []
    if req.get("sing"):   # a music video: the singer's vocal, only in his on-screen windows, for the video model only
        sg = req["sing"]
        vocal = out / ("vocal" + Path(sg["r2"]).suffix)
        r2mod.get(sg["r2"], vocal)
        wins = [(float(w["from"]), float(w["to"])) for w in sg.get("windows", [])]
        sing = sing_track(vocal, float(sg.get("start", 0)), wins, duration, out / "sing.wav")
        r2mod.put(out_r2 + "sing.wav", sing, "audio/wav"); report["r2"]["sing"] = out_r2 + "sing.wav"
        report["problems"] += sing_problems(sg.get("windows", []), req.get("shot_list", []))
        sung_lines = [{"id": f"sung-{w.get('shot', i + 1)}", "text": w.get("text", ""), "at": float(w["from"]),
                       "seconds": round(float(w["to"]) - float(w["from"]), 3)} for i, w in enumerate(sg.get("windows", []))]
    model_lines = sung_lines if sing else lines          # the words the video model hears as @Audio1
    model_audio = sing if sing else (dialogue if (dialogue and req.get("voice_to_video")) else None)
    save()
    shot_text = fmt_shots(req["shot_list"])
    ref_text = "\n".join(f"- Image {i}: {r['defines']}" for i, r in enumerate(refs, 1))

    # 4. Astra writes the prompt (or the saved one is used again)
    prompt = state.get("prompt")
    if not prompt and req.get("astra", {}).get("write_prompt", True) and not state.get("video_job") and not per_shot:
        try:
            text = WRITE_PROMPT.format(n_images=len(refs), refs=ref_text, shots=shot_text, draft=req["prompt_draft"])
            ans, usage, usd = (astra or astra_call)(guide, images, text, PROMPT_SCHEMA, "happywan_prompt", astra_model)
            paid("astra: write the prompt", usd, model=astra_model, input_tokens=usage.get("input_tokens", 0),
                 output_tokens=usage.get("output_tokens", 0))
            report["astra_prompt"] = ans
            if prompt_is_usable(ans["prompt"], len(refs)):
                prompt = ans["prompt"]
            else:
                report["problems"].append("Astra's prompt missed a reference tag or the length limit; the draft was used")
        except Exception as e:
            report["problems"].append(f"Astra could not write the prompt ({redact(e)[:200]}); the draft was used")
    prompt = prompt or req.get("prompt_draft") or ""
    if not state.get("prompt"):
        state.set("prompt", prompt)
    report["prompt_used"] = prompt
    shots_todo = []
    if per_shot:
        shots_todo = shot_prompts(req, model_lines, sung=bool(sing))
        report["prompt_used"] = {s_["shot"]: body for s_, body, _ in shots_todo}
        for s_, body, mine in shots_todo:
            if ("@Audio1" in body) != bool(mine and model_audio):
                raise SystemExit(f"{s_['shot']}: @Audio1 in the prompt must match a line in the shot; nothing paid")
    save()
    if report["spent_usd"] + est_video > cap:
        raise SystemExit(f"spent ${report['spent_usd']:.2f} + film ${est_video:.2f} is over the cap; stopped before the video model")

    # 5. the video model (each job id is saved in R2 before waiting, so nothing is paid twice)
    tag = model_tag(v["model"])
    film = out / f"{tag}-{res}.mp4"
    raw = out / f"{tag}-{res}-raw.mp4"
    uploaded = {}

    def up(path):   # each file once per run
        if str(path) not in uploaded:
            uploaded[str(path)] = pika_upload(path) if host == "pika" else ws_upload(path)
        return uploaded[str(path)]

    def submit(name, clip_guide, clip_prompt, seconds, audio):
        """Start one clip (or find the job started by an earlier run of this request)."""
        job = state.get(f"{name}_job")
        if job or video_maker:
            return job
        if host == "pika":
            bodies = pika_bodies(v["model"], clip_prompt, up(clip_guide), [up(p) for p in images], v, seconds,
                                 [up(audio)] if audio else [])
            job = pika_submit_first(v["model"], bodies, report["problems"])
            state.set(f"{name}_job", job)
        else:
            body = {"prompt": clip_prompt, "reference_videos": [up(clip_guide)],
                    "reference_images": [up(p) for p in images], "resolution": res,
                    "aspect_ratio": v.get("aspect_ratio", "16:9"), "duration": seconds,
                    "generate_audio": bool(v.get("generate_audio", True))}
            job = ws_submit(v["model"], body)
            state.set(f"{name}_job", job)
            paid(f"{tag}: {name}, {seconds} s at {res} + {seconds} s guide", video_estimate(seconds, seconds, model_key, res),
                 provider="wavespeed", model=v["model"], job=job)
        save()
        return job

    def finish(name, clip_guide, clip_prompt, seconds, guide_seconds):
        """Wait for one clip; Pika charges only a finished clip, so it is booked here, once."""
        if state.get(f"{name}_url"):
            return state.get(f"{name}_url")
        if video_maker:
            return video_maker(clip_guide, images, clip_prompt, seconds)
        job = state.get(f"{name}_job")
        print(f"waiting for {tag} job {job} ({name}) on {host}", flush=True)
        if host == "pika":
            url, charged = pika_wait(job)
            if not state.get(f"{name}_paid"):
                est = video_estimate(seconds, guide_seconds, model_key, res)
                paid(f"{tag}: {name}, {seconds} s at {res} + {math.ceil(guide_seconds)} s guide",
                     charged if charged is not None else est, provider="pika", model=v["model"], job=job,
                     charged="settled" if charged is not None else "estimate")
                state.set(f"{name}_paid", True)
        else:
            url = ws_wait(job)
        state.set(f"{name}_url", url)
        return url

    if per_shot:   # one clip per shot, then cut to length and joined: the cuts sit exactly on the guide's
        clips = []
        for (s_, body, mine), secs in zip(shots_todo, clip_secs):
            n = re.sub(r"\D", "", str(s_["shot"])) or str(len(clips) + 1)
            st, en = float(s_["start"]), float(s_["end"])
            g_ = shot_guide(guide, st, en, secs, out / f"guide-shot{n}.mp4")
            a_ = audio_slice(model_audio, st, secs, out / f"voice-shot{n}.wav") if (mine and model_audio) else None
            ttag = f"_{req['take_tag']}" if req.get("take_tag") and s_["shot"] not in use_takes else ""
            clips.append({"name": f"shot{n}{ttag}", "guide": g_, "prompt": body, "seconds": secs, "length": en - st, "audio": a_})
        for c, (s_, _, _) in zip(clips, shots_todo):
            c["use"] = use_takes.get(s_["shot"])
            if not c["use"]:
                submit(c["name"], c["guide"], c["prompt"], c["seconds"], c["audio"])
        a_cfg = req.get("astra", {})
        max_takes = int(a_cfg.get("max_takes", 1))
        speed = float(a_cfg.get("check_speed", 0.5))
        refs_named = "; ".join(f"Image {i}: {r['defines']}" for i, r in enumerate(refs, 1))
        report["shot_checks"] = {}
        # money already promised: every first take started above and its check (v5 passed its cap by $0.62
        # because retakes were allowed without counting the shots still running)
        no_pre_check = set(lips_cfg.get("shots", [])) if not a_cfg.get("check_before_sync", True) else set()
        reserve = {c["name"]: video_estimate(c["seconds"], c["seconds"], model_key, res) +
                   (ASTRA_SHOT_CHECK_USD if checks(s_["shot"]) and s_["shot"] not in no_pre_check else 0)
                   for c, (s_, _, _) in zip(clips, shots_todo) if not c["use"]}
        for c, (s_, _, _) in zip(clips, shots_todo):   # Sync 3 and its check, still to come
            if s_["shot"] in lips_cfg.get("shots", []) and c["audio"]:
                reserve[c["name"] + "_sync"] = (math.ceil(c["length"] - 1e-6) *
                    float(MODELS[lips_cfg.get("price_key", "pika-sync-3")]["usd_per_second"]["default"]) +
                    (ASTRA_SHOT_CHECK_USD if checks(s_["shot"]) else 0))

        def check_shot(s_, c, name, clip, audio):
            if audio:
                mine = [ln for ln in model_lines if float(s_["start"]) <= float(ln["at"]) < float(s_["end"])]
                a = (min(float(ln["at"]) for ln in mine) - float(s_["start"])) / speed
                b = (max(float(ln["at"]) + float(ln.get("seconds", 0)) for ln in mine) - float(s_["start"])) / speed
                speech = SHOT_SPEECH.format(words=" ".join(f'"{ln.get("text", "")}"' for ln in mine), a=a, b=b)
            else:
                speech = SHOT_SILENT
            cv = shot_check_clip(clip, c["length"], audio, out / f"{name}-check.mp4", speed)
            text = SHOT_CHECK_PROMPT.format(
                name=s_["shot"], speed_word="half" if speed == 0.5 else f"{speed:g}x", clip_len=c["length"] / speed,
                frame=s_.get("frame", ""), camera=s_.get("camera", ""), refs=refs_named, speech=speech,
                action=(s_.get("prompt") or s_.get("action", "")) + f" (times in this description are real seconds "
                       f"from the shot's start; in this clip they are {1 / speed:g} times later)")
            ans, usage, usd = (astra or astra_call)(cv, images, text, SHOT_CHECK_SCHEMA, "shot_check", astra_model)
            paid(f"astra: check {name}", usd, model=astra_model, input_tokens=usage.get("input_tokens", 0),
                 output_tokens=usage.get("output_tokens", 0))
            state.set(f"{name}_check", ans)
            return ans

        def lip_sync(s_, c, base):
            """Sync 3 redoes only the mouth of the chosen take to our line (Tomas's route for talking shots)."""
            name, check = f"{c['name']}_sync", checks(s_["shot"])
            reserve.pop(name, None)   # counted below instead
            secs = math.ceil(c["length"] - 1e-6)
            price = float(MODELS[lips_cfg.get("price_key", "pika-sync-3")]["usd_per_second"]["default"])
            est = secs * price
            if not state.get(f"{name}_url"):
                if report["spent_usd"] + sum(reserve.values()) + est + (ASTRA_SHOT_CHECK_USD if check else 0) > cap:
                    report["problems"].append(f"{c['name']}: no lip sync, it would pass the cap")
                    return None
                clip = out / f"{name}-in.mp4"
                ff("-i", base["raw"], "-vf", f"fps=24,trim=end_frame={int(round(c['length'] * 24))},setpts=PTS-STARTPTS",
                   "-an", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", clip)
                voice = out / f"{name}-voice.wav"
                ff("-i", c["audio"], "-af", f"atrim=0:{c['length']}", "-c:a", "pcm_s16le", voice)
                if lip_maker:
                    url = lip_maker(clip, voice)
                else:
                    job = state.get(f"{name}_job")
                    if not job:
                        body = {"video_url": up(clip), "audio_url": up(voice), **(lips_cfg.get("params") or {})}
                        try:
                            job = pika_submit(lips_cfg.get("model", "sync/sync-3/avatar"), body)
                        except RuntimeError as e:   # refused, not charged: the shot keeps its own take
                            why = "Pika balance too low" if "insufficient_balance" in str(e) else redact(e)[:200]
                            report["problems"].append(f"{c['name']}: no lip sync ({why}); run again after a top-up")
                            save()
                            return None
                        state.set(f"{name}_job", job)
                    print(f"waiting for lip sync job {job} ({name}) on pika", flush=True)
                    url, charged = pika_wait(job)
                    if not state.get(f"{name}_paid"):
                        paid(f"sync-3: {name}, {secs} s", charged if charged is not None else est, provider="pika",
                             model=lips_cfg.get("model", "sync/sync-3/avatar"), job=job,
                             charged="settled" if charged is not None else "estimate")
                        state.set(f"{name}_paid", True)
                state.set(f"{name}_url", url)
            url = state.get(f"{name}_url")
            raw_s = out / f"{name}-raw.mp4"
            download(url, raw_s)
            t = {"take": "sync", "name": name, "url": url, "raw": raw_s, "check": state.get(f"{name}_check")}
            if check and t["check"] is None:
                try:
                    t["check"] = check_shot(s_, c, name, raw_s, c["audio"])
                except Exception as e:
                    report["problems"].append(f"Astra could not check {name}: {redact(e)[:200]}")
            t["passed"] = shot_passes(t["check"], True) if check else True
            save()
            return t

        for c, (s_, body, mine) in zip(clips, shots_todo):
            takes, check = [], checks(s_["shot"])
            first = c["use"] or 1
            for k in range(first, (first if c["use"] else max(1, max_takes)) + 1):
                name = c["name"] if k == 1 else f"{c['name']}_take{k}"
                # no check before Sync 3 when check_before_sync is false (an earlier run's saved check still counts)
                skip_check = (s_["shot"] in lips_cfg.get("shots", []) and not a_cfg.get("check_before_sync", True)
                              and state.get(f"{name}_check") is None)
                prompt_k = c["prompt"]
                if k > 1:   # a fresh take, with the fault Astra found named in the prompt
                    prompt_k += "\n\n" + (RETAKE_LIPS if c["audio"] else RETAKE_SILENT)
                if k > first:
                    nxt = video_estimate(c["seconds"], c["seconds"], model_key, res) + (ASTRA_SHOT_CHECK_USD if check else 0)
                    if report["spent_usd"] + sum(reserve.values()) + nxt > cap:
                        report["problems"].append(f"{c['name']}: no take {k}, it would pass the cap")
                        break
                    submit(name, c["guide"], prompt_k, c["seconds"], c["audio"])
                elif c["use"] and not state.get(f"{name}_url"):
                    raise SystemExit(f"{s_['shot']}: take {k} is not in {seed}; nothing paid")
                url = finish(name, c["guide"], prompt_k, c["seconds"], c["seconds"])
                raw_k = out / f"{name}-raw.mp4"
                download(url, raw_k)
                t = {"take": k, "name": name, "url": url, "raw": raw_k, "check": state.get(f"{name}_check")}
                if check and t["check"] is None and not skip_check:
                    try:
                        t["check"] = check_shot(s_, c, name, raw_k, c["audio"])
                    except Exception as e:
                        report["problems"].append(f"Astra could not check {name}: {redact(e)[:200]}")
                reserve.pop(name, None)
                t["passed"] = (None if skip_check else shot_passes(t["check"], bool(mine))) if check else True
                takes.append(t)
                save()
                if t["passed"] or t["passed"] is None or not check:   # None: not checked, Sync 3 comes next
                    break
            best = max(takes, key=take_score)
            c["url"], c["raw"] = best["url"], best["raw"]
            if s_["shot"] in lips_cfg.get("shots", []) and c["audio"]:
                sync = lip_sync(s_, c, best)
                if sync:
                    takes.append(sync)
                    best = max([sync, best], key=take_score) if check else sync   # a tie goes to the synced take
                    c["url"], c["raw"] = best["url"], best["raw"]
            report["shot_checks"][s_["shot"]] = {
                "used_take": best["take"], "passed": best["passed"],
                "takes": [{"take": t["take"], "passed": t["passed"], **({k: t["check"][k] for k in
                          ("lips", "lips_notes", "words_heard", "follows_shot", "looks_like_reference", "looks_real",
                           "problems")} if t["check"] else {})} for t in takes]}
            save()
        join_shots([(c["raw"], c["length"]) for c in clips], raw)
        video_url = None
        report["view_shots"] = {c["name"]: c["url"] for c in clips}   # the takes used
    else:
        audio = model_audio
        submit("video", guide, prompt, duration, audio)
        video_url = finish("video", guide, prompt, duration, gsec)
        download(video_url, raw)
    if dialogue or music or ambience:   # our own sound only: lines, music, the place (the model's sound is dropped)
        mix_film(raw, film, report.get("film_seconds_raw") or seconds_of(raw), dialogue, music, ambience)
    elif v.get("generate_audio", True):
        raw.replace(film)
    else:   # a silent film: the model's own sound (and any invented speech) is taken off
        ff("-i", raw, "-map", "0:v", "-c:v", "copy", "-movflags", "+faststart", film)
    r2mod.put(out_r2 + film.name, film, "video/mp4"); report["r2"]["film"] = out_r2 + film.name
    report["view"] = {"film": video_url} if video_url else {}
    if (dialogue or music or per_shot) and not video_maker:   # the film with our sound (or the joined shots), to watch on a phone
        try:
            report["view"] = {"film": up(film), **({"model_output": video_url} if video_url else {})}
        except Exception as e:
            report["problems"].append(f"no view link for the film: {redact(e)[:200]}")
    if report.get("view_shots"):
        report["view"]["shots"] = report.pop("view_shots")
    report["film_seconds"] = round(seconds_of(film), 3)

    # 6. side by side
    sbs = side_by_side(guide, film, out / "guide-vs-film.mp4", shots_rendered, label=f"{tag} {res}")
    r2mod.put(out_r2 + sbs.name, sbs, "video/mp4"); report["r2"]["side_by_side"] = out_r2 + sbs.name
    if not video_maker:
        try:
            report["view"]["side_by_side"] = pika_upload(sbs) if host == "pika" else ws_upload(sbs)
        except Exception as e:
            report["problems"].append(f"no view link for the side-by-side: {redact(e)[:200]}")
    save()

    # 7. Astra reviews
    if req.get("astra", {}).get("review", True):
        try:
            said = "\n".join(f'- from {ln["at"]} s: "{ln.get("text", ln["id"])}"' for ln in lines)
            check = LINES_CHECK.format(lines=said) if lines else ""
            if req.get("sing"):
                wins = "\n".join(f'- {float(w["from"]):.2f}-{float(w["to"]):.2f} s ({w.get("shot", "")}): "{w.get("text", "")}"'
                                  for w in req["sing"].get("windows", []))
                check += SING_CHECK.format(windows=wins or "- nowhere: nobody sings on screen in this part")
            text = REVIEW_PROMPT.format(refs="; ".join(f"Image {i}: {r['defines']}" for i, r in enumerate(refs, 1)),
                                        shots=shot_text, lines=check)
            if review_with == "gemini" and not astra:
                ans, usage, usd = gemini_review(sbs, images, text, REVIEW_SCHEMA, "film_review")
                who, model_used = "gemini", GEMINI_REVIEW_MODEL
            else:
                ans, usage, usd = (astra or astra_call)(sbs, images, text, REVIEW_SCHEMA, "film_review", astra_model)
                who, model_used = "astra", astra_model
            paid(f"{who}: review the film", usd, model=model_used, input_tokens=usage.get("input_tokens", 0),
                 output_tokens=usage.get("output_tokens", 0))
            report["astra_review"] = ans
            report["review_by"] = model_used
            report["review_passed"] = review_passes(ans)
        except Exception as e:
            report["problems"].append(f"Astra's review failed: {redact(e)[:200]}")
    save()
    print(json.dumps({"spent_usd": report["spent_usd"], "problems": report["problems"],
                      "review": (report.get("astra_review") or {}).get("summary")}, indent=1, ensure_ascii=False))
    return report


def main(argv):
    if not argv or argv[0].startswith("-"):
        raise SystemExit(__doc__)
    out = argv[argv.index("--out") + 1] if "--out" in argv else tempfile.mkdtemp(prefix="motion-")
    if json.loads(Path(argv[0]).read_text()).get("kind") == "lip-fix":   # only the lips of a finished film (lip_fix.py)
        import lip_fix
        lip_fix.run(argv[0], out, dry_run="--dry-run" in argv)
        return
    run(argv[0], out, dry_run="--dry-run" in argv)


if __name__ == "__main__":
    main(sys.argv[1:])
