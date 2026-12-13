"""The clip library tools: R2 names, upload order and resume, and the cloud clip list."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import library_index  # noqa: E402
import library_upload as lu  # noqa: E402


def row(i, kind, path, paths=(), size=10):
    return {"id": i, "kind": kind, "path": path, "paths": [path, *paths], "bytes": size, "duration": 5.0}


def test_keys_keep_the_extension_in_lower_case():
    assert lu.clip_key(row("a1", "stock", "x/Clip.MOV")) == "library/a1.mov"
    assert lu.clip_key(row("a2", "stock", "x/clip.mp4")) == "library/a2.mp4"
    assert lu.sheet_key("a1") == "library/sheets/a1.jpg"


def test_plan_sends_useful_clips_first_and_skips_what_r2_has(tmp_path):
    for name in ("film.mp4", "james.mp4", "ai.webm", "copy/broll.mov"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(b"x" * 7)
    (tmp_path / "sheets").mkdir()
    (tmp_path / "sheets/j.jpg").write_bytes(b"jpg")
    rows = [row("f", "final-film", "film.mp4"), row("j", "james-oton", "james.mp4"),
            row("a", "ai-generated", "ai.webm"), row("b", "drive-footage", "gone/broll.mov", ["copy/broll.mov"]),
            row("m", "other", "missing.mp4")]
    jobs, missing = lu.plan(rows, {"library/a.webm"}, tmp_path, tmp_path / "sheets")
    keys = [j[0] for j in jobs]
    assert keys == ["library/j.mp4", "library/sheets/j.jpg", "library/b.mov", "library/f.mp4"]
    assert missing == ["m"]
    assert jobs[2][1] == tmp_path / "copy/broll.mov"          # falls back to another copy on disk
    assert jobs[0][2] == "video/mp4" and jobs[2][2] == "video/quicktime"


def test_plan_can_take_only_some_kinds(tmp_path):
    (tmp_path / "a.mp4").write_bytes(b"x")
    (tmp_path / "b.mp4").write_bytes(b"x")
    rows = [row("a", "stock", "a.mp4"), row("b", "final-film", "b.mp4")]
    jobs, _ = lu.plan(rows, set(), tmp_path, None, {"stock"})
    assert [j[0] for j in jobs] == ["library/a.mp4"]


def test_upload_resumes_and_reports(tmp_path, monkeypatch):
    for n in ("a.mp4", "b.mp4"):
        (tmp_path / n).write_bytes(b"x" * 3)
    manifest = tmp_path / "manifest.jsonl"
    manifest.write_text("".join(json.dumps(r) + "\n" for r in [row("a", "stock", "a.mp4"), row("b", "stock", "b.mp4")]))
    stored = {"library/a.mp4"}
    sent = []

    class FakeR2:
        @staticmethod
        def list_keys(prefix):
            return sorted(stored)

        @staticmethod
        def put(key, file, content_type):
            sent.append((key, Path(file).name, content_type))
            stored.add(key)

    monkeypatch.setitem(sys.modules, "r2", FakeR2)
    report = tmp_path / "report.json"
    assert lu.main(["--manifest", str(manifest), "--root", str(tmp_path), "--report", str(report)]) == 0
    assert sent == [("library/b.mp4", "b.mp4", "video/mp4")]
    rep = json.loads(report.read_text())
    assert rep["clips_in_r2"] == 2 and rep["sent_now"] == 1 and rep["failed"] == []
    sent.clear()
    assert lu.main(["--manifest", str(manifest), "--root", str(tmp_path), "--report", str(report)]) == 0
    assert sent == []                                          # second run sends nothing


def test_clip_list_has_r2_names_and_no_mac_copies():
    rows = [row("j", "james-oton", "a/j.mp4", ["b/j.mp4"]), row("f", "final-film", "f.MOV")]
    cards = library_index.build(rows, {"j"})
    assert [c["id"] for c in cards] == ["j", "f"]
    assert cards[0]["r2"] == "library/j.mp4" and cards[0]["sheet"] == "library/sheets/j.jpg"
    assert cards[1]["sheet"] is None and cards[1]["r2"] == "library/f.mov"
    assert "paths" not in cards[0] and cards[0]["source_path"] == "a/j.mp4"


def test_committed_clip_list_matches_the_upload_names():
    path = Path(__file__).resolve().parents[1] / "library/clips.jsonl"
    cards = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(cards) == len({c["id"] for c in cards}) > 1000
    assert all(c["r2"] == lu.clip_key({"id": c["id"], "path": c["source_path"]}) for c in cards)


def test_plan_can_take_only_named_clips(tmp_path):
    for n in ("a.mp4", "b.mp4", "c.mp4"):
        (tmp_path / n).write_bytes(b"x")
    rows = [row("a", "stock", "a.mp4"), row("b", "final-film", "b.mp4"), row("c", "stock", "c.mp4")]
    jobs, _ = lu.plan(rows, set(), tmp_path, None, None, {"b", "c"})
    assert [j[0] for j in jobs] == ["library/c.mp4", "library/b.mp4"]


def test_sources_can_come_from_several_roots(tmp_path):
    (tmp_path / "mac/local").mkdir(parents=True)
    (tmp_path / "backup/drive").mkdir(parents=True)
    (tmp_path / "mac/local/a.mp4").write_bytes(b"x")
    (tmp_path / "backup/drive/b.mp4").write_bytes(b"x")
    roots = [tmp_path / "mac", tmp_path / "backup"]
    assert lu.find_source(row("a", "stock", "local/a.mp4"), roots) == tmp_path / "mac/local/a.mp4"
    assert lu.find_source(row("b", "stock", "drive/b.mp4"), roots) == tmp_path / "backup/drive/b.mp4"
    assert lu.find_source(row("c", "stock", "drive/c.mp4"), roots) is None


def test_progress_bar_reads_the_log():
    import library_progress as lp
    log = ("manifest 1202 clips | already in R2: 10 clips | to send: 1560 files, 32.50 GB | not on disk: 0\n"
           "1/1560 library/a.mp4 5 MB | 0.01 of 32.50 GB | 4.0 MB/s | about 135 min left\n"
           "FAILED library/x.mp4: r2: curl failed (22)\n"
           "400/1560 library/b.mp4 9 MB | 8.12 of 32.50 GB | 11.3 MB/s | about 36 min left\n")
    line, finished = lp.status(log)
    assert not finished and "25%" in line and "8.1 of 32.5 GB" in line and "400/1560" in line
    assert "about 36 min left" in line and "1 failed" in line
    line, finished = lp.status(log + "done: 1202 of 1202 clips in R2, 1 failed, 0 not on disk\n")
    assert finished and "100%" in line and "1202 of 1202" in line
    assert lp.status("")[0].startswith("waiting")
    assert lp.bar(0.5, 10) == "█████░░░░░"
