"""Chalk plan for an episode: where each board item sits and when it is written.
Items stack top-down in the scene's text column; `at` is a fraction of the spoken line
(for James: seconds into his clip). Beat kinds match the template's player:
write (wipe on), line (svg stroke), erase (eraser swipe over a scene)."""

LEAD = 0.06                                       # chalk starts just before the word is heard
COLUMN_X = {"intro": 880, "scene": 1070, "james": 1170, "outro": 880}
RIGHT_EDGE = 1860
TOP = 170
BOTTOM = {"outro": 640}                           # the 3-2-1 countdown starts at 640px; elsewhere the tray (1000px)
STYLE = {  # font size, row height
    "small": (62, 95), "item": (76, 130), "note": (68, 110), "big": (124, 190),
}


def _write_time(text):
    return round(min(1.0, max(0.25, 0.045 * len(text))), 2)


def _fit(text, size, x):
    """Shrink a line that would run past the board edge (Kalam ~0.52 em per char)."""
    room = RIGHT_EDGE - x
    return min(size, int(room / max(1, 0.52 * len(text))))


def board(ep, tl):
    items, beats, rows = [], [], {}
    segs = tl["segments"]

    def add(scene, item, t):
        size, h = STYLE[item.get("style", "item")]
        x = COLUMN_X[scene]; y = rows.get(scene, TOP); rows[scene] = y + h
        assert y + h <= BOTTOM.get(scene, 1000), f"too many board items in the {scene} (row ends at {y + h}px)"
        iid = f"b{len(items)}"
        it = {"id": iid, "scene": scene, "text": item["text"], "x": x, "y": y,
              "size": _fit(item["text"], size, x), "color": item.get("color", ""),
              "bold": item.get("style") in ("big", "item"), "t": round(t, 3)}
        items.append(it)
        beats.append({"k": "write", "id": iid, "t": it["t"], "d": _write_time(item["text"])})
        return it

    def spoken(scene, lines):
        for line in lines:
            span = tl["lines"][line["id"]]; d = span["e"] - span["s"]
            for item in line.get("board", []):
                it = add(scene, item, span["s"] + item.get("at", 0) * d - LEAD)
                if "strike_at" in item:
                    beats.append({"k": "line", "id": it["id"] + "_strike", "t": round(span["s"] + item["strike_at"] * d, 3), "d": 0.35})

    for scene in ("intro", "outro"):
        beats.append({"k": "line", "id": f"frame_{scene}", "t": round(segs[scene]["s"] + 0.1, 3), "d": 0.8})
    spoken("intro", ep["intro"])
    spoken("scene", ep["scene"]["lines"])
    if "james" in segs:
        for item in ep["james"].get("board", []):
            add("james", item, segs["james"]["s"] + item.get("at", 0))
    spoken("outro", ep["outro"])
    for n, t in zip((3, 2, 1), tl["countdown"]):
        beats.append({"k": "write", "id": f"cd{n}", "t": round(t - LEAD, 3), "d": 0.2})
    for scene in ("intro", "scene", "james"):
        if scene in segs:
            beats.append({"k": "erase", "id": f"sc_{scene}", "t": round(segs[scene]["e"] - 0.3, 3), "d": 0.45})
    beats.sort(key=lambda b: b["t"])
    return {"items": items, "beats": beats}
