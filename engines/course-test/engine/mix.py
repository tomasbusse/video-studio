"""ffmpeg filter for the final mix. Inputs: 0 vo.wav, 1 bgm/track.wav, 2 james.mp4 (optional).
Only speech (narration + James's own voice) and the music bed, which is ducked under the speech.
No chalk SFX, no Pika ambience (Tomas 2026-11-06: "remove all other noise besides the music")."""

MUSIC_DB = -12   # audible bed (Tomas 2026-11-06: -19 was inaudible)


def mix_filter(ep, tl):
    T = tl["total"]; seg = tl["segments"]; parts = []
    mono = "aresample=48000,pan=mono|c0=0.5*c0+0.5*c1"
    if "james" in seg:
        j = ep["james"]; n = j["out"] - j["in"]; ms = int(seg["james"]["s"] * 1000)
        parts.append(f"[2:a]atrim={j['in']}:{j['out']},asetpts=N/SR/TB,afade=t=in:d=0.08,afade=t=out:st={round(n - 0.15, 3)}:d=0.15,"
                     f"{mono},adelay={ms}|{ms},apad=whole_dur={T}[james]")
        parts.append("[0:a][james]amix=inputs=2:normalize=0,asplit=2[voice][k2]")
    else:
        parts.append("[0:a]asplit=2[voice][k2]")
    parts.append(f"[1:a]atrim=0:{T},asetpts=N/SR/TB,{mono},volume={MUSIC_DB}dB,afade=t=in:d=1.0,"
                 f"afade=t=out:st={round(T - 1.8, 3)}:d=1.7[m]")
    parts.append("[m][k2]sidechaincompress=threshold=0.05:ratio=2.5:attack=20:release=500[md]")
    parts.append(f"[voice][md]amix=inputs=2:normalize=0:duration=longest,apad=whole_dur={T},atrim=0:{T},"
                 "loudnorm=I=-14:TP=-1.5:LRA=11")
    return ";\n".join(parts)


def line_chain(start, end):
    """Per-line clean-up before a TTS line goes on the timeline: cut to the usable part found by
    speech_edges() (Gemini lines carry a full-scale spike at the start and garbage at the end, which
    sounded like a scratched record, Tomas 2026-11-06), then soft fades so no edge clicks."""
    n = round(end - start, 3)
    return (f"atrim={start}:{end},asetpts=N/SR/TB,afade=t=in:d=0.02,"
            f"afade=t=out:st={round(n - 0.08, 3)}:d=0.08")


FULL = 32700    # a sample this high is Gemini's burst: its speech stays below full scale (loudest line seen: 32180)
TAIL = 60       # windows (0.6 s) at the end of a line in which a burst is looked for
QUIET = 300     # below this a window counts as silence
SPIKE = 6000    # start spike: one loud window followed by silence


def _windows(x, sr):
    w = max(1, sr // 100)
    return w, [max(abs(v) for v in x[i:i + w]) for i in range(0, len(x) - w + 1, w)]


def bursts(x, sr):
    """Times (s) of 10 ms windows that are noise, not speech: any sample at full scale (the burst is a sparse spike
    train, about 2 % of its samples reach full scale; Gemini's speech stays below it), or a single loud window with
    silence on both sides. Run on the kept part of a line; the build stops on any hit."""
    w, env = _windows(x, sr); hits = []
    for i, peak in enumerate(env):
        alone = peak >= 2 * SPIKE and max(env[max(0, i - 3):i] + env[i + 1:i + 4] + [0]) < QUIET
        if peak >= FULL or alone: hits.append(round(i * w / sr, 3))
    return hits


def speech_edges(x, sr, clip=30000):
    """(start, end) in seconds of the usable part of a TTS line, found in 10 ms windows.
    Start: skips Gemini's spike (one loud window, then silence). End: while the last 0.6 s holds a full-scale window,
    cut at the first one, including up to three softer windows the burst starts with and a 10 ms guard. So a burst
    with silent gaps or a soft tail is cut whole (two earlier rules each let some through, 2026-11-06 and 2026-11-12)."""
    import math
    w, env = _windows(x, sr)
    head = max((i for i in range(min(len(x), sr // 20)) if abs(x[i]) >= clip), default=-1) + 1
    start = math.ceil(head / w)
    for i in range(min(5, len(env) - 3)):
        if env[i] >= SPIKE and max(env[i + 1:i + 4]) < QUIET:
            start = max(start, i + 1)
    if len(env) > 1 and env[0] >= SPIKE and env[0] >= 10 * env[1]:
        start = max(start, 1)   # spike with speech right behind it (no silence to recognise it by)
    end = len(env)
    while True:
        full = [i for i in range(max(start, end - TAIL), end) if env[i] >= FULL]
        if not full: break
        b = full[0]
        for _ in range(3):
            if b > start and env[b - 1] >= QUIET: b -= 1
        if b > start and max(env[max(start, b - 3):b]) >= QUIET:
            break   # no silence before it: this is inside speech, not an end burst. Left in place; bursts() stops the build
        end = max(start, b - 1)
    return round(start * w / sr, 3), round(end * w / sr, 3)
