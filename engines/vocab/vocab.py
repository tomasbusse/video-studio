"""Chalkboard vocabulary film (the Travel English series, first film Airport English, 2026-11-06): pure planning.

One episode.json -> the film's timeline and its two HyperFrames pages (9:16 Short and 16:9). build_vocab.py does the
paid and the disk work. The rules below were read off the hand-timed Airport English film and reproduce it exactly
(tests/test_vocab.py).
"""
import math

HOOK_AT = 0.3        # the presenter's first word
HOOK_GAP = 0.4       # between two hook lines
HOOK_TAIL = 0.5      # the hook clip ends (whole seconds) this long after her last word, at least
JAMES = 5.5          # James's real clip
WORD_IN = 0.25       # a word's scene starts this long before the word is said
WORD_GAP = 0.35      # word, then its example
WORD_TAIL = 0.7
QUIZ_IN = 0.3
THINK = 3.0          # the viewer's seconds to answer
ANSWER_TAIL = 0.9
QUIZ_END_GAP = 0.2
QUIZ_TAIL = 0.6
OUTRO_IN = 0.3
OUTRO_GAP = 0.35
OUTRO_TAIL = 0.8     # the outro clip (whole seconds) runs at least this long after her last word
END = 0.4


def timeline(dur: dict, n_words: int, n_quiz: int, hook: list, outro: list) -> dict:
    """Where every spoken line and every part sits, in seconds. `dur`: {line id: seconds} for the hook lines, w<n>a (the
    word) and w<n>b (its example), q0 (quiz intro), a<n> (the answers), qe (quiz end) and the outro lines."""
    r = lambda x: round(x, 2)
    pos, seg = {}, {}
    t = HOOK_AT
    for i, k in enumerate(hook):
        pos[k] = r(t)
        t = t + dur[k] + HOOK_GAP
    hook_end = math.ceil(pos[hook[-1]] + dur[hook[-1]] + HOOK_TAIL)
    seg["hook"] = [0, hook_end]
    seg["james"] = [hook_end, r(hook_end + JAMES)]
    s, words = seg["james"][1], []
    for n in range(1, n_words + 1):
        a = r(s + WORD_IN)
        b = r(a + dur[f"w{n}a"] + WORD_GAP)
        e = r(b + dur[f"w{n}b"] + WORD_TAIL)
        pos[f"w{n}a"], pos[f"w{n}b"] = a, b
        words.append([s, e])
        s = e
    seg["words"] = words
    quiz_s = s
    pos["q0"] = r(quiz_s + QUIZ_IN)
    s, items = r(pos["q0"] + dur["q0"] + QUIZ_IN), []
    for n in range(1, n_quiz + 1):
        answer = r(s + THINK)
        pos[f"a{n}"] = answer
        e = r(answer + dur[f"a{n}"] + ANSWER_TAIL)
        items.append([s, answer, e])
        s = e
    pos["qe"] = r(s + QUIZ_END_GAP)
    quiz_e = r(pos["qe"] + dur["qe"] + QUIZ_TAIL)
    seg["quiz"], seg["quiz_items"] = [quiz_s, quiz_e], items
    t = quiz_e + OUTRO_IN
    for k in outro:
        pos[k] = r(t)
        t = t + dur[k] + OUTRO_GAP
    last = pos[outro[-1]] + dur[outro[-1]]
    seg["outro"] = [quiz_e, r(quiz_e + math.ceil(last - quiz_e + OUTRO_TAIL))]
    return {"pos": pos, "dur": {k: dur[k] for k in pos}, "seg": seg, "total": r(seg["outro"][1] + END)}


SHAPES = {
    "portrait": {"w": 1080, "h": 1920, "clip": "", "opts": (970, 1120, 1270), "word": (150, 940, True)},
    "landscape": {"w": 1920, "h": 1080, "clip": "-169", "opts": (430, 560, 690), "word": (112, 730, False)},
}
CHAR = 0.52          # width of one Kalam bold letter, in font sizes (measured against the airport board)
TEMPLATES = __import__("pathlib").Path(__file__).resolve().parent / "templates"


def _n(x) -> str:
    return repr(round(x, 2))


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _word_style(text: str, shape: str) -> str:
    """A word that would run out of its column gets a smaller chalk size (a portrait word sits a little lower then)."""
    base, width, tall = SHAPES[shape]["word"]
    if len(text) * CHAR * base <= width:
        return ""
    size = int(width / (len(text) * CHAR)) // 2 * 2
    return f' style="font-size:{size}px;top:{880 + int((base - size) * 0.8)}px"' if tall else f' style="font-size:{size}px !important"'


def page(ep: dict, tl: dict, shape: str) -> str:
    """The HyperFrames page of one shape: the airport film's board, with this episode's words and this timeline."""
    sh = SHAPES[shape]
    pos, dur, seg, total = tl["pos"], tl["dur"], tl["seg"], tl["total"]
    hook_end = seg["hook"][1]
    js, je = seg["james"]
    words, items = ep["words"], ep["quiz"]["items"]
    ids = {w["id"]: n for n, w in enumerate(words, 1)}
    hb, ob = ep["hook"]["board"], ep["outro"]["board"]
    body = [f'<div id="root" data-composition-id="main" data-start="0" data-duration="{_n(total)}" data-width="{sh["w"]}" data-height="{sh["h"]}">',
            f'  <audio id="mix" src="assets/mix.wav" data-start="0" data-duration="{_n(total)}" data-track-index="1"></audio>',
            f'  <canvas id="bgtex" width="{sh["w"]}" height="{sh["h"]}"></canvas>',
            f'  <div id="head"><span id="hd1" class="w bold" style="font-size:54px">{_esc(ep["header"]["left"])}</span><span id="hd2" class="w y" style="font-size:44px">{_esc(ep["header"]["right"])}</span></div>',
            '  <div id="s_hook" class="scene">',
            f'    <div class="tv teacher"><video id="vid1" class="clip" src="assets/atmee-hook{sh["clip"]}.mp4" data-start="0" data-duration="{_n(hook_end)}" data-track-index="2" muted playsinline></video></div>',
            f'    <div class="stack"><span id="hk1" class="w bold" style="font-size:78px">{_esc(hb[0])}</span>',
            f'    <span id="hk2" class="w y bold" style="font-size:82px">{_esc(hb[1])}</span>',
            f'    <span id="hk3" class="w b" style="font-size:60px">{_esc(hb[2])}</span></div>',
            '  </div>',
            '  <div id="s_james" class="scene">',
            f'    <div class="tv" id="jbox" style="left:60px;top:230px;width:960px;height:540px;border:14px solid #6e4a2a;box-shadow:0 16px 40px rgba(0,0,0,.5)"><video id="vidJ" class="clip" src="assets/james-sponge.mp4" data-start="{_n(js)}" data-duration="5.47" data-media-start="1.9" data-track-index="10" muted playsinline></video></div>',
            '    <span id="jl" class="w abs" style="left:76px;top:800px;font-size:40px">James Simmonds · Gründer, Englischlehrer</span>',
            '    <div class="stack" style="top:880px;align-items:flex-start;text-align:left;gap:18px">',
            '      <span id="j1" class="w bold" style="font-size:86px">„Your brain is not a sponge.</span>',
            '      <span id="j2" class="w y bold" style="font-size:104px">It\'s a muscle."</span>',
            '      <span id="j3" class="w b" style="font-size:58px;white-space:normal">Ihr Gehirn ist kein Schwamm, sondern ein Muskel. Er braucht Training.</span>',
            '    </div>',
            '  </div>']
    for n, (w, (s, e)) in enumerate(zip(words, seg["words"]), 1):
        note = f'<span id="w{n}_n" class="w abs note">{_esc(w["note"])}</span>' if w.get("note") else ""
        body.append(f'  <div id="s_w{n}" class="scene"><div class="pol"><div class="tv"><video id="vid{n + 1}" class="clip" src="assets/v-{w["id"]}.mp4" data-start="{_n(s)}" data-duration="{_n(e - s)}" data-track-index="{n + 2}" muted playsinline></video></div><div class="tape"></div></div>')
        body.append(f'    <span id="w{n}_t" class="w abs word y bold"{_word_style(w["en"], shape)}>{_esc(w["en"])}</span><span id="w{n}_d" class="w abs de">{_esc(w["de"])}</span><span id="w{n}_e" class="w abs ex b">{_esc(w["example"])}</span>{note}</div>')
    qs, qe_end = seg["quiz"]
    body += ['  <div id="s_quiz" class="scene">',
             '    <span id="qz1" class="w abs bold y" style="left:70px;right:70px;top:140px;font-size:96px;text-align:center">QUIZ</span>',
             '    <span id="qz1b" class="w abs" style="left:70px;right:70px;top:255px;font-size:54px;text-align:center">Wie heißt das auf Englisch?</span>']
    for n, (q, (s, a, e)) in enumerate(zip(items, seg["quiz_items"]), 1):
        body.append(f'    <div id="qi{n}" class="scene">')
        body.append(f'      <div class="pol" style="top:360px"><div class="tv"><video id="qv{n}" class="clip" src="assets/v-{q["word"]}.mp4" data-start="{_n(s)}" data-duration="{_n(e - s)}" data-media-start="1.6" data-track-index="{20 + n}" muted playsinline></video></div><div class="tape"></div></div>')
        for k, opt in enumerate(q["options"]):
            body.append(f'      <span id="q{n}o{k}" class="w abs opt" style="top:{sh["opts"][k]}px">{"ABC"[k]} · {_esc(opt)}</span>')
        body.append(f'      <div id="q{n}ring" class="qring" style="top:{sh["opts"][q["answer"]] - 5}px"></div>')
        body.append(f'      <div class="timer"><div id="q{n}bar" class="bar"></div></div>')
        body.append('    </div>')
    first = ep["quiz"]["end"].split("?")[0] + "?"
    body += [f'    <span id="qzE" class="w abs g bold" style="left:70px;right:70px;top:1150px;font-size:84px;text-align:center;white-space:normal">{_esc(first)}</span>',
             '    <span id="qzE2" class="w abs y" style="left:70px;right:70px;top:1370px;font-size:68px;text-align:center">→ in die Kommentare!</span>',
             '  </div>',
             '  <div id="s_out" class="scene">',
             f'    <div class="tv teacher"><video id="vid8" class="clip" src="assets/atmee-outro{sh["clip"]}.mp4" data-start="{_n(seg["outro"][0])}" data-duration="{_n(seg["outro"][1] - seg["outro"][0])}" data-track-index="9" muted playsinline></video></div>',
             f'    <div class="stack"><span id="ot1" class="w bold" style="font-size:80px">{_esc(ob[0])}</span>',
             f'    <span id="ot2" class="w y" style="font-size:60px">{_esc(ob[1])}</span>',
             f'    <span id="ot3" class="w" style="font-size:54px">{_esc(ob[2])}</span>',
             f'    <span id="ot4" class="w b bold" style="font-size:82px">{_esc(ob[3])}</span></div>',
             '  </div>',
             '  <span id="brand" class="w abs" style="left:0;right:0;top:1800px;font-size:44px;text-align:center;opacity:.75">simmonds.online</span>',
             '  <div id="dots">' + "<i></i>" * len(words) + '</div>',
             '  <div id="frame"></div>',
             '</div>']
    # the timeline: every line of chalk is written as it is said
    h2 = ep["hook"]["say"][-1]
    last_sentence = max(h2.rfind(". "), h2.rfind("! "), h2.rfind("? "))
    hk3 = pos["h2"] + dur["h2"] * ((last_sentence + 2) / len(h2) if last_sentence > 0 else 0.6) + 0.4
    js_ = ["  write(\"#hd1\", 0.1, 0.6); write(\"#hd2\", 0.5, 0.5);",
           f'  tl.fromTo("#dots", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.3 }}, {_n(je - 0.1)});',
           f'  show("#s_james", {_n(js)}, {_n(je)}); tl.fromTo("#jbox", {{ scale: 0.94, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.45, ease: "back.out(1.4)" }}, {_n(js)});',
           f'  write("#jl", {_n(js + 0.3)}, 0.6); write("#j1", {_n(js + 0.1)}, 1.2); write("#j2", {_n(js + 2.35)}, 0.6); write("#j3", {_n(js + 3.4)}, 1.0);',
           f'  show("#s_hook", 0, {_n(hook_end)}); tl.fromTo("#s_hook .teacher", {{ scale: 0.94 }}, {{ scale: 1, duration: 0.6, ease: "back.out(1.4)" }}, 0);',
           f'  write("#hk1", {_n(pos["h1"])}, 0.9); write("#hk2", {_n(pos["h2"] - 0.24)}, 1.1); write("#hk3", {_n(hk3)}, 0.6);']
    for n, (s, e) in enumerate(seg["words"], 1):
        ws, es = pos[f"w{n}a"], pos[f"w{n}b"]
        js_ += [f'  show("#s_w{n}", {_n(s)}, {_n(e)});',
                f'  tl.fromTo("#s_w{n} .pol", {{ y: 60, rotation: -5, opacity: 0 }}, {{ y: 0, rotation: -1.5, opacity: 1, duration: 0.5, ease: "back.out(1.5)" }}, {_n(s)});',
                f'  tl.fromTo("#s_w{n} .tv video", {{ scale: 1.0 }}, {{ scale: 1.07, duration: {_n(e - s)}, ease: "none" }}, {_n(s)});',
                f'  write("#w{n}_t", {_n(ws - 0.05)}, 0.55); write("#w{n}_d", {_n(ws + 1.0)}, 0.6); write("#w{n}_e", {_n(es - 0.05)}, 0.9);',
                f'  tl.to("#dots i:nth-child({n})", {{ opacity: 1, backgroundColor: "#f7d84a", borderColor: "#f7d84a", duration: 0.2 }}, {_n(ws)});']
        if words[n - 1].get("note"):
            js_.append(f'  write("#w{n}_n", {_n(es + 1.2)}, 0.5);')
    js_ += [f'  show("#s_quiz", {_n(qs)}, {_n(qe_end)}); write("#qz1", {_n(qs + 0.2)}, 0.4); write("#qz1b", {_n(qs + 0.6)}, 0.8);',
            f'  tl.to("#dots i", {{ opacity: 0.5, backgroundColor: "rgba(0,0,0,0)", borderColor: "#f3f1e7", duration: 0.2 }}, {_n(qs)});']
    for n, (q, (s, a, e)) in enumerate(zip(items, seg["quiz_items"]), 1):
        others = ",".join(f'"#q{n}o{k}"' for k in range(len(q["options"])) if k != q["answer"])
        js_ += [f'  show("#qi{n}", {_n(s)}, {_n(e)}); tl.fromTo("#qi{n} .pol", {{ y: 50, rotation: -5, opacity: 0 }}, {{ y: 0, rotation: -1.5, opacity: 1, duration: 0.4, ease: "back.out(1.5)" }}, {_n(s)});',
                "  " + " ".join(f'write("#q{n}o{k}", {_n(s + 0.3 * (k + 1))}, 0.4);' for k in range(len(q["options"]))),
                f'  tl.fromTo("#q{n}bar", {{ scaleX: 1 }}, {{ scaleX: 0, duration: 2.9, ease: "none" }}, {_n(s + 0.1)});',
                f'  tl.to([{others}], {{ opacity: 0.3, duration: 0.25 }}, {_n(a)}); tl.fromTo("#q{n}ring", {{ opacity: 0, scale: 0.9 }}, {{ opacity: 1, scale: 1, duration: 0.3, ease: "back.out(2)" }}, {_n(a)});',
                f'  tl.to("#dots i:nth-child({ids[q["word"]]})", {{ opacity: 1, backgroundColor: "#9be58e", borderColor: "#9be58e", duration: 0.2 }}, {_n(a)});']
    os_ = seg["outro"][0]
    js_ += [f'  write("#qzE", {_n(pos["qe"] - 0.05)}, 0.8); write("#qzE2", {_n(pos["qe"] + 1.4)}, 0.7);',
            f'  show("#s_out", {_n(os_)}, null); tl.to(["#dots", "#brand"], {{ opacity: 0, duration: 0.3 }}, {_n(os_ - 0.04)});',
            f'  write("#ot1", {_n(pos["o1"] - 0.04)}, 0.9); write("#ot2", {_n(pos["o2"] - 0.06)}, 1.0); write("#ot3", {_n(pos["o2"] + 0.46 * dur["o2"])}, 0.9); write("#ot4", {_n(pos["o3"] - 0.07)}, 0.7);']
    w, h = sh["w"], sh["h"]
    script = ("<script>\n(function () {\n  const tl = gsap.timeline({ paused: true });\n"
              "  const write = (sel, t, d) => tl.fromTo(sel, { clipPath: \"inset(-40% 103% -40% -4%)\" }, { clipPath: \"inset(-40% -4% -40% -4%)\", duration: d, ease: \"none\" }, t);\n"
              "  const show = (sel, a, b) => { tl.fromTo(sel, { opacity: 0 }, { opacity: 1, duration: 0.25 }, a); if (b) tl.to(sel, { opacity: 0, duration: 0.25 }, b - 0.25); };\n"
              + "\n".join(js_) + "\n"
              "  function rng(s) { return function () { s |= 0; s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }\n"
              "  const g = document.getElementById(\"bgtex\").getContext(\"2d\"), r = rng(11);\n"
              f"  for (let i = 0; i < 46; i++) {{ const x = r() * {w}, y = r() * {h}, rad = 120 + r() * 380, a = 0.012 + r() * 0.03; const grd = g.createRadialGradient(x, y, 0, x, y, rad); grd.addColorStop(0, `rgba(235,240,230,${{a}})`); grd.addColorStop(1, \"rgba(235,240,230,0)\"); g.fillStyle = grd; g.fillRect(x - rad, y - rad, rad * 2, rad * 2); }}\n"
              f"  for (let i = 0; i < 9000; i++) {{ g.fillStyle = `rgba(255,255,255,${{r() * 0.05}})`; g.fillRect(r() * {w}, r() * {h}, 1.5, 1.5); }}\n"
              "  window.__timelines = window.__timelines || {};\n"
              "  Promise.all([document.fonts.load('400 80px \"Kalam\"'), document.fonts.load('700 80px \"Kalam\"')]).then(() => {\n"
              "    window.__timelines[\"main\"] = tl;\n    if (window.__hfForceTimelineRebind) window.__hfForceTimelineRebind();\n  });\n})();\n</script>\n")
    head = (TEMPLATES / f"head-{shape}.html").read_text()
    return head + "\n".join(body) + "\n\n" + script + "\n</body>\n</html>\n"
