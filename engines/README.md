# Engines

Copied on 2026-12-13 from `~/apps/video-generator/explainers/` on Tomas's Mac, where they were not in git.
Code only: the music beds (`course-test/music/mureka-*.mp3`) and the presenter photo stay on the Mac until
they move to R2.

| Engine | Was | Makes | Tests |
|---|---|---|---|
| `course-test/` | `_course-test-engine` | Course test films: board, presenter, Pika scene, music bed | 38 of 39 pass; the music test needs the Mureka bed |
| `chart/` | `_chart-engine` | Chart lessons ("describing trends"): film and page | 61 pass (needs scipy) |
| `vocab/` | `_vocab-engine` | Vocabulary episodes and Shorts | 8 pass |
| `factory/` | `_factory` | Runs a batch on a rented Hetzner server that deletes itself; R2 links | 4 pass |
| `motion-guide/` | new (2026-12-14) | C++ grey-box motion guides for HappyWan story scenes (`tools/motion_film.py`) | `tools/tests/test_motion_film.py` (4) |

Still tied to the Mac (to change before they run in the cloud):

- `course-test/build.py`: `CLIP_ROOT` points at the clip library on the Mac, and the Gemini key is read from
  `video-generator/.env.local`.
- `chart/build.py`: calls `~/apps/avatar-tests/pika.sh`.
- `factory/job.sh`, `run.sh`: read keys with the Mac's Doppler login.

The song-film engine still lives in englisch-music (`videos/_songfilm/`) and uses `factory/` from the old place.
