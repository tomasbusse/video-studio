# video-studio

**Goal: stunning English lessons for adult learners, at a good price.** Lesson films come first. Music films
and promos use the same machine.

This is the one instruction file for video work. Claude reads it through `CLAUDE.md`; Codex and GPT-6.3 Astra
read it directly. Two more files complete the rules, and nothing else is needed:

- `docs/RECIPES.md`: how a stunning film is made, scene by scene, and the quality check.
- `models.json`: every model we use, with its price and the scene it is for. Prices live only there.

## Layout

| Path | Holds |
|---|---|
| `catalog/videos.jsonl` | One line per video we have or plan: what, where, status, cost, made with |
| `catalog/styles.json` | The named styles (Song Lesson, 3-Minute Lecture, ...). Tomas says "make it in the X style"; every catalogue line has its style |
| `library/clips.jsonl` | One line per library clip (1,202): kind, length, James's O-Ton facts, captions, its name in R2 |
| `requests/<kind>/<slug>.json` | One request file per film to make (kinds: `lesson-page`, `lesson-youtube`, `music-long`, `music-short`, `promo`) |
| `engines/` | The film makers: `course-test`, `chart`, `vocab`, `factory` (rented Hetzner server). Song films still live in englisch-music |
| `docs/` | `RECIPES.md`, plus notes on single engines |
| `.github/workflows/` | One workflow per kind of film (being built) |
| `tools/`, `scripts/` | `r2.py` (signed R2 links), the library upload and list, the GitHub secrets copier |

## How a film is made

1. Claude writes the lesson, script and request file. Astra picks clips from the library and writes the shot list.
2. The workflow checks the cost against the cap in the request, makes each scene with the model `models.json`
   names for it, renders with HyperFrames and writes the cost ledger.
3. Astra watches and hears the result against the check in `docs/RECIPES.md`; Claude checks the language.
4. The film goes to R2 and gets its line in the catalogue. Tomas watches it on the Video Library page.
5. Only after Tomas's yes is it copied to the public bucket and to the page or YouTube.

## Rules

1. **Good enough for a paying learner, at the target cost.** The target is in `models.json` (`targets`).
2. **Money.** Stay inside the cap in the request; no cap named means at most $10 per task. Say the cost before a
   paid run. Make one sample and let Tomas see and hear it before any batch. Log every cost in the ledger.
   Never raise a provider's spend cap.
3. **Nothing public without Tomas's yes:** no YouTube upload or schedule, no copy to the public bucket, no deploy,
   post or email. Preparing it all is fine.
4. **No secrets in git.** Keys live in Doppler (project `englisch-lehrer`, config `prd`) and, for GitHub Actions,
   in the repo's secrets. Names only, in `.env.example`. Nobody pastes a value into a chat, a commit, an issue or a
   log. Check the staged changes before every push.
5. **Google account, hard rule.** Never ask for, type, store or pass on Tomas's Google password, a login code, a
   cookie or a session file. Never put a YouTube or Google token into a cloud environment. YouTube upload stays on
   the Mac.
6. **No media in git.** Clips, music, renders and posters go to R2 (below). Nothing over 50 MB in git.
7. **James is real.** Use his real footage and his real photo. Never put words in his mouth: no AI speech, voice
   clone or lip sync of James.
   **Every lesson film has a real James clip** (Tomas, 2026-12-13): his own footage from the library, chosen by
   Astra from the clip cards. A film without one is not finished.
8. **Work on your own.** When something is unclear, make the sensible choice and write it under "Assumptions" in
   the pull request. Stop only at a Mac-only step or a rule here.
9. **Plain, short English for Tomas.** He often reads on his phone.

## Storage: R2

| Where | Holds |
|---|---|
| `video-factory-clips` (private): `library/<clip id>.<ext>`, `library/sheets/<clip id>.jpg` | Each library clip once, named by its id in `library/clips.jsonl`, and its 2x2 contact sheet |
| `video-factory-clips`: `work/<film>/` | Drafts, renders, ledger, Astra's notes. Deleted after 30 days |
| `video-factory-clips`: `films/<film>/v<n>/` | Finished versions: film, Short, poster, subtitles, card with what it was made with |
| `lesson-films` (public, own web address) | Approved films only |

Engines, Astra and the dashboard read the private bucket through links that expire after an hour. Lesson pages
play films from R2 with a native `<video>` player; YouTube is the second home, not the first.

## Keys (names only)

`R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `PIKA_API_KEY`, `ATMEE_API_KEY`, `WAVESPEED_API_KEY`,
`FAL_KEY`, `GEMINI_API_KEY`, `OPENAI_API_KEY` (Astra in Actions), `HCLOUD_TOKEN`, `MODAL_TOKEN_ID`,
`MODAL_TOKEN_SECRET`. For the credits view, read-only keys where the provider has them.

## Still Mac-only

- `engines/course-test/build.py` reads clips from `CLIP_ROOT` on the Mac and the Gemini key from
  `video-generator/.env.local`. Both move to R2 and the environment.
- `engines/chart/build.py` calls `~/apps/avatar-tests/pika.sh`.
- The library clips are on the Simmonds BK drive until the one-time upload to R2 (`tools/library_upload.py`, run on
  the Mac; it resumes where it stopped).
- YouTube upload, and songs in ACE Music.

When a cloud task reaches one of these, stop there, push what is done, and write in the pull request the exact
command left for the Mac.

## Who does what

Claude: what to teach, script, examples, exercises, translations, rules, code review.
Astra: knows the clip library, picks clips, writes the shot list and the cut, writes HyperFrames code, checks the
picture and sound. Each checks the other's work before Tomas sees it.
