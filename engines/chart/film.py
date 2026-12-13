"""Chart lesson film planning (pure functions, no I/O): what is said, when, and what is on screen.

An episode (episode.json) is a list of beats. A beat is spoken by the host (German with English parts, on camera when
talk is true, else voice-over), by a dialogue character (one English line), or is a learner pause (wait) or James's
real clip. The chart (chart.months, chart.values) is the one data source for every number the English lines say.
"""
import re
import sys

NUMBER = re.compile(r"\b\d{1,3}(?:,\d{3})+\b|\b\d+\b")


def _english(beat: dict) -> list[str]:
    say = beat.get("say")
    if isinstance(say, str):
        return [say]
    return [text for lang, text in (say or []) if lang == "en"]


def number_problems(ep: dict) -> list[str]:
    """Numbers said in English that are neither a chart value nor the difference between two (years are allowed)."""
    values = ep["chart"]["values"]
    allowed = set(values) | {abs(a - b) for a in values for b in values}
    out = []
    for beat in ep["beats"]:
        for text in _english(beat):
            for m in NUMBER.findall(text):
                n = int(m.replace(",", ""))
                if 1900 <= n <= 2100 and "," not in m:
                    continue
                if n not in allowed:
                    out.append(f"{beat['id']}: {m} is not on the chart")
    return out


LANGUAGE = {"de": "de-DE", "en": "en-GB"}
# en-GB alone gave Ben an American accent (Neon heard it, 2026-11-21); these notes in front of the line are not read aloud
BRITISH = ("# AUDIO PROFILE: {profile}\n### DIRECTOR'S NOTES\nAccent: standard Southern British English (Received Pronunciation), "
           "non-rhotic, clearly British, never American.\nStyle: natural, calm, professional business tone.\n#### TRANSCRIPT\n")


def spoken_lines(ep: dict) -> list[dict]:
    """Every line Gemini speaks, in film order: the host's in parts (each in its own language), a character's in English."""
    out = []
    for beat in ep["beats"]:
        say = beat.get("say")
        if not say:
            continue
        if isinstance(say, str):
            parts = [{"text": say, "language": "en-GB"}]
        else:
            parts = [{"text": text, "language": LANGUAGE[lang]} for lang, text in say]
        profile = (ep.get("profiles") or {}).get(beat["who"])
        if profile:
            for p in parts:
                if p["language"] == "en-GB":
                    p["notes"] = BRITISH.format(profile=profile)
        out.append({"id": beat["id"], "who": beat["who"], "voice": ep["voices"][beat["who"]], "parts": parts})
    return out


TALK_LEAD = 0.2      # an on-camera talk shows the presenter this long before he speaks (Neon read longer idle as a freeze)
TALK_TAIL = 0.15     # ... and this long after his last word
GAP = 0.3            # between two lines of the same speaker
TURN = 0.35          # between two speakers
CHAPTER_GAP = 0.8    # before a new section
WAIT_GAP = 0.15      # a learner pause follows its cue at once, and the answer follows the pause at once
END_HOLD = 1.0       # the last picture stays this long after the last word


def _gap(prev: dict, cur: dict) -> float:
    if cur.get("chapter"):
        return CHAPTER_GAP
    if "wait" in prev or "wait" in cur:
        return WAIT_GAP
    return GAP if prev.get("who") and prev.get("who") == cur.get("who") else TURN


def timeline(ep: dict, dur: dict) -> dict:
    """Start, speech span and end of every beat from the measured line lengths (seconds, 2 decimals)."""
    beats, t, prev = [], 0.0, None
    for beat in ep["beats"]:
        if prev is not None:
            t += _gap(prev, beat)
        start = t
        if "wait" in beat:
            speech, end = None, start + beat["wait"]
        elif "james" in beat:
            j = beat["james"]
            speech = [start, start + j["to"] - j["from"]]
            end = speech[1]
        else:
            s0 = start + (TALK_LEAD if beat.get("talk") else 0.0)
            speech = [s0, s0 + dur[beat["id"]]]
            end = speech[1] + (TALK_TAIL if beat.get("talk") else 0.0)
        r = lambda x: round(x, 2)
        beats.append({"id": beat["id"], "start": r(start), "speech": [r(speech[0]), r(speech[1])] if speech else None, "end": r(end)})
        t, prev = end, beat
    return {"beats": beats, "total": round(t + END_HOLD, 2)}


MAX_SHOT = 4.0       # Tomas (Graphs rebuild test, 2026-10): a picture change every 3-4 s


def shots(ep: dict, tl: dict) -> list[dict]:
    """The film cut into shots: a beat's picture lasts until the next beat starts and is cut into equal shots of at most
    MAX_SHOT seconds (k = 0, 1, 2 ... picks another framing). James's real clip and the end screen are never cut."""
    show = {b["id"]: b for b in ep["beats"]}
    beats, out = tl["beats"], []
    for i, b in enumerate(beats):
        start = b["start"]
        stop = beats[i + 1]["start"] if i + 1 < len(beats) else tl["total"]
        beat = show[b["id"]]
        whole = "james" in beat or (beat.get("show") or {}).get("end")
        n = 1 if whole else max(1, -(-round((stop - start) * 100) // round(MAX_SHOT * 100)))
        step = (stop - start) / n
        for k in range(n):
            out.append({"beat": b["id"], "start": round(start + k * step, 2), "end": round(start + (k + 1) * step if k < n - 1 else stop, 2), "k": k})
    return out


def chart_points(chart: dict, box=(150, 60, 1540, 700)) -> list[tuple[float, float]]:
    """(x, y) of each month's value: in the middle of the month's slot, y from 0 at the bottom to ymax at the top."""
    left, top, right, bottom = box
    n, slot = len(chart["values"]), (right - left) / len(chart["values"])
    return [(round(left + (i + 0.5) * slot, 1), round(bottom - v / chart["ymax"] * (bottom - top), 1)) for i, v in enumerate(chart["values"])]


def drawn_length(points: list, upto: int) -> float:
    """Length of the line from the first point to point number upto (-1 and 0: nothing drawn yet)."""
    total = 0.0
    for (x0, y0), (x1, y1) in zip(points[: max(upto, 0)], points[1: max(upto, 0) + 1]):
        total += ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    return round(total, 1)


MAX_ZOOM = 2.2
EDGE_SHARE = 0.05    # a focus point stays at least this share of the view's height inside it
CLOSER = 1.18        # the second framing of a long chart shot
WHOLE_CLOSER = 1.06  # ... of the whole chart


def camera(points: list, focus, k: int = 0, view=(1600, 820), months=None) -> tuple[float, float, float]:
    """(scale, x, y) of the chart group so the focus months (with half a month and some air around them) fill the view;
    k = 1, 3 ... frames them closer around the last focus point. No focus: the whole chart."""
    if not focus:    # the whole chart; its second framing only a little closer, so both axes stay readable
        return (1.0, 0.0, 0.0) if k % 2 == 0 else (WHOLE_CLOSER, round(view[0] * (1 - WHOLE_CLOSER) / 2, 1), round(view[1] * (1 - WHOLE_CLOSER) / 2, 1))
    a, b = months.index(focus[0]), months.index(focus[-1])
    slot = points[1][0] - points[0][0] if len(points) > 1 else view[0]
    xs = [p[0] for p in points[a: b + 1]]
    ys = [p[1] for p in points[a: b + 1]]
    x0, x1 = min(xs) - slot * 0.9, max(xs) + slot * 0.9
    y0, y1 = min(ys) - view[1] * 0.14, max(ys) + view[1] * 0.14
    s = max(1.0, min(MAX_ZOOM, view[0] / (x1 - x0), view[1] / (y1 - y0)))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if k % 2 == 1:
        s = min(MAX_ZOOM, s * CLOSER) if s * CLOSER <= MAX_ZOOM else s + (MAX_ZOOM - s) / 2
        cx, cy = (cx + points[b][0]) / 2, (cy + points[b][1]) / 2
    for _ in range(40):    # a closer framing may not push a focus point out of the picture: step back until all fit
        x = min(0.0, max(view[0] - view[0] * s, view[0] / 2 - cx * s))
        y = min(0.0, max(view[1] - view[1] * s, view[1] / 2 - cy * s))
        if all(view[1] * EDGE_SHARE <= px * s + x <= view[0] - view[1] * EDGE_SHARE and view[1] * EDGE_SHARE <= py * s + y <= view[1] * (1 - EDGE_SHARE)
               for px, py in points[a: b + 1]) or s <= 1.0:
            break
        s = max(1.0, s * 0.96)
    return (round(s, 3), round(x, 1), round(y, 1))


CUE_CHARS = 70


def _ts(t: float) -> str:
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def _split(text: str, n: int) -> list[str]:
    """text in n pieces, each cut after the punctuation mark (else the space) nearest its share of the length."""
    out, rest = [], text
    for k in range(n, 1, -1):
        goal = len(rest) / k
        cuts = [i + 1 for i, c in enumerate(rest) if c in ",.;:?!" and i + 1 < len(rest) and rest[i + 1] == " "] or \
               [i for i, c in enumerate(rest) if c == " "]
        cut = min(cuts, key=lambda i: abs(i - goal)) if cuts else len(rest)
        out.append(rest[:cut].strip())
        rest = rest[cut:].strip()
    return out + [rest]


def vtt(ep: dict, tl: dict) -> str:
    """Our own captions: what is spoken, as it is spoken; a character's line starts with the name, James's words come from his cues."""
    when = {b["id"]: b["speech"] for b in tl["beats"]}
    cues = []
    for line in spoken_lines(ep):
        s, e = when[line["id"]]
        text = " ".join(p["text"] for p in line["parts"])
        if line["who"] != "host":
            text = f"{line['who'].capitalize()}: {text}"
        pieces = _split(text, max(1, -(-len(text) // CUE_CHARS)))
        step = (e - s) / len(pieces)
        for k, piece in enumerate(pieces):
            cues.append((s + k * step, f"{_ts(s + k * step)} --> {_ts(s + (k + 1) * step)}\n{piece}"))
    for beat in ep["beats"]:
        q = (beat.get("show") or {}).get("james")
        if "james" in beat and isinstance(q, dict) and q.get("cues"):
            s, e = when[beat["id"]]
            for k, c in enumerate(q["cues"]):
                a, b = s + c["at"], (s + q["cues"][k + 1]["at"]) if k + 1 < len(q["cues"]) else e
                cues.append((a, f"{_ts(a)} --> {_ts(b)}\nJames: {c['en']}"))
    return "WEBVTT\n\n" + "\n\n".join(t for _, t in sorted(cues, key=lambda c: c[0])) + "\n"


CHAPTER_MIN = 10     # YouTube: chapters at least 10 s long


def chapters(ep: dict, tl: dict) -> list[str]:
    """YouTube chapter lines: the intro at 0:00, then every beat that opens a chapter, at least CHAPTER_MIN s apart."""
    start = {b["id"]: b["start"] for b in tl["beats"]}
    out, last = [f"0:00 {ep.get('intro', 'Einstieg')}"], 0
    for beat in ep["beats"]:
        if beat.get("chapter"):
            t = int(start[beat["id"]])
            if t - last >= CHAPTER_MIN:
                out.append(f"{t // 60}:{t % 60:02d} {beat['chapter']}")
                last = t
    return out


SHORT_TAIL = 0.3     # a Short segment runs on this long after its last beat (the last word rings out)
SHORT_END = 2.5      # the closing card "the whole video on the channel"


def short_plan(ep: dict, tl: dict) -> dict:
    """The 9:16 Short: whole beats cut from the finished film (src = film time, at = Short time), then the closing card."""
    when = {b["id"]: b for b in tl["beats"]}
    segs, at = [], 0.0
    for s in ep["short"]:
        a, b = when[s["from"]]["start"], when[s["to"]]["end"] + SHORT_TAIL
        segs.append({"src": round(a, 2), "dur": round(b - a, 2), "at": round(at, 2), "head": s["head"], "key": s.get("key", "")})
        at += b - a
    total = round(at + SHORT_END, 2)
    if total > 60:
        sys.exit(f"the Short is {total} s long: a Short must stay under 60 s")
    return {"segments": segs, "total": total}


ONES = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "eins": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10}


def _words(text: str) -> list[str]:
    """Lower-case words with numbers as plain digits: "8,000" and "eight thousand" both become "8000"."""
    raw = re.findall(r"[a-zäöüß]+|\d[\d,.]*", text.lower())
    out, i = [], 0
    while i < len(raw):
        w = raw[i]
        if w[0].isdigit():
            w = w.rstrip(".,")      # a number at the end of a sentence keeps its full stop in the text
            out.append(w.replace(",", "").replace(".", "") if re.fullmatch(r"\d{1,3}([,.]\d{3})+", w) else w)
        elif w in ONES and i + 1 < len(raw) and raw[i + 1] in ("thousand", "tausend"):
            n, i = ONES[w] * 1000, i + 1
            if i + 2 < len(raw) and raw[i + 1] in ONES and raw[i + 2] in ("hundred", "hundert"):
                n, i = n + ONES[raw[i + 1]] * 100, i + 2
            out.append(str(n))
        else:
            out.append(w)
        i += 1
    return out


def words_match(want: str, got: str) -> tuple[float, float]:
    """(share of the wanted words that were heard, share of heard words that were not wanted)."""
    w, g = _words(want), _words(got)
    coverage = sum(1 for x in w if x in g) / max(len(w), 1)
    extra = sum(1 for x in g if x not in w) / max(len(g), 1)
    return round(coverage, 2), round(extra, 2)


def part_ok(want: str, got: str) -> bool:
    """A spoken part is good when (almost) every word was heard and nothing was added: Gemini with accent notes once
    turned the part "From" into a sentence about the conditional, and "by 8,000" into "by 8,000 pounds" (2026-11-21)."""
    if len(_words(want)) == 1:     # one word alone is often misheard ("wird" as "Wirt"): it only must not grow into more
        return len(_words(got)) <= 1
    coverage, extra = words_match(want, got)
    return coverage >= 0.75 and extra == 0.0 if len(_words(want)) <= 4 else coverage >= 0.75 and extra <= 0.15
