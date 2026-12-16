"""motion_film.py without the network: a fake R2, a fake Astra and a fake HappyWan (a local file)."""
import json, math, re, shutil, subprocess, sys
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


def test_silent_h3_flex_run_takes_the_sound_off_and_pays_no_astra(setup):
    tmp, r2, req = setup
    data = json.loads(req.read_text())
    data["video"].update(model="pika/pika-h3-flex/reference-to-video", price_key="pika-h3-flex-reference",
                         generate_audio=False)
    data["astra"] = {"write_prompt": False, "review": False}
    data["prompt_draft"] = "@Video1 is the guide. @Image1 is Lena. @Image2 is the station."
    req.write_text(json.dumps(data))
    calls, seen = [], {}
    film = colour_clip(tmp / "film.mp4", 15, "green", "854x480")   # with sound, as H3 Flex always makes

    def maker(guide, images, prompt, duration):
        seen.update(prompt=prompt)
        return film.as_uri()

    rep = mf.run(req, tmp / "out", r2mod=r2, astra=fake_astra(calls), video_maker=maker, balance=lambda: {"pika": 9.0})
    assert calls == [] and seen["prompt"] == data["prompt_draft"]
    assert rep["estimate_usd"] == {"video": pytest.approx(0.9), "astra": 0, "voice": 0, "total": pytest.approx(0.9)}
    key = "work/mtg-ep01-cold-open-motion/pika-h3-flex-480p.mp4"
    assert rep["r2"]["film"] == key and r2.exists(key)
    streams = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0",
                              str(r2._p(key))], capture_output=True, text=True).stdout.split()
    assert streams == ["video"]


def test_pika_bodies_and_fallback(monkeypatch):
    v = {"resolution": "480p", "aspect_ratio": "16:9", "generate_audio": False}
    h3 = mf.pika_bodies("pika/pika-h3-flex/reference-to-video", "p", "G", ["A", "B"], v, 15)
    assert h3[0]["references"] == [{"type": "video", "url": "G"}, {"type": "image", "url": "A"},
                                   {"type": "image", "url": "B"}]
    assert h3[0]["rewrite"] is False and "voice_consent_attested" not in h3[0]
    assert h3[1]["video_urls"] == ["G"] and h3[1]["image_urls"] == ["A", "B"]
    with_voice = mf.pika_bodies("pika/pika-h3-flex/reference-to-video", "p", "G", ["A"], v, 15, ["V"])
    assert with_voice[0]["references"][-1] == {"type": "audio", "url": "V"} and with_voice[0]["voice_consent_attested"]
    hw = mf.pika_bodies("alibaba/happywan/reference-to-video", "p", "G", ["A"], v, 15)
    assert len(hw) == 1 and hw[0]["reference_video_urls"] == ["G"] and hw[0]["audio"] is False
    assert mf.model_tag("pika/pika-h3-flex/reference-to-video") == "pika-h3-flex"

    sent = []
    def submit(model, body):
        sent.append(body)
        if "references" in body:
            raise RuntimeError("POST https://api.dev.pika.art/v1/media/x: 422 references: bad item")
        return "job-1"
    monkeypatch.setattr(mf, "pika_submit", submit)
    problems = []
    assert mf.pika_submit_first("m", h3, problems) == "job-1" and len(sent) == 2 and len(problems) == 1

    def broken(model, body):
        raise RuntimeError("POST https://api.dev.pika.art/v1/media/x: 402 not enough credit")
    monkeypatch.setattr(mf, "pika_submit", broken)
    with pytest.raises(RuntimeError, match="402"):
        mf.pika_submit_first("m", h3, [])


def test_voices_music_and_mix(setup, monkeypatch):
    """Lines from R2 and from Gemini (faked) go on their times; the film gets our sound only, music ducked."""
    tmp, r2, req = setup
    data = json.loads(req.read_text())
    data["video"].update(model="pika/pika-h3-flex/reference-to-video", price_key="pika-h3-flex-reference")
    data["astra"] = {"write_prompt": False, "review": False}
    data["prompt_draft"] = "@Video1 guide, @Image1 Lena, @Image2 station, @Audio1 her lines."
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=2", "-ac", "2", "-ar", "48000",
                    str(tmp / "s02.wav")], check=True)
    r2.put("ep01/voice/S02.wav", tmp / "s02.wav")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=30", str(tmp / "cue.mp3")], check=True)
    r2.put("ep01/music/cold-open.mp3", tmp / "cue.mp3")
    data["voices"] = [{"id": "S02", "r2": "ep01/voice/S02.wav", "at": 4.5},
                      {"id": "S04", "text": "Ten minutes. Maybe fifteen.", "voice": "Kore", "language": "en-GB", "at": 12.6}]
    data["music"] = {"r2": "ep01/music/cold-open.mp3", "db": -12}
    data["voice_to_video"] = True
    req.write_text(json.dumps(data))
    said = []

    def fake_tts(text, voice, language, out, tries=3, calls=None):
        said.append((text, voice, language)); calls.append(1)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=330:d=1.5", "-ac", "2",
                        "-ar", "48000", str(out)], check=True)
        return 1
    monkeypatch.setattr(mf, "gemini_tts", fake_tts)
    film = colour_clip(tmp / "film.mp4", 15, "green", "854x480")
    rep = mf.run(req, tmp / "out", r2mod=r2, astra=fake_astra([]), video_maker=lambda *a: film.as_uri(),
                 balance=lambda: {"pika": 9.0})
    assert said == [("Ten minutes. Maybe fifteen.", "Kore", "en-GB")]
    assert [c["what"] for c in rep["costs"]] == ["gemini voice: S04"]
    assert r2.exists("work/mtg-ep01-cold-open-motion/voice/S04.wav")   # made once, used again on a re-run
    assert r2.exists("work/mtg-ep01-cold-open-motion/dialogue.wav")
    out = r2._p(rep["r2"]["film"])
    streams = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(out)],
                             capture_output=True, text=True).stdout.split()
    assert streams == ["video", "audio"]
    # the line is loud at 5 s (S02 at 4.5 s) and the music alone is quieter at 2 s
    def level(at):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(at), "-t", "0.5", "-i", str(out), "-af", "volumedetect",
                            "-f", "null", "-"], capture_output=True, text=True).stderr
        return float(re.search(r"mean_volume: (-?[\d.]+) dB", r).group(1))
    assert level(5.0) > level(2.0) + 3


def test_gemini_tts_parses_pcm_and_cuts_the_edges(tmp_path, monkeypatch):
    import array, base64, math
    rate = 24000
    x = array.array("h", [0] * 2400 + [int(8000 * math.sin(2 * math.pi * 220 * i / rate)) for i in range(rate)] + [0] * 2400)
    answer = {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": f"audio/L16;codec=pcm;rate={rate}",
                                                                      "data": base64.b64encode(x.tobytes()).decode()}}]}}]}
    sent = []
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(mf, "http", lambda method, url, body=None, headers=None: sent.append((url, body)) or answer)
    out = tmp_path / "line.wav"
    assert mf.gemini_tts("Ten minutes.", "Kore", "en-GB", out) == 1
    assert sent[0][0].endswith("gemini-3.8-flash-tts:generateContent")
    assert sent[0][1]["generationConfig"]["speechConfig"]["languageCode"] == "en-GB"
    assert sent[0][1]["contents"][0]["parts"][0]["text"] == "Ten minutes."
    assert 0.9 < mf.seconds_of(out) < 1.3


def test_gemini_tts_reads_a_wav_answer(tmp_path, monkeypatch):
    """If Gemini sends a WAV (header and all), ffmpeg decodes it: the header is never read as samples."""
    import base64
    src = tmp_path / "answer.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=1", "-af", "volume=-12dB",
                    "-ar", "24000", "-ac", "1", "-c:a", "pcm_f32le", str(src)], check=True)   # 32-bit float, as a test
    answer = {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/wav",
                                                                      "data": base64.b64encode(src.read_bytes()).decode()}}]}}]}
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(mf, "http", lambda *a, **k: answer)
    calls = []
    assert mf.gemini_tts("Hello.", "Kore", "en-GB", tmp_path / "line.wav", calls=calls) == 1 and calls == [1]
    assert 0.8 < mf.seconds_of(tmp_path / "line.wav") < 1.2


def test_gemini_review_reads_json(tmp_path, monkeypatch):
    video = colour_clip(tmp_path / "v.mp4", 1)
    img = tmp_path / "i.jpg"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=32x32", "-frames:v", "1",
                    str(img)], check=True)
    sent = []
    answer = {"candidates": [{"content": {"parts": [{"text": '```json\n{"overall": 4, "summary": "Good."}\n```'}]}}],
              "usageMetadata": {"promptTokenCount": 10000, "candidatesTokenCount": 500}}
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(mf, "http", lambda method, url, body=None, headers=None: sent.append((url, body)) or answer)
    ans, usage, usd = mf.gemini_review(video, [img], "Judge it.", {"type": "object"}, "film_review")
    assert ans == {"overall": 4, "summary": "Good."} and usage["input_tokens"] == 10000
    assert usd == pytest.approx(10000 * 0.5e-6 + 500 * 3e-6)
    parts = sent[0][1]["contents"][0]["parts"]
    assert parts[0]["inlineData"]["mimeType"] == "video/mp4" and parts[1]["inlineData"]["mimeType"] == "image/jpeg"
    assert sent[0][0].endswith("gemini-3.8-flash:generateContent")


def test_lines_only_in_close_ups():
    shots = [{"shot": "S2", "start": 4, "end": 8, "frame": "medium-wide"},
             {"shot": "S4", "start": 12, "end": 15, "frame": "close-up"}]
    lines = [{"id": "S02", "at": 4.5, "seconds": 3.0}, {"id": "S04", "at": 12.5, "seconds": 2.3},
             {"id": "S02b", "at": 5.0, "seconds": 1.0, "off_screen": True}, {"id": "late", "at": 13.5, "seconds": 2.0}]
    problems = mf.line_problems(lines, shots)
    assert len(problems) == 2
    assert "S02 at 4.5 s is in S2 (medium-wide)" in problems[0] and "after S4's cut" in problems[1]


def test_per_shot_clips_astra_checks_each_shot_and_retakes(setup):
    """Each shot is its own clip (lines only in their shot, closed mouths elsewhere), Astra checks every shot at half
    speed, a failed shot gets a fresh take, and the shots are joined exactly on the guide's cuts."""
    tmp, r2, req = setup
    data = json.loads(req.read_text())
    data["video"].update(model="pika/pika-h3-flex/reference-to-video", price_key="pika-h3-flex-reference", host="pika")
    data["per_shot"] = True
    data["prompt_header"] = "@Video1 is the guide for this one shot. @Image1 is Lena. @Image2 is the station."
    for s in data["shot_list"]:
        s["prompt"] = f"{s['shot']}: {s['action']}"
    data["shot_list"][1]["frame"] = "close tracking shot"
    for name, f, d in (("S02", 220, 2.9), ("S04", 330, 2.2)):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"sine=f={f}:d={d}", "-ac", "2",
                        "-ar", "48000", str(tmp / f"{name}.wav")], check=True)
        r2.put(f"ep01/voice/{name}.wav", tmp / f"{name}.wav")
    data["voices"] = [{"id": "S02", "text": "I become a coffee.", "r2": "ep01/voice/S02.wav", "at": 4.5},
                      {"id": "S04", "text": "Ten minutes.", "r2": "ep01/voice/S04.wav", "at": 12.5}]
    data["voice_to_video"] = True
    data["astra"] = {"write_prompt": False, "review": False, "check_shots": True, "max_takes": 2}
    req.write_text(json.dumps(data))
    colours = ["red", "green", "blue", "yellow", "white"]
    made, checks = [], []

    def maker(guide, images, prompt, duration):
        made.append({"guide_s": mf.seconds_of(guide), "duration": duration, "prompt": prompt})
        return colour_clip(tmp / f"take{len(made)}.mp4", 4, colours[len(made) - 1], "864x480").as_uri()

    def astra(video, images, text, schema, name, model):
        assert name == "shot_check" and len(images) == 2
        checks.append({"text": text, "seconds": mf.seconds_of(video)})
        bad = "S4" in text and sum("S4" in c["text"] for c in checks) == 1   # S4's first take: mouth shut
        return {"lips": 2 if bad else 5, "lips_notes": "", "words_heard": "", "follows_shot": 4,
                "looks_like_reference": 4, "looks_real": 4, "text_or_logos": "none", "problems": [],
                "good_enough": not bad}, {"input_tokens": 3000, "output_tokens": 300}, 0.05

    rep = mf.run(req, tmp / "out", r2mod=r2, astra=astra, video_maker=maker, balance=lambda: {"pika": 9.0})
    assert [m["duration"] for m in made] == [4, 4, 4, 4, 4]
    assert all(abs(m["guide_s"] - 4) < 0.05 for m in made)
    p1, p2, p4, p4b = made[0]["prompt"], made[1]["prompt"], made[3]["prompt"], made[4]["prompt"]
    assert mf.SILENT_SHOT in p1 and "@Audio1" not in p1
    assert "@Audio1" in p2 and "From 0.5 s" in p2 and "I become a coffee." in p2
    assert mf.RETAKE_LIPS in p4b and mf.RETAKE_LIPS not in p4
    assert len(checks) == 5 and all(abs(c["seconds"] - 8) < 0.2 for c in checks[:3])   # 4 s shots at half speed
    assert "from 1.0 s" in checks[1]["text"] and mf.SHOT_SILENT in checks[0]["text"]
    sc = rep["shot_checks"]
    assert sc["S4"]["used_take"] == 2 and [t["passed"] for t in sc["S4"]["takes"]] == [False, True]
    assert sc["S1"]["used_take"] == 1
    assert [c["what"] for c in rep["costs"]].count("astra: check shot4_take2") == 1
    film = r2._p(rep["r2"]["film"])
    assert abs(mf.seconds_of(film) - 15.0) < 0.1

    def colour_at(t):
        px = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", str(film), "-frames:v", "1",
                             "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        return tuple(px)
    r, g, b = colour_at(2.0); assert r > 200 and g < 60          # shot 1: red
    r, g, b = colour_at(13.5); assert min(r, g, b) > 200          # shot 4: the second take (white)
    r, g, b = colour_at(10.0); assert b > 200 and r < 60          # shot 3: blue


def test_takes_from_an_earlier_run_and_sync_3_on_talking_shots(setup):
    """The chosen takes of an earlier run are used again (nothing new made or checked); Sync 3 redoes the lips of the
    talking shots, Astra checks only those, and the better take goes into the film."""
    tmp, r2, req = setup
    data = json.loads(req.read_text())
    data["video"].update(model="pika/pika-h3-flex/reference-to-video", price_key="pika-h3-flex-reference", host="pika")
    data.update(per_shot=True, prompt_header="@Video1 guide. @Image1 Lena. @Image2 station.", voice_to_video=True,
                takes_from="work/seed/", use_takes={"S1": 3, "S2": 2, "S3": 1, "S4": 1},
                lipsync={"model": "sync/sync-3/avatar", "price_key": "pika-sync-3", "shots": ["S2", "S4"]})
    for s in data["shot_list"]:
        s["prompt"] = s["action"]
    data["shot_list"][1]["frame"] = "close tracking shot"
    for name, d in (("S02", 2.9), ("S04", 2.2)):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"sine=d={d}", "-ac", "2", "-ar", "48000",
                        str(tmp / f"{name}.wav")], check=True)
        r2.put(f"ep01/voice/{name}.wav", tmp / f"{name}.wav")
    data["voices"] = [{"id": "S02", "text": "I become a coffee.", "r2": "ep01/voice/S02.wav", "at": 4.5},
                      {"id": "S04", "text": "Ten minutes.", "r2": "ep01/voice/S04.wav", "at": 12.5}]
    data["astra"] = {"write_prompt": False, "review": False, "check_shots": True, "max_takes": 3}
    req.write_text(json.dumps(data))
    ok = {"lips": 3, "lips_notes": "", "words_heard": "", "follows_shot": 4, "looks_like_reference": 4, "looks_real": 4,
          "text_or_logos": "none", "problems": [], "good_enough": False}
    seed = {}
    for shot, take, colour in (("shot1", "_take3", "red"), ("shot2", "_take2", "green"), ("shot3", "", "blue"),
                               ("shot4", "", "yellow")):
        seed[f"{shot}{take}_url"] = colour_clip(tmp / f"{shot}.mp4", 4, colour, "864x480").as_uri()
        seed[f"{shot}{take}_check"] = ok
    (tmp / "seed.json").write_text(json.dumps(seed)); r2.put("work/seed/state.json", tmp / "seed.json")
    checked, synced = [], []

    def astra(video, images, text, schema, name, model):
        checked.append(text)
        return {**ok, "lips": 5, "good_enough": True}, {"input_tokens": 1, "output_tokens": 1}, 0.15

    def lips(clip, voice):
        synced.append((round(mf.seconds_of(clip), 2), round(mf.seconds_of(voice), 2)))
        return colour_clip(tmp / f"sync{len(synced)}.mp4", mf.seconds_of(clip), "white", "864x480").as_uri()

    def never(*a):
        raise AssertionError("no new take may be made")

    rep = mf.run(req, tmp / "out", r2mod=r2, astra=astra, video_maker=never, lip_maker=lips, balance=lambda: {"pika": 9.0})
    assert rep["estimate_usd"]["video"] == pytest.approx(7 * 0.1397, abs=0.01)   # Sync 3 on 4 s + 3 s, no new H3 take
    assert synced == [(4.0, 4.0), (3.0, 3.0)] and len(checked) == 2
    assert rep["shot_checks"]["S2"]["used_take"] == "sync" and rep["shot_checks"]["S1"]["used_take"] == 3
    film = r2._p(rep["r2"]["film"])

    def colour_at(t):
        return tuple(subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", str(film), "-frames:v", "1",
                                     "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout)
    assert min(colour_at(6.0)) > 200 and min(colour_at(13.5)) > 200     # S2 and S4: the synced takes (white)
    r, g, b = colour_at(10.0); assert b > 200 and r < 60                 # S3: its own take (blue)


def test_retakes_count_the_shots_still_running(setup):
    """v5 passed its $2 cap: retakes were allowed without counting the first takes of later shots. Now a retake
    only starts if every shot still running (and its check) also fits."""
    tmp, r2, req = setup
    data = json.loads(req.read_text())
    data["video"].update(model="pika/pika-h3-flex/reference-to-video", price_key="pika-h3-flex-reference", host="pika")
    data.update(per_shot=True, prompt_header="@Video1 guide. @Image1 Lena. @Image2 station.", cap_usd=1.66)
    for s in data["shot_list"]:
        s["prompt"] = s["action"]
    data["astra"] = {"write_prompt": False, "review": False, "check_shots": True, "max_takes": 3}
    req.write_text(json.dumps(data))
    made = []

    def maker(guide, images, prompt, duration):
        made.append(prompt)
        return colour_clip(tmp / f"t{len(made)}.mp4", 4, "gray", "864x480").as_uri()

    def astra(video, images, text, schema, name, model):   # S1 fails, the rest pass
        bad = "S1" in text
        return {"lips": 5, "lips_notes": "", "words_heard": "", "follows_shot": 2 if bad else 4, "looks_like_reference": 4,
                "looks_real": 4, "text_or_logos": "none", "problems": [], "good_enough": not bad}, {}, 0.05

    rep = mf.run(req, tmp / "out", r2mod=r2, astra=astra, video_maker=maker, balance=lambda: {"pika": 9.0})
    assert rep["estimate_usd"]["total"] == pytest.approx(4 * (0.24 + mf.ASTRA_SHOT_CHECK_USD))
    assert len(made) == 4 and "shot1: no take 2, it would pass the cap" in rep["problems"]


def test_sing_track_is_silent_outside_the_windows(tmp_path):
    """The singer's vocal goes to the video model only inside his close-up windows (film seconds), from `start`."""
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=20", str(tmp_path / "vocal.mp3")],
                   check=True)
    out = mf.sing_track(tmp_path / "vocal.mp3", 3.0, [(4.0, 6.0)], 10, tmp_path / "sing.wav")
    assert abs(mf.seconds_of(out) - 10) < 0.05
    assert level(out, 4.8) > -40 and level(out, 2.0) < -80 and level(out, 8.0) < -80


def level(path, at):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(at), "-t", "0.4", "-i", str(path), "-af", "volumedetect",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.search(r"mean_volume: (-?[\d.]+|-inf) dB", r).group(1).replace("-inf", "-200"))


def test_sung_windows_only_in_close_ups():
    shots = [{"shot": "S1", "start": 0, "end": 4, "frame": "wide"},
             {"shot": "S2", "start": 4, "end": 9, "frame": "close tracking shot"}]
    assert mf.sing_problems([{"from": 5.0, "to": 8.9}], shots) == []
    probs = mf.sing_problems([{"from": 1.0, "to": 3.0}, {"from": 6.0, "to": 9.5}], shots)
    assert "lips only follow in a close-up" in probs[0] and "runs past S2's cut" in probs[1]


def test_review_passes_needs_every_shots_lips():
    good = {"overall": 4, "shots": [{"redo": False, "lips_ok": True}, {"redo": False, "lips_ok": True}]}
    lips = {"overall": 4, "shots": [{"redo": False, "lips_ok": False}, {"redo": False, "lips_ok": True}]}
    assert mf.review_passes(good) and not mf.review_passes(lips) and not mf.review_passes(None)
    assert not mf.review_passes({**good, "overall": 2})
    assert "lips_ok" in json.dumps(mf.REVIEW_SCHEMA)


def test_per_shot_music_video_sings_only_in_its_close_up(setup):
    """A music video in per-shot mode: only the close-up with a sung window gets the singer's vocal as @Audio1 (from
    the window on, silent before it); every other shot is told nobody speaks; the vocal never goes into the film's
    sound, which is the song alone."""
    tmp, r2, req = setup
    data = json.loads(req.read_text())
    data["video"].update(model="pika/pika-h3-flex/reference-to-video", price_key="pika-h3-flex-reference", host="pika",
                         generate_audio=False)
    data["per_shot"] = True
    data["prompt_header"] = "@Video1 is the guide for this one shot. @Image1 is Theo. @Image2 is the place."
    for s in data["shot_list"]:
        s["prompt"] = f"{s['shot']}: {s['action']}"
    data["shot_list"][1]["frame"] = "close tracking shot"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=40", "-ac", "2",
                    str(tmp / "vocal.mp3")], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=500:d=40", "-ac", "2",
                    str(tmp / "song.wav")], check=True)
    r2.put("mv/vocal.mp3", tmp / "vocal.mp3"); r2.put("mv/song.wav", tmp / "song.wav")
    data["sing"] = {"r2": "mv/vocal.mp3", "start": 10.0,
                    "windows": [{"shot": "S2", "from": 5.5, "to": 7.9, "text": "I've been sitting in meetings"}]}
    data["music"] = {"r2": "mv/song.wav", "start": 10.0, "db": 0, "fade_in": 0.02, "fade_out": 0.05}
    data["voices"] = []
    data["astra"] = {"write_prompt": False, "review": False, "check_shots": True, "max_takes": 1}
    req.write_text(json.dumps(data))
    made, checks = [], []

    def maker(guide, images, prompt, duration):
        made.append(prompt)
        return colour_clip(tmp / f"shot{len(made)}.mp4", 4, "gray", "864x480").as_uri()

    def astra(video, images, text, schema, name, model):
        checks.append(text)
        return {"lips": 5, "lips_notes": "", "words_heard": "", "follows_shot": 4, "looks_like_reference": 4,
                "looks_real": 4, "text_or_logos": "none", "problems": [], "good_enough": True}, \
            {"input_tokens": 3000, "output_tokens": 300}, 0.05

    rep = mf.run(req, tmp / "out", r2mod=r2, astra=astra, video_maker=maker, balance=lambda: {"pika": 9.0})
    assert len(made) == 4
    assert "@Audio1" in made[1] and "he sings the words of @Audio1" in made[1] and "From 1.5 s" in made[1]
    assert all("@Audio1" not in p and mf.SILENT_SHOT in p for i, p in enumerate(made) if i != 1)
    assert "I've been sitting in meetings" in checks[1] and mf.SHOT_SILENT in checks[0]
    voice2 = tmp / "out" / "voice-shot2.wav"
    assert voice2.exists() and not (tmp / "out" / "voice-shot1.wav").exists()
    assert level(voice2, 0.5) < -80 and level(voice2, 2.5) > -40      # silent before the window, singing in it
    assert not rep["problems"] and r2.exists(rep["r2"]["sing"])
    film = r2._p(rep["r2"]["film"])
    assert abs(mf.seconds_of(film) - 15.0) < 0.1


def test_ambience_bed_under_lines_and_music(tmp_path):
    film = colour_clip(tmp_path / "film.mp4", 5, "green", "320x180")
    for name, src in (("voice.wav", "sine=f=300:d=5"), ("music.mp3", "sine=f=600:d=8"), ("rain.wav", "anoisesrc=d=8:c=pink")):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", src, "-ac", "2", "-ar", "48000",
                        str(tmp_path / name)], check=True)
    out = mf.mix_film(film, tmp_path / "all.mp4", 5.0, tmp_path / "voice.wav", {"local": str(tmp_path / "music.mp3")},
                      {"local": str(tmp_path / "rain.wav"), "db": -18})
    only = mf.mix_film(film, tmp_path / "amb.mp4", 5.0, None, None, {"local": str(tmp_path / "rain.wav")})
    for f in (out, only):
        streams = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(f)],
                                 capture_output=True, text=True).stdout.split()
        assert streams == ["video", "audio"] and abs(mf.seconds_of(f) - 5.0) < 0.1


def test_a_second_run_counts_the_first_runs_costs(setup):
    tmp, r2, req = setup
    data = json.loads(req.read_text())
    data["astra"] = {"write_prompt": False, "review": False}
    data["video"].update(model="pika/pika-h3-flex/reference-to-video", price_key="pika-h3-flex-reference", host="pika")
    req.write_text(json.dumps(data))
    reports = tmp / "reports"; reports.mkdir(exist_ok=True)
    (reports / f"{data['slug']}.json").write_text(json.dumps(
        {"dry_run": False, "costs": [{"what": "pika-h3-flex: shot1", "usd": 0.24}, {"what": "astra: check shot1", "usd": 0.14}]}))
    dry = mf.run(req, tmp / "out", dry_run=True, r2mod=r2, balance=lambda: {"pika": 9.0})
    assert (reports / f"{data['slug']}-dry-run.json").exists() and dry["costs"] == []
    film = colour_clip(tmp / "film.mp4", 15, "green", "854x480")
    rep = mf.run(req, tmp / "out", r2mod=r2, video_maker=lambda *a: film.as_uri(), balance=lambda: {"pika": 9.0})
    assert rep["spent_usd"] == pytest.approx(0.38) and all(c.get("earlier_run") for c in rep["costs"])


def test_music_video_lips_fixed_with_sync_3_on_the_sung_close_up_only(setup):
    """The music video's fix (Tomas, 15 Dec: "the scenes are great the lip sync is not"): every take of the earlier
    run is kept, Sync 3 redoes only the sung close-up to the singer's vocal over the whole shot, and Astra checks only
    that synced shot (no check before the sync, none of the other shots)."""
    tmp, r2, req = setup
    data = json.loads(req.read_text())
    data["video"].update(model="pika/pika-h3-flex/reference-to-video", price_key="pika-h3-flex-reference", host="pika",
                         generate_audio=False)
    data["shot_list"][1]["frame"] = "close tracking shot"
    s2 = data["shot_list"][1]
    a, b = float(s2["start"]), float(s2["end"])
    data.update(per_shot=True, prompt_header="@Video1 guide. @Image1 Theo. @Image2 the place.", voices=[],
                takes_from="work/seed/", use_takes={"S1": 1, "S2": 1, "S3": 1, "S4": 1},
                lipsync={"model": "sync/sync-3/avatar", "price_key": "pika-sync-3", "shots": ["S2"]})
    for s in data["shot_list"]:
        s["prompt"] = s["action"]
    for name, src in (("vocal.mp3", "sine=f=300:d=40"), ("song.wav", "sine=f=500:d=40")):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", src, "-ac", "2", str(tmp / name)], check=True)
        r2.put(f"mv/{name}", tmp / name)
    data["sing"] = {"r2": "mv/vocal.mp3", "start": 10.0, "windows": [{"shot": "S2", "from": a, "to": b, "text": "la la"}]}
    data["music"] = {"r2": "mv/song.wav", "start": 10.0, "db": 0, "fade_in": 0.02, "fade_out": 0.05}
    data["astra"] = {"write_prompt": False, "review": False, "check_shots": ["S2"], "check_before_sync": False}
    req.write_text(json.dumps(data))
    seed = {f"shot{n}_url": colour_clip(tmp / f"shot{n}.mp4", 4, "gray", "864x480").as_uri() for n in range(1, 5)}
    (tmp / "seed.json").write_text(json.dumps(seed)); r2.put("work/seed/state.json", tmp / "seed.json")
    checked, synced = [], []

    def astra(video, images, text, schema, name, model):
        checked.append(name)
        return {"lips": 4, "lips_notes": "", "words_heard": "la la", "follows_shot": 4, "looks_like_reference": 4,
                "looks_real": 4, "text_or_logos": "none", "problems": [], "good_enough": True}, {}, 0.15

    def lips(clip, voice):
        synced.append((round(mf.seconds_of(clip), 2), level(voice, 0.2), level(voice, b - a - 0.5)))
        return colour_clip(tmp / "sync.mp4", mf.seconds_of(clip), "white", "864x480").as_uri()

    def never(*a_):
        raise AssertionError("no new take may be made")

    rep = mf.run(req, tmp / "out", r2mod=r2, astra=astra, video_maker=never, lip_maker=lips, balance=lambda: {"pika": 9.0})
    secs = math.ceil(b - a - 1e-6)
    assert rep["estimate_usd"]["total"] == pytest.approx(secs * 0.1397 + mf.ASTRA_SHOT_CHECK_USD, abs=0.01)
    assert len(synced) == 1 and synced[0][0] == pytest.approx(b - a, abs=0.05)
    assert synced[0][1] > -40 and synced[0][2] > -40        # the vocal is there from the cut to the end of the shot
    assert checked == ["shot_check"] and rep["shot_checks"]["S2"]["used_take"] == "sync"
    assert rep["shot_checks"]["S1"]["used_take"] == 1 and "lips" not in rep["shot_checks"]["S1"]["takes"][0]
    film = r2._p(rep["r2"]["film"])
    px = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str((a + b) / 2), "-i", str(film), "-frames:v", "1",
                         "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    assert min(px) > 200                                     # S2 is the synced take (white)
