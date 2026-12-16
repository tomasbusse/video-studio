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
3. **Cheap generated clips:** Pika H3 Flex for scenes without speech, Atmee for a presenter, MAGI-2 for dialogue.
4. **Premium only where it shows:** HappyHorse 1.1 for natural sound and hero shots, HappyWan for a long single
   take or a story sequence (see the motion guide below).

`models.json` → `routes` holds the exact model and resolution for each kind of scene.

Example: a 3-minute lesson film with 20 s of James, 60 s of presenter, 70 s of graphics, 20 s of B-roll and two
5 s hero shots costs about $4 in clips. Target: under $5.

### Story sequences: the motion guide (route `story-sequence`)

For a run of story shots with the same people (a cold open, a scene in a series), block it first as a grey box in
C++ (`engines/motion-guide`) and give that to a reference-to-video model with pictures of the characters and the
place. Tomas's way (2026-12-14): C++ for the scenes, Codex (on the Mac, his ChatGPT login) for the pictures, ACE
Music for the music, a British Gemini voice for every line. Mind the Gap cold open, 2026-12-14: HappyWan $1.89;
Pika H3 Flex with our voice and the ACE cue about 2 cents (Pika billed H3 at $0.00).

- **Spoken lines only in close-ups.** Giving our voice to the video model (`@Audio1`) moves the lips only in a
  close-up (Tomas, 2026-12-14: "lip sync this way only works close up"). Put every line in a close-up or a close
  tracking shot. In a wider shot the speaker is off screen, turned away or behind the phone, and the line is
  marked `"off_screen": true`; or cut to a close-up for the line. `tools/motion_film.py` flags a line that falls in
  a shot whose frame is not a close-up. If a close-up's lips still miss, Sync 3 on that shot alone.
- **One clip per shot when anyone speaks** (`"per_shot": true`). Asked for four shots in one clip, H3 Flex moved
  the cuts by up to 1.3 s and the lips no longer met the lines (Tomas on v4: "extra lip movement and none at the
  end"). Each shot is now its own clip: only a shot with a line gets it as `@Audio1`, with its times; every other
  shot is told nobody speaks. The clips are cut to length and joined on the guide's cuts.
- **Astra checks each scene** (Tomas: "Astra should see that and check each scene"). `"check_shots": true` has
  Astra watch every shot at half speed (it sees 2 frames a second) with only its own line, score the lips, and a
  shot that fails gets a fresh take (`max_takes`, best take used). About 11 cents a shot; nothing reaches Tomas
  before every shot passed or ran out of takes.
- **H3's own lips are not good enough for a line** (v5, three takes per talking shot: lips 2-3 of 5, the mouth open
  in the silence before the line). Talking shots get Sync 3 on the chosen take (`"lipsync"`), Tomas's route for
  talking shots; about $0.14 a second. Pika charged H3 Flex its list price from 14 Dec ($0.24 per 4 s clip).
- **The place has a sound** (`"ambience"`): a station, street or room bed under everything, never with words
  (Astra on v5: "only music, no rain, footsteps or crowd"). The Mind the Gap station bed is Freesound 256626
  (Euston, CC0), already in London Life's sources. Put no open umbrella in a guide or a prompt for an indoor scene:
  H3 carried the guide's outdoor umbrellas inside.
- Keep a gesture inside its own shot in the guide, with room before the cut: the watch check planned for the end
  of the escalator shot slipped into the close-up.
- The guide decides the place: HappyWan copies the guide's walls and roof over the reference image. Block the
  real architecture (arches, stairs) in the guide.
- Hosts bill the guide's seconds too: a 15 s film with a 15 s guide is 30 billed seconds.
- Video models invent background speech. Use our own sound only: the lines and the music (the film tool does this
  when a request has `voices` or `music`).
- Check left and right in the guide (which hand holds the phone) and that props make sense in the place
  (no open umbrellas indoors).
- Draft at 480p; re-take one weak shot alone rather than the whole sequence.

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
