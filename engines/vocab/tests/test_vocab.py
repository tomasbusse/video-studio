import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import vocab

AIRPORT = json.loads((HERE / "fixtures" / "airport-timeline.json").read_text())


def test_timeline_reproduces_the_airport_film_from_its_line_lengths():
    # the first film of the series was timed by hand; the same line lengths must give the same film
    tl = vocab.timeline(AIRPORT["dur"], n_words=6, n_quiz=6, hook=["h1", "h2"], outro=["o1", "o2", "o3"])
    assert tl["pos"] == AIRPORT["pos"]
    assert tl["seg"] == AIRPORT["seg"]
    assert tl["total"] == AIRPORT["total"]


EP = {
    "slug": "restaurant-english",
    "header": {"left": "RESTAURANT ENGLISH", "right": "A2 · 6 Sätze"},
    "hook": {"say": ["Gehen Sie bald in England essen?", "Diese sechs Ausdrücke brauchen Sie im Restaurant. Und am Ende gibt es ein kleines Quiz!"],
             "board": ["Gehen Sie bald in England essen?", "6 Sätze für das Restaurant", "+ Quiz am Ende"]},
    "words": [{"id": f"w{n}", "en": en, "de": "= " + en, "example": "„" + en + ".“", "note": "US-Englisch: x" if n == 2 else None,
               "say_a": en + ".", "say_b": en + "."} for n, en in enumerate(["a table for two", "starter", "main course", "allergic to", "the bill", "service charge"], 1)],
    "quiz": {"intro": "Quiz!", "end": "Wie viele hatten Sie richtig?",
             "items": [{"word": "w5", "options": ["starter", "the bill", "a table for two"], "answer": 1, "say": "The bill!"}] * 6},
    "outro": {"say": ["a", "b", "c"], "board": ["Benutzen Sie die neuen Ausdrücke!", "Konversationskurse", "mit Lehrkräften", "simmonds.online"]},
}


def test_page_builds_both_shapes_from_the_episode_and_its_timeline():
    tl = vocab.timeline(AIRPORT["dur"], n_words=6, n_quiz=6, hook=["h1", "h2"], outro=["o1", "o2", "o3"])
    tall, wide = vocab.page(EP, tl, "portrait"), vocab.page(EP, tl, "landscape")
    assert 'data-duration="101.33" data-width="1080" data-height="1920"' in tall
    assert 'data-duration="101.33" data-width="1920" data-height="1080"' in wide
    assert "assets/atmee-hook.mp4" in tall and "assets/atmee-hook-169.mp4" in wide and "assets/atmee-outro-169.mp4" in wide
    for html in (tall, wide):
        assert ">RESTAURANT ENGLISH<" in html and ">service charge<" in html and "US-Englisch: x" in html
        assert 'write("#w1_t", 13.7, 0.55)' in html and 'write("#w1_e", 16.55, 0.9)' in html   # the word as it is said, then its example
        assert 'show("#qi1", 52.72, 57.69)' in html
    # a long phrase gets a smaller chalk size so it stays on one line in its column
    assert 'id="w1_t" class="w abs word y bold" style="font-size:' in tall
    assert 'id="w2_t" class="w abs word y bold">' in tall                              # a short word keeps the board size
    # the ring goes round the right answer: option B in both shapes
    assert 'id="q1o1" class="w abs opt" style="top:1120px"' in tall and 'id="q1ring" class="qring" style="top:1115px"' in tall
    assert 'id="q1o1" class="w abs opt" style="top:560px"' in wide and 'id="q1ring" class="qring" style="top:555px"' in wide
    assert 'tl.to(["#q1o0","#q1o2"]' in tall


def test_the_quiz_end_lines_do_not_overlap_on_the_tall_board():
    # "Wie viele hatten Sie richtig?" takes two lines at 84 px in 9:16; the next line used to sit on its second line
    tl = vocab.timeline(AIRPORT["dur"], n_words=6, n_quiz=6, hook=["h1", "h2"], outro=["o1", "o2", "o3"])
    assert 'id="qzE2" class="w abs y" style="left:70px;right:70px;top:1370px' in vocab.page(EP, tl, "portrait")
