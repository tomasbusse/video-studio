#!/usr/bin/env python3
"""Keep paid presenter clips after a voice clean-up fix.

The engine buys an Atmee clip per intro.wav / outro.wav and keys it on the wav's bytes. A fix to the line clean-up
(2026-11-12: Gemini's noise bursts) re-cuts those wavs without moving a single word, so the clips still fit, but the
engine would buy them again. This points each PASSED clip at the re-cut wav. Use it only when timeline.json is
unchanged (same words at the same times); new text or new timing must buy a new clip.

  python3 -I rekey_atmee.py <chapter-dir> [<chapter-dir> ...]"""
import hashlib, json, sys
from pathlib import Path


def rekey(chapter):
    """Returns the segments that were re-keyed."""
    a = Path(chapter) / "assets"; done = []
    for seg in ("intro", "outro"):
        meta_f, wav, clip = a / f"atmee-{seg}.json", a / f"{seg}.wav", a / f"atmee-{seg}.mp4"
        if not (meta_f.exists() and wav.exists() and clip.exists()): continue
        meta = json.loads(meta_f.read_text()); now = hashlib.sha256(wav.read_bytes()).hexdigest()[:16]
        if not meta.get("passed") or meta.get("audio") == now: continue
        meta["rekeyed_from"], meta["audio"] = meta.get("audio"), now
        meta_f.write_text(json.dumps(meta)); done.append(seg)
    return done


if __name__ == "__main__":
    if len(sys.argv) < 2: raise SystemExit(__doc__)
    for d in sys.argv[1:]: print(d, rekey(d))
