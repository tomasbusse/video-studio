"""The engine must run on a server, not only on Tomas's Mac: keys and the clip folder come from the
environment first; the Mac's old sources (Doppler CLI, .env.local files, the footage-library path) stay as fallbacks."""
import build


def _no_mac(monkeypatch):
    """Make every Mac-only source blow up, so a test passes only if the environment was used."""
    def boom(*a, **k):
        raise AssertionError("fell back to a Mac-only source")
    monkeypatch.setattr(build.subprocess, "check_output", boom)
    monkeypatch.setattr("builtins.open", boom)


def test_provider_keys_come_from_the_environment_without_the_doppler_cli(monkeypatch):
    monkeypatch.setenv("ATMEE_API_KEY", " atmee-123\n")
    _no_mac(monkeypatch)
    assert build.doppler("ATMEE_API_KEY") == "atmee-123"


def test_gemini_key_comes_from_the_environment_without_env_local(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gem-123")
    _no_mac(monkeypatch)
    assert build.gemini_key() == "gem-123"


def test_mureka_key_comes_from_the_environment_without_env_local(monkeypatch):
    monkeypatch.setenv("MUREKA_302_API_KEY", "mur-123")
    _no_mac(monkeypatch)
    assert build.mureka_key() == "mur-123"


def test_james_clips_are_read_from_the_folder_named_in_the_environment(monkeypatch, tmp_path):
    clips = tmp_path / "clips"; clips.mkdir(); (clips / "hello.mp4").write_bytes(b"clip")
    ep_dir = tmp_path / "ep"; (ep_dir / "assets").mkdir(parents=True)
    monkeypatch.setenv("COURSE_TEST_CLIP_ROOT", str(clips))
    build.step_james(ep_dir, {"james": {"clip": "hello"}})
    assert (ep_dir / "assets" / "james.mp4").read_bytes() == b"clip"


def test_presenter_prompt_tells_atmee_outright_that_she_speaks():
    """2026-11-11: the old wording ("talks warmly to the camera") came back as a silent smile in 9 of 9 clips, each charged."""
    p = build.PRESENTER_PROMPT.lower()
    assert "speaks directly to the camera" in p and "every word" in p and "lip and jaw movement" in p
