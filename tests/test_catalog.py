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
