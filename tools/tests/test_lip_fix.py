"""lip_fix: Sync 3 on the sung close-ups of a finished film, everything else kept frame for frame."""
import json, subprocess, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lip_fix as lf  # noqa: E402
import motion_film as mf  # noqa: E402
from test_motion_film import FakeR2, colour_clip  # noqa: E402


def film_of(path, parts, size="864x480"):
    """A film of coloured shots [(colour, seconds)] with a tone under it."""
    clips = [colour_clip(path.with_name(f"{path.stem}-{i}.mp4"), s, c, size) for i, (c, s) in enumerate(parts)]
    lst = path.with_name(path.stem + ".txt")
    lst.write_text("".join(f"file '{c}'\n" for c in clips))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "libx264",
                    "-c:a", "aac", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def colour_at(film, t):
    return tuple(subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", str(film), "-frames:v", "1",
                                 "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("MOTION_REPORTS", str(tmp_path / "reports"))
    monkeypatch.delenv("PIKA_API_KEY", raising=False)
    r2 = FakeR2(tmp_path / "r2")
    film = film_of(tmp_path / "part.mp4", [("red", 3), ("blue", 4.5), ("green", 2.5)])
    r2.put("work/p/film-480p.mp4", film)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=40", "-ac", "2",
                    str(tmp_path / "vocal.mp3")], check=True)
    r2.put("song/vocal.mp3", tmp_path / "vocal.mp3")
    colour_clip(tmp_path / "ref.mp4", 2, "gray")
    r2.put("refs/ref.mp4", tmp_path / "ref.mp4")
    base = tmp_path / "base.json"
    base.write_text(json.dumps({"r2": {"film": "work/p/film-480p.mp4"}, "spent_usd": 1.29,
                                "costs": [{"what": "pika-h3-flex: shot2", "usd": 1.29}],
                                "made_with": {"video": "pika/pika-h3-flex/reference-to-video on pika 480p"}}))
    req = {"kind": "lip-fix", "slug": "p-lips", "base_report": str(base), "out_r2": "work/p-lips/", "cap_usd": 1.2,
           "vocal": {"r2": "song/vocal.mp3", "start": 15.0},
           "lipsync": {"model": "sync/sync-3/avatar", "price_key": "pika-sync-3"},
           "astra": {"check": True},
           "references": [{"id": "theo", "defines": "Theo", "source": {"r2_frame": "refs/ref.mp4", "at": 1.0}}],
           "fix": [{"shot": "S2", "from": 3.0, "to": 7.5, "text": "la la la", "frame": "close tracking shot"}]}
    path = tmp_path / "req.json"; path.write_text(json.dumps(req))
    return tmp_path, r2, path


def test_dry_run_prices_sync_3_and_the_check_and_pays_nothing(setup):
    tmp, r2, req = setup
    rep = lf.run(req, tmp / "out", dry_run=True, r2mod=r2, astra=lambda *a: pytest.fail("no check"),
                 lip_maker=lambda *a: pytest.fail("no sync"), balance=lambda: {"pika": 4.0})
    assert rep["estimate_usd"]["total"] == pytest.approx(5 * 0.1397 + mf.ASTRA_SHOT_CHECK_USD, abs=0.01)
    assert rep["fix_spent_usd"] == 0 and rep["spent_usd"] == pytest.approx(1.29) and rep["balances_usd"] == {"pika": 4.0}


def test_only_the_sung_shot_is_synced_and_put_back_on_its_frames(setup):
    tmp, r2, req = setup
    synced, checked = [], []

    def lips(clip, voice):
        synced.append((round(mf.seconds_of(clip), 2), round(mf.seconds_of(voice), 2)))
        return colour_clip(tmp / "sync.mp4", mf.seconds_of(clip), "white", "640x360").as_uri()

    def astra(video, images, text, schema, name, model):
        checked.append(text)
        return {"lips": 4, "lips_notes": "", "words_heard": "la la la", "follows_shot": 4, "looks_like_reference": 4,
                "looks_real": 4, "text_or_logos": "none", "problems": [], "good_enough": True}, {}, 0.15

    rep = lf.run(req, tmp / "out", r2mod=r2, astra=astra, lip_maker=lips, balance=lambda: {"pika": 4.0})
    assert synced == [(4.5, 4.5)] and len(checked) == 1 and '"la la la"' in checked[0]
    assert rep["fix_spent_usd"] == pytest.approx(0.15) and rep["spent_usd"] == pytest.approx(1.44)
    assert rep["shot_checks"]["S2"]["used"] == "sync" and rep["shot_checks"]["S2"]["passed"] is True
    assert "Sync 3 lips (S2)" in rep["made_with"]["video"]
    film = r2._p(rep["r2"]["film"])
    assert abs(mf.seconds_of(film) - 10.0) < 0.1 and mf.frame_size(film) == (864, 480)
    r, g, b = colour_at(film, 2.9); assert r > 200 and g < 60          # S1 as it was (red), to its last frame
    assert min(colour_at(film, 3.05)) > 200 and min(colour_at(film, 7.45)) > 200   # S2: the synced take (white)
    r, g, b = colour_at(film, 7.55); assert g > 100 and r < 60          # S3 as it was (green)
    streams = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(film)],
                             capture_output=True, text=True).stdout.split()
    assert streams == ["video", "audio"]


def test_over_the_cap_or_short_balance_pays_nothing(setup):
    tmp, r2, req = setup
    with pytest.raises(SystemExit, match="balance"):
        lf.run(req, tmp / "out", r2mod=r2, lip_maker=lambda *a: pytest.fail("no sync"), balance=lambda: {"pika": 0.5})
    data = json.loads(req.read_text()); data["cap_usd"] = 0.5; req.write_text(json.dumps(data))
    with pytest.raises(SystemExit, match="over the cap"):
        lf.run(req, tmp / "out2", r2mod=r2, lip_maker=lambda *a: pytest.fail("no sync"), balance=lambda: {"pika": 9.0})


def test_find_cut_snaps_to_the_films_own_cut(tmp_path):
    film = film_of(tmp_path / "f.mp4", [("red", 2.5), ("blue", 2.5)], "320x180")
    assert lf.find_cut(film, 2.2) == pytest.approx(2.5, abs=0.05)
    assert lf.find_cut(film, 4.2, window=0.5) == 4.2      # no cut near: the asked time stays


def test_a_dry_run_finds_the_films_own_cut_for_a_one_clip_part(setup):
    tmp, r2, req = setup
    data = json.loads(req.read_text()); data["fix"][0].update({"from": 3.4, "snap_to_cut": True}); req.write_text(json.dumps(data))
    rep = lf.run(req, tmp / "out", dry_run=True, r2mod=r2, lip_maker=lambda *a: pytest.fail("no sync"),
                 balance=lambda: {"pika": 4.0})
    cs = rep["cut_search"]["S2"]
    assert cs["used"][0] == pytest.approx(3.0, abs=0.05) and cs["used"][1] == pytest.approx(7.5, abs=0.05)
    assert cs["scores_near_from"][0][1] > 0.2 and "film's own cuts" in rep["problems"][0]
