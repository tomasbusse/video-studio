import json
from build import plan


def test_plan_lists_the_steps_in_order_and_skips_paid_work_already_on_disk(tmp_path):
    (tmp_path / "episode.json").write_text(json.dumps({"slug": "x", "intro": [], "scene": {"lines": []}, "outro": []}))
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "atmee-intro.mp4").write_bytes(b"x")
    (tmp_path / "assets" / "pika-scene.mp4").write_bytes(b"x")
    steps = plan(tmp_path)
    assert [s["name"] for s in steps] == ["tts", "layout", "atmee-intro", "atmee-outro", "pika", "james", "music",
                                         "mix", "html", "render", "master", "qc"]   # mix first: lint needs mix.wav
    done = {s["name"]: s["done"] for s in steps}
    assert done["atmee-intro"] and done["pika"] and not done["atmee-outro"] and not done["render"]
    assert done["james"]                                  # no james block in the episode -> nothing to do
