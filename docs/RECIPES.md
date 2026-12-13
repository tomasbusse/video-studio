# Recipes: stunning English lesson films at a good price

How a film is made well and cheaply. The rules in `AGENTS.md` come first; prices are in `models.json`.
Each point names Tomas's own rule where there is one, with its date, from the claude-knowledge notes.

## What "stunning" means here

Astra checks every film against this list before Tomas sees it. Claude checks the English.

1. **A real person within the first 2 seconds.** Real James footage, after at most 1.5 s of title or establishing
   shot (Tomas, 2026-10-01).
2. **The English is exact.** Every spoken line comes from our own voice track, never from a video model's own
   speech. Subtitles match the voice word for word.
3. **Premium voices only.** Gemini TTS prebuilt voices with the noise-burst check. No lite, system or on-device
   voices, no ElevenLabs, no Cartesia (Tomas, 2026-10-10).
4. **Lips match.** Lip sync is judged by eye, not only by the automatic check (Tomas, song films).
5. **No AI glitches** in hands, faces, text or objects. A shot that fails is remade or replaced by a library clip.
6. **Calm and clear.** One idea on screen at a time. Lesson pages were "too busy" when they had many props
   (Tomas, 2026-10-17).
7. **Poster** = the designed thumbnail (James's face and a headline), never a plain frame (Tomas, 2026-09-08).
8. **James is real.** His real photo (`james-splash.jpg`) or real footage. Edited stills and silent motion from his
   real photo are allowed after Tomas has seen them; speech, lip sync or words in his mouth never are
   (Tomas, 2026-10-09 and 2026-10-17).
9. **A James clip in every lesson film** (Tomas, 2026-12-13): at least one clip of the real James from the
   library, picked by Astra from the clip cards to fit the lesson. Astra fails the check if there is none.

## Formats

| Format | Shape | Rules |
|---|---|---|
| Lesson-page film | 16:9, in the hero of the lesson page | The approved "Lesson Player" page (2026-10-19): film, chapters, worksheet buttons, practice panel. MP4 on R2, native `<video>`, VideoObject and Clip markup. YouTube only as a second home (2026-09-07) |
| Lesson film for YouTube | One long film plus 8 vertical Shorts | Short widescreen films of 2 to 3 minutes had a median of 7 views, so long film plus Shorts. Titles lead with what people search (the grammar term), never the episode name |
| Song film | 16:9 and 9:16, in EN, DE, FR, IT, ES (song stays English) | The singer presents on camera; cut singer, scene, singer, a change every 3 to 7 s. Two new topics a week (2026-12-03). Engine still in englisch-music |
| Vocab Short | 9:16 | English only: no German, no false-friend jokes, simple word cards (2026-09-07) |

## Scene by scene: the cheapest model that does the job

Work down this order and stop at the first that fits:

1. **Our clip library** (free). Astra's clip cards say what is said and shown in each clip.
2. **Code graphics** in HyperFrames (free): chalkboard, charts, captions, quizzes.
3. **Cheap generated clips:** Pika H3 Flex for scenes without speech, Atmee for a long still presenter take.
   **People talking or singing on camera (never James): MAGI-2 for the moving shot, then Sync 3 lip sync on Pika**
   (the standard since the talk test, 2026-12-13: Astra lips 4/5 against 2/5 for MAGI-2 alone; Tomas: "lipsync is
   very good"). MAGI-2 brings the camera moves and the movement, Sync 3 redoes only the mouth to our own voice
   track. Together about $0.22 a second, so keep these shots short (hooks, dialogue, up to 15 s each) and fill the
   rest with library clips, graphics and B-roll.
4. **Premium only where it shows:** HappyHorse 1.1 for natural sound and hero shots, HappyWan for a long single
   take (still to be tested).

`models.json` → `routes` holds the exact model and resolution for each kind of scene.

Example: a 3-minute lesson film with 20 s of James, 60 s of presenter, 70 s of graphics, 20 s of B-roll and two
5 s hero shots costs about $4 in clips. Target: under $5.

## Prompts for moving shots

- **Say which way things move.** In a car, write where the road runs and that the car drives along it, e.g.
  "the road runs straight ahead through the windscreen, the car drives along it". In the talk test MAGI-2 drew the
  car crossing the road sideways, seen through the side window (Tomas, 2026-12-13).
- One camera move per shot, named plainly: slow push-in, slow arc, tracking beside.
- Two shots that follow each other keep the same light, place and framing size, or the cut looks like a jump
  (Astra marked the hard cut between the two talk-test shots).

## Before paying

- Say the cost first. Make drafts at 480p.
- One sample film, seen and heard by Tomas, before any batch. In September a batch of seven Shorts was made
  before one was checked, and all seven were thrown away (2026-09-07).
- Astra may plan, but the creative idea is checked before anything is generated: is the point of the scene
  visible in the picture?

## The library

`englisch-lehrer/videos/_index/manifest.jsonl`: 1,202 clips, about 17.8 hours, 32.6 GB once each. 71 clips show
James (about 18 minutes); 56 have their words written out. The rest get clip cards from Astra (Phase 2). Until
the library is on R2, the clips are only on the Simmonds BK drive.
