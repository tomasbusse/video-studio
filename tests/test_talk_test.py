"""The talking-shot test: prices from models.json, our own voice, the cap, no double pay, a refused model is free."""
import array
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import talk_test as tt  # noqa: E402
from test_singer_test import FakeR2  # noqa: E402

REQUEST = ROOT / "requests/talk-test/car-dawn.json"
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def test_prices_come_from_models_json():
    assert tt.lipsync_price("sync/lipsync-3") == pytest.approx(0.135)
    assert tt.lipsync_price("pruna-ai/p-video-2-pro/lipsync") == pytest.approx(0.025)
    shots, lips = tt.estimate([12.2, 3.0], [{"id": "s", "model": "sync/lipsync-3"}])
    assert shots == pytest.approx((13 + 4) * 0.08)        # whole seconds, at least 4
    assert lips["s"] == pytest.approx((13 + 3) * 0.135)


def test_pika_lip_sync_prices_and_requests():
    assert tt.lipsync_price("sync/sync-3/avatar", "pika") == pytest.approx(0.1397)
    assert tt.lipsync_price("kling/kling-lipsync/avatar", "pika") == pytest.approx(0.012)
    with pytest.raises(ValueError):
        tt.lipsync_price("sync/sync-3/avatar")                    # not a WaveSpeed path
    part = {"seconds": 12.34}
    kling = tt.lips_body({"host": "pika", "model": "kling/kling-lipsync/avatar"}, part, "v", "a")
    assert kling == {"video_url": "v", "audio_url": "a", "sound_end_time": 12140}
    sync3 = tt.lips_body({"host": "pika", "model": "sync/sync-3/avatar", "params": {"sync_mode": "cut_off"}},
                         part, "v", "a")
    assert sync3 == {"video_url": "v", "audio_url": "a", "sync_mode": "cut_off"}
    assert tt.lips_body({"model": "sync/lipsync-3"}, part, "v", "a") == {"video": "v", "audio": "a"}


def test_the_request_is_ours_and_inside_its_cap():
    req = json.loads(REQUEST.read_text())
    assert req["cap_usd"] <= 10 and len(req["parts"]) >= 1
    assert all("{words}" in p["prompt"] for p in req["parts"])
    assert "james" not in json.dumps(req).lower()                 # an AI character, never James
    secs = [len(p["text"].split()) / 2.4 for p in req["parts"]]   # Charon spoke 2.5 words a second (run 1)
    runs = [ls for ls in req["lipsync"] if not ls.get("instead_of")]   # a stand-in runs only if the other can't
    shots, lips = tt.estimate(secs, runs)
    assert shots + sum(lips.values()) + 0.3 * (len(runs) + 1) <= req["cap_usd"]


def _wav_answer(samples, rate=24000):
    data = array.array("h", samples).tobytes()
    fmt = struct.pack("<HHIIHH", 1, 1, rate, rate * 2, 2, 16)
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(data)) + data
    return b"RIFF" + struct.pack("<I", len(body)) + body


def test_gemini_wav_answer_gives_only_the_sound():
    raw = _wav_answer([1, 2, 3])
    data, rate = tt.voice_pcm(raw + b"C2PAjunk", "audio/wav")
    assert rate == 24000 and array.array("h", data).tolist() == [1, 2, 3]


@needs_ffmpeg
def test_speak_says_it_again_when_a_burst_is_inside(tmp_path):
    import math
    rate = 24000
    tone = [int(8000 * math.sin(i / 8)) for i in range(rate)]
    burst = tone[: rate // 2] + [32767, -32767] * 50 + tone[rate // 2:]
    answers = [(array.array("h", burst).tobytes(), rate), (array.array("h", tone).tobytes(), rate)]
    asked = []

    def ask(body):
        asked.append(body)
        return answers[len(asked) - 1]
    out = tt.speak("Hello there.", "Charon", tmp_path / "v.wav", "en-GB", ask=ask)
    assert len(asked) == 2 and Path(out).exists()
    assert asked[0]["generationConfig"]["speechConfig"]["languageCode"] == "en-GB"


@needs_ffmpeg
def test_run_makes_every_version_and_a_refused_model_costs_nothing(tmp_path):
    def ff(*a):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *map(str, a)], check=True)
    ff("-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=5", "-c:v", "libx264", "-pix_fmt", "yuv420p",
       tmp_path / "v.mp4")
    ff("-f", "lavfi", "-i", "color=c=gray:size=640x360", "-frames:v", "1", tmp_path / "s.jpg")
    req = {"slug": "t", "cap_usd": 9, "image": "in/s.jpg", "out": "o", "voice": "Charon",
           "parts": [{"id": "a", "text": "one two three", "prompt": "{words}"},
                     {"id": "b", "text": "four five six", "prompt": "{words}"}],
           "lipsync": [{"id": "good", "label": "Good", "model": "sync/lipsync-3"},
                       {"id": "bad", "label": "Bad", "model": "pruna-ai/p-video-2-pro/lipsync"}]}
    rp = tmp_path / "req.json"
    rp.write_text(json.dumps(req))
    r2 = FakeR2({"in/s.jpg": (tmp_path / "s.jpg").read_bytes()})

    def speaker(text, voice, out, language=None):
        ff("-f", "lavfi", "-i", "sine=frequency=300:duration=3", "-ar", "48000", "-ac", "2", out)
    shots, lips = [], []

    def shot_maker(part, ctx, state):
        shots.append(part["id"])
        return tmp_path / "v.mp4"

    def lips_maker(ls, part, shot, ctx, state):
        lips.append((ls["id"], part["id"]))
        if ls["id"] == "bad":
            raise RuntimeError("422 refused")
        return tmp_path / "v.mp4"

    def scorer(path, label):
        return ({"lip_sync": 4, "movement": 4, "camera": 4, "likeness": 4, "overall": 4, "glitches": [],
                 "best_seconds": {"start": 0, "end": 3}, "verdict": "fine"}, {"input_tokens": 5}, 0.01)

    rep = tt.run(rp, tmp_path / "out", r2mod=r2, shot_maker=shot_maker, lips_maker=lips_maker, speaker=speaker,
                 scorer=scorer)
    assert shots == ["a", "b"]
    assert rep["reel_order"] == ["magi-alone", "good"]
    status = {r["id"]: r["status"] for r in rep["routes"]}
    assert status["good"] == "made" and "nothing paid" in status["bad"]
    # paid: two shots (4 s each at $0.08), sync-3 on 6 s of voice, Astra twice; the refused model is not counted
    assert rep["spent_usd"] == pytest.approx(8 * 0.08 + 6 * 0.135 + 0.02)
    assert "o/voice-a.wav" in r2.store and "o/reel.mp4" in r2.store
    assert abs(tt.st.seconds_of(tmp_path / "out/reel.mp4") - 12) < 0.5   # two versions of 2 x 3 s

    # A second run reuses the voice and pays nothing more for what was made.
    before = json.loads(r2.store["o/state.json"])["spent_usd"]
    tt.run(rp, tmp_path / "out2", r2mod=r2, shot_maker=shot_maker, lips_maker=lips_maker,
           speaker=lambda *a, **k: pytest.fail("spoke again"), scorer=scorer)
    assert json.loads(r2.store["o/state.json"])["spent_usd"] == pytest.approx(before)


@needs_ffmpeg
def test_a_low_balance_skips_for_free_and_a_half_paid_model_gives_back_its_unpaid_part(tmp_path):
    def ff(*a):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *map(str, a)], check=True)
    ff("-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=5", "-c:v", "libx264", "-pix_fmt", "yuv420p",
       tmp_path / "v.mp4")
    ff("-f", "lavfi", "-i", "color=c=gray:size=640x360", "-frames:v", "1", tmp_path / "s.jpg")
    req = {"slug": "t", "cap_usd": 9, "image": "in/s.jpg", "out": "o", "voice": "Charon",
           "parts": [{"id": "a", "text": "one two three", "prompt": "{words}"},
                     {"id": "b", "text": "four five six", "prompt": "{words}"}],
           "lipsync": [{"id": "ws3", "label": "WS", "model": "sync/lipsync-3"},
                       {"id": "pk3", "label": "Pika", "model": "sync/sync-3/avatar", "host": "pika",
                        "instead_of": "ws3"},
                       {"id": "kl", "label": "Kling", "model": "kling/kling-lipsync/avatar", "host": "pika"}]}
    rp = tmp_path / "req.json"
    rp.write_text(json.dumps(req))
    r2 = FakeR2({"in/s.jpg": (tmp_path / "s.jpg").read_bytes()})

    def speaker(text, voice, out, language=None):
        ff("-f", "lavfi", "-i", "sine=frequency=300:duration=3", "-ar", "48000", "-ac", "2", out)
    calls = []

    def lips_maker(ls, part, shot, ctx, state):
        calls.append((ls["id"], part["id"]))
        if ls["id"] == "ws3":                      # part a went through and was paid, then the credit ran out
            if part["id"] == "a":
                state.set({"job": "j1"}, "ws3", "part-a")
                return tmp_path / "v.mp4"
            raise RuntimeError("400 Insufficient credits")
        return tmp_path / "v.mp4"

    def scorer(path, label):
        return ({"lip_sync": 4, "movement": 4, "camera": 4, "likeness": 4, "overall": 4, "glitches": [],
                 "best_seconds": {"start": 0, "end": 3}, "verdict": "fine"}, {"input_tokens": 5}, 0.01)
    balances = {"wavespeed": 1.0, "pika": 0.5}     # enough for Kling (6 s x $0.012), not for Sync 3 on Pika

    rep = tt.run(rp, tmp_path / "out", r2mod=r2, shot_maker=lambda p, c, s: tmp_path / "v.mp4",
                 lips_maker=lips_maker, speaker=speaker, scorer=scorer, balance_checker=balances.get)
    status = {r["id"]: r["status"] for r in rep["routes"]}
    assert status["ws3"].startswith("failed") and "nothing paid" not in status["ws3"]
    assert status["pk3"].startswith("skipped: pika balance") and ("pk3", "a") not in calls
    assert status["kl"] == "made"
    # paid: two shots, Sync 3 on part a only (3 s), Kling on 6 s, Astra twice (MAGI alone, Kling)
    assert rep["spent_usd"] == pytest.approx(8 * 0.08 + 3 * 0.135 + 6 * 0.012 + 0.02)


@needs_ffmpeg
def test_a_half_paid_model_skipped_for_balance_on_a_rerun_gives_back_its_unpaid_part(tmp_path):
    def ff(*a):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *map(str, a)], check=True)
    ff("-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=5", "-c:v", "libx264", "-pix_fmt", "yuv420p",
       tmp_path / "v.mp4")
    ff("-f", "lavfi", "-i", "color=c=gray:size=640x360", "-frames:v", "1", tmp_path / "s.jpg")
    req = {"slug": "t", "cap_usd": 9, "image": "in/s.jpg", "out": "o", "voice": "Charon",
           "parts": [{"id": "a", "text": "one two three", "prompt": "{words}"},
                     {"id": "b", "text": "four five six", "prompt": "{words}"}],
           "lipsync": [{"id": "ws3", "label": "WS", "model": "sync/lipsync-3"}]}
    rp = tmp_path / "req.json"
    rp.write_text(json.dumps(req))
    r2 = FakeR2({"in/s.jpg": (tmp_path / "s.jpg").read_bytes()})
    # An older run held all of Sync 3 (True), paid part a, then ran out of credit.
    r2.store["o/state.json"] = json.dumps({"spent_usd": 8 * 0.08 + 6 * 0.135,
                                           "shot-a": {"charged": True}, "shot-b": {"charged": True},
                                           "ws3": {"charged": True, "part-a": {"job": "j1"}}}).encode()

    def speaker(text, voice, out, language=None):
        ff("-f", "lavfi", "-i", "sine=frequency=300:duration=3", "-ar", "48000", "-ac", "2", out)

    def scorer(path, label):
        return ({"lip_sync": 2, "movement": 4, "camera": 4, "likeness": 4, "overall": 3, "glitches": [],
                 "best_seconds": {"start": 0, "end": 3}, "verdict": "x"}, {"input_tokens": 5}, 0.01)
    rep = tt.run(rp, tmp_path / "out", r2mod=r2, shot_maker=lambda p, c, s: tmp_path / "v.mp4",
                 lips_maker=lambda *a: pytest.fail("must not submit"), speaker=speaker, scorer=scorer,
                 balance_checker=lambda host: 0.1)
    assert rep["routes"][-1]["status"].startswith("skipped: wavespeed balance")
    # the shots were already held; part b of Sync 3 (3 s) is given back, Astra scores MAGI alone
    assert rep["spent_usd"] == pytest.approx(8 * 0.08 + 3 * 0.135 + 0.01)
    # skipped again on a later run: the paid part a stays counted
    rep = tt.run(rp, tmp_path / "out2", r2mod=r2, shot_maker=lambda p, c, s: tmp_path / "v.mp4",
                 lips_maker=lambda *a: pytest.fail("must not submit"), speaker=speaker, scorer=scorer,
                 balance_checker=lambda host: 0.1)
    assert rep["spent_usd"] == pytest.approx(8 * 0.08 + 3 * 0.135 + 0.01)


def test_a_failed_provider_job_is_forgotten_and_sent_once_more(tmp_path, monkeypatch):
    saved = {}

    class State:
        def get(self, *keys):
            return dict(saved.get(keys, {}))

        def set(self, value, *keys):
            saved[keys] = value
    sent, waits = [], []
    monkeypatch.setattr(tt, "pika_upload", lambda path: "u")
    monkeypatch.setattr(tt, "pika_submit", lambda model, body: sent.append(body) or f"job{len(sent)}")

    def wait(job):
        waits.append(job)
        if job == "old":
            raise RuntimeError("Pika job old failed: provider_error")
        return "https://example.invalid/v.mp4"
    monkeypatch.setattr(tt, "pika_wait", wait)
    monkeypatch.setattr(tt.st, "download", lambda url, path: path)
    saved[("kl", "part-a")] = {"job": "old"}           # failed in an earlier run
    ls = {"id": "kl", "model": "kling/kling-lipsync/avatar", "host": "pika"}
    tt.make_lips(ls, {"id": "a", "seconds": 5.0, "voice": tmp_path / "v.wav"}, tmp_path / "s.mp4",
                 {"work": tmp_path}, State())
    assert waits == ["old", "job1"] and sent[0]["sound_end_time"] == 4800
