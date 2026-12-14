# motion-guide

A tiny C++ renderer for **motion guides**: a rough grey-box film of a scene (simple shapes for people and the place,
the real camera positions, lenses and moves, hard cuts on the right frames). The guide goes to HappyWan
reference-to-video as `Video 1`, with reference pictures as `Image 1, 2 ...`, so the model knows where everyone is,
where the camera goes and when it cuts. Fixing a shot here costs nothing; fixing it in the video model costs money.

Idea from Chase AI's video "GPT 6.3 Astra + C++ = Disgustingly Good AI Videos" (14 Dec 2026; starter kit
`cth9191/cpp-motion-guide`, MIT). This code is our own. No Higgsfield: HappyWan runs on Pika or WaveSpeed.

- `guide.h`: the renderer (header only, C++17, no libraries, no GPU): boxes, beams, spheres, cones, people with a
  face side (so the model reads where they look), keyframed paths, a lens in mm, handheld wobble, near-plane
  clipping, 2x supersampling. Same picture on the Mac, in GitHub Actions and in a cloud container.
- `films/<film>.cpp`: one film = one file: its shots, its place, its people and paths, one camera per shot.

```bash
g++ -O2 -std=c++17 -o /tmp/film films/mtg_cold_open.cpp
/tmp/film --list                          # the shots and their times
/tmp/film --still 9.5 > /tmp/frame.ppm    # one frame to look at
/tmp/film --shot 3 | ffmpeg -f rawvideo -pix_fmt rgb24 -s 854x480 -r 24 -i - shot3.mp4
/tmp/film | ffmpeg -f rawvideo -pix_fmt rgb24 -s 854x480 -r 24 -i - -c:v libx264 -pix_fmt yuv420p guide.mp4
```

The whole chain (guide, pictures from R2, Astra writes the HappyWan prompt, HappyWan, side-by-side, Astra's review,
costs) is `tools/motion_film.py`, run by `.github/workflows/motion-film.yml` from a file in `requests/motion-film/`.

Rules for a guide: no text or labels in the picture (the model may copy them); the main character in her own
colour (Lena's mustard coat); faces on the side people look; say in the prompt that the grey shapes are markers,
not the look.
