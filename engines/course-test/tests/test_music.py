import json, subprocess
import build


def test_music_reuses_the_approved_mureka_bed_without_any_api_call(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "timeline.json").write_text(json.dumps({"total": 10.0}))
    monkeypatch.setattr(build, "curl_json", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no API call expected")))
    build.step_music(tmp_path, {"slug": "x"})
    out = tmp_path / "assets" / "bgm" / "track.wav"
    d = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)]))
    assert abs(d - 14.0) < 0.1                       # total + 4 s of the Mureka track, never Lyria
