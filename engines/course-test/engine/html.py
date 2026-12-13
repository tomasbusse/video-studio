"""Fill engine/template.html with an episode's scenes, media clips, board items and beats."""
import html as H
import json
from pathlib import Path

TEMPLATE = Path(__file__).with_name("template.html")
FRAME = '<path id="frame_{s}" d="M112 184 L770 180 L768 838 L114 842 Z" stroke="#f3f1e7" stroke-width="7" />'


def _video(vid, src, start, dur, track, media_start=None):
    ms = f' data-media-start="{media_start}"' if media_start is not None else ""
    return (f'<video id="{vid}" class="clip" src="{src}" data-start="{start}" data-duration="{round(dur, 3)}"'
            f'{ms} data-track-index="{track}" muted playsinline></video>')


def _items(b, scene):
    out, strikes = [], []
    for it in b["items"]:
        if it["scene"] != scene:
            continue
        cls = " ".join(c for c in ("w abs", it["color"], "bold" if it["bold"] else "") if c)
        out.append(f'<span id="{it["id"]}" class="{cls}" style="left: {it["x"]}px; top: {it["y"]}px; font-size: {it["size"]}px">{H.escape(it["text"])}</span>')
    for x in b["beats"]:
        if x["id"].endswith("_strike") and any(i["id"] == x["id"][:-7] and i["scene"] == scene for i in b["items"]):
            strikes.append(f'<path id="{x["id"]}" data-strike="{x["id"][:-7]}" stroke="#f3f1e7" stroke-width="8" />')
    return out, strikes


def _presenter(scene, seg, track, b, countdown=False):
    items, strikes = _items(b, scene)
    cd = ""
    if countdown:
        cd = ('<div class="abs" style="left: 900px; top: 640px; display: flex; gap: 120px">'
              '<span id="cd3" class="w bold" style="font-size: 170px">3</span>'
              '<span id="cd2" class="w bold" style="font-size: 170px">2</span>'
              '<span id="cd1" class="w bold y" style="font-size: 170px">1</span></div>')
    return (f'<div id="sc_{scene}" class="scene">'
            f'<div id="box_{scene}" class="tv" style="left: 130px; top: 200px; width: 620px; height: 620px">'
            + _video(f"v_{scene}", f"assets/atmee-{scene}.mp4", seg["s"], seg["e"] - seg["s"], track) + "</div>"
            + "".join(items) + cd
            + '<svg class="lines">' + FRAME.format(s=scene) + "".join(strikes) + "</svg></div>")


def render_html(ep, tl, b):
    seg = tl["segments"]; body, scenes = [], []
    body.append(_presenter("intro", seg["intro"], 2, b))
    scenes.append({"id": "sc_intro", "t": 0, "box": "box_intro", "from": {"opacity": 0, "scale": 0.94}, "to": {"opacity": 1, "scale": 1}})
    s = seg["scene"]; items, strikes = _items(b, "scene")
    body.append('<div id="sc_scene" class="scene">'
                '<div id="box_scene" class="polaroid" style="left: 110px; top: 220px; transform: rotate(-2.5deg)">'
                '<div class="tv" style="width: 832px; height: 480px">'
                + _video("v_scene", "assets/pika-scene.mp4", round(s["s"] + 0.1, 3), s["e"] - s["s"] - 0.2, 3) + "</div>"
                f'<div class="cap" data-layout-allow-occlusion>{H.escape(ep["scene"].get("caption", ""))}</div>'
                '<div class="tape" style="left: 360px; top: -20px; transform: rotate(3deg)"></div></div>'
                + "".join(items) + '<svg class="lines">' + "".join(strikes) + "</svg></div>")
    scenes.append({"id": "sc_scene", "t": s["s"], "box": "box_scene", "from": {"opacity": 0, "y": 40, "rotation": -6}, "to": {"opacity": 1, "y": 0, "rotation": -2.5}})
    if "james" in seg:
        j = seg["james"]; items, _ = _items(b, "james")
        body.append('<div id="sc_james" class="scene">'
                    '<div id="box_james" class="tv" style="left: 110px; top: 200px; width: 960px; height: 540px; border: 14px solid #6e4a2a; box-shadow: 0 16px 40px rgba(0,0,0,0.5)">'
                    + _video("v_james", "assets/james.mp4", j["s"], j["e"] - j["s"], 4, ep["james"]["in"]) + "</div>"
                    f'<span class="w abs" data-layout-allow-occlusion style="left: 130px; top: 770px; font-size: 38px">{H.escape(ep["james"].get("label", ""))}</span>'
                    + "".join(items) + "</div>")
        scenes.append({"id": "sc_james", "t": j["s"], "box": "box_james", "from": {"opacity": 0, "scale": 0.94}, "to": {"opacity": 1, "scale": 1}})
    body.append(_presenter("outro", seg["outro"], 5, b, countdown=True))
    scenes.append({"id": "sc_outro", "t": seg["outro"]["s"], "box": "box_outro", "from": {"opacity": 0, "scale": 0.94}, "to": {"opacity": 1, "scale": 1}})
    out = TEMPLATE.read_text()
    for k, v in {"{{TITLE}}": H.escape(ep.get("title", "Course test")), "{{DUR}}": str(tl["total"]),
                 "{{BODY}}": "\n".join("        " + x for x in body),
                 "{{BEATS}}": json.dumps(b["beats"]), "{{SCENES}}": json.dumps(scenes)}.items():
        out = out.replace(k, v)
    return out
