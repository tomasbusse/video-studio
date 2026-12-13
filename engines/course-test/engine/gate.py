"""Does the presenter really speak? Atmee can return our audio over a silent smile and charge in full (2026-11-11).
Measure: share of frames, while the line is spoken, in which the mouth area changes visibly. Speaking clips measured
0.79-0.85, silent smiles 0.04-0.45 (home-page film, level 2.5). Ported from home-business-englisch/tools/produce.py."""
import subprocess

LEVEL = 2.5          # mean grey-level change in the mouth box that counts as "moved"
MIN_SHARE = 0.6      # below this the clip is treated as a silent smile


def speaking_share(values, level=LEVEL):
    """Share of frame-to-frame differences above `level`."""
    return sum(v > level for v in values) / len(values) if values else 0.0


def mouth_values(path, start, end, box):
    """Frame-to-frame change (YAVG) inside the mouth box between start and end seconds.
    box = (w, h, x, y) in a 720 px wide frame; it is scaled to the clip's real width."""
    width = int(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width",
                                         "-of", "csv=p=0", str(path)]))
    w, h, x, y = (round(v * width / 720) for v in box)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-an", "-vf",
                        f"trim=start={start}:end={end},crop={w}:{h}:{x}:{y},format=gray,tblend=all_mode=difference,signalstats,"
                        "metadata=print:key=lavfi.signalstats.YAVG:file=-", "-f", "null", "-"], capture_output=True, text=True, check=True)
    return [float(line.split("=")[1]) for line in r.stdout.splitlines() if "YAVG=" in line][1:]


def clip_speaks(path, start, end, box, min_share=MIN_SHARE):
    share = speaking_share(mouth_values(path, start, end, box))
    return share >= min_share, round(share, 3)
