import film
import page

EP = {"slug": "x", "title": "Grafiken", "header": {"left": "BUSINESS ENGLISH", "right": "Grafiken"}, "voices": {"host": "S", "ben": "P", "sarah": "K"},
      "chart": {"title": "Shine Limited · Sales 2025", "unit": "units", "months": ["Jan", "Feb", "Mar"], "values": [2500, 2000, 10000], "ymax": 11000, "ystep": 2000},
      "beats": [{"id": "m4", "who": "ben", "say": "In February, sales fell slightly to 2,000.", "de": "Im Februar …", "hi": ["fell slightly"], "show": {"chart": {"to": "Feb"}}}]}
TL = {"beats": [{"id": "m4", "start": 0.0, "speech": [0.0, 3.0], "end": 3.0}], "total": 4.0}


def test_the_page_is_one_hyperframes_composition_with_the_mix_and_a_registered_timeline():
    html = page.page(EP, TL, film.shots(EP, TL), {})
    assert 'data-composition-id="main"' in html and 'data-duration="4.0"' in html
    assert '<audio id="mix" src="assets/mix.wav" data-start="0" data-duration="4.0"' in html
    assert 'window.__timelines["main"] = tl' in html


FULL = {**EP, "beats": [
    {"id": "h1", "who": "host", "talk": True, "say": [["en", "Went down a lot."], ["de", "Schwach."]],
     "board": {"kicker": "IM MEETING", "title": "Wie beschreibt man das?", "lines": [{"html": "<s>went down a lot</s>", "on": "Went down"}]}},
    {"id": "m1", "who": "sarah", "say": "Ben, can you take us through last year's sales?", "de": "Ben, können Sie …", "show": {"clip": "m-wide"}},
    {"id": "m4", "who": "ben", "say": "In February, sales fell slightly to 2,000.", "de": "Im Februar …", "hi": ["fell slightly"], "show": {"chart": {"to": "Feb"}}},
    {"id": "a4", "who": "host", "say": [["de", "Sehr schnell nach oben:"], ["en", "rocket. Sales rocketed in March."]],
     "show": {"chart": {"focus": ["Feb", "Mar"], "mark": {"at": "Mar", "text": "rocketed", "dir": "up"}}}},
    {"id": "a2", "who": "host", "say": [["de", "Nach oben:"], ["en", "rise, increase."]],
     "show": {"card": {"kind": "list", "dir": "up", "kicker": "NACH OBEN", "items": [{"en": "rise", "de": "steigen"}, {"en": "increase", "de": "zunehmen"}]}}},
    {"id": "p1w", "wait": 3, "show": {"card": {"kind": "drill", "cue": "Sales increased dramatically.", "countdown": True}}},
    {"id": "t1", "who": "host", "say": [["de", "Titel."]], "show": {"title": True}},
    {"id": "j1", "james": {"src": "j.mp4", "from": 48.6, "to": 55.95}, "show": {"james": {"en": ["Your brain is not a sponge."], "de": "Ihr Gehirn …"}}},
    {"id": "z1", "who": "host", "say": [["de", "Hausaufgabe."]], "show": {"homework": True}},
    {"id": "e1", "who": "host", "say": [["de", "Ende."]], "show": {"end": True}},
], "homework": {"title": "Website visitors 2025", "unit": "visitors", "months": ["Jan", "Feb", "Mar"], "values": [3000, 3500, 4000], "ymax": 12000, "ystep": 2000}}
MEDIA = {"talk": {"h1": {"src": "assets/talk-h1.mp4", "media_start": 0.6, "seconds": 5.0}},
         "clips": {"m-wide": {"src": "assets/clip-m-wide.mp4", "seconds": 7.0}},
         "james": {"src": "assets/james.mp4"}, "still": "assets/meet-wide.jpg", "host": "assets/host.jpg"}


def test_every_beat_gets_its_picture_at_its_start_time():
    durs = {"h1": 2.0, "m1": 2.5, "m4": 3.0, "a4": 3.2, "a2": 2.0, "t1": 1.5, "z1": 2.0, "e1": 1.0}
    tl = film.timeline(FULL, durs)
    html = page.page(FULL, tl, film.shots(FULL, tl), MEDIA)
    start = {b["id"]: b["start"] for b in tl["beats"]}
    for bid in ("h1", "m1", "a2", "p1w", "t1", "j1", "z1", "e1"):
        assert f'id="s_{bid}"' in html and f'show("#s_{bid}", {start[bid]}' in html, bid
    for bid in ("m4", "a4"):
        assert f'show("#chartScene", {start[bid]}' in html, bid
    assert 'src="assets/talk-h1.mp4"' in html and 'data-media-start="0.4"' in html   # voice 0.6 s into the clip, picture 0.2 s before it
    assert 'src="assets/clip-m-wide.mp4"' in html and 'src="assets/james.mp4"' in html and 'data-media-start="48.6"' in html
    assert '<span class="hi">fell slightly</span>' in html
    assert '>rocketed<' in html and '>increase<' in html and 'Sales increased dramatically.' in html
    assert 'Website visitors 2025' in html and 'Your brain is not a sponge.' in html


def test_the_presenter_clip_starts_with_his_voice_so_the_lips_match():
    beats = [FULL["beats"][0]]
    ep = {**FULL, "beats": beats}
    tl = film.timeline(ep, {"h1": 2.0})
    media = {**MEDIA, "talk": {"h1": {"src": "assets/talk-h1.mp4", "media_start": 0.0, "seconds": 2.6}}}
    html = page.page(ep, tl, film.shots(ep, tl), media)
    speech = tl["beats"][0]["speech"][0]
    assert f'src="assets/talk-h1.mp4" data-start="{speech}" data-duration="2.6" data-media-start="0.0"' in html


def test_james_clip_cut_to_his_words_plays_from_its_own_start():
    ep = {**FULL, "beats": [FULL["beats"][7]]}
    tl = film.timeline(ep, {})
    media = {**MEDIA, "james": {"src": "assets/james-j1.mp4", "media_start": 0.0}}
    html = page.page(ep, tl, film.shots(ep, tl), media)
    assert 'src="assets/james-j1.mp4" data-start="0.0" data-duration="7.35" data-media-start="0.0"' in html


def test_the_chart_ends_above_the_subtitle_zone_and_the_header_sits_on_its_own_dark_pill():
    left, top, w, h = page.CHART_RECT
    assert top + h <= page.SUB_TOP - 10
    assert abs(w / h - page.VIEW[0] / page.VIEW[1]) < 0.01
    assert "#head span { background: rgba(8,16,26,.72)" in page.CSS


def test_a_dialogue_chart_beat_labels_the_new_point_with_month_and_value_and_clipped_axis_labels_are_allowed_to_overlap():
    tl = film.timeline(EP, {"m4": 3.0})
    html = page.page(EP, tl, film.shots(EP, tl), {})
    assert ">Feb · 2,000<" in html
    assert '<g class="axis" data-layout-allow-overlap>' in html


def test_labels_read_well_a_fall_is_labelled_below_its_point_captions_join_parts_and_a_learner_pause_repeats_the_question():
    ep = {**EP, "chart": {**EP["chart"], "months": ["Jan", "Feb", "Mar"], "values": [9000, 1000, 4000]}, "beats": [
        {"id": "m13", "who": "ben", "say": "Sales fell to 1,000.", "show": {"chart": {"to": "Feb"}}},
        {"id": "r3", "who": "host", "say": [["en", "By"], ["de", "zeigt den Unterschied:"], ["en", "Sales fell by 8,000."]],
         "show": {"chart": {"focus": ["Jan", "Feb"], "bracket": {"from": "Jan", "to": "Feb", "text": "by 8,000"}}}},
        {"id": "y2w", "wait": 3, "show": {"chart": {"focus": ["Jan", "Feb"], "ask": True, "countdown": True, "question": "What happened in February?"}}},
    ]}
    tl = film.timeline(ep, {"m13": 2.0, "r3": 3.0})
    html = page.page(ep, tl, film.shots(ep, tl), {})
    pts = film.chart_points(ep["chart"], page.CHART_BOX)
    feb_y = pts[1][1]
    tag = html.split(">Feb · 1,000<")[0].rsplit("<text", 1)[1]
    assert float(tag.split(' y="')[1].split('"')[0]) > feb_y
    assert '>By · Sales fell <span class="hi">by 8,000</span>.<' in html
    assert "What happened in February?" in html
    assert ".sub { position: absolute; left: 0; right: 0; bottom: 26px; margin: 0 auto; width: fit-content;" in page.CSS


def test_the_homework_chart_never_zooms_so_far_that_its_numbers_are_cut_off():
    ep = {**FULL, "beats": [FULL["beats"][8]]}
    tl = film.timeline(ep, {"z1": 9.0})
    html = page.page(ep, tl, film.shots(ep, tl), MEDIA)
    scales = [float(p.split(",")[0]) for p in html.split('tl.to("#cam_hw_z1", {scale: ')[1:]]
    assert scales and max(scales) <= 1.05


def test_a_caption_drops_the_comma_a_part_ends_with():
    ep = {**FULL, "beats": [{"id": "y8", "who": "host", "say": [["de", "Klingt viel besser als"], ["en", "went down a lot,"], ["de", "oder?"]], "show": {"clip": "m-wide"}}]}
    tl = film.timeline(ep, {"y8": 2.0})
    html = page.page(ep, tl, film.shots(ep, tl), MEDIA)
    assert '<div class="caption">went down a lot</div>' in html


def test_the_short_page_plays_each_cut_of_the_film_with_its_headline_on_a_phone_sized_card():
    plan = {"segments": [{"src": 0.0, "dur": 5.3, "at": 0.0, "head": "Die Chefin fragt …", "key": ""},
                         {"src": 120.0, "dur": 4.3, "at": 5.3, "head": "Sehr schnell hoch", "key": "rocket ↗"}], "total": 12.1}
    html = page.short_page({"title": "Grafiken auf Englisch beschreiben", "header": {"left": "BUSINESS ENGLISH"}}, plan)
    assert 'data-width="1080" data-height="1920"' in html and 'data-duration="12.1"' in html
    assert 'src="assets/film.mp4" data-start="5.3" data-duration="4.3" data-media-start="120.0"' in html
    assert "Sehr schnell hoch" in html and "rocket ↗" in html and "Ganzes Video" in html
    assert '<audio id="mix" src="assets/short.wav"' in html


def test_a_clip_plays_on_through_the_crossfade_so_it_never_snaps_back_to_its_first_frame():
    ep = {**FULL, "beats": [FULL["beats"][1], {"id": "m2", "who": "ben", "say": "x", "show": {"clip": "m-wide"}}]}
    tl = film.timeline(ep, {"m1": 2.5, "m2": 2.0})
    html = page.page(ep, tl, film.shots(ep, tl), MEDIA)
    span = round(tl["beats"][1]["start"] - tl["beats"][0]["start"] + page.FADE, 2)
    assert f'src="assets/clip-m-wide.mp4" data-start="0.0" data-duration="{span}"' in html


def test_each_month_gets_its_point_when_the_line_reaches_it_and_the_line_is_hidden_until_it_is_drawn():
    tl = film.timeline(EP, {"m4": 3.0})
    html = page.page(EP, tl, film.shots(EP, tl), {})
    assert html.count('class="dot"') == 3
    assert 'id="ln" ' in html and 'opacity="0"' in html.split('id="ln" ')[1].split("/>")[0]
    assert 'tl.set("#ln", {opacity: 1}' in html
    assert 'tl.to("#dot1", {opacity: 1' in html and 'tl.to("#dot2", {opacity: 1' not in html


def test_a_host_caption_highlights_the_phrases_the_beat_names():
    ep = {**EP, "beats": [{"id": "k2", "who": "host", "say": [["de", "Ganz oben:"], ["en", "Sales peaked at 10,000."], ["de", "Oder:"], ["en", "Sales reached a peak of 10,000."]],
                           "hi": ["peaked at", "reached a peak of"], "show": {"chart": {"focus": ["Feb", "Mar"], "mark": {"at": "Mar", "text": "peak", "dir": "up"}}}}]}
    tl = film.timeline(ep, {"k2": 4.0})
    html = page.page(ep, tl, film.shots(ep, tl), {})
    assert 'Sales <span class="hi">peaked at</span> 10,000. · Sales <span class="hi">reached a peak of</span> 10,000.' in html


def test_a_band_marks_the_months_on_the_whole_chart_so_the_axes_stay_readable_and_a_ghost_shows_the_shape():
    ep = {**EP, "beats": [{"id": "m2", "who": "ben", "say": "ups and downs", "show": {"chart": {"to": -1, "ghost": True}}},
                          {"id": "y2", "who": "sarah", "say": "What happened in March?", "show": {"chart": {"band": ["Feb", "Mar"], "ask": True}}}]}
    tl = film.timeline(ep, {"m2": 2.0, "y2": 2.0})
    html = page.page(ep, tl, film.shots(ep, tl), {})
    assert 'id="band_y2"' in html and 'id="ghost_m2"' in html
    y2 = tl["beats"][1]["start"]
    assert f'tl.to("#cam_ln", {{scale: 1.0, x: 0.0, y: 0.0, transformOrigin: "0 0", duration: 0.7, ease: "power2.inOut"}}, {y2});' in html


def test_the_meeting_screen_picture_shows_the_whole_chart_drawn():
    html = page.screen_chart_page(EP)
    assert 'data-width="1600" data-height="900"' in html and "Shine Limited · Sales 2025" in html
    assert 'stroke-dashoffset="0"' in html and html.count('class="dot"') == 3


def test_a_dialogue_subtitle_leaves_with_its_line_not_with_the_crossfade_and_wraps_evenly():
    ep = {**FULL, "beats": [FULL["beats"][1], {"id": "m2", "who": "ben", "say": "x", "show": {"clip": "m-wide"}}]}
    tl = film.timeline(ep, {"m1": 2.5, "m2": 2.0})
    html = page.page(ep, tl, film.shots(ep, tl), MEDIA)
    stop = tl["beats"][1]["start"]
    assert 'id="sub_m1"' in html and f'tl.set("#sub_m1", {{opacity: 0}}, {stop});' in html
    assert ".sub .en { font-size: 42px; line-height: 1.25; font-weight: 400; text-wrap: balance;" in page.CSS


def test_a_rising_points_label_sits_clear_above_its_dot():
    ep = {**EP, "beats": [{"id": "m6", "who": "ben", "say": "Sales rocketed to 10,000.", "show": {"chart": {"to": "Mar"}}}]}
    tl = film.timeline(ep, {"m6": 2.0})
    html = page.page(ep, tl, film.shots(ep, tl), {})
    pts = film.chart_points(ep["chart"], page.CHART_BOX)
    s0 = film.camera(pts, ["Feb", "Mar"], 0, page.VIEW, ep["chart"]["months"])[0]
    tag = html.split(">Mar · 10,000<")[0].rsplit("<text", 1)[1]
    assert pts[2][1] - float(tag.split(' y="')[1].split('"')[0]) >= 40 / s0


def test_each_cut_in_the_short_hides_the_films_dissolve_from_the_scene_before():
    plan = {"segments": [{"src": 0.0, "dur": 5.3, "at": 0.0, "head": "A", "key": ""}, {"src": 120.0, "dur": 4.3, "at": 5.3, "head": "B", "key": ""}], "total": 12.1}
    html = page.short_page({"title": "T", "header": {"left": "B"}}, plan)
    assert f'tl.set("#sv1", {{opacity: 0}}, 5.3); tl.to("#sv1", {{opacity: 1, duration: 0.12}}, {round(5.3 + page.FADE, 2)});' in html


def test_each_james_scene_plays_its_own_clip():
    j2 = {"id": "j2", "james": {"src": "j.mp4", "from": 29.6, "to": 48.8}, "show": {"james": {"en": ["A lot of students"], "de": "Viele"}}}
    ep = {**FULL, "beats": [FULL["beats"][7], j2]}
    tl = film.timeline(ep, {})
    media = {**MEDIA, "james_clips": {"j1": {"src": "assets/james-j1.mp4", "media_start": 0.0}, "j2": {"src": "assets/james-j2.mp4", "media_start": 0.0}}}
    html = page.page(ep, tl, film.shots(ep, tl), media)
    assert 'src="assets/james-j1.mp4"' in html and 'src="assets/james-j2.mp4"' in html and 'src="assets/james.mp4"' not in html


def test_a_long_james_clip_shows_his_words_cue_by_cue_with_the_key_phrase_marked():
    j = {"id": "j2", "james": {"src": "j.mp4", "from": 29.6, "to": 48.8}, "show": {"james": {"cues": [
        {"at": 0.0, "en": "A lot of students watch films.", "de": "Viele schauen Filme."},
        {"at": 13.8, "en": "It won't help you present the latest figures.", "de": "Es hilft nicht.", "hi": ["present the latest figures"]}]}}}
    ep = {**FULL, "beats": [j]}
    tl = film.timeline(ep, {})
    html = page.page(ep, tl, film.shots(ep, tl), MEDIA)
    assert 'tl.fromTo("#q_j2_0", {opacity: 0}, {opacity: 1, duration: 0.2}, 0.0); tl.set("#q_j2_0", {opacity: 0}, 13.8);' in html
    assert 'tl.fromTo("#q_j2_1", {opacity: 0}, {opacity: 1, duration: 0.2}, 13.8);' in html
    assert '<span class="hi">present the latest figures</span>' in html and 'Viele schauen Filme.' in html


def test_the_james_box_holds_his_last_frame_until_the_scene_fades():
    ep = {**FULL, "beats": [FULL["beats"][7]]}
    tl = film.timeline(ep, {})
    html = page.page(ep, tl, film.shots(ep, tl), {**MEDIA, "james_last": {"j1": "assets/james-j1-last.jpg"}})
    assert '<img class="last" src="assets/james-j1-last.jpg" alt="">' in html
