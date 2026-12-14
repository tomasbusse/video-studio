"""motion_film.py without the network: a fake R2, a fake Astra and a fake HappyWan (a local file)."""
import json, re, shutil, subprocess, sys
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


def test_sing_track_is_silent_outside_the_windows(tmp_path):
    """The singer's vocal goes to the video model only inside his close-up windows (film seconds), from `start`."""
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=20", str(tmp_path / "vocal.mp3")],
                   check=True)
    out = mf.sing_track(tmp_path / "vocal.mp3", 3.0, [(4.0, 6.0)], 10, tmp_path / "sing.wav")
    assert abs(mf.seconds_of(out) - 10) < 0.05

    def level(at):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(at), "-t", "0.4", "-i", str(out), "-af", "volumedetect",
                            "-f", "null", "-"], capture_output=True, text=True).stderr
        return float(re.search(r"mean_volume: (-?[\d.]+) dB", r).group(1))
    assert level(4.8) > -40 and level(2.0) < -80 and level(8.0) < -80


def test_sung_windows_only_in_close_ups():
    shots = [{"shot": "S1", "start": 0, "end": 4, "frame": "wide"},
             {"shot": "S2", "start": 4, "end": 9, "frame": "close tracking shot"}]
    assert mf.sing_problems([{"from": 5.0, "to": 8.9}], shots) == []
    probs = mf.sing_problems([{"from": 1.0, "to": 3.0}, {"from": 6.0, "to": 9.5}], shots)
    assert "lips only follow in a close-up" in probs[0] and "runs past S2's cut" in probs[1]


def test_review_passes_and_take_score():
    good = {"overall": 4, "follows_guide": 4, "shots": [{"redo": False, "lips_ok": True}, {"redo": False, "lips_ok": True}]}
    lips = {"overall": 4, "follows_guide": 4, "shots": [{"redo": False, "lips_ok": False}, {"redo": False, "lips_ok": True}]}
    assert mf.review_passes(good) and not mf.review_passes(lips) and not mf.review_passes(None)
    assert not mf.review_passes({**good, "overall": 2})
    assert mf.take_score(good) > mf.take_score(lips)


def test_second_take_when_the_lips_fail_and_the_better_take_is_kept(setup):
    """Take 1's review finds a mouth moving where nobody sings: take 2 is made with Astra's fix in the prompt and kept."""
    tmp, r2, req = setup
    data = json.loads(req.read_text())
    data["video"].update(model="pika/pika-h3-flex/reference-to-video", price_key="pika-h3-flex-reference", resolution="480p")
    data["astra"] = {"write_prompt": False, "review": True}
    data["prompt_draft"] = "@Video1 guide, @Image1 Lena, @Image2 station."
    data["takes"] = 2
    data["cap_usd"] = 5
    req.write_text(json.dumps(data))
    reviews = iter([
        {"shots": [{"shot": "S1", "start": 0, "end": 4, "follows_guide": 4, "looks_real": 4, "lips": "she talks at 2 s",
                    "lips_ok": False, "problems": ["mouth moves"], "redo": True}],
         "character_consistency": 4, "follows_guide": 4, "looks_real": 4, "sound": "", "text_or_logos": "none",
         "overall": 4, "good_enough_for_a_paying_learner": False, "fix_first": ["S1: keep her mouth closed"], "summary": "Lips."},
        {"shots": [{"shot": "S1", "start": 0, "end": 4, "follows_guide": 4, "looks_real": 4, "lips": "no mouth moves",
                    "lips_ok": True, "problems": [], "redo": False}],
         "character_consistency": 4, "follows_guide": 4, "looks_real": 4, "sound": "", "text_or_logos": "none",
         "overall": 4, "good_enough_for_a_paying_learner": True, "fix_first": [], "summary": "Good."}])
    prompts = []

    def astra(video, images, text, schema, name, model):
        assert "lips_ok" in json.dumps(schema)
        return next(reviews), {"input_tokens": 100, "output_tokens": 10}, 0.2
    films = iter([colour_clip(tmp / "t1.mp4", 15, "red", "854x480"), colour_clip(tmp / "t2.mp4", 15, "blue", "854x480")])

    def maker(guide, images, prompt, duration):
        prompts.append(prompt)
        return next(films).as_uri()
    rep = mf.run(req, tmp / "out", r2mod=r2, astra=astra, video_maker=maker, balance=lambda: {"pika": 9.0})
    assert len(rep["takes"]) == 2 and rep["chosen_take"] == 2
    assert "Fix from the last take: S1: keep her mouth closed" in prompts[1]
    assert rep["r2"]["film"].endswith("pika-h3-flex-480p-take2.mp4") and r2.exists(rep["r2"]["film"])
    assert rep["astra_review"]["summary"] == "Good."
