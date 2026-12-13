"""The paid steps run unattended on a server that deletes itself: a crash or a rerun must never buy a clip twice,
lose a paid clip, or mark a wrong clip as good (blind review 2026-11-12)."""
import json
from pathlib import Path

import pytest

import build


def _episode(tmp_path):
    a = tmp_path / "assets"; a.mkdir()
    (a / "intro.wav").write_bytes(b"audio")
    (a / "timeline.json").write_text(json.dumps({"segments": {"intro": {"s": 0.0, "e": 9.0}, "scene": {"s": 9.0, "e": 16.2}},
                                                 "lines": {"i1": {"s": 0.3, "e": 4.0}}}))
    return a


def _fake_atmee(monkeypatch, replies, speaks):
    """Atmee without the network: notes every clip request, answers from `replies`; `speaks` feeds the mouth check."""
    posts, ids = [], iter(range(100))
    monkeypatch.setattr(build, "doppler", lambda name: "key")
    monkeypatch.setattr(build, "_atmee_upload", lambda key, kind, path, ctype: f"upload:{next(ids)}")

    def curl_json(url, key_header, body=None, method=None, extra=(), timeout=None):
        posts.append({"body": body, "ikey": extra[1]}); r = replies.pop(0)
        if isinstance(r, Exception): raise r
        return r
    monkeypatch.setattr(build, "curl_json", curl_json)
    monkeypatch.setattr(build, "sh", lambda *cmd, **kw: Path(cmd[3]).write_bytes(b"clip"))      # the download
    monkeypatch.setattr(build, "mouth_values", lambda path, s, e, box: speaks.pop(0))
    monkeypatch.setattr(build.time, "sleep", lambda s: None)
    return posts


def _slow_clock(monkeypatch, step):
    """Every look at the clock is `step` seconds later: a slow API without waiting for it."""
    now = [0.0]

    def tick():
        now[0] += step; return now[0]
    monkeypatch.setattr(build.time, "monotonic", tick)


CLIP = {"clip": {"url": "https://clip"}, "microcreditsCharged": 40}
TALKS, SMILES = [9.0] * 10, [0.0] * 10


def test_a_crash_after_paying_resends_the_same_request_instead_of_buying_again(tmp_path, monkeypatch):
    a = _episode(tmp_path)
    posts = _fake_atmee(monkeypatch, [RuntimeError("the server died"), dict(CLIP)], [TALKS])
    with pytest.raises(RuntimeError):
        build.step_atmee(tmp_path, {}, "intro")
    assert json.loads((a / "atmee-intro.json").read_text())["tries"] == 1      # counted before the money went out
    build.step_atmee(tmp_path, {}, "intro")
    assert posts[1] == posts[0]                                                  # same Idempotency-Key, same uploads
    meta = json.loads((a / "atmee-intro.json").read_text())
    assert meta["tries"] == 1 and meta["passed"] and (a / "atmee-intro.mp4").exists()


def test_a_clip_left_from_older_audio_is_not_done_until_a_new_clip_passes(tmp_path):
    a = tmp_path / "assets"; a.mkdir()
    (a / "intro.wav").write_bytes(b"new audio"); (a / "atmee-intro.mp4").write_bytes(b"clip for the old audio")
    (a / "atmee-intro.json").write_text(json.dumps({"audio": build.sha(a / "intro.wav"), "tries": 1}))
    assert not build._atmee_done(tmp_path, "intro")        # the try was started, nothing has passed yet
    (a / "atmee-intro.json").write_text(json.dumps({"audio": build.sha(a / "intro.wav"), "tries": 1, "passed": True}))
    assert build._atmee_done(tmp_path, "intro")


def _fake_pika(monkeypatch, replies):
    """Pika without the network: notes every paid request (the ones with a body), answers from `replies` (last one repeats)."""
    paid = []
    monkeypatch.setattr(build, "doppler", lambda name: "key")

    def curl_json(url, key_header, body=None, method=None, extra=(), timeout=None):
        if body is not None: paid.append({"body": body, "ikey": extra[1]})
        r = replies.pop(0) if len(replies) > 1 else replies[0]
        if isinstance(r, Exception): raise r
        return r
    monkeypatch.setattr(build, "curl_json", curl_json)
    monkeypatch.setattr(build, "sh", lambda *cmd, **kw: Path(cmd[3]).write_bytes(b"scene"))     # the download
    monkeypatch.setattr(build.time, "sleep", lambda s: None)
    _slow_clock(monkeypatch, 5)
    return paid


def test_pika_saves_its_key_before_paying_so_a_rerun_cannot_buy_the_scene_twice(tmp_path, monkeypatch):
    a = _episode(tmp_path); ep = {"scene": {"pika_prompt": "an office"}}
    done = {"status": "completed", "output": {"video": {"url": "https://scene"}}, "billing": {}}
    paid = _fake_pika(monkeypatch, [RuntimeError("the server died"), {"id": "job1"}, done])
    with pytest.raises(RuntimeError):
        build.step_pika(tmp_path, ep)
    build.step_pika(tmp_path, ep)
    assert paid[1] == paid[0]                                                    # same Idempotency-Key, same request
    assert (a / "pika-scene.mp4").read_bytes() == b"scene" and not list(a.glob("*.part"))


def test_a_pika_job_that_never_finishes_ends_the_step_and_a_rerun_does_not_pay_again(tmp_path, monkeypatch):
    _episode(tmp_path); ep = {"scene": {"pika_prompt": "an office"}}
    paid = _fake_pika(monkeypatch, [{"id": "job1"}, {"status": "queued"}])
    for _ in range(2):
        with pytest.raises(SystemExit, match="not finished"):
            build.step_pika(tmp_path, ep)
    assert len(paid) == 1 and not (tmp_path / "assets" / "pika-scene.mp4").exists()


def test_two_silent_smiles_are_the_limit_and_a_rerun_buys_nothing_more(tmp_path, monkeypatch):
    a = _episode(tmp_path)
    posts = _fake_atmee(monkeypatch, [dict(CLIP), dict(CLIP)], [SMILES, SMILES])
    for _ in range(2):
        with pytest.raises(SystemExit, match="silent smile"):
            build.step_atmee(tmp_path, {}, "intro")
    assert len(posts) == 2 and posts[0]["ikey"] != posts[1]["ikey"] and posts[1]["body"]["seed"] == 1
    assert not (a / "atmee-intro.mp4").exists() and not build._atmee_done(tmp_path, "intro")


def test_a_speaking_check_that_measures_nothing_stops_without_buying_a_retry(tmp_path, monkeypatch):
    _episode(tmp_path)
    posts = _fake_atmee(monkeypatch, [dict(CLIP), dict(CLIP)], [[], []])
    with pytest.raises(SystemExit, match="no frames"):
        build.step_atmee(tmp_path, {}, "intro")
    assert len(posts) == 1 and not build._atmee_done(tmp_path, "intro")


def test_an_answer_that_is_not_json_is_handed_back_as_a_message_instead_of_crashing(monkeypatch):
    class Reply: stdout = "<html>502 Bad Gateway</html>"
    monkeypatch.setattr(build.subprocess, "run", lambda *a, **k: Reply())
    assert build.curl_json("https://api", "X-Api-Key: k") == {"message": "<html>502 Bad Gateway</html>"}


def test_the_try_limit_cannot_be_raised_from_the_environment(tmp_path, monkeypatch):
    _episode(tmp_path); monkeypatch.setenv("ATMEE_MAX_TRIES", "5")
    posts = _fake_atmee(monkeypatch, [dict(CLIP)] * 5, [SMILES] * 5)
    with pytest.raises(SystemExit, match="silent smile"):
        build.step_atmee(tmp_path, {}, "intro")
    assert len(posts) == build.MAX_ATMEE_TRIES


def test_a_renderer_that_stays_busy_is_given_up_after_twenty_minutes_by_the_clock(tmp_path, monkeypatch):
    _episode(tmp_path); _slow_clock(monkeypatch, 300)       # every answer takes five minutes
    posts = _fake_atmee(monkeypatch, [{"code": "request_in_progress"}] * 40, [])
    with pytest.raises(SystemExit, match="request_in_progress"):
        build.step_atmee(tmp_path, {}, "intro")
    assert len(posts) <= 5 and len({p["ikey"] for p in posts}) == 1


def test_pika_polling_stops_by_the_clock_even_when_every_answer_is_slow(tmp_path, monkeypatch):
    _episode(tmp_path)
    paid = _fake_pika(monkeypatch, [{"id": "job1"}, {"status": "queued"}]); _slow_clock(monkeypatch, 300)
    polls = []
    slow = build.curl_json
    monkeypatch.setattr(build, "curl_json", lambda *a, **k: (polls.append(k.get("timeout")), slow(*a, **{x: y for x, y in k.items() if x != "timeout"}))[1])
    with pytest.raises(SystemExit, match="not finished"):
        build.step_pika(tmp_path, {"scene": {"pika_prompt": "an office"}})
    assert len(paid) == 1 and len(polls) <= 9 and polls[-1] == 30      # status polls use a short curl timeout


def test_a_provider_key_reaches_curl_on_stdin_and_never_as_an_argument_or_a_file(monkeypatch):
    """On the server /tmp is a real disk and other processes can read command lines: the key must touch neither."""
    seen = {}

    class Reply: stdout = "{}"

    def run(cmd, **kw):
        seen["cmd"], seen["input"] = cmd, kw.get("input"); return Reply()
    monkeypatch.setattr(build.subprocess, "run", run)
    monkeypatch.setattr("tempfile.mkstemp", lambda *a, **k: (_ for _ in ()).throw(AssertionError("key written to a file")))
    build.curl_json("https://api", "X-Api-Key: secret-123", {"a": 1})
    assert not any("secret-123" in str(c) for c in seen["cmd"]) and 'header = "X-Api-Key: secret-123"' in seen["input"]


def test_a_voice_line_with_a_noise_burst_left_after_clean_up_stops_the_build(monkeypatch):
    """Tomas heard the thump twice (2026-11-06, 2026-11-12): a film is not built on a line the clean-up could not fix,
    and the clean-up never cuts a long piece off the end of a line without saying so."""
    import struct
    speech = [500, -400] * 48000                                              # 2 s
    burst = [32767, -32768] * 480
    middle = speech[:24000] + burst + speech[24000:]                          # burst 1.5 s before the end: out of the clean-up's reach
    late = speech + [0] * 4800 + burst + [0] * 24000                          # an end burst with 0.5 s behind it: too long a cut to make unseen
    for samples, error in ((speech, None), (middle, "i1.wav.*burst"), (late, "i1.wav.*cut")):
        monkeypatch.setattr(build.subprocess, "check_output", lambda *a, **k: struct.pack(f"<{len(samples)}h", *samples))
        if error is None:
            assert build.line_edges(Path("i1.wav")) == (0.0, 2.0)
        else:
            with pytest.raises(SystemExit, match=error):
                build.line_edges(Path("i1.wav"))
