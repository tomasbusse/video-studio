"""The catalogue builds from the snapshots alone and every line has the agreed fields."""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "catalog"))
import build_catalog  # noqa: E402

ROWS = build_catalog.build(today=date(2026, 12, 13))
CATEGORIES = {"music", "lesson", "other"}


def test_every_video_has_one_line_with_every_field():
    ids = [r["id"] for r in ROWS]
    assert len(ids) == len(set(ids))
    for r in ROWS:
        assert set(r) == set(build_catalog.FIELDS), r["id"]
        assert r["category"] in CATEGORIES, r["id"]
        assert isinstance(r["made_with"], list), r["id"]


def test_song_films_are_music_with_their_page_and_grammar():
    films = json.loads((ROOT / "catalog/sources/englisch-music-youtubeFilms.json").read_text(encoding="utf-8"))
    by_id = {r["youtube_id"]: r for r in ROWS if r["youtube_id"]}
    for f in films:
        row = by_id[f["videoId"]]
        assert row["category"] == "music" and row["format"] == "long-16x9"
        assert row["page"].endswith(f["slug"]) and row["grammar"] == f["rule"]


def test_the_duet_pilot_is_planned_as_a_lesson_page_film():
    pilot = next(r for r in ROWS if r["id"] == "plan-participle-clauses-en")
    assert pilot["category"] == "lesson" and pilot["format"] == "lesson-page" and pilot["status"] == "idea"


def test_the_committed_catalogue_is_up_to_date():
    committed = [json.loads(line) for line in (ROOT / "catalog/videos.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["id"] for r in committed] == [r["id"] for r in ROWS]


STYLES = json.loads((ROOT / "catalog/styles.json").read_text(encoding="utf-8"))["styles"]


def test_every_video_has_a_known_style():
    ids = {s["id"] for s in STYLES}
    unknown = [(r["id"], r["style"]) for r in ROWS if r["style"] not in ids]
    assert not unknown, unknown[:10]


def test_styles_are_complete_and_their_examples_match():
    by_youtube = {r["youtube_id"]: r for r in ROWS if r["youtube_id"]}
    for s in STYLES:
        assert s["name"] and s["status"] in {"make", "pilot", "real", "archive"}, s["id"]
        for vid in s["examples"]:
            assert vid in by_youtube, (s["id"], vid)
            assert by_youtube[vid]["style"] == s["id"], (s["id"], vid, by_youtube[vid]["style"])


def test_song_lessons_and_lectures_come_from_the_lesson_film_list():
    styles = {r["youtube_id"]: r["style"] for r in ROWS}
    for film in build_catalog.lesson_films():
        assert styles[film["videoId"]] == ("board-lecture" if film.get("kind") == "lecture" else "song-lesson")


def test_style_previews_name_known_styles_and_dashboard_files():
    styles = {s["id"] for s in json.loads((ROOT / "catalog/styles.json").read_text())["styles"]}
    previews = json.loads((ROOT / "catalog/style_previews.json").read_text())["previews"]
    for style, p in previews.items():
        assert style in styles
        assert p["image"].startswith("/_blob/")
        assert p.get("video", "/_blob/").startswith("/_blob/")
        assert len(p["youtube"]) == 11
