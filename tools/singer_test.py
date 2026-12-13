#!/usr/bin/env python3
"""Moving-singer test: one sung line made several ways, scored by Astra, joined into one reel for Tomas.

    python3 tools/singer_test.py requests/singer-test/<slug>.json [--dry-run] [--out DIR]

Tomas (2026-12-13): the Atmee singer "just stares at the camera", so the song films feel stiff. This makes the same
sung line with models that move the singer and the camera, puts our own song under each, lets Astra watch and score
them against the old Atmee shot, and writes one reel (old shot first, then each new way, labelled).

Inputs in R2 under the request's "inputs" folder: singer.jpg, vocal.wav (the clean vocal of the line), mix.wav (the
song for the same seconds), before.mp4 (the old Atmee shots), meta.json ({"words": ...}).
Outputs in R2 under <inputs>/out/<slug>/, in --out (for the workflow artifact) and reports/singer-test/<slug>.json.

Money: each paid step is priced from models.json before it runs and skipped if it would pass cap_usd. Every job id
is saved (state.json in R2) before waiting, so a second run polls the same jobs and never pays twice.
Keys from the environment: FAL_KEY, WAVESPEED_API_KEY, OPENAI_API_KEY, R2_*. Nothing here prints a key or a link.
"""
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))

MODELS = json.loads((REPO / "models.json").read_text())["models"]
FAL_QUEUE = "https://queue.fal.run/"
WS_API = "https://api.wavespeed.ai/api/v3/"
ASTRA_EST_PER_CLIP = 0.15     # dollars, from the 10-clip sample ($0.09 a clip of ~8 s): a 15 s clip costs a little more
LABELS = {"before": "Before: Atmee, as in our song films"}

SCORE_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["lip_sync", "movement", "camera", "likeness", "overall", "glitches", "best_seconds", "verdict"],
    "properties": {
        "lip_sync": {"type": "integer", "minimum": 1, "maximum": 5},
        "movement": {"type": "integer", "minimum": 1, "maximum": 5},
        "camera": {"type": "integer", "minimum": 1, "maximum": 5},
        "likeness": {"type": "integer", "minimum": 1, "maximum": 5},
        "overall": {"type": "integer", "minimum": 1, "maximum": 5},
        "glitches": {"type": "array", "items": {"type": "string"}},
        "best_seconds": {"type": "object", "additionalProperties": False, "required": ["start", "end"],
                         "properties": {"start": {"type": "number"}, "end": {"type": "number"}}},
        "verdict": {"type": "string"},
    },
}

SCORE_PROMPT = """You are the film editor for Simmonds, an English school for adult learners. Our song films show a
singer who sings the lesson's song. Today the singer only stares at the camera and barely moves, which feels stiff.
We are testing ways to make the singer look alive. Watch and listen to this clip ({label}).

The man sings exactly these words: "{words}"

Score each point from 1 (bad) to 5 (excellent). Be strict: 5 means a paying learner would find it as good as a real
music video.
- lip_sync: do his lips match every sung word, including held notes and pauses?
- movement: does he move like a real singer (body, head, hands, breathing), neither stiff nor overacting?
- camera: is there motivated camera movement or framing that feels cinematic?
- likeness: is he the same man all through, with a stable face, teeth, eyes and hands?
- overall: how good is this as a shot in a lesson film?
List every visible glitch with its second (warped face or hands, flicker, teeth, extra fingers, garbled text).
Give the best stretch of 3 to 8 seconds to use in a cut, and one plain sentence as your verdict."""


# ---------------------------------------------------------------- prices

def per_second(model, res=None):
    p = MODELS[model]["usd_per_second"]
    return p.get(res) if res in p else p.get("default", max(p.values()))


def parts(total, split_at):
    """The [start, end] pieces a clip is cut into for a lip-sync model that takes at most 10 s."""
    cuts = [0.0] + [s for s in (split_at or []) if 0 < s < total] + [total]
    return [(round(a, 3), round(b, 3)) for a, b in zip(cuts, cuts[1:])]


def estimate(route, seconds):
    """Dollars a route will cost at most, from models.json."""
    kind = route["kind"]
    if kind == "omnihuman":
        return round(seconds * per_second("omnihuman-2"), 4)
    if kind == "magi":
        return round(math.ceil(seconds) * per_second("magi-2", "1080p"), 4)
    if kind == "moving-shot-lipsync":
        shot = math.ceil(seconds) * per_second("happywan", route.get("resolution", "720p"))
        lips = sum(math.ceil((b - a) / 5) * 5 for a, b in parts(seconds, route.get("split_at"))) * per_second(
            "kling-lipsync", "720p")
        return round(shot + lips, 4)
    raise ValueError(f"unknown route kind {kind}")


# ---------------------------------------------------------------- web calls (no link or key is ever printed)

def _clean(url):
    return url.split("?")[0]


def redact(text):
    """Cut the query off every web address in a message, so a provider's error never prints a signed link."""
    import re
    return re.sub(r"https?://[^\s\"'<>]+", lambda m: _clean(m.group(0)), str(text))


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
                time.sleep(5 * (attempt + 1))
                continue
            raise RuntimeError(f"{method} {_clean(url)}: {e.code} {text}")
        except urllib.error.URLError as e:
            if attempt < 3 and method == "GET":
                time.sleep(5 * (attempt + 1))
                continue
            raise RuntimeError(f"{method} {_clean(url)}: {redact(e.reason)}")


def download(url, path):
    with urllib.request.urlopen(urllib.request.Request(url), timeout=600) as r, open(path, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    return path


def key(name):
    v = os.environ.get(name, "").strip()
    if not v:
        raise SystemExit(f"{name} is not set (Tomas runs scripts/github-secrets.sh on the Mac)")
    return v


def fal_submit(endpoint, args):
    r = http("POST", FAL_QUEUE + endpoint, args, {"Authorization": "Key " + key("FAL_KEY")})
    return {"request_id": r["request_id"], "status_url": r["status_url"], "response_url": r["response_url"]}


def fal_wait(job, minutes=25):
    auth = {"Authorization": "Key " + key("FAL_KEY")}
    for _ in range(minutes * 6):
        s = http("GET", job["status_url"], headers=auth)
        if s.get("status") == "COMPLETED":
            return http("GET", job["response_url"], headers=auth)
        if s.get("status") not in ("IN_QUEUE", "IN_PROGRESS"):
            raise RuntimeError(f"fal job {job['request_id']}: {s.get('status')} {redact(s)[:300]}")
        time.sleep(10)
    raise RuntimeError(f"fal job {job['request_id']} not finished after {minutes} min; run again to keep waiting")


def ws_upload(path):
    auth = {"Authorization": "Bearer " + key("WAVESPEED_API_KEY")}
    t = http("POST", WS_API + "media/uploads", {"filename": Path(path).name, "size": Path(path).stat().st_size},
             auth)["data"]
    req = urllib.request.Request(t["upload"]["url"], data=Path(path).read_bytes(), method="PUT",
                                 headers=t["upload"].get("headers") or {})
    urllib.request.urlopen(req, timeout=300).read()
    return t["download_url"]


def ws_submit(model_path, body):
    auth = {"Authorization": "Bearer " + key("WAVESPEED_API_KEY")}
    return http("POST", WS_API + model_path, body, auth)["data"]["id"]


def ws_wait(job_id, minutes=25):
    auth = {"Authorization": "Bearer " + key("WAVESPEED_API_KEY")}
    for _ in range(minutes * 6):
        d = http("GET", WS_API + f"predictions/{job_id}/result", headers=auth)["data"]
        if d["status"] == "completed":
            return d["outputs"][0]
        if d["status"] == "failed":
            raise RuntimeError(f"WaveSpeed job {job_id} failed: {redact(d.get('error'))[:300]}")
        time.sleep(10)
    raise RuntimeError(f"WaveSpeed job {job_id} not finished after {minutes} min; run again to keep waiting")


# ---------------------------------------------------------------- ffmpeg

def ff(*args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("ffmpeg: " + r.stderr.strip()[-400:])


def seconds_of(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


FONT = next((f for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                         "/System/Library/Fonts/Supplemental/Arial Bold.ttf") if Path(f).exists()), None)


def _label_filter(label):
    if not FONT or not label:
        return ""
    text = label.replace("\\", "").replace(":", "\\:").replace("'", "")
    return (f",drawtext=fontfile={FONT}:text='{text}':x=28:y=24:fontsize=30:fontcolor=white"
            f":box=1:boxcolor=black@0.55:boxborderw=12")


def finish(raw, mix, out, seconds, label=""):
    """1280x720, 30 fps, exactly `seconds` long, our song as the sound, the label in the corner."""
    ff("-i", raw, "-i", mix, "-filter_complex",
       "[0:v]scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,"
       f"tpad=stop_mode=clone:stop_duration=2{_label_filter(label)}[v]",
       "-map", "[v]", "-map", "1:a", "-t", f"{seconds:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out)
    return out


def cut(src, start, end, out, video=True):
    if video:
        ff("-ss", f"{start:.3f}", "-i", src, "-t", f"{end - start:.3f}", "-an", "-vf",
           "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30",
           "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", out)
    else:
        ff("-ss", f"{start:.3f}", "-i", src, "-t", f"{end - start:.3f}", "-c:a", "pcm_s16le", out)
    return out


def join(clips, out):
    lst = Path(out).with_suffix(".txt")
    lst.write_text("".join(f"file '{Path(c).resolve()}'\n" for c in clips))
    ff("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out)
    lst.unlink()
    return out


# ---------------------------------------------------------------- state (job ids survive a second run)

class State:
    def __init__(self, r2mod, key_, local):
        self.r2, self.key, self.local = r2mod, key_, Path(local)
        self.data = {}
        try:
            if r2mod.exists(key_):
                r2mod.get(key_, self.local)
                self.data = json.loads(self.local.read_text())
        except SystemExit:
            self.data = {}

    def get(self, *path):
        d = self.data
        for p in path:
            d = d.get(p, {}) if isinstance(d, dict) else {}
        return d

    def set(self, value, *path):
        d = self.data
        for p in path[:-1]:
            d = d.setdefault(p, {})
        d[path[-1]] = value
        self.local.write_text(json.dumps(self.data, indent=1))
        self.r2.put(self.key, self.local, "application/json")


# ---------------------------------------------------------------- the routes

def started_a_job(saved):
    """True if any step of a way has a provider job id saved (that job may have cost money)."""
    if isinstance(saved, dict):
        return bool(saved.get("job")) or any(started_a_job(v) for v in saved.values())
    return False


def _job(state, route_id, step, submit, wait):
    """Submit once (the id is saved before waiting), then wait; returns the provider's result."""
    saved = state.get(route_id, step)
    if not saved.get("job"):
        job = submit()
        state.set({"job": job, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, route_id, step)
        saved = state.get(route_id, step)
    return wait(saved["job"])


def make_omnihuman(route, ctx, state):
    def submit():
        return fal_submit("bytedance/omnihuman/v2", {
            "image_url": ctx["link"]("singer.jpg"), "audio_url": ctx["link"]("vocal.wav"), "prompt": route["prompt"]})
    res = _job(state, route["id"], "omnihuman", submit, fal_wait)
    return download(res["video"]["url"], ctx["work"] / f"{route['id']}-raw.mp4")


def make_magi(route, ctx, state):
    def submit():
        return ws_submit("sand-ai/magi-2/reference-to-video", {
            "prompt": route["prompt"].replace("{words}", ctx["words"]), "aspect_ratio": "16:9",
            "duration": math.ceil(ctx["seconds"]), "generate_audio": True,
            "images": [ws_upload(ctx["work"] / "singer.jpg")], "audios": [ws_upload(ctx["work"] / "vocal.wav")]})
    url = _job(state, route["id"], "magi", submit, ws_wait)
    return download(url, ctx["work"] / f"{route['id']}-raw.mp4")


def make_moving_shot_lipsync(route, ctx, state):
    rid, work, total = route["id"], ctx["work"], ctx["seconds"]

    def submit_shot():
        return fal_submit("alibaba/happy-wan/image-to-video", {
            "prompt": route["prompt"], "start_image_url": ctx["link"]("singer.jpg"),
            "resolution": route.get("resolution", "720p"), "aspect_ratio": "16:9",
            "duration": math.ceil(total), "audio": False})
    shot = _job(state, rid, "shot", submit_shot, fal_wait)
    shot_file = download(shot["video"]["url"], work / f"{rid}-shot.mp4")
    pieces = []
    for i, (a, b) in enumerate(parts(total, route.get("split_at"))):
        v = cut(shot_file, a, b, work / f"{rid}-v{i}.mp4")
        w = cut(work / "vocal.wav", a, b, work / f"{rid}-a{i}.wav", video=False)
        vk, ak = f"{ctx['out_prefix']}/tmp/{rid}-v{i}.mp4", f"{ctx['out_prefix']}/tmp/{rid}-a{i}.wav"
        ctx["r2"].put(vk, v, "video/mp4")
        ctx["r2"].put(ak, w, "audio/wav")

        def submit_lips(vk=vk, ak=ak):
            return fal_submit("fal-ai/kling-video/lipsync/audio-to-video", {
                "video_url": ctx["r2"]._link("GET", vk), "audio_url": ctx["r2"]._link("GET", ak)})
        res = _job(state, rid, f"lips{i}", submit_lips, fal_wait)
        pieces.append(download(res["video"]["url"], work / f"{rid}-l{i}.mp4"))
    normalised = [cut(p, 0, seconds_of(p), work / f"{rid}-n{i}.mp4") for i, p in enumerate(pieces)]
    return join(normalised, work / f"{rid}-raw.mp4")


MAKERS = {"omnihuman": make_omnihuman, "magi": make_magi, "moving-shot-lipsync": make_moving_shot_lipsync}


# ---------------------------------------------------------------- Astra

def astra_score(path, label, words, model):
    import astra_cards as ac
    file_id = ac.upload(path)
    try:
        body = {
            "model": model,
            "tools": [{"type": "video_read", "execution": "server"}],
            "input": [{"role": "user", "content": [
                {"type": "input_video_reference", "execution": "server", "file_id": file_id},
                {"type": "input_text", "text": SCORE_PROMPT.format(label=label, words=words)}]}],
            "text": {"format": {"type": "json_schema", "name": "singer_score", "strict": True,
                                "schema": SCORE_SCHEMA}},
        }
        resp = ac._call("POST", "/responses", body)
        usage = resp.get("usage", {})
        return json.loads(ac.output_text(resp)), usage, ac.usd(usage, model)
    finally:
        try:
            ac._call("DELETE", f"/files/{file_id}")
        except Exception:
            pass


# ---------------------------------------------------------------- the run

def run(request_path, out_dir, dry_run=False, r2mod=None, makers=None, scorer=None):
    req = json.loads(Path(request_path).read_text())
    slug, cap, inputs = req["slug"], float(req["cap_usd"]), req["inputs"].strip("/")
    model = req.get("astra_model", "gpt-6.3-astra")
    makers = makers or MAKERS
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {"slug": slug, "request": str(request_path), "cap_usd": cap, "routes": [], "problems": [],
              "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if r2mod is None:
        import r2 as r2mod
    out_prefix = f"{inputs}/out/{slug}"
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name in ("singer.jpg", "vocal.wav", "mix.wav", "before.mp4", "meta.json"):
            r2mod.get(f"{inputs}/{name}", work / name)
        meta = json.loads((work / "meta.json").read_text())
        seconds = round(seconds_of(work / "mix.wav"), 3)
        words = meta["words"]
        est = {r["id"]: estimate(r, seconds) for r in req["routes"]}
        astra_est = ASTRA_EST_PER_CLIP * (len(req["routes"]) + 1)
        report.update(seconds=seconds, words=words, estimate_usd=round(sum(est.values()) + astra_est, 2))
        print(f"{slug}: {seconds} s line, estimate ${report['estimate_usd']:.2f} "
              f"({', '.join(f'{k} ${v:.2f}' for k, v in est.items())}, Astra about ${astra_est:.2f}); cap ${cap:.2f}",
              flush=True)
        if dry_run:
            return report
        ctx = {"work": work, "words": words, "seconds": seconds, "r2": r2mod, "out_prefix": out_prefix,
               "link": lambda name: r2mod._link("GET", f"{inputs}/{name}")}
        state = State(r2mod, f"{out_prefix}/state.json", work / "state.json")
        prior = state.get("spent_usd")
        spent = float(prior) if isinstance(prior, (int, float)) else 0.0
        finished = [("before", LABELS["before"], finish(work / "before.mp4", work / "mix.wav",
                                                         out_dir / "before.mp4", seconds, LABELS["before"]))]
        for route in req["routes"]:
            rid, label = route["id"], route["label"]
            entry = {"id": rid, "label": label, "kind": route["kind"], "estimate_usd": est[rid]}
            report["routes"].append(entry)
            if state.get(rid, "charged") is not True:
                # Counted at its full price before the first paid call, so a failed job can never let us pass the cap.
                if spent + est[rid] > cap:
                    entry["status"] = "skipped: over the cap"
                    report["problems"].append(f"{rid}: skipped, ${spent:.2f} + ${est[rid]:.2f} would pass the cap")
                    continue
                spent += est[rid]
                state.set(True, rid, "charged")
                state.set(round(spent, 4), "spent_usd")
            try:
                raw = makers[route["kind"]](route, ctx, state)
                final = finish(raw, work / "mix.wav", out_dir / f"{rid}.mp4", seconds, label)
                r2mod.put(f"{out_prefix}/{rid}.mp4", final, "video/mp4")
                entry.update(status="made", usd=est[rid], r2=f"{out_prefix}/{rid}.mp4")
                finished.append((rid, label, final))
                print(f"{rid}: made, ${est[rid]:.2f} (total ${spent:.2f})", flush=True)
            except Exception as e:  # one failed way must not stop the others
                entry["status"] = f"failed: {redact(e)}"
                if not started_a_job(state.get(rid)):
                    # The provider refused the first call, so no job ran and nothing was paid: give the money back.
                    spent -= est[rid]
                    state.set(False, rid, "charged")
                    state.set(round(spent, 4), "spent_usd")
                    entry["status"] += " (no job started, nothing paid)"
                report["problems"].append(f"{rid}: {redact(e)}")
                print(f"FAILED {rid}: {redact(e)}", flush=True)
        scores = {}
        scorer = scorer or (lambda p, label: astra_score(p, label, words, model))
        for rid, label, path in finished:
            if spent + ASTRA_EST_PER_CLIP > cap:
                report["problems"].append(f"Astra did not score {rid}: the cap is reached")
                continue
            try:
                score, usage, cost = scorer(path, label)
                spent += cost
                scores[rid] = {**score, "usd": cost, "input_tokens": usage.get("input_tokens", 0)}
                print(f"Astra on {rid}: overall {score['overall']}, lips {score['lip_sync']}, "
                      f"movement {score['movement']}, camera {score['camera']} (${cost:.3f})", flush=True)
            except Exception as e:
                report["problems"].append(f"Astra on {rid}: {redact(e)}")
        report["scores"] = scores
        order = ["before"] + sorted((r for r, _, _ in finished if r != "before"),
                                    key=lambda r: -(scores.get(r, {}).get("overall") or 0))
        paths = {r: p for r, _, p in finished}
        reel = join([paths[r] for r in order], out_dir / "reel.mp4")
        r2mod.put(f"{out_prefix}/reel.mp4", reel, "video/mp4")
        report.update(reel=f"{out_prefix}/reel.mp4", reel_order=order, spent_usd=round(spent, 4),
                      finished=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
        r2mod.put(f"{out_prefix}/report.json", out_dir / "report.json", "application/json")
    return report


def parse(argv):
    import argparse
    ap = argparse.ArgumentParser(description="Moving-singer test")
    ap.add_argument("request")
    ap.add_argument("--out", default="singer-test-out")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_args(argv[1:])


def main(argv):
    a = parse(argv)
    report = run(a.request, Path(a.out), dry_run=a.dry_run)
    if not a.dry_run:
        reports = REPO / "reports/singer-test"
        reports.mkdir(parents=True, exist_ok=True)
        (reports / f"{report['slug']}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({k: report.get(k) for k in ("estimate_usd", "spent_usd", "reel_order", "problems")}, indent=1))
    return 1 if report.get("problems") and not report.get("scores") and not a.dry_run else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
