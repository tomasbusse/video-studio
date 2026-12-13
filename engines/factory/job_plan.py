#!/usr/bin/env python3
"""What an unattended film job needs to know before it starts (run on the Mac by job.sh).

  python3 -I job_plan.py order <film-dir>             chapters in build order, one "lang/chN" per line; stops if a chapter is not ready
  python3 -I job_plan.py names <film-dir> <film-name>  every file the server may upload, one name per line

A film dir holds <lang>/ch<N>/episode.json. "Ready" = the free and pennies steps (tts, layout, james) are done on the Mac,
so the server only buys presenter clips and scenes and renders."""
import json, re, sys
from pathlib import Path

PAID = ["assets/atmee-intro.mp4", "assets/atmee-intro.json", "assets/atmee-outro.mp4", "assets/atmee-outro.json",
        "assets/atmee-intro.try.mp4", "assets/atmee-outro.try.mp4",     # a paid try that failed the speaking check
        "assets/pika-scene.mp4", "assets/pika-job.json", "assets/costs.json", "renders/qc.json"]


def order(scenes):
    """`scenes` = {"de/ch1": scene seconds, ...}. Film order by chapter; inside a chapter the longer scene first,
    because it buys the Pika clip that the other language reuses."""
    number = lambda ch: int(re.search(r"(\d+)$", ch).group(1))
    return sorted(scenes, key=lambda ch: (number(ch), -scenes[ch], ch))


def chapters(film):
    return sorted(p.parent for p in Path(film).glob("*/ch*/episode.json"))


def not_ready(d):
    ep = json.loads((d / "episode.json").read_text()); a = d / "assets"
    need = ["timeline.json", "vo.wav", "intro.wav", "outro.wav"] + (["james.mp4"] if "james" in ep else [])
    return [n for n in need if not (a / n).exists()]


def main(argv):
    if len(argv) < 2 or argv[0] not in ("order", "names"): raise SystemExit(__doc__)
    film = Path(argv[1]).resolve(); chs = chapters(film); rel = lambda d: f"{d.parent.name}/{d.name}"
    if not chs: raise SystemExit(f"no <lang>/ch<N>/episode.json under {film}")
    if argv[0] == "order":
        bad = {rel(d): not_ready(d) for d in chs if not_ready(d)}
        if bad: raise SystemExit("not ready (run build.py <chapter> --only tts,layout,james on the Mac first): " + json.dumps(bad))
        seg = lambda d: json.loads((d / "assets" / "timeline.json").read_text())["segments"]["scene"]
        print("\n".join(order({rel(d): seg(d)["e"] - seg(d)["s"] for d in chs})))
    else:
        name = argv[2]
        for d in chs:
            slug = json.loads((d / "episode.json").read_text())["slug"]
            for f in PAID + [f"renders/{slug}.mp4"]: print(f"{rel(d)}/{f}")
        for lang in sorted({d.parent.name for d in chs}): print(f"{name}-{lang}.mp4\n{name}-{lang}.qc.json")
        print("job.log\nstatus.txt")


if __name__ == "__main__":
    main(sys.argv[1:])
