"""Request bodies the paid steps send. Episode settings added for the lesson films (2026-11-12)."""
import build


def test_tts_sends_a_language_code_only_when_the_episode_sets_one():
    """English-only films need en-GB or Gemini reads British lines with an American voice; German/English mixes send none."""
    plain = build.tts_body({"voice": "Charon"}, "Hello")
    assert plain["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Charon"
    assert "languageCode" not in plain["generationConfig"]["speechConfig"]
    british = build.tts_body({"voice": "Charon", "tts_language": "en-GB"}, "Hello")
    assert british["generationConfig"]["speechConfig"]["languageCode"] == "en-GB"
    assert british["contents"][0]["parts"][0]["text"] == "Hello"


def test_atmee_clip_size_and_wording_come_from_the_episode():
    """Test films use 480 px (a third of the credits); a male presenter needs his own wording ("He speaks ...")."""
    default = build.atmee_body({}, "img", "aud", 9)
    assert default["resolution"] == {"width": 720, "height": 720} and default["prompt"] == build.PRESENTER_PROMPT
    assert default["image"] == "img" and default["audio"] == "aud" and default["durationSeconds"] == 9
    small = build.atmee_body({"presenter_px": 480, "presenter_prompt": "He speaks."}, "img", "aud", 5, seed=2)
    assert small["resolution"] == {"width": 480, "height": 480} and small["prompt"] == "He speaks." and small["seed"] == 2
    assert "seed" not in default


def test_line_windows_are_the_spoken_stretches_inside_one_presenter_clip():
    """The speaking check looks only at the moments a line is spoken, counted from the start of that clip."""
    tl = {"segments": {"intro": {"s": 0.0, "e": 9.0}, "outro": {"s": 26.46, "e": 35.46}},
          "lines": {"i1": {"s": 0.3, "e": 3.987}, "i2": {"s": 4.387, "e": 6.474}, "m1": {"s": 9.4, "e": 12.0},
                    "o1": {"s": 26.76, "e": 29.68}}}
    assert build.line_windows(tl, "intro") == [(0.3, 3.987), (4.387, 6.474)]
    assert build.line_windows(tl, "outro") == [(0.3, 3.22)]
