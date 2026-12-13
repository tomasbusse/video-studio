import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import build_vocab
from test_vocab import EP


def test_lines_lists_every_spoken_line_with_its_language():
    ls = build_vocab.lines(EP)
    ids = [l["id"] for l in ls]
    assert ids == ["h1", "h2"] + [f"w{n}{p}" for n in range(1, 7) for p in "ab"] + ["q0"] + [f"a{n}" for n in range(1, 7)] + ["qe", "o1", "o2", "o3"]
    by = {l["id"]: l for l in ls}
    # German narration and the mixed word lines go without a language; the English sentences a guest says are British
    assert by["h1"]["language"] is None and by["w1a"]["language"] is None and by["qe"]["language"] is None
    assert by["w1b"]["language"] == "en-GB" and by["a1"]["language"] == "en-GB"
    assert by["w1b"]["text"] == EP["words"][0]["say_b"] and by["a1"]["text"] == "The bill!"


def test_a_word_line_is_spoken_in_two_parts_so_the_german_keeps_a_german_voice():
    # one call for "Pay by card. Mit Karte zahlen." carried the English accent into the German half (2026-11-21)
    w = {l["id"]: l for l in build_vocab.lines(EP)}["w1a"]
    assert w["parts"] == [{"text": "a table for two.", "language": "en-GB"}, {"text": "= a table for two", "language": "de-DE"}] or \
        [p["language"] for p in w["parts"]] == ["en-GB", "de-DE"]
    ep = {**EP, "words": [{**EP["words"][0], "say_a": "Pay by card. Mit Karte zahlen."}] + EP["words"][1:]}
    w = {l["id"]: l for l in build_vocab.lines(ep)}["w1a"]
    assert w["parts"] == [{"text": "Pay by card.", "language": "en-GB"}, {"text": "Mit Karte zahlen.", "language": "de-DE"}]
    assert "parts" not in {l["id"]: l for l in build_vocab.lines(ep)}["w1b"]


def test_a_wide_presenter_clip_can_be_cut_from_the_tall_one_when_atmee_cannot_sell_another():
    # 2026-11-21: the Atmee key reached its spend cap after three of four clips; the fourth is the third, cut wide
    assert build_vocab.wide_from_tall(200) == "crop=720:405:0:200,scale=1280:720:flags=lanczos"
    assert build_vocab.wide_from_tall(0) == "crop=720:405:0:0,scale=1280:720:flags=lanczos"


def test_the_sound_is_mixed_before_the_pages_are_checked():
    # hyperframes check fails on a page whose <audio> file is not there yet (2026-11-21)
    assert build_vocab.STAGES.index("mix") < build_vocab.STAGES.index("html")


def test_the_whole_tall_clip_is_set_into_the_wide_picture_over_a_blurred_copy():
    # a 16:9 crop of the 9:16 clip cut off her mouth or her head (2026-11-21): keep the whole clip, fill the sides with a blur
    f = build_vocab.tall_in_wide()
    assert "scale=-2:720" in f and "boxblur" in f and "overlay=(W-w)/2:0" in f and "crop=1280:720" in f
