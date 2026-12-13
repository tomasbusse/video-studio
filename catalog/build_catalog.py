#!/usr/bin/env python3
"""Build catalog/videos.jsonl: one line per video we have or plan.

Reads the snapshots in catalog/sources/ (copied from the Mac on 2026-12-13; the channel list itself is from 2026-11-21) and writes one JSON object per line.
No network, no keys. Run:  python3 catalog/build_catalog.py

Sources:
  youtube-videos.json             the channel's videos (youtube-channel/playlists/videos.json)
  youtube-classified.json         topic and kind per video (youtube-channel/playlists/classified.json)
  englisch-music-youtubeFilms.json  song films and their Shorts (englisch-music src/content/youtubeFilms.json)
  englisch-music-lessonFilms.ts   long lesson films of the songs (englisch-music src/content/lessonFilms.ts)
  song-stock.json                 songs made for films (song-stock/index.json)
  planned.json                    films we plan, kept by hand
"""
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "sources"
OUT = HERE / "videos.jsonl"

# Topic from youtube-classified.json -> category. "podcast" episodes are lessons for adult learners too.
LESSON_TOPICS = {"podcast", "grammar", "tenses", "business", "vocab", "idioms", "phrasal", "everyday", "lesson-film"}
MUSIC_TOPICS = {"song-short", "song-50s"}

FIELDS = ["id", "title", "category", "format", "language", "status", "page", "youtube_id", "youtube_short_id",
          "views", "seconds", "r2", "poster", "cost_usd", "made_with", "character", "grammar", "level", "topic",
          "made", "published", "source", "notes"]


def blank(**kw):
    row = {k: None for k in FIELDS}
    row["made_with"] = []
    row.update(kw)
    return row


def load(name):
    return json.loads((SRC / name).read_text(encoding="utf-8"))


def lesson_films():
    """Pull the entries out of lessonFilms.ts without a TypeScript parser: each entry is a flat object literal."""
    text = (SRC / "englisch-music-lessonFilms.ts").read_text(encoding="utf-8")
    body = text[text.index("LESSON_FILMS"):]
    films = []
    for block in re.findall(r"\{([^{}]*videoId[^{}]*)\}", body):
        entry = {}
        for key, val in re.findall(r'(\w+):\s*("(?:[^"\\]|\\.)*"|\d+)', block):
            entry[key] = json.loads(val) if val.startswith('"') else int(val)
        if entry.get("videoId"):
            films.append(entry)
    return films


def youtube_status(v, today):
    if v.get("privacy") == "public":
        return "published"
    if v.get("publishAt"):
        when = datetime.fromisoformat(v["publishAt"].replace("Z", "+00:00")).date()
        return "scheduled" if when >= today else "published"
    return v.get("privacy") or "unknown"


def build(today=None):
    today = today or datetime.now(timezone.utc).date()
    videos = load("youtube-videos.json")
    classified = {c["id"]: c for c in load("youtube-classified.json")}
    song_films = load("englisch-music-youtubeFilms.json")
    by_long = {f["videoId"]: f for f in song_films if f.get("videoId")}
    by_short = {f["shortId"]: f for f in song_films if f.get("shortId")}
    lessons = {f["videoId"]: f for f in lesson_films()}

    rows, seen = [], set()
    for v in videos:
        vid = v["id"]
        if vid in seen:  # the channel list repeats some videos (once per playlist)
            continue
        c = classified.get(vid, {})
        title = v.get("title", "")
        desc = v.get("desc1", "") or ""
        if vid in by_long:
            is_short = False
        elif vid in by_short:
            is_short = True
        else:
            is_short = c.get("kind") == "short" or "#shorts" in title.lower()
        topic = c.get("topic")
        if vid in by_long or vid in by_short or topic in MUSIC_TOPICS or "englisch.music" in desc:
            category = "music"
        elif vid in lessons or topic in LESSON_TOPICS:
            category = "lesson"
        else:
            category = "other"
        row = blank(
            id=f"yt-{vid}", title=title, category=category,
            format="short-9x16" if is_short else ("podcast" if topic == "podcast" else "long-16x9"),
            language=(v.get("lang") or None), status=youtube_status(v, today), youtube_id=vid,
            views=v.get("views"), seconds=v.get("sec"), topic=topic,
            published=(v.get("publishAt") or v.get("published") or None),
            source="youtube channel list 2026-11-21",
        )
        film = by_long.get(vid) or by_short.get(vid)
        if film:
            row.update(page=f"https://englisch.music/songs/{film['slug']}", grammar=film.get("rule"),
                       poster=film.get("poster"), character="singer")
        if vid in lessons:
            lf = lessons[vid]
            row.update(grammar=lf.get("grammar"), level=lf.get("level"), language=lf.get("language"),
                       character="singer and James", notes=lf.get("song"))
        if row["made_with"] == []:
            row["notes"] = row["notes"] or "made before the cost ledger: models not recorded"
        rows.append(row)
        seen.add(vid)

    # Song films and lesson films scheduled after the channel list was taken.
    for f in song_films:
        for vid, fmt, when in ((f.get("videoId"), "long-16x9", f.get("publishAt")),
                               (f.get("shortId"), "short-9x16", f.get("shortPublishAt"))):
            if vid and vid not in seen:
                rows.append(blank(
                    id=f"yt-{vid}", title=f["title"], category="music", format=fmt, language="en",
                    status="scheduled" if when and when[:10] >= today.isoformat() else "published",
                    page=f"https://englisch.music/songs/{f['slug']}", youtube_id=vid, grammar=f.get("rule"),
                    poster=f.get("poster"), seconds=f.get("durationSec"), character="singer", published=when,
                    source="englisch.music youtubeFilms.json", notes="made before the cost ledger: models not recorded"))
                seen.add(vid)
    for vid, lf in lessons.items():
        if vid not in seen:
            rows.append(blank(
                id=f"yt-{vid}", title=lf.get("title"), category="lesson", format="long-16x9",
                language=lf.get("language"), status="scheduled" if lf.get("publishAt", "")[:10] >= today.isoformat()
                else "published", youtube_id=vid, grammar=lf.get("grammar"), level=lf.get("level"),
                seconds=lf.get("durationSec"), poster=lf.get("poster"), character="singer and James",
                published=lf.get("publishAt"), source="englisch.music lessonFilms.ts",
                notes="made before the cost ledger: models not recorded"))
            seen.add(vid)

    # Songs that are made but have no film yet.
    filmed = {f["slug"] for f in song_films}
    for s in load("song-stock.json")["songs"]:
        if s.get("status") == "made" and s["slug"] not in filmed:
            rows.append(blank(
                id=f"song-{s['slug']}", title=s["title"], category="music", format="long-16x9", language="en",
                status="idea", grammar=s.get("topic"), level=s.get("level"), made=s.get("updated"),
                page=f"https://englisch.music/songs/{s['slug']}", source="song-stock",
                notes="song is made; film not made yet"))

    # Films we plan (kept by hand).
    planned = SRC / "planned.json"
    if planned.exists():
        for p in json.loads(planned.read_text(encoding="utf-8")):
            rows.append(blank(**p))
    return rows


def main():
    rows = build()
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    counts = {}
    for r in rows:
        counts[(r["category"], r["status"])] = counts.get((r["category"], r["status"]), 0) + 1
    print(f"{len(rows)} videos -> {OUT.relative_to(HERE.parent)}")
    for (cat, st), n in sorted(counts.items()):
        print(f"  {cat:7} {st:10} {n}")


if __name__ == "__main__":
    sys.exit(main())
