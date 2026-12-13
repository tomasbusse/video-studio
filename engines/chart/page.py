"""The HyperFrames page of a chart lesson film: one composition, one paused GSAP timeline, every picture timed from
film.timeline and film.shots. Scenes: the presenter at his board (talk), a meeting clip with the dialogue line (clip),
the animated chart (chart), teaching cards (card), the title, James's real clip, the homework chart and the end screen.
"""
import html as H

import film

W, HGT = 1920, 1080

CSS = """
@font-face { font-family: "Inter"; font-weight: 400; src: url("assets/Inter-400.woff2") format("woff2"); }
@font-face { font-family: "Inter"; font-weight: 700; src: url("assets/Inter-700.woff2") format("woff2"); }
@font-face { font-family: "Kalam"; font-weight: 700; src: url("assets/kalam-700.woff2") format("woff2"); }
:root { --ink: #0b1826; --text: #f4f6f8; --muted: #a9bccf; --line: #7cc4ff; --up: #3ddc97; --down: #ff6b6b; --flat: #ffc857; --hi: #ffc857; }
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body { width: 1920px; height: 1080px; overflow: hidden; background: var(--ink); }
#root { position: relative; width: 1920px; height: 1080px; overflow: hidden; font-family: "Inter", sans-serif; color: var(--text);
  background: radial-gradient(ellipse 90% 80% at 50% 35%, #15304a 0%, #0f2236 55%, #0a1624 100%); }
.scene { position: absolute; inset: 0; opacity: 0; overflow: hidden; }
.full { position: absolute; inset: 0; width: 1920px; height: 1080px; object-fit: cover; }
.bgstill { position: absolute; inset: -40px; width: 2000px; height: 1160px; object-fit: cover; filter: blur(18px) saturate(.8); opacity: .22; }
.grid { position: absolute; inset: 0; background-image: linear-gradient(rgba(124,196,255,.05) 1px, transparent 1px), linear-gradient(90deg, rgba(124,196,255,.05) 1px, transparent 1px); background-size: 80px 80px; }
#head { position: absolute; left: 56px; right: 56px; top: 30px; display: flex; justify-content: space-between; font-size: 24px; letter-spacing: .16em; color: var(--muted); z-index: 50; text-transform: uppercase; }
#head b { color: var(--text); font-weight: 700; }
#head span { background: rgba(8,16,26,.72); padding: 8px 16px; border-radius: 10px; }
.board { position: absolute; left: 80px; top: 190px; width: 820px; padding: 44px 48px 48px; border-radius: 28px; background: rgba(11,24,38,.80);
  border: 1px solid rgba(255,255,255,.14); box-shadow: 0 30px 80px rgba(0,0,0,.45); backdrop-filter: blur(6px); }
.kicker { font-size: 26px; font-weight: 700; letter-spacing: .2em; color: var(--hi); margin-bottom: 18px; }
.btitle { font-size: 60px; font-weight: 700; line-height: 1.1; margin-bottom: 26px; text-wrap: balance; }
.bline { font-size: 42px; line-height: 1.3; margin-top: 14px; color: var(--text); }
.bline small { font-size: 28px; color: var(--muted); }
.a { color: var(--hi); font-weight: 700; } .up { color: var(--up); font-weight: 700; } .down { color: var(--down); font-weight: 700; } .flat { color: var(--flat); font-weight: 700; }
s { text-decoration-color: var(--down); text-decoration-thickness: 5px; color: var(--muted); }
.sub { position: absolute; left: 0; right: 0; bottom: 26px; margin: 0 auto; width: fit-content; max-width: 1640px; padding: 16px 36px 18px; border-radius: 20px;
  background: rgba(8,16,26,.78); border: 1px solid rgba(255,255,255,.10); text-align: center; z-index: 40; }
.sub .who { font-size: 22px; font-weight: 700; letter-spacing: .18em; text-transform: uppercase; margin-bottom: 4px; }
.sub .who.ben { color: var(--line); } .sub .who.sarah { color: var(--hi); }
.sub .en { font-size: 42px; line-height: 1.25; font-weight: 400; text-wrap: balance; }
.sub .en .hi { color: var(--hi); font-weight: 700; }
.sub .de { font-size: 28px; line-height: 1.3; color: var(--muted); font-style: italic; margin-top: 4px; }
.chartwrap { position: absolute; left: CHART_L; top: CHART_T; width: CHART_W; height: CHART_H; overflow: hidden; border-radius: 26px;
  background: rgba(8,18,30,.72); border: 1px solid rgba(255,255,255,.12); box-shadow: 0 30px 80px rgba(0,0,0,.4); }
.ctitle { position: absolute; left: CTITLE_L; top: 84px; font-size: 28px; font-weight: 700; letter-spacing: .04em; }
.ctitle span { color: var(--muted); font-weight: 400; margin-left: 16px; font-size: 24px; }
.axis text { font-family: "Inter"; font-size: 22px; fill: #8aa3bb; }
.mark { font-family: "Kalam"; font-weight: 700; font-size: 54px; }
.tag { font-family: "Inter"; font-weight: 700; font-size: 28px; }
.caption { position: absolute; left: 0; right: 0; bottom: 34px; margin: 0 auto; width: fit-content; max-width: 1700px; padding: 16px 34px; border-radius: 16px; background: rgba(8,16,26,.82);
  font-size: 42px; white-space: nowrap; z-index: 40; }
.caption .hi { color: var(--hi); font-weight: 700; }
.card { position: absolute; left: 50%; top: 52%; transform: translate(-50%, -50%); width: 1400px; padding: 56px 72px; border-radius: 30px;
  background: rgba(11,24,38,.84); border: 1px solid rgba(255,255,255,.14); box-shadow: 0 30px 90px rgba(0,0,0,.5); }
.row { display: flex; align-items: baseline; gap: 36px; font-size: 64px; margin-top: 22px; }
.row .en { font-weight: 700; min-width: 520px; } .row .de { font-size: 40px; color: var(--muted); }
.arrow { font-size: 54px; width: 60px; }
.big { font-size: 68px; font-weight: 700; line-height: 1.2; }
.mid { font-size: 52px; line-height: 1.25; }
.big b, .mid b { color: var(--line); } .big i, .mid i { color: var(--hi); font-style: normal; }
.wrong { color: var(--down); } .right { color: var(--up); }
.ring { position: absolute; right: 150px; top: 50%; width: 220px; height: 220px; margin-top: -110px; }
.ring text { font-family: "Inter"; font-weight: 700; font-size: 96px; fill: var(--text); }
.tv { position: absolute; overflow: hidden; border-radius: 22px; box-shadow: 0 30px 80px rgba(0,0,0,.5); border: 2px solid rgba(255,255,255,.18); }
.tv video { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.cta { position: absolute; right: 90px; bottom: 90px; padding: 22px 44px; border-radius: 999px; background: #e62117; color: #fff; font-size: 34px; font-weight: 700; letter-spacing: .08em; box-shadow: 0 16px 40px rgba(0,0,0,.4); z-index: 45; }
.cta.like { background: #fff; color: #0b1826; }
.title { position: absolute; left: 0; right: 0; top: 330px; text-align: center; }
.title .kicker { font-size: 34px; } .title h1 { font-size: 108px; line-height: 1.05; font-weight: 700; text-wrap: balance; padding: 0 200px; }
.quote { position: absolute; left: 1210px; top: 250px; width: 620px; }
.quote .en { font-size: 58px; font-weight: 700; line-height: 1.2; } .quote .en.y { color: var(--hi); }
.quote .de { font-size: 32px; color: var(--muted); margin-top: 26px; line-height: 1.35; }
.quote .cue { position: absolute; left: 0; top: 0; width: 620px; opacity: 0; }
.quote .cue .en { font-size: 46px; line-height: 1.22; text-wrap: balance; } .quote .cue .en .hi { color: var(--hi); }
.quote .cue .de { font-size: 34px; line-height: 1.3; color: #d3dee9; margin-top: 22px; text-wrap: balance; }
.tv img.last { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.label { position: absolute; left: 110px; top: 815px; font-size: 30px; color: var(--muted); }
.endl { position: absolute; left: 90px; top: 200px; width: 760px; }
.endl h2 { font-size: 64px; line-height: 1.1; margin-bottom: 34px; }
.endl p { font-size: 34px; line-height: 1.4; color: var(--muted); margin-top: 16px; } .endl p b { color: var(--text); }
"""

CHART_BOX = (150, 70, 1540, 720)
VIEW = (1600, 820)
CHART_RECT = (238, 128, 1444, 740)     # where the chart's 1600x820 view sits on screen: above the subtitles
SUB_TOP = 890                          # the subtitle box (two lines and the speaker) starts here
for _k, _v in {"CHART_L": f"{CHART_RECT[0]}px", "CHART_T": f"{CHART_RECT[1]}px", "CHART_W": f"{CHART_RECT[2]}px", "CHART_H": f"{CHART_RECT[3]}px",
               "CTITLE_L": f"{CHART_RECT[0] + 10}px"}.items():
    CSS = CSS.replace(_k, _v)
FADE = 0.18
WHO = {"ben": "Ben · Analyst", "sarah": "Sarah · Sales Director"}
ARROW = {"up": "↗", "down": "↘", "flat": "→"}


def _hi(text: str, phrases) -> str:
    out = H.escape(text, quote=False)
    for p in phrases or []:
        e = H.escape(p, quote=False)
        out = out.replace(e, f'<span class="hi">{e}</span>', 1)
    return out


def _text(beat: dict) -> str:
    say = beat.get("say") or ""
    return say if isinstance(say, str) else " ".join(t for _, t in say)


def _cue(beat: dict, speech, on: str) -> float:
    """When the words `on` are spoken (by their place in the text), a little early; the speech start if not found."""
    text = _text(beat)
    i = text.lower().find(on.lower())
    s, e = speech
    return round(s + (e - s) * (i / max(len(text), 1) if i >= 0 else 0) - 0.1, 2) if i > 0 else round(s + 0.05, 2)


def _fmt(v: int) -> str:
    return f"{v:,}"


class Film:
    def __init__(self, ep, tl, shots, media):
        self.ep, self.tl, self.media, self.track = ep, tl, media, 2
        self.beat = {b["id"]: b for b in ep["beats"]}
        self.when = {b["id"]: b for b in tl["beats"]}
        order = [b["id"] for b in tl["beats"]]
        self.stop = {bid: (self.when[order[i + 1]]["start"] if i + 1 < len(order) else tl["total"]) for i, bid in enumerate(order)}
        self.shots = {}
        for s in shots:
            self.shots.setdefault(s["beat"], []).append(s)
        self.scenes, self.js, self.uses = [], [], {}
        self.chart = ep.get("chart")
        if self.chart:
            self.pts = film.chart_points(self.chart, CHART_BOX)
            self.L = film.drawn_length(self.pts, len(self.pts) - 1)
        self.chart_parts, self.drawn = [], -1

    def video(self, vid, src, start, dur, media_start=0.0, cls="clip full"):
        self.track += 1
        return (f'<video id="{vid}" class="{cls}" src="{src}" data-start="{start}" data-duration="{round(dur, 2)}" '
                f'data-media-start="{round(media_start, 2)}" data-track-index="{self.track}" muted playsinline></video>')

    def show(self, sel, a, b, keep=False):
        self.js.append(f'show("{sel}", {a}, {b}{", 1" if keep else ""});')

    # --- scenes -------------------------------------------------------------------------------------------------
    def talk(self, beat, w, stop):
        bid, m = beat["id"], self.media["talk"][beat["id"]]
        # the clip starts where his voice starts (Atmee's lead-in is cut off): his still shows in front of it
        vstart = round(max(w["start"], w["speech"][0] - m["media_start"]), 2)
        ms = round(m["media_start"] - (w["speech"][0] - vstart), 2)
        dur = min(stop + FADE - vstart, m["seconds"] - ms)
        bd = beat["board"]
        lines = "".join(f'<div class="bline" id="bl_{bid}_{k}">{l["html"]}</div>' for k, l in enumerate(bd.get("lines", [])))
        cta = ""
        if beat.get("cta"):
            cta = f'<div class="cta{" like" if beat["cta"] == "like" else ""}" id="ct_{bid}">{"ABONNIEREN" if beat["cta"] == "subscribe" else "GEFÄLLT MIR"}</div>'
        self.scenes.append(f'<div id="s_{bid}" class="scene">'
                           f'<div class="full" id="vw_{bid}"><img class="full" src="{self.media["host"]}" alt="">{self.video("v_" + bid, m["src"], vstart, dur, ms)}</div>'
                           f'<div class="board" id="bd_{bid}"><div class="kicker">{H.escape(bd["kicker"])}</div><div class="btitle">{H.escape(bd["title"])}</div>{lines}</div>{cta}</div>')
        self.show(f"#s_{bid}", w["start"], stop)
        self.js.append(f'tl.fromTo("#bd_{bid}", {{x: -50, opacity: 0}}, {{x: 0, opacity: 1, duration: 0.5, ease: "power2.out"}}, {w["start"] + 0.1});')
        for k, l in enumerate(bd.get("lines", [])):
            self.js.append(f'tl.fromTo("#bl_{bid}_{k}", {{y: 18, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.35}}, {_cue(beat, w["speech"], l["on"])});')
        if cta:
            on = "Abonnieren" if beat["cta"] == "subscribe" else "Gefällt mir"
            self.js.append(f'tl.fromTo("#ct_{bid}", {{scale: 0.6, opacity: 0}}, {{scale: 1, opacity: 1, duration: 0.4, ease: "back.out(2)"}}, {_cue(beat, w["speech"], on)});')
        for s in self.shots[bid]:
            self.js.append(f'tl.set("#vw_{bid}", {{scale: {1.0 if s["k"] % 2 == 0 else 1.13}, transformOrigin: "63% 34%"}}, {s["start"]});')

    def sub(self, beat, sid=None):
        who = beat.get("who")
        if who not in WHO:
            return ""
        de = f'<div class="de">{H.escape(beat["de"])}</div>' if beat.get("de") else ""
        idattr = f' id="{sid}"' if sid else ""
        return (f'<div class="sub"{idattr}><div class="who {who}">{WHO[who]}</div>'
                f'<div class="en">{_hi(beat["say"], beat.get("hi"))}</div>{de}</div>')

    def clip(self, beat, w, stop):
        bid, name = beat["id"], beat["show"]["clip"]
        c = self.media["clips"][name]
        n = self.uses[name] = self.uses.get(name, -1) + 1
        span = stop - w["start"] + FADE      # it plays on under the next scene's fade-in
        room = max(c["seconds"] - span, 0.0)
        ms = round((n * 1.9) % room, 2) if room > 0.05 else 0.0
        dur = min(span, c["seconds"] - ms)
        poster = f'<img class="full" src="{c["still"]}" alt="">' if c.get("still") else ""
        self.scenes.append(f'<div id="s_{bid}" class="scene">{poster}<div class="full" id="vw_{bid}">{self.video("v_" + bid, c["src"], w["start"], dur, ms)}</div>'
                           f'{self.sub(beat, "sub_" + bid)}{self.caption(beat)}</div>')
        self.show(f"#s_{bid}", w["start"], stop)
        if beat.get("who") in WHO:    # the line's subtitle goes with the line, before the next scene fades in over it
            self.js.append(f'tl.set("#sub_{bid}", {{opacity: 0}}, {stop});')
        for s in self.shots[bid]:
            z = 1.0 if s["k"] % 2 == 0 else 1.16
            self.js.append(f'tl.fromTo("#vw_{bid}", {{scale: {z}}}, {{scale: {z + 0.05}, duration: {round(s["end"] - s["start"], 2)}, ease: "none", transformOrigin: "{"50% 45%" if s["k"] % 2 == 0 else "58% 38%"}"}}, {s["start"]});')

    def caption(self, beat, cid=None, mark=None):
        """The English of a host line as a caption: its parts joined with a dot, the chart's words (mark, bracket, tags) highlighted."""
        if beat.get("who") != "host" or isinstance(beat.get("say"), str):
            return ""
        en = [t.rstrip(",;: ") for lang, t in beat["say"] if lang == "en"]
        if not en:
            return ""
        idattr = f' id="{cid}"' if cid else ""
        marks = beat.get("hi") or (mark if isinstance(mark, list) else ([mark] if mark else []))
        return f'<div class="caption"{idattr}>{_hi(" · ".join(en), marks)}</div>'

    # --- the chart ------------------------------------------------------------------------------------------------
    def chart_svg(self, chart, pts, line_id, color, extra=""):
        left, top, right, bottom = CHART_BOX
        dots = "".join(f'<circle class="dot" id="dot{i}" cx="{x}" cy="{y}" r="9" fill="{color}" stroke="#0b1826" stroke-width="3" opacity="0"/>'
                       for i, (x, y) in enumerate(pts)) if line_id == "ln" else ""
        grid = []
        for v in range(0, chart["ymax"] + 1, chart["ystep"]):
            y = round(bottom - v / chart["ymax"] * (bottom - top), 1)
            grid.append(f'<line x1="{left}" y1="{y}" x2="{right}" y2="{y}" stroke="rgba(170,200,230,.16)" stroke-width="2"/>'
                        f'<text x="{left - 18}" y="{y + 8}" text-anchor="end">{_fmt(v)}</text>')
        months = "".join(f'<text x="{x}" y="{bottom + 44}" text-anchor="middle">{m}</text>' for m, (x, _) in zip(chart["months"], pts))
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        L = film.drawn_length(pts, len(pts) - 1)
        return (f'<svg viewBox="0 0 {VIEW[0]} {VIEW[1]}" width="{CHART_RECT[2]}" height="{CHART_RECT[3]}">'
                f'<g class="cam" id="cam_{line_id}" data-layout-allow-overflow><g class="axis" data-layout-allow-overlap>{"".join(grid)}{months}</g>'
                f'<path id="{line_id}" d="{d}" fill="none" stroke="{color}" stroke-width="7" stroke-linejoin="round" stroke-linecap="round" '
                f'stroke-dasharray="{L}" stroke-dashoffset="{L}"{" opacity=\"0\"" if line_id == "ln" else ""}/>{dots}{extra}</g></svg>')

    def chart_beat(self, beat, w, stop, run_stop, first_in_run):
        bid, c, months = beat["id"], beat["show"]["chart"], self.chart["months"]
        to = c.get("to")
        focus = None if c.get("band") else c.get("focus")
        if to is not None and to != -1:
            i = months.index(to)
            focus = [months[max(0, i - 1)], to]
        s0 = film.camera(self.pts, focus, 0, VIEW, months)[0]
        ov = []
        def P(m):
            return self.pts[months.index(m)]
        if to is not None and to != -1:
            x, y = P(to)
            i = months.index(to)
            fell = i > 0 and self.chart["values"][i] < self.chart["values"][i - 1]
            ty = round(y + 56 / s0, 1) if fell else round(y - 44 / s0, 1)    # clear of the 9 px dot
            anchor = "end" if x > VIEW[0] * 0.85 else "middle"
            ov.append(f'<text class="tag" x="{x}" y="{ty}" text-anchor="{anchor}" font-size="{round(30 / s0, 1)}" fill="#ffffff">{to} · {_fmt(self.chart["values"][months.index(to)])}</text>')
        if c.get("mark"):
            mk = c["mark"]
            x, y = P(mk["at"])
            col = {"up": "#3ddc97", "down": "#ff6b6b", "flat": "#ffc857"}[mk["dir"]]
            tx, ty, anchor = {"up": (x - 30 / s0, y - 40 / s0, "end"), "down": (x + 30 / s0, y + 74 / s0, "start"), "flat": (x, y - 44 / s0, "middle")}[mk["dir"]]
            ov.append(f'<circle cx="{x}" cy="{y}" r="{round(18 / s0, 1)}" fill="none" stroke="{col}" stroke-width="{round(5 / s0, 1)}"/>'
                      f'<text class="mark" x="{round(tx, 1)}" y="{round(ty, 1)}" text-anchor="{anchor}" font-size="{round(56 / s0, 1)}" fill="{col}">{H.escape(mk["text"])}</text>')
        for t in c.get("tags", []):
            x, y = P(t["at"])
            anchor = "end" if x > VIEW[0] * 0.85 else "middle"
            ov.append(f'<text class="tag" x="{x}" y="{round(y - 30 / s0, 1)}" text-anchor="{anchor}" font-size="{round(32 / s0, 1)}" fill="#ffc857">{H.escape(t["text"])}</text>'
                      f'<circle cx="{x}" cy="{y}" r="{round(12 / s0, 1)}" fill="#ffc857"/>')
        if c.get("bracket"):
            br = c["bracket"]
            (x0, y0), (x1, y1) = P(br["from"]), P(br["to"])
            bx = round(x1 + 60 / s0, 1)
            tick = round(14 / s0, 1)
            ov.append(f'<path d="M{bx - tick} {y0} L{bx} {y0} L{bx} {y1} L{bx - tick} {y1}" fill="none" stroke="#ffc857" stroke-width="{round(5 / s0, 1)}"/>'
                      f'<line x1="{x0}" y1="{y0}" x2="{bx}" y2="{y0}" stroke="#ffc857" stroke-width="{round(3 / s0, 1)}" stroke-dasharray="{round(10 / s0, 1)} {round(8 / s0, 1)}"/>'
                      f'<text class="mark" x="{round(bx + 18 / s0, 1)}" y="{round((y0 + y1) / 2, 1)}" font-size="{round(56 / s0, 1)}" fill="#ffc857">{H.escape(br["text"])}</text>')
        if c.get("band"):    # the asked-about months, marked on the whole chart: months and numbers stay readable
            (bx0, _), (bx1, _) = P(c["band"][0]), P(c["band"][-1])
            half = (self.pts[1][0] - self.pts[0][0]) / 2 if len(self.pts) > 1 else 40
            ov.append(f'<rect id="band_{bid}" x="{round(bx0 - half, 1)}" y="{CHART_BOX[1]}" width="{round(bx1 - bx0 + 2 * half, 1)}" '
                      f'height="{CHART_BOX[3] - CHART_BOX[1]}" fill="#ffc857" opacity="0.16" rx="12"/>')
        if c.get("ghost"):   # the whole year's shape, faint, while the line is still to be drawn
            d = "M" + " L".join(f"{x} {y}" for x, y in self.pts)
            ov.append(f'<path id="ghost_{bid}" d="{d}" fill="none" stroke="#7cc4ff" stroke-width="5" stroke-linejoin="round" opacity="0.22" stroke-dasharray="10 12"/>')
        if c.get("ask"):
            x, y = P((c.get("band") or focus)[-1])
            ov.append(f'<text class="mark" x="{round(x + 40 / s0, 1)}" y="{round(y - 40 / s0, 1)}" font-size="{round(110 / s0, 1)}" fill="#ffc857">?</text>')
        if ov:
            self.chart_parts.append(f'<g id="ov_{bid}" opacity="0">{"".join(ov)}</g>')
            self.js.append(f'tl.to("#ov_{bid}", {{opacity: 1, duration: 0.3}}, {round(w["start"] + 0.25, 2)}); tl.set("#ov_{bid}", {{opacity: 0}}, {stop});')
        words = [x for x in [(c.get("mark") or {}).get("text"), (c.get("bracket") or {}).get("text")] + [t["text"] for t in c.get("tags", [])] if x]
        sub = self.sub(beat, f"sb_{bid}") or self.caption(beat, f"cp_{bid}", words)
        if not sub and c.get("question"):
            sub = f'<div class="caption" id="cp_{bid}">Sarah: {H.escape(c["question"])} <span class="hi">Ihre Antwort?</span></div>'
        if sub:
            self.chart_overlays.append(sub.replace('class="sub"', 'class="sub" style="opacity:0"').replace('class="caption"', 'class="caption" style="opacity:0"'))
            sel = f"#sb_{bid}" if 'id="sb_' in sub else f"#cp_{bid}"
            self.js.append(f'tl.to("{sel}", {{opacity: 1, duration: 0.2}}, {w["start"]}); tl.set("{sel}", {{opacity: 0}}, {stop});')
        if c.get("countdown"):
            self.chart_overlays.append(self.ring(bid))
            self.countdown(bid, w["start"], w["end"])
        # the line: drawn to the month a dialogue line names, else complete
        target = months.index(to) if to not in (None, -1) else (-1 if to == -1 else len(months) - 1)
        if target != self.drawn:
            off = round(self.L - film.drawn_length(self.pts, target), 1)
            if self.drawn < 0 <= target:
                self.js.append(f'tl.set("#ln", {{opacity: 1}}, {w["start"]});')
            if target > self.drawn and w.get("speech"):
                s, e = w["speech"]
                t0, dur = round(s + 0.15, 2), round(max(0.6, (e - s) * 0.6), 2)
                self.js.append(f'tl.to("#ln", {{attr: {{"stroke-dashoffset": {off}}}, duration: {dur}, ease: "power1.inOut"}}, {t0});')
                for i in range(max(self.drawn, -1) + 1, target + 1):
                    self.js.append(f'tl.to("#dot{i}", {{opacity: 1, duration: 0.2}}, {round(t0 + dur * (i - self.drawn) / max(target - self.drawn, 1), 2)});')
            else:
                self.js.append(f'tl.set("#ln", {{attr: {{"stroke-dashoffset": {off}}}}}, {w["start"]});')
                for i in range(max(self.drawn, -1) + 1, target + 1):
                    self.js.append(f'tl.set("#dot{i}", {{opacity: 1}}, {w["start"]});')
            self.drawn = target
        self.show("#chartScene", w["start"], run_stop, keep=not first_in_run)
        for k, s in enumerate(self.shots[bid]):
            sc, x, y = film.camera(self.pts, focus, s["k"], VIEW, months)
            if first_in_run and k == 0:
                self.js.append(f'tl.set("#cam_ln", {{scale: {sc}, x: {x}, y: {y}, transformOrigin: "0 0"}}, {s["start"]});')
            else:
                self.js.append(f'tl.to("#cam_ln", {{scale: {sc}, x: {x}, y: {y}, transformOrigin: "0 0", duration: 0.7, ease: "power2.inOut"}}, {s["start"]});')

    def ring(self, bid, extra_class=""):
        nums = "".join(f'<text id="rn_{bid}_{n}" x="110" y="144" text-anchor="middle" opacity="0">{n}</text>' for n in (3, 2, 1))
        return (f'<svg class="ring" id="rg_{bid}" viewBox="0 0 220 220" style="opacity:0"><circle cx="110" cy="110" r="96" fill="rgba(8,16,26,.8)" stroke="rgba(255,255,255,.15)" stroke-width="12"/>'
                f'<circle id="rc_{bid}" cx="110" cy="110" r="96" fill="none" stroke="#ffc857" stroke-width="12" stroke-linecap="round" stroke-dasharray="603.2" stroke-dashoffset="0" transform="rotate(-90 110 110)"/>{nums}</svg>')

    def countdown(self, bid, a, b):
        third = (b - a) / 3
        self.js.append(f'tl.to("#rg_{bid}", {{opacity: 1, duration: 0.15}}, {a}); tl.set("#rg_{bid}", {{opacity: 0}}, {b});')
        self.js.append(f'tl.fromTo("#rc_{bid}", {{attr: {{"stroke-dashoffset": 0}}}}, {{attr: {{"stroke-dashoffset": 603.2}}, duration: {round(b - a, 2)}, ease: "none"}}, {a});')
        for k, n in enumerate((3, 2, 1)):
            t0 = round(a + k * third, 2)
            self.js.append(f'tl.set("#rn_{bid}_{n}", {{opacity: 1}}, {t0}); tl.set("#rn_{bid}_{n}", {{opacity: 0}}, {round(t0 + third, 2)});')

    # --- cards -------------------------------------------------------------------------------------------------------
    def card(self, beat, w, stop):
        bid, c = beat["id"], beat["show"]["card"]
        sp = w.get("speech") or [w["start"], w["end"]]
        rows, reveals = [], []
        kind = c["kind"]
        kicker = f'<div class="kicker">{H.escape(c["kicker"])}</div>' if c.get("kicker") else ""
        if kind == "list":
            for k, it in enumerate(c["items"]):
                rows.append(f'<div class="row" id="r_{bid}_{k}"><span class="arrow {c.get("dir", "up")}">{ARROW[c.get("dir", "up")]}</span>'
                            f'<span class="en">{H.escape(it["en"])}</span><span class="de">{H.escape(it["de"])}</span></div>')
                reveals.append((f"#r_{bid}_{k}", _cue(beat, sp, it["en"])))
        elif kind == "forms":
            for k, r in enumerate(c["rows"]):
                rows.append(f'<div class="row" id="r_{bid}_{k}"><span class="en" style="min-width:0">{" <span class=\"arrow\">→</span> ".join(H.escape(x) for x in r)}</span></div>')
                reveals.append((f"#r_{bid}_{k}", _cue(beat, sp, r[0])))
        elif kind == "mistake":
            if c.get("note"):
                kicker = f'<div class="kicker">{H.escape(c["note"])}</div>'
            if c.get("wrong"):
                rows.append(f'<div class="big wrong" id="r_{bid}_w">✗ <s>{H.escape(c["wrong"])}</s></div>')
                reveals.append((f"#r_{bid}_w", _cue(beat, sp, c["wrong"].split()[1] if len(c["wrong"].split()) > 1 else c["wrong"])))
            rows.append(f'<div class="big right" id="r_{bid}_r" style="margin-top:24px">✓ {H.escape(c["right"])}</div>')
            reveals.append((f"#r_{bid}_r", _cue(beat, sp, c["right"])))
        elif kind == "swap":
            rows.append(f'<div class="mid" id="r_{bid}_a">{c["from"]}</div><div class="arrow" style="margin:18px 0">↓</div>'
                        f'<div class="big" id="r_{bid}_b">{c["to"]}</div>')
            reveals += [(f"#r_{bid}_a", sp[0]), (f"#r_{bid}_b", _cue(beat, sp, "There was"))]
        elif kind == "slopes":
            for k, it in enumerate(c["items"]):
                y = round(70 - 60 * it["k"], 1)
                rows.append(f'<div class="row" id="r_{bid}_{k}" style="font-size:52px;margin-top:10px"><svg width="120" height="80" viewBox="0 0 120 80">'
                            f'<line x1="10" y1="70" x2="110" y2="{y}" stroke="#7cc4ff" stroke-width="8" stroke-linecap="round"/></svg>'
                            f'<span class="en">{H.escape(it["en"])}</span><span class="de">{H.escape(it["de"])}</span></div>')
                reveals.append((f"#r_{bid}_{k}", _cue(beat, sp, it["en"])))
        elif kind == "zigzag":
            rows.append(f'<svg width="1200" height="220" viewBox="0 0 1200 220"><path id="zz_{bid}" d="M20 150 L170 60 L320 170 L470 50 L620 160 L770 70 L920 150 L1070 60 L1180 120" '
                        f'fill="none" stroke="#ffc857" stroke-width="10" stroke-linejoin="round" stroke-dasharray="1700" stroke-dashoffset="1700"/></svg>'
                        f'<div class="big" id="r_{bid}_e">{H.escape(c["en"])} <span class="de" style="font-size:40px;color:var(--muted);font-weight:400">= {H.escape(c["de"])}</span></div>')
            self.js.append(f'tl.to("#zz_{bid}", {{attr: {{"stroke-dashoffset": 0}}, duration: 1.4, ease: "none"}}, {sp[0]});')
            reveals.append((f"#r_{bid}_e", _cue(beat, sp, c["en"].split()[0])))
        elif kind == "drill":
            rows.append(f'<div class="kicker">JETZT SIE · THERE WAS …</div><div class="mid">{H.escape(c["cue"])}</div>')
            if c.get("answer"):
                rows.append(f'<div class="big right" id="r_{bid}_a" style="margin-top:28px">{c["answer"]}</div>')
                reveals.append((f"#r_{bid}_a", sp[0]))
        elif kind == "promise":
            for k, it in enumerate(c["items"]):
                rows.append(f'<div class="row" id="r_{bid}_{k}"><span class="arrow up">▸</span><span class="en" style="min-width:0">{H.escape(it)}</span></div>')
                reveals.append((f"#r_{bid}_{k}", _cue(beat, sp, it.split()[-1])))
        elif kind == "worksheet":
            rows.append(f'<div class="kicker">KOSTENLOSES ARBEITSBLATT</div><div class="big">Grafiken &amp; Trends beschreiben</div>'
                        f'<div class="mid" style="margin-top:26px;color:var(--line)">{H.escape(c["url"])}</div><div class="mid" style="color:var(--muted)">Link unter dem Video</div>')
        ring = self.ring(bid) if c.get("countdown") else ""
        self.scenes.append(f'<div id="s_{bid}" class="scene"><img class="bgstill" data-layout-allow-overflow src="{self.media["still"]}" alt=""><div class="grid"></div>'
                           f'<div class="card" id="cd_{bid}">{kicker}{"".join(rows)}</div>{ring}</div>')
        self.show(f"#s_{bid}", w["start"], stop)
        for sel, t in reveals:
            self.js.append(f'tl.fromTo("{sel}", {{y: 16, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.35}}, {max(w["start"], t)});')
        if ring:
            self.countdown(bid, w["start"], w["end"])
        for s in self.shots[bid]:
            self.js.append(f'tl.set("#cd_{bid}", {{scale: {1.0 if s["k"] % 2 == 0 else 1.05}}}, {s["start"]});')

    # --- single scenes ----------------------------------------------------------------------------------------------
    def title(self, beat, w, stop):
        bid = beat["id"]
        self.scenes.append(f'<div id="s_{bid}" class="scene"><img class="bgstill" data-layout-allow-overflow src="{self.media["still"]}" alt="" style="opacity:.35"><div class="grid"></div>'
                           f'<svg class="full" viewBox="0 0 1920 1080"><path id="tt_{bid}" d="M120 900 L520 760 L760 820 L1100 520 L1380 600 L1800 260" fill="none" stroke="rgba(124,196,255,.55)" '
                           f'stroke-width="10" stroke-linejoin="round" stroke-dasharray="2200" stroke-dashoffset="2200"/></svg>'
                           f'<div class="title"><div class="kicker">{H.escape(self.ep["header"]["left"])}</div><h1>{H.escape(self.ep["title"])}</h1></div></div>')
        self.show(f"#s_{bid}", w["start"], stop)
        self.js.append(f'tl.to("#tt_{bid}", {{attr: {{"stroke-dashoffset": 0}}, duration: {round(stop - w["start"], 2)}, ease: "power1.out"}}, {w["start"]});')
        self.js.append(f'tl.fromTo("#s_{bid} .title", {{y: 30, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.5}}, {w["start"]});')
        self.js.append(f'tl.set("#head", {{opacity: 0}}, {w["start"]}); tl.set("#head", {{opacity: 1}}, {stop});')

    def james(self, beat, w, stop):
        bid, j, q = beat["id"], beat["james"], beat["show"]["james"]
        m = self.media.get("james_clips", {}).get(bid) or self.media["james"]
        last = self.media.get("james_last", {}).get(bid)    # under the clip: his last frame stays when the clip ends before the scene does
        hold = f'<img class="last" src="{last}" alt="">' if last else ""
        cues = q.get("cues")
        if cues:    # his words as he says them, one cue after another, the German under each
            words = "".join(f'<div class="cue" id="q_{bid}_{k}"><div class="en">{_hi(c["en"], c.get("hi"))}</div>'
                            f'<div class="de">{H.escape(c.get("de", ""))}</div></div>' for k, c in enumerate(cues))
        else:
            words = "".join(f'<div class="en{" y" if k else ""}" id="q_{bid}_{k}">{H.escape(t)}</div>' for k, t in enumerate(q.get("en", [])))
            words += f'<div class="de">{H.escape(q.get("de", ""))}</div>'
        self.scenes.append(f'<div id="s_{bid}" class="scene"><div class="grid"></div><div class="tv" style="left:110px;top:200px;width:1040px;height:585px">{hold}'
                           f'{self.video("v_" + bid, m["src"], w["start"], j["to"] - j["from"], m.get("media_start", j["from"]), "clip")}</div>'
                           f'<div class="label">James Simmonds · Gründer, Englischlehrer</div>'
                           f'<div class="quote">{words}</div></div>')
        self.show(f"#s_{bid}", w["start"], stop)
        if cues:
            for k, c in enumerate(cues):
                a = round(w["start"] + c["at"], 2)
                js = f'tl.fromTo("#q_{bid}_{k}", {{opacity: 0}}, {{opacity: 1, duration: 0.2}}, {a});'
                if k + 1 < len(cues):
                    js += f' tl.set("#q_{bid}_{k}", {{opacity: 0}}, {round(w["start"] + cues[k + 1]["at"], 2)});'
                self.js.append(js)
            return
        for k, t in enumerate(q.get("en", [])):
            self.js.append(f'tl.fromTo("#q_{bid}_{k}", {{y: 16, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.4}}, {round(w["start"] + 0.3 + k * 1.6, 2)});')

    def homework(self, beat, w, stop):
        bid, hw = beat["id"], self.ep["homework"]
        pts = film.chart_points(hw, CHART_BOX)
        L = film.drawn_length(pts, len(pts) - 1)
        self.scenes.append(f'<div id="s_{bid}" class="scene"><div class="grid"></div><div class="ctitle">Ihre Hausaufgabe: {H.escape(hw["title"])}<span>{H.escape(hw["unit"])}</span></div>'
                           f'<div class="chartwrap">{self.chart_svg(hw, pts, "hw_" + bid, "#ffc857")}</div>'
                           f'<div class="caption">Beschreiben Sie die Grafik in <span class="hi">3 Sätzen</span> · in den Kommentaren</div></div>')
        self.show(f"#s_{bid}", w["start"], stop)
        self.js.append(f'tl.to("#hw_{bid}", {{attr: {{"stroke-dashoffset": 0}}, duration: 2.4, ease: "power1.inOut"}}, {w["start"] + 0.2});')
        for s in self.shots[bid]:
            sc = 1.0 if s["k"] % 2 == 0 else 1.04
            self.js.append(f'tl.to("#cam_hw_{bid}", {{scale: {sc}, x: {round(VIEW[0] * (1 - sc) / 2, 1)}, y: {round(VIEW[1] * (1 - sc) / 2, 1)}, transformOrigin: "0 0", duration: 0.7}}, {s["start"]});')

    def end(self, beat, w, stop, first):
        bid = beat["id"]
        ws = self.ep.get("worksheet", "").replace("https://www.", "")
        self.scenes.append(f'<div id="s_{bid}" class="scene"><div class="grid"></div><div class="endl"><div class="kicker">DANKE FÜRS ZUSCHAUEN</div>'
                           f'<h2>Grafiken &amp; Trends beschreiben</h2><p><b>Arbeitsblatt:</b> {H.escape(ws)}</p>'
                           f'<p><b>Firmenkurse:</b> englisch-lehrer.com/business-englisch-kurs</p><p><b>Konversation:</b> simmonds.online</p></div></div>')
        self.show(f"#s_{bid}", w["start"], stop, keep=not first)
        self.js.append(f'tl.set("#head", {{opacity: 0}}, {w["start"]});')

    def build(self) -> str:
        self.chart_overlays = []
        beats = self.tl["beats"]
        chart_ids = [b["id"] for b in beats if "chart" in (self.beat[b["id"]].get("show") or {})]
        runs, prev_chart = {}, False
        for i, b in enumerate(beats):
            is_chart = b["id"] in chart_ids
            if is_chart and not prev_chart:
                j = i
                while j + 1 < len(beats) and beats[j + 1]["id"] in chart_ids:
                    j += 1
                stop = self.stop[beats[j]["id"]]
                for k in range(i, j + 1):
                    runs[beats[k]["id"]] = (stop, k == i)
            prev_chart = is_chart
        chart_at = None
        prev_end = False
        for b in beats:
            beat, w, stop = self.beat[b["id"]], b, self.stop[b["id"]]
            show = beat.get("show") or {}
            if beat.get("talk"):
                self.talk(beat, w, stop)
            elif "chart" in show:
                if chart_at is None:
                    chart_at = len(self.scenes)
                    self.scenes.append(None)
                self.chart_beat(beat, w, stop, *runs[b["id"]])
            elif "clip" in show:
                self.clip(beat, w, stop)
            elif "card" in show:
                self.card(beat, w, stop)
            elif show.get("title"):
                self.title(beat, w, stop)
            elif "james" in beat:
                self.james(beat, w, stop)
            elif show.get("homework"):
                self.homework(beat, w, stop)
            elif show.get("end"):
                self.end(beat, w, stop, not prev_end)
            prev_end = bool(show.get("end"))
        if chart_at is not None:
            ch = self.chart
            svg = self.chart_svg(ch, self.pts, "ln", "#7cc4ff", "".join(self.chart_parts))
            self.scenes[chart_at] = (f'<div id="chartScene" class="scene"><img class="bgstill" data-layout-allow-overflow src="{self.media.get("still", "")}" alt=""><div class="grid"></div>'
                                     f'<div class="ctitle">{H.escape(ch["title"])}<span>{H.escape(ch["unit"])}</span></div>'
                                     f'<div class="chartwrap">{svg}</div>{"".join(self.chart_overlays)}</div>')
        return "\n  ".join(s for s in self.scenes if s)


def page(ep: dict, tl: dict, shots: list, media: dict) -> str:
    total = tl["total"]
    f = Film(ep, tl, shots, media)
    scenes = f.build()
    js = "\n  ".join(f.js)
    head = (f'<div id="head"><span><b>{H.escape(ep["header"]["left"])}</b> · {H.escape(ep["header"]["right"])}</span><span><b>SIMMONDS</b></span></div>')
    return f"""<!doctype html>
<html lang="{ep.get('lang', 'de')}">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1920, height=1080" />
<title>{H.escape(ep['title'])}</title>
<script src="assets/gsap.min.js"></script>
<style>{CSS}</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1920" data-height="1080">
  <audio id="mix" src="assets/mix.wav" data-start="0" data-duration="{total}" data-track-index="1"></audio>
  {scenes}
  {head}
</div>
<script>
(function () {{
  const tl = gsap.timeline({{ paused: true }});
  const show = (sel, a, b, keep) => {{ if (keep) tl.set(sel, {{ opacity: 1 }}, a); else tl.fromTo(sel, {{ opacity: 0 }}, {{ opacity: 1, duration: {FADE}, ease: "none" }}, a); tl.set(sel, {{ opacity: 0 }}, b + {FADE}); }};
  {js}
  window.__timelines = window.__timelines || {{}};
  Promise.all([document.fonts.load('400 40px "Inter"'), document.fonts.load('700 40px "Inter"'), document.fonts.load('700 40px "Kalam"')]).then(() => {{
    window.__timelines["main"] = tl;
    if (window.__hfForceTimelineRebind) window.__hfForceTimelineRebind();
  }});
}})();
</script>
</body>
</html>
"""


SHORT_CSS = """
@font-face { font-family: "Inter"; font-weight: 400; src: url("assets/Inter-400.woff2") format("woff2"); }
@font-face { font-family: "Inter"; font-weight: 700; src: url("assets/Inter-700.woff2") format("woff2"); }
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body { width: 1080px; height: 1920px; overflow: hidden; background: #0b1826; }
#root { position: relative; width: 1080px; height: 1920px; overflow: hidden; font-family: "Inter", sans-serif; color: #f4f6f8;
  background: radial-gradient(ellipse 90% 70% at 50% 40%, #15304a 0%, #0f2236 55%, #0a1624 100%); }
.grid { position: absolute; inset: 0; background-image: linear-gradient(rgba(124,196,255,.05) 1px, transparent 1px), linear-gradient(90deg, rgba(124,196,255,.05) 1px, transparent 1px); background-size: 60px 60px; }
.top { position: absolute; left: 70px; right: 70px; top: 170px; }
.kicker { font-size: 34px; font-weight: 700; letter-spacing: .2em; color: #ffc857; }
.top h1 { font-size: 74px; line-height: 1.08; font-weight: 700; margin-top: 18px; text-wrap: balance; }
.frame { position: absolute; left: 0; top: 560px; width: 1080px; height: 608px; overflow: hidden; }
.frame video { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0; }
.seg { position: absolute; left: 70px; right: 70px; top: 1250px; opacity: 0; }
.seg .head { font-size: 66px; font-weight: 700; line-height: 1.12; text-wrap: balance; }
.seg .key { font-size: 58px; font-weight: 700; color: #ffc857; margin-top: 26px; line-height: 1.2; }
.end { position: absolute; inset: 0; opacity: 0; background: rgba(8,16,26,.92); display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 40px; text-align: center; }
.end .big { font-size: 80px; font-weight: 700; line-height: 1.1; padding: 0 80px; }
.end .pill { padding: 26px 56px; border-radius: 999px; background: #e62117; font-size: 44px; font-weight: 700; letter-spacing: .08em; }
"""


def short_page(ep: dict, plan: dict) -> str:
    """The 9:16 Short: the film's cuts in a 16:9 window, the lesson title above, each cut's headline and key phrase below."""
    total, vids, segs, js = plan["total"], [], [], []
    for k, s in enumerate(plan["segments"]):
        vids.append(f'<video id="sv{k}" class="clip" src="assets/film.mp4" data-start="{s["at"]}" data-duration="{s["dur"]}" '
                    f'data-media-start="{s["src"]}" data-track-index="{k + 2}" muted playsinline></video>')
        key = f'<div class="key">{H.escape(s["key"])}</div>' if s["key"] else ""
        segs.append(f'<div class="seg" id="sg{k}"><div class="head">{H.escape(s["head"])}</div>{key}</div>')
        end = round(s["at"] + s["dur"], 2)
        # the film's own dissolve from an unrelated scene sits in the cut's first FADE seconds: keep the window dark through it
        js.append(f'tl.set("#sv{k}", {{opacity: 0}}, {s["at"]}); tl.to("#sv{k}", {{opacity: 1, duration: 0.12}}, {round(s["at"] + FADE, 2)}); '
                  f'tl.set("#sv{k}", {{opacity: 0}}, {end});')
        js.append(f'tl.fromTo("#sg{k}", {{y: 30, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.4}}, {s["at"]}); tl.set("#sg{k}", {{opacity: 0}}, {end});')
    last = round(plan["segments"][-1]["at"] + plan["segments"][-1]["dur"], 2)
    js.append(f'tl.fromTo("#end", {{opacity: 0}}, {{opacity: 1, duration: 0.3}}, {last});')
    return f"""<!doctype html>
<html lang="{ep.get('lang', 'de')}">
<head><meta charset="UTF-8" /><meta name="viewport" content="width=1080, height=1920" /><title>{H.escape(ep['title'])} Short</title>
<script src="assets/gsap.min.js"></script><style>{SHORT_CSS}</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1920">
  <audio id="mix" src="assets/short.wav" data-start="0" data-duration="{total}" data-track-index="1"></audio>
  <div class="grid"></div>
  <div class="top"><div class="kicker">{H.escape(ep['header']['left'])}</div><h1>{H.escape(ep['title'])}</h1></div>
  <div class="frame">{"".join(vids)}</div>
  {"".join(segs)}
  <div class="end" id="end"><div class="big">Ganzes Video: {H.escape(ep['title'])}</div><div class="pill">ABONNIEREN</div></div>
</div>
<script>
(function () {{
  const tl = gsap.timeline({{ paused: true }});
  {chr(10).join(js)}
  window.__timelines = window.__timelines || {{}};
  Promise.all([document.fonts.load('700 40px "Inter"')]).then(() => {{
    window.__timelines["main"] = tl;
    if (window.__hfForceTimelineRebind) window.__hfForceTimelineRebind();
  }});
}})();
</script>
</body>
</html>
"""


def screen_chart_page(ep: dict) -> str:
    """A 16:9 slide of the whole chart, fully drawn: the picture keyed onto the meeting room's wall screen."""
    ch = ep["chart"]
    pts = film.chart_points(ch, CHART_BOX)
    left, top, right, bottom = CHART_BOX
    grid = "".join(f'<line x1="{left}" y1="{round(bottom - v / ch["ymax"] * (bottom - top), 1)}" x2="{right}" y2="{round(bottom - v / ch["ymax"] * (bottom - top), 1)}" '
                   f'stroke="rgba(170,200,230,.22)" stroke-width="2"/><text x="{left - 18}" y="{round(bottom - v / ch["ymax"] * (bottom - top) + 8, 1)}" text-anchor="end">{_fmt(v)}</text>'
                   for v in range(0, ch["ymax"] + 1, ch["ystep"]))
    months = "".join(f'<text x="{x}" y="{bottom + 44}" text-anchor="middle">{m}</text>' for m, (x, _) in zip(ch["months"], pts))
    d = "M" + " L".join(f"{x} {y}" for x, y in pts)
    dots = "".join(f'<circle class="dot" cx="{x}" cy="{y}" r="10" fill="#7cc4ff"/>' for x, y in pts)
    return f"""<!doctype html><html><head><meta charset="UTF-8"><meta name="viewport" content="width=1600, height=900"><title>screen</title>
<script src="assets/gsap.min.js"></script><style>
@font-face {{ font-family: "Inter"; font-weight: 700; src: url("assets/Inter-700.woff2") format("woff2"); }}
* {{ margin: 0; padding: 0; }} html, body {{ width: 1600px; height: 900px; overflow: hidden; background: #0d2038; }}
#root {{ position: relative; width: 1600px; height: 900px; font-family: "Inter", sans-serif; color: #fff;
  background: linear-gradient(180deg, #12304f 0%, #0b1a2c 100%); }}
h1 {{ position: absolute; left: 70px; top: 34px; font-size: 44px; }} svg {{ position: absolute; left: 0; top: 80px; }}
text {{ font-family: "Inter"; font-weight: 700; font-size: 26px; fill: #b9cde0; }}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="1" data-width="1600" data-height="900">
<h1>{H.escape(ch["title"])}</h1>
<svg viewBox="0 0 {VIEW[0]} {VIEW[1]}" width="{VIEW[0]}" height="{VIEW[1]}">{grid}{months}
<path d="{d}" fill="none" stroke="#7cc4ff" stroke-width="9" stroke-linejoin="round" stroke-linecap="round" stroke-dashoffset="0"/>{dots}</svg>
</div><script>window.__timelines = {{ main: gsap.timeline({{ paused: true }}) }};</script></body></html>
"""
