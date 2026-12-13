"""Atmee can return our audio over a silent smile and still charge for it (2026-11-11). The gate measures how many
frames show the mouth area moving while the line is spoken: speech moves in most frames, a smile in few."""
from engine.gate import speaking_share


def test_share_of_frames_in_which_the_mouth_area_moves():
    assert speaking_share([3.0, 4.1, 0.5, 2.6, 9.0], level=2.5) == 0.8
    assert speaking_share([0.2, 0.4, 3.0, 0.1], level=2.5) == 0.25
    assert speaking_share([], level=2.5) == 0.0
