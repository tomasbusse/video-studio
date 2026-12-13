import re
from engine.layout import layout
from engine.board import board
from engine.html import render_html
from tests.test_board import EP, DUR


def test_html_places_every_clip_board_item_and_countdown_on_the_timeline():
    tl = layout(EP, DUR); b = board(EP, tl)
    ep = dict(EP, scene=dict(EP["scene"], caption="im Café"), james=dict(EP["james"], label="James, Trainer"))
    html = render_html(ep, tl, b)
    assert not re.search(r"\{\{[A-Z]+\}\}", html)            # every placeholder filled
    assert f'data-duration="{tl["total"]}"' in html
    intro = re.search(r'<video id="v_intro"[^>]*>', html).group(0)
    assert 'src="assets/atmee-intro.mp4"' in intro and 'data-start="0.0"' in intro and "muted" in intro
    james = re.search(r'<video id="v_james"[^>]*>', html).group(0)
    assert f'data-start="{tl["segments"]["james"]["s"]}"' in james and 'data-media-start="2.7"' in james
    for it in b["items"]:
        assert f'id="{it["id"]}"' in html
    assert 'id="b2_strike"' in html                       # the struck-through "I'm fine"
    assert all(f'id="cd{n}"' in html for n in (3, 2, 1))
    assert "im Café" in html and "James, Trainer" in html
    assert html.count("data-layout-allow-occlusion") >= 3   # dust layer + caption + James label sit under the dust canvas on purpose
    assert "window.BEATS = " in html
