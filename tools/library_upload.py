#!/usr/bin/env python3
"""Upload the clip library to R2, once: each unique clip to library/<clip id>.<ext>, its contact sheet to
library/sheets/<clip id>.jpg (bucket video-factory-clips, private).

Runs on the Mac, because the clips are on the Simmonds BK drive. It can be stopped and started again at any time:
it first lists what R2 already holds and sends only the rest. Useful clips go first (James, source footage, AI clips,
drive footage), finished films last. No key or link is ever printed.

  python3 tools/library_upload.py --dry-run      # what would be sent, and which clips are not on disk
  python3 tools/library_upload.py                # send everything that R2 does not have yet
  python3 tools/library_upload.py --kind james-oton --kind ai-generated
  python3 tools/library_upload.py --ids-from requests/library-cards/drafts/sample-10.json   # just these clips
  python3 tools/library_upload.py --check        # compare R2 with the manifest, send nothing

Defaults: manifest ~/apps/englisch-lehrer/videos/_index/manifest.jsonl, clips under ~/apps/englisch-lehrer/videos/.
Keys as tools/r2.py reads them: the environment, else ~/apps/video-generator/.env.local.
A report goes to library/upload-report.json (ids and counts only)."""
import argparse, datetime, json, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
VIDEOS = Path.home() / "apps/englisch-lehrer/videos"

# Most useful first, so a stopped upload has already sent what films need most.
KIND_ORDER = ["james-oton", "james-oton-derived", "james-2020-proxy", "source-footage", "ai-generated", "stock",
              "screen-capture", "drive-footage", "other", "legacy-cut", "archive", "intermediate", "final-film"]
TYPES = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
         ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


def clip_key(row):
    ext = Path(row["path"]).suffix.lower() or ".mp4"
    return f"library/{row['id']}{ext}"


def sheet_key(clip_id):
    return f"library/sheets/{clip_id}.jpg"


def kind_rank(kind):
    return KIND_ORDER.index(kind) if kind in KIND_ORDER else KIND_ORDER.index("final-film") - 0.5


def load(manifest):
    return [json.loads(line) for line in Path(manifest).read_text().splitlines() if line.strip()]


def find_source(row, roots):
    """The canonical copy, else the first other copy that is on disk, looking in each root in turn."""
    roots = [roots] if isinstance(roots, (str, Path)) else roots
    for root in roots:
        for rel in [row["path"], *row.get("paths", [])]:
            f = Path(root) / rel
            if f.is_file():
                return f
    return None


def plan(rows, have, root, sheets_dir=None, kinds=None, ids=None):
    """(jobs, missing): jobs are (key, file, content type, bytes) for what R2 lacks, most useful first."""
    rows = sorted((r for r in rows if (not kinds or r["kind"] in kinds) and (not ids or r["id"] in ids)),
                  key=lambda r: (kind_rank(r["kind"]), r["bytes"]))
    jobs, missing = [], []
    for r in rows:
        key = clip_key(r)
        if key not in have:
            src = find_source(r, root)
            if src is None:
                missing.append(r["id"])
            else:
                jobs.append((key, src, TYPES.get(src.suffix.lower(), "application/octet-stream"), src.stat().st_size))
        if sheets_dir:
            sheet = Path(sheets_dir) / f"{r['id']}.jpg"
            if sheet.is_file() and sheet_key(r["id"]) not in have:
                jobs.append((sheet_key(r["id"]), sheet, "image/jpeg", sheet.stat().st_size))
    return jobs, missing


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", default=str(VIDEOS / "_index/manifest.jsonl"))
    ap.add_argument("--root", action="append", help="folder the manifest paths are relative to; repeat to look in "
                    "more places, e.g. a copy of the offload on another drive (default: ~/apps/englisch-lehrer/videos)")
    ap.add_argument("--sheets", default=None, help="contact sheets folder (default: <manifest folder>/cache/sheets)")
    ap.add_argument("--kind", action="append", help="only these kinds (repeatable)")
    ap.add_argument("--ids-from", help="a request file with a \"clips\" list: send only those clips")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--report", default=str(REPO / "library/upload-report.json"))
    a = ap.parse_args(argv)

    sys.path.insert(0, str(HERE))
    import r2

    rows = load(a.manifest)
    sheets = a.sheets or str(Path(a.manifest).parent / "cache/sheets")
    have = set(r2.list_keys("library"))
    ids = set(json.loads(Path(a.ids_from).read_text())["clips"]) if a.ids_from else None
    jobs, missing = plan(rows, have, a.root or [str(VIDEOS)], sheets, set(a.kind) if a.kind else None, ids)
    clips_in_r2 = sum(clip_key(r) in have for r in rows)
    total = sum(j[3] for j in jobs)
    print(f"manifest {len(rows)} clips | already in R2: {clips_in_r2} clips | to send: {len(jobs)} files, "
          f"{total / 1e9:.2f} GB | not on disk: {len(missing)}", flush=True)
    if missing:
        print("not on disk (is the Simmonds BK drive connected?):", " ".join(missing[:20]), "..." if len(missing) > 20 else "", flush=True)
    if a.dry_run or a.check:
        return 0 if not (a.check and (jobs or missing)) else 1

    sent, failed, lock = [], [], threading.Lock()
    done_bytes, t0 = 0, time.time()

    def send(job):
        key, src, ctype, size = job
        for attempt in (1, 2):
            try:
                r2.put(key, src, ctype)
                return job, None
            except SystemExit as e:          # r2._curl stops with a message that holds no link
                err = str(e)
                time.sleep(5 * attempt)
        return job, err

    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for fut in as_completed([pool.submit(send, j) for j in jobs]):
            (key, src, ctype, size), err = fut.result()
            with lock:
                if err:
                    failed.append(key)
                    print(f"FAILED {key}: {err}", flush=True)
                else:
                    sent.append(key)
                    done_bytes += size
                    rate = done_bytes / max(time.time() - t0, 1) / 1e6
                    left = (total - done_bytes) / 1e6 / max(rate, 0.01) / 60
                    print(f"{len(sent)}/{len(jobs)} {key} {size / 1e6:.0f} MB | {done_bytes / 1e9:.2f} of "
                          f"{total / 1e9:.2f} GB | {rate:.1f} MB/s | about {left:.0f} min left", flush=True)

    have |= set(sent)
    report = {"at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
              "manifest_clips": len(rows), "clips_in_r2": sum(clip_key(r) in have for r in rows),
              "sheets_in_r2": sum(k.startswith("library/sheets/") for k in have),
              "sent_now": len(sent), "failed": failed, "not_on_disk": missing}
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    Path(a.report).write_text(json.dumps(report, indent=1) + "\n")
    print(f"done: {report['clips_in_r2']} of {len(rows)} clips in R2, {len(failed)} failed, {len(missing)} not on disk",
          flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
