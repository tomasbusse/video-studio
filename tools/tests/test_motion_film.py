"""motion_film.py without the network: a fake R2, a fake Astra and a fake HappyWan (a local file)."""
import json, shutil, subprocess, sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import motion_film as mf  # noqa: E402

REQUEST = TOOLS.parent / "requests/motion-film/mtg-ep01-cold-open.json"


class FakeR2:
    def __init__(self, root):
        self.root = Path(root); self.root.mkdir(parents=True, exist_ok=True)

    def _p(self, key):
        return self.root / key

    def put(self, key, file, content_type="application/octet-stream"):
        self._p(key).parent.mkdir(parents=True, exist_ok=True); shutil.copy(file, self._p(key))

    def get(self, key, file):
        shutil.copy(self._p(key), file)

    def exists(self, key):
        return self._p(key).exists()

    def list_keys(self, prefix):
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*") if p.is_file())


def colour_clip(path, seconds=3, colour="orange", size="320x180"):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"color=c={colour}:s={size}:d={seconds}:r=24", "-f", "lavfi", "-i", f"sine=d={seconds}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)
    return path


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("MOTION_REPORTS", str(tmp_path / "reports"))
    monkeypatch.delenv("WAVESPEED_API_KEY", raising=False)
    monkeypatch.delenv("PIKA_API_KEY", raising=False)
    r2 = FakeR2(tmp_path / "r2")
    colour_clip(tmp_path / "ep01.mp4", 4, "gray")
    r2.put("films/mind-the-gap-ep01/final.mp4", tmp_path / "ep01.mp4")
    req = json.loads(REQUEST.read_text())
    req.update(dry_run=False, guide={"width": 160, "height": 90, "fps": 6})
    req["references"] = [
        {"id": "lena", "defines": "Lena", "source": {"r2_frame": "films/mind-the-gap-ep01/final.mp4", "at": 1.0, "crop": "100:100:10:10"}},
        {"id": "station", "defines": "the station", "source": {"r2_frame": "films/mind-the-gap-ep01/final.mp4", "at": 2.0}}]
    path = tmp_path / "req.json"; path.write_text(json.dumps(req))
    return tmp_path, r2, path


def fake_astra(calls):
    def astra(video, images, text, schema, name, model):
        calls.append(name)
        assert Path(video).exists() and len(images) == 2
        if name == "happywan_prompt":
            return {"prompt": "Video 1 gives the cuts. Image 1 is Lena. Image 2 is the station.", "guide_reading": [],
                    "risks": []}, {"input_tokens": 1000, "output_tokens": 100}, 0.012
        return {"shots": [], "character_consistency": 4, "follows_guide": 4, "looks_real": 3, "sound": "rain",
                "text_or_logos": "none", "overall": 4, "good_enough_for_a_paying_learner": False, "fix_first": [],
                "summary": "Fine."}, {"input_tokens": 2000, "output_tokens": 200}, 0.02
    return astra


def test_dry_run_pays_nothing_and_finds_keys(setup):
    tmp, r2, req = setup
    calls = []
    rep = mf.run(req, tmp / "out", dry_run=True, r2mod=r2, astra=fake_astra(calls),
                 video_maker=lambda *a: pytest.fail("no film in a dry run"))
    assert calls == [] and rep["costs"] == [] and rep["spent_usd"] == 0
    assert "films/mind-the-gap-ep01/final.mp4" in rep["found_in_r2"]
    assert rep["guide"]["seconds"] == pytest.approx(15, abs=0.2) and len(rep["guide"]["shots"]) == 4
    assert rep["estimate_usd"]["video"] == pytest.approx(30 * mf.video_price_per_second("happywan-pika", "480p"))
    assert r2.exists("work/mtg-ep01-cold-open-motion/guide.mp4")


def test_full_run_uses_astras_prompt_and_reviews(setup):
    tmp, r2, req = setup
    calls, seen = [], {}
    film = colour_clip(tmp / "film.mp4", 15, "green", "854x480")

    def maker(guide, images, prompt, duration):
        seen.update(prompt=prompt, duration=duration)
        return film.as_uri()

    rep = mf.run(req, tmp / "out", r2mod=r2, astra=fake_astra(calls), video_maker=maker, balance=lambda: {"pika": 9.0, "wavespeed": 9.0})
    assert calls == ["happywan_prompt", "film_review"]
    assert seen == {"prompt": "Video 1 gives the cuts. Image 1 is Lena. Image 2 is the station.", "duration": 15}
    assert rep["spent_usd"] == pytest.approx(0.032)
    assert rep["astra_review"]["overall"] == 4
    assert r2.exists("work/mtg-ep01-cold-open-motion/guide-vs-film.mp4")
    assert r2.exists("work/mtg-ep01-cold-open-motion/refs/ref-lena.jpg")
    ledger = (tmp / "reports/ledger.jsonl").read_text().splitlines()
    assert len(ledger) == 2


def test_balance_too_low_stops_before_paying(setup):
    tmp, r2, req = setup
    calls = []
    with pytest.raises(SystemExit, match="top up"):
        mf.run(req, tmp / "out", r2mod=r2, astra=fake_astra(calls), video_maker=lambda *a: pytest.fail("paid"),
               balance=lambda: {"pika": 0.05, "wavespeed": 0.05})
    assert calls == []


def test_prompt_guard_and_estimate():
    assert mf.prompt_is_usable("Video 1 ... Image 1 ... Image 2", 2)
    assert not mf.prompt_is_usable("Video 1 ... Image 1", 2)
    assert not mf.prompt_is_usable("Image 1 Image 2", 2)
    assert mf.video_estimate(15, 15.0, "happywan-wavespeed", "480p") == pytest.approx(1.425)
    assert mf.video_estimate(40, 40.2, "happywan-wavespeed", "480p") == pytest.approx((40 + 41) * 0.0475)
    assert mf.video_estimate(45, 60, "happywan-wavespeed", "480p") == pytest.approx((45 + 45) * 0.0475)
    assert mf.video_estimate(15, 15.0, "happywan-pika", "480p") == pytest.approx(1.5)
