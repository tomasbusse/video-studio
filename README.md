# video-studio

Stunning English lesson films for adult learners, at a good price.

Start with [AGENTS.md](AGENTS.md) (the rules), then [docs/RECIPES.md](docs/RECIPES.md) (how a film is made) and
[models.json](models.json) (models and prices). The list of every video is [catalog/videos.jsonl](catalog/videos.jsonl).

```sh
python3 -m pytest                  # catalogue and price-list tests
(cd engines/chart && python3 -m pytest)   # each engine has its own tests (pytest, numpy, pillow, scipy, ffmpeg)
python3 catalog/build_catalog.py   # rebuild the catalogue from catalog/sources/
```
