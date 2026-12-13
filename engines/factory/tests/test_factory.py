"""Factory helpers that run without the Mac: upload links for the object store, joining chapters into one film."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import r2  # noqa: E402


def test_presigned_link_matches_the_worked_example_in_the_aws_signature_v4_docs():
    """So the server can upload with a plain curl PUT and never holds the store's keys."""
    url = r2.presign("GET", "examplebucket.s3.amazonaws.com", "/test.txt", "AKIAIOSFODNN7EXAMPLE",
                     "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", region="us-east-1", amzdate="20130524T000000Z", expires=86400)
    assert url.startswith("https://examplebucket.s3.amazonaws.com/test.txt?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential="
                          "AKIAIOSFODNN7EXAMPLE%2F20130524%2Fus-east-1%2Fs3%2Faws4_request&X-Amz-Date=20130524T000000Z"
                          "&X-Amz-Expires=86400&X-Amz-SignedHeaders=host&X-Amz-Signature=")
    assert url.endswith("X-Amz-Signature=aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404")


def test_a_film_is_joined_from_the_chapter_renders_in_the_order_given_and_refuses_a_missing_chapter(tmp_path, monkeypatch):
    """One film per language: the chapters' unmastered renders, in order; a hole in the film is an error, not a shorter film."""
    import json
    import pytest
    import film_join
    for n in (1, 2):
        d = tmp_path / f"ch{n}"; (d / "renders").mkdir(parents=True)
        (d / "episode.json").write_text(json.dumps({"slug": f"fc-de-{n}"}))
    (tmp_path / "ch1" / "renders" / "fc-de-1.mp4").write_bytes(b"x")
    with pytest.raises(SystemExit, match="ch2"):
        film_join.chapter_renders([tmp_path / "ch1", tmp_path / "ch2"])
    (tmp_path / "ch2" / "renders" / "fc-de-2.mp4").write_bytes(b"x")
    files = film_join.chapter_renders([tmp_path / "ch2", tmp_path / "ch1"])
    assert [f.name for f in files] == ["fc-de-2.mp4", "fc-de-1.mp4"]
    monkeypatch.chdir(tmp_path)                           # ffmpeg reads list entries relative to the list file, not the cwd
    assert all(f.is_absolute() for f in film_join.chapter_renders(["ch1", "ch2"]))
    assert film_join.concat_list(files) == f"file '{files[0]}'\nfile '{files[1]}'\n"


def test_chapters_are_built_in_film_order_with_the_longer_scene_of_each_pair_first():
    """One Pika scene serves both languages of a chapter, so the language whose scene runs longer must buy it."""
    import job_plan
    scenes = {"de/ch1": 6.5, "en/ch1": 6.7, "de/ch2": 7.7, "en/ch2": 7.4, "de/ch10": 8.1, "en/ch10": 8.6, "de/ch3": 6.3, "en/ch3": 7.2}
    assert job_plan.order(scenes) == ["en/ch1", "de/ch1", "de/ch2", "en/ch2", "en/ch3", "de/ch3", "en/ch10", "de/ch10"]


def test_rekey_points_a_passed_presenter_clip_at_the_recut_audio_and_leaves_failed_ones_alone(tmp_path):
    """After a clean-up fix that changes the wav bytes but no timing, the paid clips still fit: no second purchase."""
    import hashlib, json
    import rekey_atmee
    a = tmp_path / "assets"; a.mkdir()
    for seg, passed in (("intro", True), ("outro", False)):
        (a / f"{seg}.wav").write_bytes(f"recut {seg}".encode()); (a / f"atmee-{seg}.mp4").write_bytes(b"clip")
        (a / f"atmee-{seg}.json").write_text(json.dumps({"audio": "old", "tries": 1, "passed": passed, "share": 0.8}))
    assert rekey_atmee.rekey(tmp_path) == ["intro"]
    meta = lambda seg: json.loads((a / f"atmee-{seg}.json").read_text())
    assert meta("intro")["audio"] == hashlib.sha256(b"recut intro").hexdigest()[:16] and meta("intro")["rekeyed_from"] == "old"
    assert meta("outro")["audio"] == "old"
    assert rekey_atmee.rekey(tmp_path) == []            # nothing left to do on a second run
