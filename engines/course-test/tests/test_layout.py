from engine.layout import layout

DUR = {"i1": 3.69, "i2": 2.09, "i3": 1.87, "m1": 2.84, "m2": 2.41, "m3": 3.37, "m4": 1.44, "o1": 2.92, "o2": 1.80}
EP = {
    "intro": [{"id": "i1"}, {"id": "i2"}, {"id": "i3"}],
    "scene": {"lines": [{"id": "m1"}, {"id": "m2"}, {"id": "m3"}, {"id": "m4"}]},
    "james": {"in": 2.7, "out": 7.6},
    "outro": [{"id": "o1"}, {"id": "o2"}],
}


def test_layout_matches_the_approved_pilot_timing():
    tl = layout(EP, DUR)
    assert list(tl["segments"]) == ["intro", "scene", "james", "outro"]
    assert tl["segments"]["intro"] == {"s": 0.0, "e": 9.0}
    assert tl["lines"]["m1"]["s"] == 9.3
    assert tl["segments"]["james"]["s"] == 21.21
    assert tl["segments"]["outro"]["e"] - tl["segments"]["outro"]["s"] == 9
    assert tl["countdown"] == [32.28, 33.28, 34.28]


def test_layout_refuses_a_scene_longer_than_one_pika_clip():
    import pytest
    long = dict(DUR, m1=6.0, m2=6.0)
    with pytest.raises(AssertionError, match="Pika"):
        layout(EP, long)


def test_a_film_chapter_can_end_with_its_presenter_clip_instead_of_an_empty_box():
    """After the outro clip the presenter box is empty for the 0.6 s end pad. Joined into a film that flashes a dark box
    at every chapter change (seen 2026-11-12), so a chapter sets "end_pad": 0. Presenter slots and words do not move."""
    from engine.layout import layout
    from tests.test_board import EP, DUR
    plain, chapter = layout(EP, DUR), layout(dict(EP, end_pad=0), DUR)
    assert chapter["total"] == chapter["segments"]["outro"]["e"] == round(plain["total"] - 0.6, 3)
    assert chapter["segments"] == plain["segments"] and chapter["lines"] == plain["lines"]
