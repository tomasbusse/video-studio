"""The moving-singer test prices from models.json, keeps to the cap, never pays twice, and survives a failed way."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import singer_test as st  # noqa: E402

REQUEST = ROOT / "requests/singer-test/morning-hook.json"
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def test_parts_cut_at_the_word_gap_and_fit_the_lipsync_limit():
    assert st.parts(15.0, [8.3]) == [(0.0, 8.3), (8.3, 15.0)]
    assert st.parts(8.0, None) == [(0.0, 8.0)]
    for a, b in st.parts(15.0, [8.3]):
        assert 2 <= b - a <= 10


def test_estimates_come_from_models_json():
    assert st.estimate({"kind": "omnihuman"}, 15.0) == pytest.approx(15 * 0.105)
    assert st.estimate({"kind": "magi"}, 15.0) == pytest.approx(15 * 0.08)
    # 15 s of HappyWan at 720p, plus two lip-sync pieces of 8.3 and 6.7 s, each billed as 10 s
    assert st.estimate({"kind": "moving-shot-lipsync", "split_at": [8.3]}, 15.0) == pytest.approx(1.5 + 20 * 0.014)


def test_the_request_names_known_ways_and_stays_small():
    req = json.loads(REQUEST.read_text())
    assert req["cap_usd"] <= 10
    assert {r["kind"] for r in req["routes"]} <= set(st.MAKERS)
    total = sum(st.estimate(r, 15.0) for r in req["routes"]) + st.ASTRA_EST_PER_CLIP * (len(req["routes"]) + 1)
    assert total <= req["cap_usd"]
    assert len({r["id"] for r in req["routes"]}) == len(req["routes"])


class FakeR2:
    def __init__(self, files):
        self.store = dict(files)

    def get(self, key, path):
        Path(path).write_bytes(self.store[key])

    def put(self, key, path, content_type=None):
        self.store[key] = Path(path).read_bytes()

    def exists(self, key):
        return key in self.store

    def _link(self, method, key):
        return "https://example.invalid/" + key


def _media(tmp):
    def run(*a):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *a], check=True)
    run("-f", "lavfi", "-i", "sine=frequency=440:duration=6", "-ar", "48000", str(tmp / "a.wav"))
    run("-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=6", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        str(tmp / "v.mp4"))
    run("-f", "lavfi", "-i", "color=c=gray:size=640x360", "-frames:v", "1", str(tmp / "s.jpg"))
    return {
        "in/singer.jpg": (tmp / "s.jpg").read_bytes(), "in/vocal.wav": (tmp / "a.wav").read_bytes(),
        "in/mix.wav": (tmp / "a.wav").read_bytes(), "in/before.mp4": (tmp / "v.mp4").read_bytes(),
        "in/meta.json": json.dumps({"words": "la la la"}).encode(),
    }, tmp / "v.mp4"


def _request(tmp, cap, kinds=("omnihuman", "magi")):
    req = {"slug": "t", "cap_usd": cap, "inputs": "in",
           "routes": [{"id": k, "label": k.upper(), "kind": k, "prompt": "sing"} for k in kinds]}
    p = tmp / "req.json"
    p.write_text(json.dumps(req))
    return p


@needs_ffmpeg
def test_run_makes_a_reel_skips_over_cap_and_never_pays_twice(tmp_path):
    files, video = _media(tmp_path)
    r2 = FakeR2(files)
    calls = []

    def maker(route, ctx, state):
        calls.append(route["id"])
        if route["id"] == "magi":
            raise RuntimeError("provider said no")
        return video

    def scorer(path, label):
        return ({"lip_sync": 3, "movement": 3, "camera": 3, "likeness": 4, "overall": 3, "glitches": [],
                 "best_seconds": {"start": 0, "end": 3}, "verdict": "ok"}, {"input_tokens": 10}, 0.01)

    makers = {"omnihuman": maker, "magi": maker}
    rep = st.run(_request(tmp_path, cap=10), tmp_path / "out", r2mod=r2, makers=makers, scorer=scorer)
    assert calls == ["omnihuman", "magi"]
    assert rep["routes"][0]["status"] == "made" and rep["routes"][1]["status"].startswith("failed")
    assert (tmp_path / "out/reel.mp4").exists() and "in/out/t/reel.mp4" in r2.store
    assert rep["reel_order"][0] == "before"
    assert abs(st.seconds_of(tmp_path / "out/reel.mp4") - 12) < 0.3  # before + one way, 6 s each
    # magi failed before any job started, so its price is not counted as spent.
    omni_est = rep["routes"][0]["estimate_usd"]
    assert abs(rep["spent_usd"] - (omni_est + 0.02)) < 1e-6
    assert "nothing paid" in rep["routes"][1]["status"]

    # A second run: both ways are already counted, so nothing is added to the spend.
    spent = json.loads(r2.store["in/out/t/state.json"])["spent_usd"]
    rep2 = st.run(_request(tmp_path, cap=10), tmp_path / "out2", r2mod=r2, makers=makers, scorer=scorer)
    assert json.loads(r2.store["in/out/t/state.json"])["spent_usd"] == spent
    assert rep2["routes"][0]["status"] == "made"

    # A tiny cap skips every paid way.
    rep3 = st.run(_request(tmp_path, cap=0.05, kinds=("omnihuman",)), tmp_path / "out3",
                  r2mod=FakeR2(files), makers=makers, scorer=scorer)
    assert rep3["routes"][0]["status"].startswith("skipped")


def test_a_saved_job_id_anywhere_counts_as_started():
    assert not st.started_a_job({}) and not st.started_a_job({"charged": True})
    assert st.started_a_job({"happywan": {"job": "abc", "at": "t"}})
    assert st.started_a_job({"kling": {"part0": {"job": "x"}}})


def test_errors_never_carry_a_signed_link():
    msg = st.redact('bad input {"image_url": "https://acc.r2.cloudflarestorage.com/b/k.jpg?X-Amz-Signature=abc&X"}')
    assert "X-Amz" not in msg and "https://acc.r2.cloudflarestorage.com/b/k.jpg" in msg


def test_the_command_line_takes_the_workflow_arguments():
    a = st.parse(["singer_test.py", "requests/singer-test/x.json", "--out", "out/x"])
    assert (a.request, a.out, a.dry_run) == ("requests/singer-test/x.json", "out/x", False)
    assert st.parse(["s", "r.json", "--dry-run"]).dry_run
