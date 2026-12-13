import film

CHART = {"months": ["Jan", "Feb", "Mar", "Apr"], "values": [2500, 2000, 10000, 9000], "ymax": 11000}


def test_every_number_spoken_in_english_is_a_chart_value_or_a_difference_between_two():
    ep = {"chart": CHART, "beats": [
        {"id": "a", "who": "ben", "say": "In March, sales rocketed by 8,000 units, from 2,000 to a peak of 10,000."},
        {"id": "b", "who": "host", "say": [["de", "Ganz oben:"], ["en", "Sales peaked at 10,500."]]},
        {"id": "c", "who": "ben", "say": "As you can see, 2025 was a year of ups and downs."},
    ]}
    assert film.number_problems(ep) == ["b: 10,500 is not on the chart"]


def test_spoken_lines_give_each_part_its_language_and_each_speaker_their_voice():
    ep = {"voices": {"host": "Sadaltager", "ben": "Puck"}, "beats": [
        {"id": "a2", "who": "host", "say": [["de", "Nach oben:"], ["en", "rise, increase, go up."]]},
        {"id": "p1w", "wait": 3},
        {"id": "m3", "who": "ben", "say": "We sold 2,500 units."},
        {"id": "j1", "james": {"src": "x.mp4", "from": 1, "to": 2}},
    ]}
    assert film.spoken_lines(ep) == [
        {"id": "a2", "who": "host", "voice": "Sadaltager",
         "parts": [{"text": "Nach oben:", "language": "de-DE"}, {"text": "rise, increase, go up.", "language": "en-GB"}]},
        {"id": "m3", "who": "ben", "voice": "Puck", "parts": [{"text": "We sold 2,500 units.", "language": "en-GB"}]},
    ]


def test_timeline_places_beats_one_after_another_with_short_gaps_a_talk_lead_and_a_longer_gap_before_a_chapter():
    ep = {"beats": [
        {"id": "h1", "who": "host", "talk": True, "say": [["de", "x"]]},
        {"id": "a2", "who": "host", "chapter": "Verben", "say": [["de", "y"]]},
        {"id": "p1w", "wait": 3},
        {"id": "m3", "who": "ben", "say": "z"},
        {"id": "j1", "james": {"src": "j.mp4", "from": 10.0, "to": 12.0}},
    ]}
    tl = film.timeline(ep, {"h1": 3.0, "a2": 2.0, "m3": 1.5})
    got = [(b["id"], b["start"], b["speech"], b["end"]) for b in tl["beats"]]
    assert got == [("h1", 0.0, [0.2, 3.2], 3.35), ("a2", 4.15, [4.15, 6.15], 6.15), ("p1w", 6.3, None, 9.3),
                   ("m3", 9.45, [9.45, 10.95], 10.95), ("j1", 11.3, [11.3, 13.3], 13.3)]
    assert tl["total"] == 14.3


def test_no_picture_stays_longer_than_four_seconds_except_the_end_screen_and_james():
    ep = {"beats": [{"id": "a", "show": {"chart": {}}}, {"id": "b", "show": {"clip": "m"}}, {"id": "j", "james": {}, "show": {"james": True}},
                    {"id": "e", "show": {"end": True}}]}
    tl = {"beats": [{"id": "a", "start": 0.0, "end": 8.7}, {"id": "b", "start": 9.0, "end": 12.0},
                    {"id": "j", "start": 12.0, "end": 19.0}, {"id": "e", "start": 19.0, "end": 24.0}], "total": 25.0}
    assert film.shots(ep, tl) == [
        {"beat": "a", "start": 0.0, "end": 3.0, "k": 0}, {"beat": "a", "start": 3.0, "end": 6.0, "k": 1},
        {"beat": "a", "start": 6.0, "end": 9.0, "k": 2}, {"beat": "b", "start": 9.0, "end": 12.0, "k": 0},
        {"beat": "j", "start": 12.0, "end": 19.0, "k": 0}, {"beat": "e", "start": 19.0, "end": 25.0, "k": 0}]


def test_chart_points_sit_in_the_middle_of_each_month_and_the_line_length_grows_point_by_point():
    pts = film.chart_points(CHART, box=(100, 0, 500, 400))
    assert [p[0] for p in pts] == [150.0, 250.0, 350.0, 450.0]
    assert [p[1] for p in pts] == [309.1, 327.3, 36.4, 72.7]
    assert film.drawn_length(pts, -1) == 0 and film.drawn_length(pts, 0) == 0
    assert film.drawn_length(pts, 2) == 409.3   # 101.64 + 307.61


def test_the_camera_frames_the_focus_months_and_a_second_framing_moves_closer():
    pts = film.chart_points(CHART, box=(100, 0, 500, 400))
    assert film.camera(pts, None, 0, view=(600, 400)) == (1.0, 0.0, 0.0)
    s0, x0, y0 = film.camera(pts, ["Feb", "Mar"], 0, view=(600, 400), months=CHART["months"])
    s1, x1, y1 = film.camera(pts, ["Feb", "Mar"], 1, view=(600, 400), months=CHART["months"])
    assert 1.0 <= s0 < s1 <= film.MAX_ZOOM
    for s, x, y in ((s0, x0, y0), (s1, x1, y1)):
        for px, py in pts[1:3]:
            assert 0 <= px * s + x <= 600 and 0 <= py * s + y <= 400


def test_captions_follow_the_speech_and_split_long_lines():
    ep = {"voices": {"host": "S", "ben": "P"}, "beats": [
        {"id": "a", "who": "host", "say": [["de", "Nach oben:"], ["en", "rise, increase, go up."]]},
        {"id": "w", "wait": 3},
        {"id": "b", "who": "ben", "say": "Exactly. In March, sales rocketed by 8,000 units, from 2,000 to a peak of 10,000."},
    ]}
    tl = {"beats": [{"id": "a", "speech": [0.4, 2.4]}, {"id": "w", "speech": None}, {"id": "b", "speech": [65.0, 71.0]}]}
    vtt = film.vtt(ep, tl)
    assert vtt.startswith("WEBVTT\n\n")
    assert "00:00:00.400 --> 00:00:02.400\nNach oben: rise, increase, go up." in vtt
    assert "00:01:05.000 --> 00:01:08.000\nBen: Exactly. In March, sales rocketed by 8,000 units," in vtt
    assert "00:01:08.000 --> 00:01:11.000\nfrom 2,000 to a peak of 10,000." in vtt


def test_chapters_start_at_zero_and_keep_ten_seconds_apart():
    ep = {"intro": "Einstieg", "beats": [{"id": "h1"}, {"id": "m0", "chapter": "Das Meeting"}, {"id": "a1", "chapter": "Verben"},
                                         {"id": "b1", "chapter": "Adverbien"}]}
    tl = {"beats": [{"id": "h1", "start": 0.0}, {"id": "m0", "start": 31.4}, {"id": "a1", "start": 125.9}, {"id": "b1", "start": 131.0}]}
    assert film.chapters(ep, tl) == ["0:00 Einstieg", "0:31 Das Meeting", "2:05 Verben"]


def test_the_second_framing_of_the_whole_chart_keeps_the_axis_labels_in_view():
    pts = film.chart_points({"values": [1000, 9000, 4000], "ymax": 11000}, box=(150, 70, 1540, 720))
    s, x, y = film.camera(pts, None, 1, view=(1600, 820))
    assert s > 1.0
    assert 132 * s + x >= 60          # the y labels end at x = 132
    assert 764 * s + y <= 810         # the month labels sit at y = 764


def test_the_short_plan_cuts_whole_beats_from_the_film_and_stays_under_a_minute():
    tl = {"beats": [{"id": "c1", "start": 0.0, "end": 2.5}, {"id": "c2", "start": 2.85, "end": 5.0}, {"id": "h1", "start": 5.35, "end": 9.5},
                    {"id": "a4", "start": 120.0, "end": 124.0}], "total": 400.0}
    ep = {"short": [{"from": "c1", "to": "c2", "head": "A"}, {"from": "a4", "to": "a4", "head": "B", "key": "rocket"}]}
    plan = film.short_plan(ep, tl)
    assert plan["segments"] == [{"src": 0.0, "dur": 5.3, "at": 0.0, "head": "A", "key": ""},
                                {"src": 120.0, "dur": 4.3, "at": 5.3, "head": "B", "key": "rocket"}]
    assert plan["total"] == round(5.3 + 4.3 + film.SHORT_END, 2) and plan["total"] <= 60


def test_english_parts_carry_the_speakers_accent_notes_so_the_voice_stays_british():
    ep = {"voices": {"host": "S", "ben": "A"}, "profiles": {"ben": "Ben, a British analyst", "host": "a German teacher quoting English"}, "beats": [
        {"id": "a2", "who": "host", "say": [["de", "Nach oben:"], ["en", "rise."]]},
        {"id": "m3", "who": "ben", "say": "We sold 2,500 units."}]}
    lines = film.spoken_lines(ep)
    assert "notes" not in lines[0]["parts"][0]
    assert lines[0]["parts"][1]["notes"].startswith("# AUDIO PROFILE: a German teacher quoting English")
    assert "Received Pronunciation" in lines[1]["parts"][0]["notes"] and lines[1]["parts"][0]["notes"].endswith("#### TRANSCRIPT\n")


def test_the_closer_framing_never_cuts_off_a_focus_point_even_on_a_steep_fall():
    chart = {"values": [9000, 9000, 7000, 8000, 8000, 1000, 2500, 4000], "ymax": 11000}
    months = ["a", "b", "c", "d", "e", "f", "g", "h"]
    pts = film.chart_points(chart, box=(150, 70, 1540, 720))
    for k in (0, 1):
        s, x, y = film.camera(pts, ["e", "f"], k, view=(1600, 820), months=months)
        for px, py in (pts[4], pts[5]):
            assert 40 <= px * s + x <= 1560 and 40 <= py * s + y <= 780, (k, s)


def test_an_on_camera_talk_is_framed_tightly_so_the_presenter_is_never_idle_for_long():
    assert film.TALK_LEAD <= 0.2 and film.TALK_TAIL <= 0.2


def test_a_spoken_part_matches_its_text_numbers_spoken_as_words_count_and_invented_words_do_not():
    assert film.words_match("Sales rose by 8,000.", "sales rose by eight thousand") == (1.0, 0.0)
    assert film.words_match("Jan · 2,500 units", "january two thousand five hundred units")[0] < 1.0
    cov, extra = film.words_match("From", "From if I were to go, the if I were to go part is what we call the conditional.")
    assert cov == 1.0 and extra > 0.8
    assert film.words_match("by 8,000.", "by 8000 pounds")[1] > 0.3
    assert film.part_ok("Sales dipped in July.", "So, sales dipped in July.") is False
    assert film.part_ok("Sales dipped in July.", "Sales dipped in July.") is True
    assert film.part_ok("From", "from") is True


def test_a_one_word_part_only_has_to_stay_one_word_because_asr_mishears_single_words():
    assert film.part_ok("wird:", "Wirt.") is True
    assert film.part_ok("From", "From if I were to go the conditional") is False
    assert film.part_ok("by 8,000.", "by 8000 pounds") is False


def test_the_captions_carry_james_words_at_his_cue_times():
    ep = {"beats": [{"id": "j2", "james": {"src": "j.mp4", "from": 10.0, "to": 20.0}, "show": {"james": {"cues": [
        {"at": 0.0, "en": "A lot of students watch films.", "de": "x"}, {"at": 6.0, "en": "It won't help.", "de": "y"}]}}}]}
    vtt = film.vtt(ep, film.timeline(ep, {}))
    assert "00:00:00.000 --> 00:00:06.000\nJames: A lot of students watch films." in vtt
    assert "00:00:06.000 --> 00:00:10.000\nJames: It won't help." in vtt
