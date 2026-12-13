#!/usr/bin/env python3
"""Write library/clips.jsonl: one line per unique library clip, as the cloud sees it (no Mac paths needed).

Read from the clip manifest on the Mac (englisch-lehrer/videos/_index/manifest.jsonl). Each line keeps what the
manifest knows (kind, length, size, James's O-Ton facts, captions) and adds where the clip lives in R2:
`r2` (library/<id>.<ext>) and `sheet` (library/sheets/<id>.jpg, when the clip has a contact sheet).

  python3 tools/library_index.py <manifest.jsonl> [--sheets <folder of <id>.jpg>]"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from library_upload import clip_key, kind_rank, load, sheet_key  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "library/clips.jsonl"
FIRST = ["id", "kind", "r2", "sheet", "duration", "bytes", "width", "height", "aspect", "fps", "codec", "has_audio",
         "language", "register", "verbatim_text", "topic_tags", "ki_only", "james_on_camera_fraction", "page_fit",
         "status", "catalogue_id", "generator", "visual", "source_path", "copies", "projects"]


def card(row, sheet_ids):
    out = {k: v for k, v in row.items() if k not in ("path", "paths")}
    out["r2"] = clip_key(row)
    out["sheet"] = sheet_key(row["id"]) if row["id"] in sheet_ids else None
    out["source_path"] = row["path"]
    order = {k: i for i, k in enumerate(FIRST)}
    return dict(sorted(out.items(), key=lambda kv: order.get(kv[0], len(FIRST))))


def build(rows, sheet_ids=()):
    sheet_ids = set(sheet_ids)
    rows = sorted(rows, key=lambda r: (kind_rank(r["kind"]), r["id"]))
    return [card(r, sheet_ids) for r in rows]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest")
    ap.add_argument("--sheets")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    sheets = {p.stem for p in Path(a.sheets).glob("*.jpg")} if a.sheets else set()
    cards = build(load(a.manifest), sheets)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cards))
    print(f"wrote {len(cards)} clips to {a.out}")
