#!/usr/bin/env python3
"""Write the Video Library dashboard's data files from the catalogue and the styles.

    python3 tools/dashboard_data.py OUT_DIR

Writes OUT_DIR/catalog.json (one row per video, with its style's name, a "made with" line and its YouTube link)
and OUT_DIR/styles.json (one row per style, with its preview from catalog/style_previews.json). They are uploaded to the dashboard as its "catalog" and "styles"
sources. No network, no keys.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def made_with_text(row):
    parts = []
    for m in row.get("made_with") or []:
        if isinstance(m, dict):
            bit = m.get("model") or m.get("name") or ""
            if m.get("seconds"):
                bit += f" {m['seconds']} s"
            if m.get("usd") is not None:
                bit += f" ${m['usd']:.2f}"
            parts.append(bit.strip())
        else:
            parts.append(str(m))
    return "; ".join(p for p in parts if p) or "not recorded"


def build(root=ROOT):
    styles = json.loads((root / "catalog/styles.json").read_text(encoding="utf-8"))["styles"]
    names = {s["id"]: s["name"] for s in styles}
    prev_file = root / "catalog/style_previews.json"
    previews = json.loads(prev_file.read_text(encoding="utf-8"))["previews"] if prev_file.exists() else {}
    catalog = []
    for line in (root / "catalog/videos.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        r["style_name"] = names.get(r["style"], r["style"])
        r["made_with_text"] = made_with_text(r)
        r["youtube_url"] = f"https://www.youtube.com/watch?v={r['youtube_id']}" if r.get("youtube_id") else None
        r.pop("made_with", None)
        catalog.append(r)
    style_rows = [{
        "id": s["id"], "name": s["name"], "status": s["status"], "what": s["what"],
        "scenes": " → ".join(s.get("scenes") or []), "length": s.get("length") or "",
        "formats": ", ".join(s.get("formats") or []), "languages": ", ".join(s.get("languages") or []),
        "engine": s.get("engine") or "", "cost": s.get("cost") or "",
        "examples": " ".join(s.get("examples") or []), "order": i,
        "preview_image": previews.get(s["id"], {}).get("image") or "",
        "preview_video": previews.get(s["id"], {}).get("video") or "",
        "preview_youtube": previews.get(s["id"], {}).get("youtube") or "",
        "preview_caption": previews.get(s["id"], {}).get("caption") or "",
    } for i, s in enumerate(styles)]
    return catalog, style_rows


def main(argv):
    out = Path(argv[1] if len(argv) > 1 else "dashboard-data")
    out.mkdir(parents=True, exist_ok=True)
    catalog, style_rows = build()
    (out / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
    (out / "styles.json").write_text(json.dumps(style_rows, ensure_ascii=False), encoding="utf-8")
    print(f"{len(catalog)} videos, {len(style_rows)} styles -> {out}")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
