import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import music_video as mv


def test_frame_plan_keeps_the_cuts_on_the_beat():
    parts = [{"use": [0, 15.0]}, {"use": [0, 14.434]}, {"use": [0, 14.434]}, {"use": [0, 15.0]}]
    plan, total = mv.frame_plan(parts, 24)
    assert abs(total - 58.868) < 1e-9
    assert sum(p["frames"] for p in plan) == round(58.868 * 24)
    starts = [0, 15.0, 29.434, 43.868]
    for p, s in zip(plan, starts):
        assert abs(p["film_start"] - s) <= 0.5 / 24 + 1e-9   # never more than half a frame off the beat


def test_captions_use_film_time_and_the_highlight_is_gold():
    req = {"captions": [{"from": 10.64, "to": 15.76, "text": "I've been working late", "highlight": "I've been working"},
                        {"from": 70, "to": 72, "text": "after the end"}],
           "title": {"text": "Title", "from": 1.2, "to": 5.4}}
    ass = mv.captions_ass(req, 0.293, 58.868, (1920, 1080))
    assert "0:00:10.35,0:00:15.47,Lyric" in ass
    assert "{\\c" + mv.GOLD + "}I've been working{\\c&H00FFFFFF&} late" in ass
    assert "after the end" not in ass
    srt = mv.captions_srt(req, 0.293, 58.868)
    assert "00:00:10,347 --> 00:00:15,467\nI've been working late" in srt and "after the end" not in srt


def test_braces_in_lyrics_cannot_become_ass_tags():
    assert mv.highlighted("a {b} c", None) == "a (b) c"
