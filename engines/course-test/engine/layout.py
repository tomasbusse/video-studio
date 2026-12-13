"""Timeline for a course-test episode: intro (presenter) -> scene (Pika polaroid, voice-over)
-> james (optional clip, his own sound) -> outro (presenter, then a 3-2-1 countdown).
Pure function of the episode and the measured line durations; single source of timing."""
import math

LEAD = 0.3            # silence before the first line of a segment
GAP = {"intro": 0.4, "scene": 0.5, "outro": 0.4}
TAIL = 0.35           # pause after the scene and the James clip
COUNT_GAP = 0.4       # last outro line -> first countdown number
COUNT_STEP = 1.0      # 3, 2, 1
END_PAD = 0.6         # after the outro clip
MAX_CLIP = 15         # Atmee clip limit (seconds)
MAX_PIKA = 15         # Pika H3 Flex clip limit (seconds); the polaroid must not outrun the clip


def _speak(lines, durations, gap, t, out):
    t += LEAD
    for i, line in enumerate(lines):
        d = durations[line["id"]]
        out[line["id"]] = {"s": round(t, 3), "e": round(t + d, 3)}
        t += d + (gap if i < len(lines) - 1 else 0)
    return t


def layout(ep, durations):
    lines, seg, t = {}, {}, 0.0
    # intro: one Atmee clip, whole seconds
    end = _speak(ep["intro"], durations, GAP["intro"], t, lines)
    n = math.ceil(end - t)
    assert n <= MAX_CLIP, f"intro speech too long for one Atmee clip ({end - t:.1f} s)"
    seg["intro"] = {"s": t, "e": round(t + n, 3)}; t += n
    # scene: voice-over over the Pika clip
    s = t
    t = _speak(ep["scene"]["lines"], durations, GAP["scene"], t, lines) + TAIL
    assert t - s <= MAX_PIKA, f"scene voice-over too long for one Pika clip ({t - s:.1f} s > {MAX_PIKA} s)"
    seg["scene"] = {"s": round(s, 3), "e": round(t, 3)}
    # james: his own clip and sound (optional)
    if ep.get("james"):
        s = t; t += ep["james"]["out"] - ep["james"]["in"] + TAIL
        seg["james"] = {"s": round(s, 3), "e": round(t, 3)}
    # outro: one Atmee clip covering the lines and the countdown
    s = t
    end = _speak(ep["outro"], durations, GAP["outro"], t, lines)
    first = end + COUNT_GAP
    countdown = [round(first + k * COUNT_STEP, 3) for k in range(3)]
    n = math.ceil(countdown[-1] + COUNT_STEP * 0.5 - s)
    assert n <= MAX_CLIP, f"outro too long for one Atmee clip ({n} s)"
    seg["outro"] = {"s": round(s, 3), "e": round(s + n, 3)}
    total = round(s + n + ep.get("end_pad", END_PAD), 3)   # a film chapter sets 0: the box is empty during the pad
    return {"lines": lines, "segments": seg, "countdown": countdown, "total": total}
