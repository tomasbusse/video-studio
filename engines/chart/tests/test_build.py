import build


EP = {"voices": {"host": "Sadaltager", "ben": "Puck"}, "beats": [
    {"id": "a2", "who": "host", "say": [["de", "Nach oben:"], ["en", "rise."]]},
    {"id": "m3", "who": "ben", "say": "We sold 2,500 units."},
]}


def test_the_voice_stage_speaks_each_line_once_and_names_the_file_after_voice_and_text(tmp_path):
    said = []
    fake = lambda line, out: (said.append(line["id"]), out.write_bytes(b"RIFF"))
    build.stage_voice(tmp_path, EP, speak=fake)
    build.stage_voice(tmp_path, EP, speak=fake)
    assert said == ["a2", "m3"]
    files = sorted(p.name for p in (tmp_path / "assets" / "lines").iterdir())
    assert len(files) == 2 and files[0].startswith("a2-") and files[1].startswith("m3-")
    changed = {**EP, "beats": [{**EP["beats"][1], "say": "We sold 2,000 units."}]}
    build.stage_voice(tmp_path, changed, speak=fake)
    assert said == ["a2", "m3", "m3"]


def test_main_refuses_an_unknown_stage_before_doing_anything(tmp_path):
    (tmp_path / "episode.json").write_text('{"beats": []}')
    try:
        build.main([str(tmp_path), "voice", "nonsense"])
    except SystemExit as e:
        assert "unknown stage: nonsense" in str(e)
    else:
        raise AssertionError("no exit")
    assert not (tmp_path / "assets").exists()


def test_the_mix_places_each_voice_at_its_speech_start_without_any_music():
    f = build.mix_filter([("a.wav", 0.4), ("b.wav", 12.25)], total=20.0)
    assert "[0:a]aformat=sample_rates=48000:channel_layouts=mono,adelay=400|400[v0]" in f
    assert "[1:a]aformat=sample_rates=48000:channel_layouts=mono,adelay=12250|12250[v1]" in f
    assert f.endswith("[v0][v1]amix=inputs=2:normalize=0,apad=whole_dur=20.0,atrim=0:20.0[out]")


def test_a_talk_is_ordered_in_whole_seconds_and_a_talk_over_nine_and_a_half_seconds_is_refused():
    assert build.talk_order("h1", 6.2) == 7
    try:
        build.talk_order("z3", 9.8)
    except SystemExit as e:
        assert "z3" in str(e) and "9.8" in str(e)
    else:
        raise AssertionError("long talk accepted")


def test_the_clips_stage_buys_each_meeting_clip_once_and_again_only_when_its_prompt_changes(tmp_path):
    (tmp_path / "s.png").write_bytes(b"png")
    ep = {"clips": {"m-wide": {"still": "s.png", "prompt": "Ben gestures."}}}
    bought = []
    def fake(prompt, still, out):
        bought.append(prompt)
        out.write_bytes(b"mp4")
        return 0.14
    build.stage_clips(tmp_path, ep, make=fake)
    build.stage_clips(tmp_path, ep, make=fake)
    assert bought == ["Ben gestures."] and (tmp_path / "assets" / "clip-m-wide.mp4").exists()
    ep["clips"]["m-wide"]["prompt"] = "Ben points."
    build.stage_clips(tmp_path, ep, make=fake)
    assert bought == ["Ben gestures.", "Ben points."]


def test_the_composition_names_each_clip_by_its_role():
    ep = {"beats": [{"id": "h1", "talk": True}, {"id": "m1"}, {"id": "j1", "james": {"src": "j.mp4", "from": 1.0, "to": 3.0}}],
          "clips": {"m-wide": {"still": "stills/meet-wide.png", "prompt": "x"}}}
    m = build.comp_media(ep, talk_seconds={"h1": 4.2}, clip_seconds={"m-wide": 7.29})
    assert m["talk"] == {"h1": {"src": "assets/talk-h1.mp4", "media_start": 0.0, "seconds": 4.2}}
    assert m["clips"] == {"m-wide": {"src": "assets/clip-m-wide.mp4", "seconds": 7.29, "still": "assets/still-m-wide.jpg"}}
    assert m["james"] == {"src": "assets/james-j1.mp4", "media_start": 0.0}
    assert m["still"] == "assets/still-m-wide.jpg" and m["host"] == "assets/host.jpg"


def test_the_stages_run_in_film_order_and_end_with_render_master_qc_and_the_short():
    assert build.STAGES == ["voice", "layout", "presenter", "clips", "screens", "html", "render", "master", "qc", "short"]


def test_the_short_sound_is_the_films_sound_at_each_cut_with_short_fades_and_a_quiet_tail():
    segs = [{"src": 0.0, "dur": 5.3, "at": 0.0}, {"src": 120.0, "dur": 4.3, "at": 5.3}]
    f = build.short_audio_filter(segs, end=2.5)
    assert "[0:a]atrim=0.0:5.3,asetpts=N/SR/TB,afade=t=in:d=0.04,afade=t=out:st=5.22:d=0.08[s0]" in f
    assert "[0:a]atrim=120.0:124.3,asetpts=N/SR/TB,afade=t=in:d=0.04,afade=t=out:st=4.22:d=0.08[s1]" in f
    assert f.endswith("[s0][s1]concat=n=2:v=0:a=1,apad=pad_dur=2.5[out]")


def test_the_accent_notes_go_in_front_of_the_english_text_sent_to_gemini():
    line = {"parts": [{"text": "Nach oben:", "language": "de-DE"}, {"text": "rise.", "language": "en-GB", "notes": "# AUDIO PROFILE: x\n#### TRANSCRIPT\n"}]}
    assert build.tts_parts(line) == [{"text": "Nach oben:", "language": "de-DE"}, {"text": "# AUDIO PROFILE: x\n#### TRANSCRIPT\nrise.", "language": "en-GB"}]


def test_a_talk_clip_keeps_its_lead_in_so_the_presenter_moves_before_he_speaks():
    ep = {"beats": [{"id": "h1", "talk": True}], "clips": {}}
    m = build.comp_media(ep, talk_seconds={"h1": 5.0}, clip_seconds={}, talk_leads={"h1": 0.4})
    assert m["talk"]["h1"] == {"src": "assets/talk-h1.mp4", "media_start": 0.4, "seconds": 5.0}


def test_a_clip_can_start_later_and_a_talk_gets_a_back_and_forth_idle_tail():
    assert build.clip_copy_args("in.mp4", "out.mp4", trim=1.5) == ["-ss", "1.5", "-i", "in.mp4", "-an", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "out.mp4"]
    f = build.idle_tail_filter(6.0, tail=0.5)
    assert f.startswith("[0:v]split=3[a][b][c];[b]trim=start=5.5,setpts=PTS-STARTPTS,reverse[r];[c]trim=start=5.5,setpts=PTS-STARTPTS[f]")
    assert f.endswith("[a][r][f]concat=n=3:v=1:a=0[v]")


def test_the_blank_meeting_screen_is_found_as_a_quad_and_a_light_blue_shirt_is_not_part_of_it():
    import numpy as np
    f = np.full((200, 300, 3), 128, np.uint8)
    f[20:120, 150:280] = (25, 55, 130)       # the dark-blue screen
    f[100:180, 20:80] = (170, 190, 220)      # Ben's shirt
    quad, color = build.screen_quad(f)
    assert quad == [(150, 20), (279, 20), (279, 119), (150, 119)]
    assert color == (25, 55, 130)


def test_the_screen_filter_warps_the_chart_into_the_screen_and_keys_only_inside_the_screens_box():
    f = build.screen_filter([(150, 20), (279, 20), (279, 119), (150, 119)], (25, 55, 130), 300, 200)
    assert "perspective=x0=150:y0=20:x1=279:y1=20:x2=150:y2=119:x3=279:y3=119:sense=destination" in f
    assert "crop=138:108:146:16" in f and "colorkey=0x193782:0.16:0.06" in f
    assert f.endswith("[base][s]overlay=146:16:shortest=1[v]")


def test_the_screens_stage_runs_between_the_clips_and_the_composition():
    assert build.STAGES.index("clips") < build.STAGES.index("screens") < build.STAGES.index("html")


def test_the_composition_takes_the_clip_with_the_chart_on_its_screen_when_there_is_one(tmp_path):
    (tmp_path / "clip-m-wide.mp4").write_bytes(b"a")
    (tmp_path / "clip-m-sarah.mp4").write_bytes(b"a")
    (tmp_path / "clip-m-wide-screen.mp4").write_bytes(b"b")
    assert build.clip_source(tmp_path, "m-wide").name == "clip-m-wide-screen.mp4"
    assert build.clip_source(tmp_path, "m-sarah").name == "clip-m-sarah.mp4"


def test_a_dark_blue_jacket_bigger_than_the_screen_is_not_taken_for_the_screen():
    import numpy as np
    f = np.full((300, 400, 3), 128, np.uint8)
    f[20:120, 250:380] = (25, 55, 130)                 # the screen: a solid quad
    for y in range(140, 300):                          # a jacket: a big ragged triangle of the same blue
        f[y, 20:20 + (y - 140) * 2: 2] = (25, 55, 128)
    f[60, 100] = (25, 55, 130)                          # a stray pixel far away
    quad, _ = build.screen_quad(f)
    assert quad == [(250, 20), (379, 20), (379, 119), (250, 119)]


def test_each_part_is_heard_back_and_spoken_again_until_it_says_its_text(tmp_path):
    line = {"id": "r2", "voice": "S", "parts": [{"text": "From", "language": "en-GB", "notes": "N\n"}, {"text": "und", "language": "de-DE"}]}
    heard = iter(["from if I were to go the conditional", "from", "und"])
    spoken = []
    def speak_part(text, voice, out, language):
        spoken.append(text)
        out.write_bytes(b"x")
    joined = []
    build.speak_checked(line, tmp_path / "r2.wav", speak_part=speak_part, hear=lambda f, lang: next(heard), join=lambda pieces, out: joined.append(len(pieces)))
    assert spoken == ["N\nFrom", "N\nFrom", "und"] and joined == [2]


def test_checked_parts_are_joined_with_a_short_pause_between_them():
    f = build.join_filter(3, gap=0.3)
    assert f == ("[0:a]aformat=sample_rates=48000:channel_layouts=stereo,apad=pad_dur=0.3[p0];[1:a]aformat=sample_rates=48000:channel_layouts=stereo,apad=pad_dur=0.3[p1];"
                 "[2:a]aformat=sample_rates=48000:channel_layouts=stereo[p2];[p0][p1][p2]concat=n=3:v=0:a=1")


def test_a_part_that_keeps_inventing_words_with_the_accent_notes_is_spoken_without_them(tmp_path):
    line = {"id": "r4", "voice": "S", "parts": [{"text": "About 8,000", "language": "en-GB", "notes": "N\n"}]}
    heard = iter(["about 8000 pounds"] * build.PART_TRIES + ["about 8000"])
    spoken = []
    build.speak_checked(line, tmp_path / "r4.wav", speak_part=lambda t, v, o, l: (spoken.append(t), o.write_bytes(b"x")),
                        hear=lambda f, lang: next(heard), join=lambda p, o: None)
    assert spoken[-1] == "About 8,000" and spoken[0] == "N\nAbout 8,000"


def test_the_short_plays_a_copy_of_the_film_with_a_keyframe_every_second_so_seeking_lands_on_the_right_frame():
    args = build.short_film_args("final.mp4", "film.mp4")
    assert args[:2] == ["-i", "final.mp4"] and "-g" in args and args[args.index("-g") + 1] == "30" and args[-1] == "film.mp4"


def test_every_james_beat_plays_its_own_cut_of_his_clip():
    ep = {"beats": [{"id": "j1", "james": {"src": "a.mp4", "from": 1.0, "to": 3.0}}, {"id": "m1"}, {"id": "j2", "james": {"src": "a.mp4", "from": 9.0, "to": 12.0}}]}
    m = build.comp_media(ep, talk_seconds={}, clip_seconds={})
    assert m["james_clips"] == {"j1": {"src": "assets/james-j1.mp4", "media_start": 0.0}, "j2": {"src": "assets/james-j2.mp4", "media_start": 0.0}}


def test_a_james_cut_is_made_again_when_its_span_changes(tmp_path):
    out, j = tmp_path / "james-j1.wav", {"src": "a.mp4", "from": 1.0, "to": 3.0}
    assert not build.james_cut_fresh(out, j)
    out.write_bytes(b"x")
    build.james_cut_done(out, j)
    assert build.james_cut_fresh(out, j) and not build.james_cut_fresh(out, {**j, "to": 3.5})


def test_james_voice_lands_at_the_presenters_loudness(tmp_path):
    import re, subprocess
    src = tmp_path / "talk.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=d=6:c=pink:a=0.02", str(src)], check=True)
    (tmp_path / "assets").mkdir()
    wav = build.james_sound(tmp_path, {"beats": [{"id": "j1", "james": {"src": str(src), "from": 0.5, "to": 5.5}}]})["j1"]
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(wav), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    assert abs(float(re.findall(r"I:\s+(-?[\d.]+) LUFS", out)[-1]) - build.JAMES_LUFS) <= 0.6


def test_each_james_clip_ends_on_its_own_last_frame():
    ep = {"beats": [{"id": "j1", "james": {"src": "a.mp4", "from": 1.0, "to": 3.0}}, {"id": "m1"}]}
    m = build.comp_media(ep, talk_seconds={}, clip_seconds={})
    assert m["james_last"] == {"j1": "assets/james-j1-last.jpg"}
