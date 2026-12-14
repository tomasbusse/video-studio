#!/usr/bin/env python3
"""Astra watches a film Tomas gives as a style guide, writes the style down and turns it into prompts we can reuse.

  python3 tools/style_guide.py <video.mp4> --name <style-id> --out <dir> [--brief <brief.txt>] [--model gpt-6.3-astra]

Tomas, 14 Dec 2026, about a music video on YouTube: "This video is a great style guide astra watch it and describe and
create prompts". The film is downloaded on the Mac (the cloud cannot reach YouTube), Astra watches and hears it through
the OpenAI Files API and its hosted video_read tool (the file is deleted afterwards), and answers with:
  - the style: look, light, lenses, camera, editing rhythm, transitions, how the singer and people are shown, story
  - a style block for every reference-to-video prompt, a block for reference pictures (Codex), and do / don't lists
  - with --brief (our own film's plan): one prompt per shot of our film in that style
It writes <out>/<style-id>.json and <out>/<style-id>.md and adds the cost to <out>/ledger.jsonl.
We describe a style, never copy a film: no names of artists, songs, brands or places from it go into our prompts.
Keys: OPENAI_API_KEY (environment only, never printed)."""
import json, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (HERE, Path.home() / "apps/video-studio/tools"):
    if (p / "astra_cards.py").exists():
        sys.path.insert(0, str(p))
        break
import astra_cards as ac   # noqa: E402

MAX_UPLOAD = 200 * 1024 * 1024

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["style_name", "summary", "look", "camera", "editing", "performance", "story", "shot_types", "do",
                 "dont", "video_prompt_block", "image_prompt_block", "shot_prompts"],
    "properties": {
        "style_name": {"type": "string", "description": "A short name for the style, 2-4 words, no artist or song names."},
        "summary": {"type": "string", "description": "Three plain sentences for Tomas, who reads on his phone."},
        "look": {"type": "string", "description": "Colour and grade, light, contrast, lenses and depth of field, texture and grain, aspect ratio, time of day."},
        "camera": {"type": "string", "description": "How the camera moves (and how often), heights, distances, handheld or smooth, speed."},
        "editing": {"type": "string", "description": "Average shot length in seconds, how cuts sit on the beat, transitions, speed ramps, repeats."},
        "performance": {"type": "string", "description": "How the singer and other people are shown: how often and how long anyone sings on camera, framing when they do, where they look, what they do instead."},
        "story": {"type": "string", "description": "The structure from start to end and how it builds with the song."},
        "shot_types": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                       "required": ["shot", "share", "how"],
                       "properties": {"shot": {"type": "string"}, "share": {"type": "string", "description": "About how often, e.g. '30%'"},
                                      "how": {"type": "string"}}}},
        "do": {"type": "array", "items": {"type": "string"}},
        "dont": {"type": "array", "items": {"type": "string"}},
        "video_prompt_block": {"type": "string", "description": "A style paragraph to add to every reference-to-video prompt (at most 700 characters): look, light, camera and movement in this style, written as instructions."},
        "image_prompt_block": {"type": "string", "description": "A style paragraph for reference pictures (at most 400 characters)."},
        "shot_prompts": {"type": "array", "description": "With a brief: one prompt per shot of our film, in the brief's order. Without one: 8 example shot prompts in this style.",
                         "items": {"type": "object", "additionalProperties": False, "required": ["shot", "prompt"],
                                   "properties": {"shot": {"type": "string"}, "prompt": {"type": "string"}}}},
    },
}

PROMPT = """You are the director's assistant for Simmonds, an English school for adult learners; englisch.music makes
music videos for English-learning songs. Tomas sent this music video as a STYLE GUIDE: he likes how it looks and moves.
Watch and listen to all of it closely, then describe its style so we can make our own films in that style with a
reference-to-video model (we give it a rough grey-box motion guide for blocking, camera and cuts, plus reference
pictures, plus a text prompt).

Be concrete and measurable (seconds, how often, which lens feel, which colours), not vague praise. Describe the style
only: no names of the artist, the song, brands, or recognisable places from it, and nothing that copies its story or a
person's look. Tomas's own rules for our videos: no boring singing into the camera, many different places and lots of
movement; people sing on camera only in short close-ups while they move.{brief}"""

# Astra picks its own frame rate and size in video_read, so the cost is set here. Measured 14 Dec 2026 on a 10 s sample:
# 2 fps at 480x360 with sound = about 550 input tokens a second (a 5.5 min film = about 185k tokens, about $2 in all).
# Above 272k input tokens the whole request is billed at the long rate (models.json), so the reading stays bounded.
READ = """

How to watch (cost limit): read the whole film in ONE video_read call from start to end, frames at 2 fps (or, for a
film over 5 minutes, the highest rate under the reader's 600-frame limit), frame size 480x360, with the sound. After that you may read at most two short passages again (each under 15 seconds) at a bigger
size if you need a detail. Keep the total input under 250,000 tokens."""
MAX_TOOL_CALLS = 4   # video_metadata + the one full read + two short re-reads

BRIEF = """

Our film to make in this style (write one prompt per shot, in this order, each 300-700 characters, for the video
model: what we see, the camera, the light; refer to the lead as "the man in the reference sheet"):
{text}"""


def run(video, name, out, brief=None, model="gpt-6.3-astra"):
    video, out = Path(video), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if video.stat().st_size > MAX_UPLOAD:
        raise SystemExit(f"{video.stat().st_size / 1e6:.0f} MB is over the upload limit: make a smaller copy first")
    text = PROMPT.format(brief=BRIEF.format(text=Path(brief).read_text().strip()) if brief else "") + READ
    file_id = ac.upload(video)
    try:
        t0 = time.time()
        resp = ac._call("POST", "/responses", {
            "model": model, "tools": [{"type": "video_read", "execution": "server"}], "max_tool_calls": MAX_TOOL_CALLS,
            "input": [{"role": "user", "content": [
                {"type": "input_video_reference", "execution": "server", "file_id": file_id},
                {"type": "input_text", "text": text}]}],
            "text": {"format": {"type": "json_schema", "name": "style_guide", "strict": True, "schema": SCHEMA}}},
            timeout=1800)
        kept = {**resp, "output": [{**i, "output": "[frames and sound left out]"} if i.get("type") == "video_read_call_output"
                                   else i for i in resp.get("output", [])]}
        (out / f"{name}.response.json").write_text(json.dumps(kept, indent=1, ensure_ascii=False) + "\n")
        guide = json.loads(last_text(resp))
    finally:
        try:
            ac._call("DELETE", f"/files/{file_id}")
        except Exception:
            pass
    usage = resp.get("usage", {})
    cost = ac.usd(usage, model)
    with (out / "ledger.jsonl").open("a") as f:
        f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "what": f"astra: style guide {name}",
                            "usd": cost, "model": model, "input_tokens": usage.get("input_tokens", 0),
                            "output_tokens": usage.get("output_tokens", 0), "seconds": round(time.time() - t0, 1)}) + "\n")
    guide["_made"] = {"by": model, "usd": cost, "from": video.name}
    (out / f"{name}.json").write_text(json.dumps(guide, indent=1, ensure_ascii=False) + "\n")
    (out / f"{name}.md").write_text(to_markdown(guide))
    print(json.dumps({"style_name": guide["style_name"], "usd": cost, "summary": guide["summary"]}, ensure_ascii=False, indent=1))
    return guide


def last_text(resp):
    """The answer is the last message: Astra may write a short note between tool calls before it."""
    texts = [c["text"] for i in resp.get("output", []) if i.get("type") == "message"
             for c in i.get("content", []) if c.get("type") == "output_text"]
    if not texts:
        raise ValueError(f"no text in the answer (status {resp.get('status')})")
    return texts[-1]


def to_markdown(g):
    lines = [f"# {g['style_name']}", "", g["summary"], ""]
    for k in ("look", "camera", "editing", "performance", "story"):
        lines += [f"**{k.capitalize()}.** {g[k]}", ""]
    lines += ["## Shot types", ""] + [f"- {s['shot']} ({s['share']}): {s['how']}" for s in g["shot_types"]] + [""]
    lines += ["## Do", ""] + [f"- {x}" for x in g["do"]] + ["", "## Don't", ""] + [f"- {x}" for x in g["dont"]] + [""]
    lines += ["## Video prompt block", "", g["video_prompt_block"], "", "## Picture prompt block", "", g["image_prompt_block"], ""]
    lines += ["## Shot prompts", ""] + [f"- **{s['shot']}**: {s['prompt']}" for s in g["shot_prompts"]] + [""]
    return "\n".join(lines)


def main(argv):
    if not argv or argv[0].startswith("-"):
        raise SystemExit(__doc__)
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    run(argv[0], opt("--name", Path(argv[0]).stem), opt("--out", "."), opt("--brief"), opt("--model", "gpt-6.3-astra"))


if __name__ == "__main__":
    main(sys.argv[1:])
