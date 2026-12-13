from engine.layout import layout
from engine.mix import mix_filter
from tests.test_board import EP, DUR


def test_mix_is_only_voice_james_and_music_no_ambience_no_sfx():
    tl = layout(EP, DUR)
    f = mix_filter(EP, tl)
    j = tl["segments"]["james"]
    assert f"atrim=2.7:7.6" in f and f"adelay={int(j['s'] * 1000)}" in f       # James's own voice at his slot
    assert "[3:a]" not in f and "amb" not in f                                  # inputs: vo, music, james; no Pika cafe ambience
    assert f.count("sidechaincompress") == 1                                    # music ducked under speech
    assert f"apad=whole_dur={tl['total']}" in f and "sfx" not in f


def test_every_voice_line_is_trimmed_and_faded_so_its_edges_never_click():
    from engine.mix import line_chain
    c = line_chain(0.01, 3.56)                         # edges from speech_edges()
    assert "atrim=0.01:3.56" in c
    assert "afade=t=in:d=0.02" in c and "afade=t=out:st=3.47:d=0.08" in c


def test_edges_cut_off_the_full_scale_garbage_gemini_leaves_at_both_ends_of_a_line():
    from engine.mix import speech_edges
    sr = 1000
    x = [32767] + [0] * 9 + [500, -400] * 100 + [0] * 50 + [32768, -32768] * 65   # spike, speech, silence, garbage
    start, end = speech_edges(x, sr)
    assert start == 0.01 and end == 0.25               # keep the speech and its silence, drop both garbage runs (10 ms guard before the end burst)


SPEECH = [500, -400] * 100          # 0.2 s at 1 kHz


def test_edges_cut_the_whole_end_burst_even_when_it_has_a_gap_and_a_softer_first_window():
    """Tomas 2026-11-12: "it again has that thump noise", 0:32 in the Future Continuous chapter. The burst had two
    silent windows inside it, so only its second half was cut; its first window was also under the old 30000 mark."""
    from engine.mix import speech_edges
    burst = [27000, -27000] * 5 + [32768, -32768] * 20 + [0] * 20 + [32768, -32768] * 40
    x = [0] * 10 + SPEECH + [0] * 50 + burst
    start, end = speech_edges(x, 1000)
    assert end == 0.25                                  # speech ends at 0.21; cut 10 ms before the burst starts at 0.26
    assert max(abs(v) for v in x[int(start * 1000):int(end * 1000)]) == 500


def test_edges_skip_a_start_spike_that_stays_just_under_full_scale():
    """After our speed-up and resampling Gemini's start spike arrives at about 28000, not 32767."""
    from engine.mix import speech_edges
    x = [28000] + [10] * 39 + SPEECH + [0] * 30
    assert speech_edges(x, 1000) == (0.01, 0.27)


def test_a_burst_left_inside_the_kept_part_of_a_line_is_reported_with_its_time():
    """The build stops on these instead of shipping a thump: hard-clipped windows, or one loud window alone in silence."""
    from engine.mix import bursts
    clean = [0] * 10 + SPEECH + [0] * 50
    assert bursts(clean, 1000) == []
    assert bursts(clean + [32768, -32768] * 10 + [0] * 30, 1000) == [0.26, 0.27]      # hard-clipped noise
    assert bursts([0] * 40 + [15000] + [0] * 49 + SPEECH, 1000) == [0.04]              # a lone click in silence


def test_edges_cut_an_end_burst_that_trails_off_through_a_softer_window():
    """Found 2026-11-12 in 5 of 84 lines after the first fix: burst, then one mid-level window, then zeros.
    The walk back from the end stopped at that mid-level window and kept the whole burst."""
    from engine.mix import speech_edges
    x = [0] * 10 + SPEECH + [0] * 50 + [32768, -32768] * 25 + [4000, -4000] * 5 + [0] * 20
    assert speech_edges(x, 1000) == (0.0, 0.25)


def test_the_burst_check_catches_a_sparse_spike_train_with_only_a_few_full_scale_samples():
    """Gemini's burst is a spike train: after resampling only about 2 % of its samples sit at full scale."""
    from engine.mix import bursts
    sparse = ([32767] + [100] * 79) * 5                     # at 8 kHz: one full-scale sample per 10 ms window
    x = [0] * 80 + [500, -400] * 800 + [0] * 400 + sparse + [0] * 160
    assert bursts(x, 8000) == [0.26, 0.27, 0.28, 0.29, 0.3]


def test_a_full_scale_sample_inside_speech_is_never_cut_silently():
    """Blind review 2026-11-12: one full-scale sample in a loud last word moved the cut into the word and nothing
    said so. A burst always follows silence; full scale inside speech is left in place for the burst check to stop on."""
    from engine.mix import speech_edges, bursts
    loud_word = [0] * 10 + SPEECH + [20000, -20000] * 30 + [32767] + [15000, -15000] * 20 + [0] * 30
    start, end = speech_edges(loud_word, 1000)
    assert end == round(len(loud_word) // 10 / 100, 3)          # nothing cut
    assert bursts(loud_word[int(start * 1000):int(end * 1000)], 1000) != []


def test_a_start_spike_is_dropped_even_when_speech_begins_right_after_it():
    """Real line how-are-you/m2: speech starts 11 ms in. With the spike at 28000 instead of 32767 both rules missed it."""
    from engine.mix import speech_edges
    x = [28000] + [10] * 9 + SPEECH + [0] * 30
    assert speech_edges(x, 1000)[0] == 0.01
