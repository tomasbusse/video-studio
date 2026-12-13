"""Astra clip cards: cost from models.json, the request shape, the money cap, resume."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import astra_cards as ac  # noqa: E402

MODEL = "gpt-6.3-astra"


def test_cost_uses_models_json_prices():
    assert ac.usd({"input_tokens": 100_000, "output_tokens": 0}, MODEL) == 0.8
    assert ac.usd({"input_tokens": 100_000, "output_tokens": 1_000,
                   "input_tokens_details": {"cached_tokens": 50_000}}, MODEL) == round((50_000 * 8 + 50_000 * 0.4 + 1_000 * 40) / 1e6, 6)
    # above 272k input tokens the long rates apply to the whole request
    assert ac.usd({"input_tokens": 300_000, "output_tokens": 1_000}, MODEL) == round((300_000 * 16 + 1_000 * 60) / 1e6, 6)


def test_request_reads_the_video_on_the_server_and_asks_for_the_card_schema():
    clip = {"id": "c1", "kind": "james-oton", "duration": 12.0, "verbatim_text": "Hello", "visual": {"caption": "x"}}
    body = ac.response_body("file-123", clip, MODEL)
    assert body["tools"] == [{"type": "video_read", "execution": "server"}]
    video, text = body["input"][0]["content"]
    assert video == {"type": "input_video_reference", "execution": "server", "file_id": "file-123"}
    assert '"verbatim_text": "Hello"' in text["text"] and "James" in text["text"]
    schema = body["text"]["format"]["schema"]
    assert body["text"]["format"]["strict"] and set(schema["required"]) == set(schema["properties"])


def test_output_text_finds_the_message():
    resp = {"output": [{"type": "video_read_call"}, {"type": "message", "content": [{"type": "output_text", "text": "{}"}]}]}
    assert ac.output_text(resp) == "{}"


def test_run_keeps_inside_the_cap_skips_made_cards_and_logs_costs(tmp_path):
    clips = {c: {"id": c, "kind": "stock", "duration": 30.0, "r2": f"library/{c}.mp4"} for c in ("a", "b", "c", "d")}
    (tmp_path / "cards").mkdir()
    (tmp_path / "cards/a.json").write_text("{}")
    req = tmp_path / "req.json"
    req.write_text(json.dumps({"clips": ["a", "b", "c", "x", "d"], "cap_usd": 0.1}))
    calls = []

    def fake(clip, model, work):
        calls.append(clip["id"])
        return {"summary": "s"}, {"input_tokens": 10_000, "output_tokens": 1_000}, 1.0   # $0.12 each

    s = ac.run(req, clips, tmp_path / "cards", fake)
    assert calls == ["b"]                                   # a exists; after b the $0.10 cap is reached
    assert s["cards"] == 1 and s["usd"] == 0.12 and s["usd_per_clip_minute"] == 0.24
    assert any(p.startswith("c:") and "cap" in p for p in s["problems"])
    card = json.loads((tmp_path / "cards/b.json").read_text())
    assert card["made_with"] == MODEL and card["usd"] == 0.12 and card["summary"] == "s"
    line = json.loads((tmp_path / "cards/ledger.jsonl").read_text())
    assert line["clip"] == "b" and line["usd"] == 0.12


def test_one_failing_clip_does_not_stop_the_run(tmp_path):
    clips = {c: {"id": c, "kind": "stock", "duration": 10.0, "r2": f"library/{c}.mp4"} for c in ("a", "b")}
    req = tmp_path / "req.json"
    req.write_text(json.dumps({"clips": ["a", "b"], "cap_usd": 1}))

    def fake(clip, model, work):
        if clip["id"] == "a":
            raise RuntimeError("too big")
        return {"summary": "ok"}, {"input_tokens": 1000, "output_tokens": 100}, 1.0

    s = ac.run(req, clips, tmp_path / "cards", fake)
    assert s["cards"] == 1 and s["problems"] == ["a: too big"]


def test_sample_request_names_real_clips_and_a_small_cap():
    reqs = sorted((Path(__file__).resolve().parents[1] / "requests/library-cards").rglob("*.json"))
    clips = {json.loads(l)["id"] for l in (Path(__file__).resolve().parents[1] / "library/clips.jsonl").read_text().splitlines()}
    for r in reqs:
        req = json.loads(r.read_text())
        assert set(req["clips"]) <= clips and req["cap_usd"] <= 10
