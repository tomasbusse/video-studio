#!/usr/bin/env python3
"""Talking-shot test: a person talks to camera in a moving shot, and dedicated lip-sync models fit the lips to our
own voice. Scored by Astra, joined into one reel for Tomas.

    python3 tools/talk_test.py requests/talk-test/<slug>.json [--dry-run] [--out DIR]

Tomas (2026-12-13) on the singer test: MAGI-2's camera angles and car scene are great, its lip sync is terrible.
So MAGI-2 makes the moving shot (it gets our voice as its sound), and video-to-video lip-sync models redo only the
mouth with the same voice. Each part of the text is one shot (one camera move); the parts are joined.

The words are always our own voice track (Gemini TTS, RECIPES check 2), never a model's speech. The person is an AI
character from the request's image, never James.

Inputs: the request (text parts, voice, prompts, lip-sync models, cap) and the reference image in R2 (`image`).
Outputs in R2 under `out`, in --out (the workflow artifact) and reports/talk-test/<slug>.json.
Money: priced from models.json before each paid call and skipped past cap_usd; job ids saved before waiting, so a
second run never pays twice; a call refused at once (no job) is not counted.
Keys from the environment: WAVESPEED_API_KEY, GEMINI_API_KEY, OPENAI_API_KEY, R2_*, and PIKA_API_KEY for a lip-sync
model with "host": "pika" (Pika's developer API has Sync 3 and Kling LipSync on one prepaid balance). Nothing prints a key or a link.
"""
import array
import base64
import json
import math
import struct
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "engines/course-test/engine"))

import singer_test as st  # noqa: E402  the web, ffmpeg, state and Astra helpers

TTS_MODEL = "gemini-3.8-flash-tts"
VOICE_TRIES = 3

SCORE_PROMPT = """You are the film editor for Simmonds, an English school for adult learners. We are testing ways to
film a person talking to camera in a moving shot, with the lips matched to our own recorded voice. Watch and listen
to this clip ({label}).

He says exactly these words: "{words}"

Score each point from 1 (bad) to 5 (excellent). Be strict: 5 means a paying learner would take it for real footage.
- lip_sync: do his lips match every word, the pauses included, also when his head turns or the camera moves?
- movement: does he move like a real person talking (head, face, hands, breathing), neither stiff nor overacting?
- camera: is the camera movement or framing cinematic and motivated?
- likeness: is he the same man all through, with a stable face, teeth, eyes and hands?
- overall: how good is this as a shot in a lesson film?
List every visible glitch with its second (blurred or wobbling mouth, teeth, warped face or hands, flicker, garbled
text). Give the best stretch of 3 to 8 seconds, and one plain sentence as your verdict."""


# ---------------------------------------------------------------- prices

def lipsync_price(model_path, host="wavespeed"):
    """Dollars a second of voice for a lip-sync model, from models.json: its endpoint is the WaveSpeed path, or
    "<host>: <path>" for another host (e.g. "pika: sync/sync-3/avatar")."""
    names = {model_path} if host == "wavespeed" else {f"{host}: {model_path}"}
    for m in st.MODELS.values():
        if m.get("endpoint") in names:
            p = m["usd_per_second"]
            return p.get("default", max(p.values()))
    raise ValueError(f"no price in models.json for {model_path}")


def shot_seconds(seconds):
    """MAGI-2 makes whole seconds, at least 4: a shot as long as its words, rounded up."""
    return max(4, math.ceil(seconds))


def estimate(parts_seconds, lipsyncs):
    """Dollars at most: one MAGI-2 shot per part plus every lip-sync model on every part (billed by whole seconds of
    voice), from models.json."""
    shots = sum(shot_seconds(s) for s in parts_seconds) * st.per_second("magi-2", "1080p")
    lips = {ls["id"]: round(sum(math.ceil(s) for s in parts_seconds) * lipsync_price(ls["model"], ls.get("host", "wavespeed")), 4)
            for ls in lipsyncs}
    return round(shots, 4), lips


# ---------------------------------------------------------------- our voice (Gemini TTS)

def tts_body(text, voice, language=None):
    speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}
    if language:
        speech["languageCode"] = language
    return {"contents": [{"parts": [{"text": text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech}}


def voice_pcm(data, mime):
    """16-bit mono samples and their rate from Gemini's answer (a WAV whose data chunk is the only sound)."""
    if data[:4] != b"RIFF":
        rate = next((t.split("=")[1] for t in mime.split(";") if t.strip().startswith("rate=")), "24000")
        return data, int(rate)
    rate, at = 24000, 12
    while at + 8 <= len(data):
        name, size = data[at:at + 4], struct.unpack("<I", data[at + 4:at + 8])[0]
        if name == b"fmt ":
            rate = struct.unpack("<I", data[at + 12:at + 16])[0]
        if name == b"data":
            return data[at + 8:at + 8 + size], rate
        at += 8 + size + (size & 1)
    raise RuntimeError("Gemini's audio answer has no data chunk")


def speak(text, voice, out, language=None, ask=None):
    """One text as 48 kHz stereo wav: Gemini's click and end burst cut off (engines/course-test mix.py), spoken
    again when a burst sits inside the speech."""
    import mix
    ask = ask or _ask_gemini
    for attempt in range(VOICE_TRIES):
        data, rate = ask(tts_body(text, voice, language))
        samples = array.array("h")
        samples.frombytes(data[: len(data) // 2 * 2])
        x = samples.tolist()
        start, end = mix.speech_edges(x, rate)
        if not mix.bursts(x[int(start * rate):int(end * rate)], rate):
            break
        print(f"  voice {Path(out).name}: noise burst inside the speech, speaking it again ({attempt + 1})", flush=True)
    else:
        raise RuntimeError(f"voice for {Path(out).name} still has a noise burst after {VOICE_TRIES} tries")
    raw = Path(out).with_suffix(".pcm")
    raw.write_bytes(data)
    trim = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
            "silenceremove=start_periods=1:start_threshold=-45dB,areverse")
    st.ff("-f", "s16le", "-ar", rate, "-ac", 1, "-i", raw, "-af",
          f"atrim={start}:{end},asetpts=N/SR/TB,{trim},afade=t=in:d=0.02,areverse,afade=t=in:d=0.05,areverse,"
          "apad=pad_dur=0.25", "-ar", 48000, "-ac", 2, out)
    raw.unlink()
    return out


def _ask_gemini(body):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{TTS_MODEL}:generateContent"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": st.key("GEMINI_API_KEY")})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            answer = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini TTS: {e.code} {st.redact(e.read()[:300].decode(errors='replace'))}")
    part = answer["candidates"][0]["content"]["parts"][0]["inlineData"]
    return voice_pcm(base64.b64decode(part["data"]), part.get("mimeType", ""))


# ---------------------------------------------------------------- Pika's developer API (same models, one balance)

PIKA_API = "https://api.dev.pika.art/"


def _pika_auth():
    return {"X-API-Key": st.key("PIKA_API_KEY")}


def pika_upload(path):
    path = Path(path)
    kind = {".mp4": "video/mp4", ".wav": "audio/wav", ".jpg": "image/jpeg", ".png": "image/png"}[path.suffix]
    t = st.http("POST", PIKA_API + "v1/media/uploads", {"content_type": kind, "size_bytes": path.stat().st_size},
                _pika_auth())
    req = urllib.request.Request(t["upload_url"], data=path.read_bytes(), method="PUT", headers=t.get("headers") or {})
    urllib.request.urlopen(req, timeout=300).read()
    return t["url"]


def pika_submit(model_path, body):
    return st.http("POST", PIKA_API + "v1/media/" + model_path, body, _pika_auth())["id"]


def _output_url(out):
    if isinstance(out, str):
        return out
    if isinstance(out, list) and out:
        return _output_url(out[0])
    if isinstance(out, dict):
        for k in ("url", "video_url", "video"):
            if out.get(k):
                return _output_url(out[k])
    raise RuntimeError("Pika job finished without a video address")


def pika_wait(job_id, minutes=25):
    for _ in range(minutes * 6):
        j = st.http("GET", PIKA_API + f"v1/media/jobs/{job_id}", headers=_pika_auth())
        if j.get("status") == "completed":
            return _output_url(j.get("output"))
        if j.get("status") in ("failed", "cancelled"):
            raise RuntimeError(f"Pika job {job_id} {j['status']}: {st.redact(j.get('error'))[:300]}")
        time.sleep(10)
    raise RuntimeError(f"Pika job {job_id} not finished after {minutes} min; run again to keep waiting")


def _number(obj, names):
    """The first number under one of these keys, anywhere in a provider's answer."""
    if isinstance(obj, dict):
        for k in names:
            if isinstance(obj.get(k), (int, float)) and not isinstance(obj.get(k), bool):
                return float(obj[k])
        for v in obj.values():
            n = _number(v, names)
            if n is not None:
                return n
    return None


def balance_usd(host):
    """Dollars left on the account of the key we use, or None if the provider won't say. Free to ask."""
    try:
        if host == "pika":
            micro = _number(st.http("GET", PIKA_API + "billing/balance", headers=_pika_auth()), ["balance_micro_usd"])
            return None if micro is None else round(micro / 1e6, 4)
        auth = {"Authorization": "Bearer " + st.key("WAVESPEED_API_KEY")}
        return _number(st.http("GET", st.WS_API + "balance", headers=auth), ["balance"])
    except (Exception, SystemExit):          # no key or no answer: don't block, the provider refuses for free
        return None


# ---------------------------------------------------------------- the paid steps

def make_shot(part, ctx, state):
    """MAGI-2: the moving shot for one part, with our voice as its sound."""
    def submit():
        return st.ws_submit("sand-ai/magi-2/reference-to-video", {
            "prompt": part["prompt"].replace("{words}", part["text"]), "aspect_ratio": "16:9",
            "duration": shot_seconds(part["seconds"]), "generate_audio": True,
            "images": [st.ws_upload(ctx["work"] / "image.jpg")], "audios": [st.ws_upload(part["voice"])]})
    url = st._job(state, f"shot-{part['id']}", "magi", submit, st.ws_wait)
    return st.download(url, ctx["work"] / f"shot-{part['id']}.mp4")


def lips_body(ls, part, video_url, audio_url):
    """The request for one part. Pika names the fields video_url/audio_url; Kling there also wants the voice's end."""
    if ls.get("host") == "pika":
        body = {"video_url": video_url, "audio_url": audio_url}
        if "kling-lipsync" in ls["model"]:
            # where the words end: our voice track ends in 0.25 s of silence, and Kling refuses a time past the end
            body["sound_end_time"] = max(1000, int(part["seconds"] * 1000) - 200)
    else:
        body = {"video": video_url, "audio": audio_url}
    return {**body, **(ls.get("params") or {})}


def make_lips(ls, part, shot, ctx, state):
    """A video-to-video lip-sync model: the same shot, the mouth redone to our voice."""
    pika = ls.get("host") == "pika"
    up, submit_to, wait = (pika_upload, pika_submit, pika_wait) if pika else (st.ws_upload, st.ws_submit, st.ws_wait)

    def submit():
        return submit_to(ls["model"], lips_body(ls, part, up(shot), up(part["voice"])))
    step = f"part-{part['id']}"
    try:
        url = st._job(state, ls["id"], step, submit, wait)
    except RuntimeError as e:
        if " failed" not in str(e) and " cancelled" not in str(e):
            raise
        state.set({}, ls["id"], step)          # a failed job is not charged: forget it and submit once more
        url = st._job(state, ls["id"], step, submit, wait)
    return st.download(url, ctx["work"] / f"{ls['id']}-{part['id']}.mp4")


# ---------------------------------------------------------------- the run

def run(request_path, out_dir, dry_run=False, r2mod=None, shot_maker=None, lips_maker=None, speaker=None,
        scorer=None, balance_checker=None):
    req = json.loads(Path(request_path).read_text())
    slug, cap, prefix = req["slug"], float(req["cap_usd"]), req["out"].strip("/")
    model = req.get("astra_model", "gpt-6.3-astra")
    shot_maker, lips_maker = shot_maker or make_shot, lips_maker or make_lips
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {"slug": slug, "request": str(request_path), "cap_usd": cap, "routes": [], "problems": [],
              "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if r2mod is None:
        import r2 as r2mod
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        r2mod.get(req["image"], work / "image.jpg")
        parts = [dict(p) for p in req["parts"]]
        words = " ".join(p["text"] for p in parts)
        # 1. Our voice, one file per part (Gemini costs a fraction of a cent; kept in R2 so a second run reuses it).
        for p in parts:
            p["voice"] = work / f"voice-{p['id']}.wav"
            key_ = f"{prefix}/voice-{p['id']}.wav"
            if r2mod.exists(key_):
                r2mod.get(key_, p["voice"])
            elif dry_run:
                p["seconds"] = round(len(p["text"].split()) / 2.5, 2)   # about 2.5 words a second
                continue
            else:
                (speaker or speak)(p["text"], req["voice"], p["voice"], req.get("language"))
                r2mod.put(key_, p["voice"], "audio/wav")
            p["seconds"] = round(st.seconds_of(p["voice"]), 3)
        total = round(sum(p["seconds"] for p in parts), 3)
        shots_est, lips_est = estimate([p["seconds"] for p in parts], req["lipsync"])
        astra_est = st.ASTRA_EST_PER_CLIP * 2 * (len(req["lipsync"]) + 1)   # 30 s clips: twice a 15 s one
        report.update(seconds=total, words=words, estimate_usd=round(shots_est + sum(lips_est.values()) + astra_est, 2),
                      estimate_parts={"shots": shots_est, **lips_est, "astra": round(astra_est, 2)})
        print(f"{slug}: {total} s of speech in {len(parts)} shots, estimate ${report['estimate_usd']:.2f} "
              f"(cap ${cap:.2f})", flush=True)
        if dry_run:
            return report
        ctx = {"work": work}
        state = st.State(r2mod, f"{prefix}/state.json", work / "state.json")
        prior = state.get("spent_usd")
        spent = float(prior) if isinstance(prior, (int, float)) else 0.0

        def held(rid, usd):
            have = state.get(rid, "charged")
            return usd if have is True else float(have or 0.0)       # True: an older run held all of it

        def reserve(rid, usd):
            """Hold this much of the cap for a paid step; a rerun only adds what is not held yet."""
            nonlocal spent
            need = round(usd - held(rid, usd), 4)
            if need <= 0:
                return True
            if spent + need > cap:
                report["problems"].append(f"{rid}: skipped, ${spent:.2f} + ${need:.2f} would pass the cap")
                return False
            spent += need
            state.set(round(usd, 4), rid, "charged")
            state.set(round(spent, 4), "spent_usd")
            return True

        def release(rid, usd, unpaid=None):
            """Give back what was held but never paid: all of it if no job started, else `unpaid` (the parts
            without a job). True when nothing at all was paid."""
            nonlocal spent
            have = held(rid, usd)
            back = have if not st.started_a_job(state.get(rid)) else min(have, unpaid or 0.0)
            if back <= 0:
                return False
            spent -= back
            state.set(round(have - back, 4), rid, "charged")
            state.set(round(spent, 4), "spent_usd")
            return back >= have

        # 2. The moving shots (MAGI-2, its own lips): the base for every lip-sync model.
        shots = {}
        for p in parts:
            rid, usd = f"shot-{p['id']}", round(shot_seconds(p["seconds"]) * st.per_second("magi-2", "1080p"), 4)
            if not reserve(rid, usd):
                continue
            try:
                shots[p["id"]] = shot_maker(p, ctx, state)
            except Exception as e:
                freed = release(rid, usd)
                report["problems"].append(f"{rid}: {st.redact(e)}" + (" (no job started, nothing paid)" if freed else ""))
        finished = []

        def assemble(rid, label, clips):
            pieces = [st.finish(c, p["voice"], work / f"{rid}-f-{p['id']}.mp4", p["seconds"], label)
                      for c, p in zip(clips, parts)]
            out = st.join(pieces, out_dir / f"{rid}.mp4")
            r2mod.put(f"{prefix}/{rid}.mp4", out, "video/mp4")
            finished.append((rid, label, out))

        if len(shots) == len(parts):
            assemble("magi-alone", "Before: MAGI-2 alone, its own lips", [shots[p["id"]] for p in parts])
            report["routes"].append({"id": "magi-alone", "label": "MAGI-2 alone", "status": "made", "usd": shots_est})
        else:
            report["problems"].append("not every shot was made, so no lip-sync model ran")
        # 3. Each lip-sync model on every shot.
        made = set()
        report["balances"] = {}
        for ls in req["lipsync"] if len(shots) == len(parts) else []:
            host = ls.get("host", "wavespeed")
            price = lipsync_price(ls["model"], host)
            entry = {"id": ls["id"], "label": ls["label"], "model": ls["model"], "host": host,
                     "estimate_usd": lips_est[ls["id"]]}
            report["routes"].append(entry)
            if ls.get("instead_of") in made:
                entry["status"] = f"not needed: {ls['instead_of']} was made"
                continue
            todo = [p for p in parts if not st.started_a_job(state.get(ls["id"], f"part-{p['id']}"))]
            need = round(sum(math.ceil(p["seconds"]) for p in todo) * price, 4)
            if need > 0:
                if host not in report["balances"]:
                    report["balances"][host] = (balance_checker or balance_usd)(host)
                bal = report["balances"][host]
                if bal is not None and bal < need:
                    entry["status"] = f"skipped: {host} balance ${bal:.2f}, needs ${need:.2f} (nothing paid)"
                    report["problems"].append(f"{ls['id']}: {entry['status']}")
                    print(f"SKIPPED {ls['id']}: {entry['status']}", flush=True)
                    release(ls["id"], lips_est[ls["id"]], need)   # give back what is held for the unpaid parts
                    continue
            if not reserve(ls["id"], lips_est[ls["id"]]):
                entry["status"] = "skipped: over the cap"
                continue
            try:
                clips = [lips_maker(ls, p, shots[p["id"]], ctx, state) for p in parts]
                assemble(ls["id"], ls["label"], clips)
                made.add(ls["id"])
                if bal_known := report["balances"].get(host):
                    report["balances"][host] = round(bal_known - need, 4)
                entry.update(status="made", usd=lips_est[ls["id"]], r2=f"{prefix}/{ls['id']}.mp4")
                print(f"{ls['id']}: made, ${lips_est[ls['id']]:.2f} (total ${spent:.2f})", flush=True)
            except Exception as e:
                entry["status"] = f"failed: {st.redact(e)}"
                unpaid = sum(math.ceil(p["seconds"]) * price for p in parts
                             if not st.started_a_job(state.get(ls["id"], f"part-{p['id']}")))
                if release(ls["id"], lips_est[ls["id"]], unpaid):
                    entry["status"] += " (no job started, nothing paid)"
                report["problems"].append(f"{ls['id']}: {st.redact(e)}")
                print(f"FAILED {ls['id']}: {st.redact(e)}", flush=True)
        # 4. Astra watches each one.
        scores = {}
        for rid, label, path in finished:
            kept = state.get("scores", rid)
            if kept:
                scores[rid] = kept
                continue
            if spent + st.ASTRA_EST_PER_CLIP * 2 > cap:
                report["problems"].append(f"Astra did not score {rid}: the cap is reached")
                continue
            try:
                score, usage, cost = (scorer or (lambda p_, l_: astra_score(p_, l_, words, model)))(path, label)
                spent += cost
                scores[rid] = {**score, "usd": cost, "input_tokens": usage.get("input_tokens", 0)}
                state.set(scores[rid], "scores", rid)
                state.set(round(spent, 4), "spent_usd")
                print(f"Astra on {rid}: overall {score['overall']}, lips {score['lip_sync']} (${cost:.3f})", flush=True)
            except Exception as e:
                report["problems"].append(f"Astra on {rid}: {st.redact(e)}")
        report["scores"] = scores
        if finished:
            order = ["magi-alone"] + sorted((r for r, _, _ in finished if r != "magi-alone"),
                                            key=lambda r: -(scores.get(r, {}).get("overall") or 0))
            paths = {r: p for r, _, p in finished}
            reel = st.join([paths[r] for r in order if r in paths], out_dir / "reel.mp4")
            r2mod.put(f"{prefix}/reel.mp4", reel, "video/mp4")
            report.update(reel=f"{prefix}/reel.mp4", reel_order=[r for r in order if r in paths])
        report.update(spent_usd=round(spent, 4), finished=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
        r2mod.put(f"{prefix}/report.json", out_dir / "report.json", "application/json")
    return report


def astra_score(path, label, words, model):
    old = st.SCORE_PROMPT
    st.SCORE_PROMPT = SCORE_PROMPT
    try:
        return st.astra_score(path, label, words, model)
    finally:
        st.SCORE_PROMPT = old


def main(argv):
    a = st.parse(argv)
    out = a.out if a.out != "singer-test-out" else "talk-test-out"
    report = run(a.request, Path(out), dry_run=a.dry_run)
    if not a.dry_run:
        reports = REPO / "reports/talk-test"
        reports.mkdir(parents=True, exist_ok=True)
        (reports / f"{report['slug']}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({k: report.get(k) for k in ("estimate_usd", "spent_usd", "reel_order", "problems")}, indent=1))
    return 1 if report.get("problems") and not report.get("scores") and not a.dry_run else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
