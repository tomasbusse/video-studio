#!/usr/bin/env python3
"""Astra watches library clips and writes a clip card for each: what is seen and heard, who is on screen, the best
segments to cut, and what a lesson film could use it for. Cards go to library/cards/<clip id>.json, costs to
library/cards/ledger.jsonl.

  python3 tools/astra_cards.py requests/library-cards/<name>.json

The request file names the clips and the money cap:
  {"clips": ["<clip id>", ...], "cap_usd": 2, "model": "gpt-6.3-astra"}

How: the clip comes from R2 (signed link, never printed), goes to the OpenAI Files API (purpose user_data), and Astra
reads it with its hosted `video_read` tool (picture and sound). The uploaded file is deleted afterwards. The run stops
before a clip once the cap is reached. A clip that already has a card is skipped.
Keys: OPENAI_API_KEY, and the R2 keys as tools/r2.py reads them. None is printed."""
import json, os, sys, tempfile, time, urllib.error, urllib.request, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
CLIPS = REPO / "library/clips.jsonl"
CARDS = REPO / "library/cards"
API = "https://api.openai.com/v1"
MAX_UPLOAD = 200 * 1024 * 1024



def prices(model):
    """USD per million tokens, from models.json (prices live only there)."""
    m = json.loads((REPO / "models.json").read_text())["models"][model]["usd_per_million_tokens"]
    return {**m, "long_from": m.get("long_from_tokens", 10**12)}


CARD_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["summary", "james_on_camera", "people", "speech_language", "transcript", "setting", "shot", "camera",
                 "on_screen_text", "sound", "quality_score", "quality_flags", "best_segments", "good_for", "tags", "notes"],
    "properties": {
        "summary": {"type": "string", "description": "One plain sentence: what happens in the clip."},
        "james_on_camera": {"type": "boolean"},
        "people": {"type": "string", "description": "Who is seen. Name only James, and only when the facts say it is him."},
        "speech_language": {"type": "string", "description": "en, de, mixed, or none"},
        "transcript": {"type": "string", "description": "What is said, word for word; empty if nothing is said."},
        "setting": {"type": "string"},
        "shot": {"type": "string", "description": "close-up, medium, wide, screen, graphic, mixed"},
        "camera": {"type": "string", "description": "static, pan, tilt, handheld, zoom, cut sequence"},
        "on_screen_text": {"type": "string"},
        "sound": {"type": "string", "description": "speech, music, ambient, silence, or a mix"},
        "quality_score": {"type": "integer", "minimum": 1, "maximum": 5,
                          "description": "5 = good enough for a paying learner's lesson film as it is"},
        "quality_flags": {"type": "array", "items": {"type": "string"},
                          "description": "e.g. blur, watermark, ai-glitch, bad-audio, burned-in-subtitles, logo, other-person"},
        "best_segments": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["start", "end", "use"],
            "properties": {"start": {"type": "number"}, "end": {"type": "number"}, "use": {"type": "string"}}}},
        "good_for": {"type": "array", "items": {"type": "string"},
                     "description": "Lesson-film uses, e.g. hook, presenter intro, b-roll: office, example of a phone call"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "notes": {"type": "string", "description": "Anything an editor must know; where you disagree with the known facts."},
    },
}

PROMPT = """You are the film editor for Simmonds, a business English school for adult learners in Germany. We make
short lesson films with our teacher James (real footage only; we never put words in his mouth). Watch and listen to this
library clip and write its clip card, so an editor can find and cut it without watching it again.

Facts we already have about the clip (from file analysis and older captions made from 4 still frames; check them,
and say in notes where they are wrong):
{facts}

Be exact with time codes (seconds from the start). Transcribe speech word for word in its language. Name only James,
and only if the facts say the clip shows James or he is clearly the same man; call anyone else by role ("a woman at a
desk"). Judge quality strictly: we only use what is good enough for a paying learner."""


def usd(usage, model):
    p = prices(model)
    inp = usage.get("input_tokens", 0)
    cached = (usage.get("input_tokens_details") or {}).get("cached_tokens", 0)
    out = usage.get("output_tokens", 0)
    long = inp > p["long_from"]
    rate = (lambda k: p[("long_" if long else "") + k])
    return round(((inp - cached) * rate("input") + cached * rate("cached") + out * rate("output")) / 1e6, 6)


def facts_for(clip):
    keep = ("kind", "duration", "width", "height", "has_audio", "language", "register", "verbatim_text", "topic_tags",
            "james_on_camera_fraction", "generator", "visual", "source_path")
    return json.dumps({k: clip[k] for k in keep if clip.get(k) not in (None, "", [])}, ensure_ascii=False, indent=1)


def response_body(file_id, clip, model):
    return {
        "model": model,
        "tools": [{"type": "video_read", "execution": "server"}],
        "input": [{"role": "user", "content": [
            {"type": "input_video_reference", "execution": "server", "file_id": file_id},
            {"type": "input_text", "text": PROMPT.format(facts=facts_for(clip))}]}],
        "text": {"format": {"type": "json_schema", "name": "clip_card", "strict": True, "schema": CARD_SCHEMA}},
    }


def output_text(resp):
    for item in resp.get("output", []):
        if item.get("type") == "message":
            for c in item.get("content", []):
                if c.get("type") == "output_text":
                    return c["text"]
    raise ValueError(f"no text in the answer (status {resp.get('status')})")


def _call(method, path, body=None, headers=None, timeout=600):
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        raise SystemExit("OPENAI_API_KEY is not set (run scripts/github-secrets.sh on the Mac)")
    h = {"Authorization": f"Bearer {key}", **(headers or {})}
    if isinstance(body, dict):
        body, h["Content-Type"] = json.dumps(body).encode(), "application/json"
    req = urllib.request.Request(API + path, data=body, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"OpenAI {method} {path.split('?')[0]}: {e.code} {e.read()[:300].decode(errors='replace')}")


def upload(file):
    boundary = uuid.uuid4().hex
    head = (f'--{boundary}\r\nContent-Disposition: form-data; name="purpose"\r\n\r\nuser_data\r\n'
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{Path(file).name}"\r\n'
            f'Content-Type: video/mp4\r\n\r\n').encode()
    body = head + Path(file).read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    return _call("POST", "/files", body, {"Content-Type": f"multipart/form-data; boundary={boundary}"})["id"]


def card_for(clip, model, workdir):
    import r2
    local = Path(workdir) / Path(clip["r2"]).name
    r2.get(clip["r2"], local)
    if local.stat().st_size > MAX_UPLOAD:
        raise RuntimeError(f"{local.stat().st_size / 1e6:.0f} MB is over the {MAX_UPLOAD // 2**20} MB upload limit")
    file_id = upload(local)
    try:
        t0 = time.time()
        resp = _call("POST", "/responses", response_body(file_id, clip, model))
        card = json.loads(output_text(resp))
        return card, resp.get("usage", {}), round(time.time() - t0, 1)
    finally:
        try:
            _call("DELETE", f"/files/{file_id}")
        except Exception:
            pass
        local.unlink(missing_ok=True)


def run(request, clips_by_id, cards_dir=CARDS, make_card=card_for):
    req = json.loads(Path(request).read_text())
    model, cap = req.get("model", "gpt-6.3-astra"), float(req["cap_usd"])
    cards_dir = Path(cards_dir)
    cards_dir.mkdir(parents=True, exist_ok=True)
    ledger = cards_dir / "ledger.jsonl"
    spent, made, problems = 0.0, [], []
    with tempfile.TemporaryDirectory() as work:
        for cid in req["clips"]:
            out = cards_dir / f"{cid}.json"
            if out.exists():
                print(f"skip {cid}: card exists", flush=True)
                continue
            if spent >= cap:
                problems.append(f"{cid}: not made, the cap of ${cap:.2f} is reached")
                continue
            clip = clips_by_id.get(cid)
            if not clip:
                problems.append(f"{cid}: not in library/clips.jsonl")
                continue
            try:
                card, usage, secs = make_card(clip, model, work)
            except Exception as e:  # one bad clip must not stop the rest
                problems.append(f"{cid}: {e}")
                print(f"FAILED {cid}: {e}", flush=True)
                continue
            cost = usd(usage, model)
            spent += cost
            card = {"id": cid, "made_with": model, "usd": cost, "clip_seconds": clip.get("duration"), **card}
            out.write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
            with ledger.open("a") as f:
                f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "clip": cid, "model": model,
                                    "input_tokens": usage.get("input_tokens", 0),
                                    "output_tokens": usage.get("output_tokens", 0), "usd": cost,
                                    "clip_seconds": clip.get("duration"), "wall_seconds": secs}) + "\n")
            made.append(cid)
            print(f"card {cid}: {clip.get('kind')} {clip.get('duration')} s | ${cost:.4f} | total ${spent:.4f}", flush=True)
    minutes = sum((clips_by_id[c].get("duration") or 0) for c in made) / 60
    summary = {"cards": len(made), "usd": round(spent, 4), "clip_minutes": round(minutes, 2),
               "usd_per_clip_minute": round(spent / minutes, 4) if minutes else None, "problems": problems}
    print(json.dumps(summary, indent=1), flush=True)
    return summary


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.path.insert(0, str(HERE))
    clips = {c["id"]: c for c in map(json.loads, CLIPS.read_text().splitlines())}
    s = run(sys.argv[1], clips)
    sys.exit(1 if s["problems"] and not s["cards"] else 0)
