# Chart lesson engine

Business English films built around one animated chart, in the style of our most-watched video
"Business English: How to Describe Graphs and Trends" (N1uAImH4GwA). First film: German version with a meeting
dialogue, no music (2026-11-21), `~/apps/video-generator/explainers/2026-11-21-graphs-trends-de` (on the Backup drive, linked).

## One command

```
python3 build.py <episode-dir> [stage ...]       # run unsandboxed (network, Doppler, SSH, npx)
```

Stages, in order: `voice layout presenter clips screens html render master qc short`. Every paid step is cached by its input
(voice + text, prompt + still), so a re-run only buys what changed.

| Stage | What | Cost |
|---|---|---|
| voice | Gemini TTS per line: host in parts (de-DE / en-GB), Ben and Sarah in en-GB; noise-burst check, levelled | cents |
| layout | measured lengths → `assets/timeline.json` (beats + shots), `assets/mix.wav` (voices + James, no music), `captions.de.vtt` | free |
| presenter | Atmee 1280x720 clip per on-camera talk (`talk: true`), lip-checked | 1.4 credits each (≤ 10 s) |
| clips | Pika H3 image-to-video, 7 s, from our stills (`clips` in the episode) | $0–0.14 each |
| screens | our chart slide keyed onto the meeting room's blank wall screen (clips with `screen: true`); the hand stays in front | free |
| html | HyperFrames composition `comp/` + `hyperframes check` | free |
| render | Hetzner factory server (created, used, deleted); `CHART_LOCAL=1` renders on the Mac | ~€0.10 |
| master, qc | -14 LUFS, true peak < -1 dBTP; `video-qc` (the planned 3-4 s answer pauses are flagged as silence: no music) | free |
| short | 9:16 Short (< 60 s) cut from the final film per the episode's `short` list, rendered on the Mac | free |

## episode.json

- `chart`: `months`, `values`, `ymax`, `ystep`, `title`, `unit`. Every number said in English must be a value
  or a difference of two (`film.number_problems` checks it).
- `voices`: `host`, `ben`, `sarah` (Gemini voice names; Algenib and Erinome sound British with the notes below).
- `profiles`: speaker → one-line description. English parts get Gemini "director's notes" (British RP) in front; they are not read aloud. Without them `en-GB` alone gave an American accent.
- `clips`: name → `{still, prompt, trim?, screen?}` (stills made with Gemini 3 Pro Image from one wide shot as reference, so the faces match). Shot rule: during a character's line show the LISTENER or an over-the-shoulder shot (Pika mouths never match a voice); `trim` skips a clip's first seconds (half-open mouth from the still).
- `beats`: in film order. A beat is
  - host: `say: [["de", "…"], ["en", "…"]]`, on camera with `talk: true` + `board` (kicker, title, lines with `on` = the words that reveal them), keep it under 9.5 s spoken;
  - Ben/Sarah: `say: "English line"`, `de` (German subtitle), `hi` (highlighted phrases);
  - `wait: 3` (learner pause with a countdown), `james: {src, from, to}` (his real clip) with `show.james.cues: [{at, en, de, hi?}]`: his words as he says them, one cue after another (`at` = seconds into the clip), the German under each; they also go into `captions.de.vtt` as "James: …". Any number of James beats; each plays its own cut, his voice is evened out and brought to the presenter's loudness (`JAMES_LUFS`, -19), and his last frame holds until the scene fades. A changed `from`/`to` cuts again (`.cut.json` next to each cut).
  - `show`: `clip` | `chart` (`to` = draw the line to this month; `focus` = [from, to] months, zoomed; `band` = [from, to] marked on the whole chart, axes readable (use it when the learner must read values); `ghost` = the year's shape, faint; `mark`, `tags`, `bracket`, `ask`, `countdown`, `question`) | `card` (`list`, `forms`, `mistake`, `swap`, `slopes`, `zigzag`, `drill`, `promise`, `worksheet`) | `title` | `homework` | `end`.
  - `chapter`: the YouTube chapter that starts here.

## Rules built in (each has a test in `tests/`)

- A picture change at least every 4 s (Tomas on the 2026 rebuild test: "too static"); James and the end screen are never cut.
- The presenter's clip starts with his voice (Atmee's lead-in is cut off); his still shows before it.
- Captions are our own (`captions.de.vtt`), chapters 10 s apart, the chart stays above the subtitles.

## Workflow that worked

1. Write the episode, then have it reviewed by Opus (blind-reviewer) and Neon (`gemini-review ask`) before any paid step.
2. `voice layout`, then transcribe every line (`fluidaudiocli`, in pieces for mixed lines) and check talk lengths.
3. `presenter clips`, contact-sheet the Pika clips (no text on screens, no talking mouths), `html`, then
   `npx hyperframes@0.8.181 snapshot --at …` on 20-30 moments and look at every one before `render`.

## Lessons from the first film (2026-11-21)

- Get the finished film watched and heard by a model that did not make it (`~/apps/_tools/watch-neon` on an excerpt, ~$0.5-3 a call): it caught the American accent, speakers shown with closed mouths, blank meeting screens and unreadable zoomed charts, none of which frames or QC show. Its sub-second timing claims are not reliable (it samples about 1 frame a second): measure lip sync instead (frame match of film vs. clip, the clip's lip check).
- Talk clips are used with Atmee's lead-in (`<stem>-withlead.mp4`) and get a back-and-forth idle tail, so the presenter never freezes.
- Careful with globs: `clip-*-screen.mp4` also matches a clip NAMED `m-ben-screen`.
- Every spoken part is transcribed and spoken again until it says its text (`film.part_ok`, `build.speak_checked`): Gemini with accent notes turned the one-word part "From" into a sentence about the conditional and added "pounds" to "8,000". One word alone is often misheard, so it only must not grow.
- The Short keeps its film window dark through each cut's first 0.18 s (the film's dissolve from an unrelated scene) and plays a keyframe-dense copy of the film.

## Lessons from the James version (2026-11-22)

- Tomas: "we need James in it as well". Second episode `2026-11-22-graphs-trends-de-james`: 5 clips of his English talk "We Need to Talk About" (`james-full-720.mp4`, on the Mac) placed where they make the lesson's point (intro, after the meeting: watching isn't enough to present figures, after the irregular verbs: memorise, before the first drill: passive vs active, before "Jetzt Sie": the brain is a muscle), each led in by the presenter. His German interview clips (`_footage-library`) are on the Simmonds BK drive.
- Cut James on a 10 ms RMS envelope of the source, not on silencedetect alone: "…either. Either you memorise" has no pause, and a cut at a -30 dB gap inside the next word lost "Either". Transcribe the film's sound at every James span after the render.
- Neon on the first James render: his box went empty at the end of every clip (fixed: held last frame), he was 1-3 dB quieter than the presenter (fixed: JAMES_LUFS), an inhale/click at two edges (fixed: cut points), the German line too small and pale (fixed: 34 px, brighter). Its "subtitles late" claim was wrong when measured (cues sit 0.06 s before his words).
