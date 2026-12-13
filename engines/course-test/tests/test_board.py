from engine.layout import layout
from engine.board import board

DUR = {"i1": 3.69, "i2": 2.09, "m1": 2.84, "o1": 2.92}
EP = {
    "intro": [{"id": "i1", "board": [{"text": "Jemand fragt Sie:", "style": "small", "at": 0.15},
                                     {"text": "How are you?", "style": "big", "color": "y", "at": 0.65}]},
              {"id": "i2", "board": [{"text": "„I'm fine.\"", "style": "item", "at": 0.6, "strike_at": 1.1}]}],
    "scene": {"lines": [{"id": "m1", "board": [{"text": "Not bad, thanks!", "style": "item", "color": "y", "at": 0.55}]}]},
    "james": {"in": 2.7, "out": 7.6, "board": [{"text": "Fehler?", "style": "big", "at": 0.6}]},
    "outro": [{"id": "o1", "board": [{"text": "How are you today?", "style": "big", "color": "y", "at": 0.4}]}],
}


def test_board_items_are_timed_to_their_lines_and_stacked_in_the_scene_column():
    tl = layout(EP, DUR)
    b = board(EP, tl)
    q = next(i for i in b["items"] if i["text"] == "How are you?")
    assert q["scene"] == "intro" and q["x"] == 880
    assert abs(q["t"] - (0.3 + 0.65 * 3.69 - 0.06)) < 0.01
    small = next(i for i in b["items"] if i["text"] == "Jemand fragt Sie:")
    assert q["y"] > small["y"]                                   # stacked below the header
    fine = next(i for i in b["items"] if i["text"].startswith("„I'm fine"))
    assert any(x["k"] == "line" and x["id"] == fine["id"] + "_strike" for x in b["beats"])
    erases = [x for x in b["beats"] if x["k"] == "erase"]
    assert [e["id"] for e in erases] == ["sc_intro", "sc_scene", "sc_james"]   # the outro is never erased
    assert [x["id"] for x in b["beats"] if x["id"].startswith("cd")] == ["cd3", "cd2", "cd1"]
    times = [x["t"] for x in b["beats"]]
    assert times == sorted(times)


def test_board_refuses_outro_items_that_would_run_into_the_countdown():
    import pytest
    big = [{"text": f"Line {k}", "style": "big", "at": 0.1} for k in range(3)]
    ep = dict(EP, outro=[{"id": "o1", "board": big}])
    with pytest.raises(AssertionError, match="outro"):
        board(ep, layout(ep, DUR))
