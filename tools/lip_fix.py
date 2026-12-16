#!/usr/bin/env python3
"""Fix the lips of a finished motion film without making its scenes again.

Tomas, 15 Dec 2026, on the music video: "The scenes are great the lip sync is not." So the picture stays exactly as
it is, and only the close-ups where the lead sings are sent to Sync 3 (Pika, sync/sync-3/avatar), with the singer's
own voice (the vocal stem) under the whole shot. Astra then checks each synced shot, lips against the sung words, at
half speed. The synced shots are put back on the same frames, so every cut and every other shot stays as it was.

A request in requests/motion-film/ with "kind": "lip-fix" (the motion-film workflow runs it through motion_film.py):

  {"kind": "lip-fix", "slug": "mv-weekend-p2-lips", "base_report": "reports/motion-film/mv-weekend-p2.json",
   "out_r2": "work/mv-weekend/p2-lips/", "cap_usd": 1.2, "dry_run": true,
   "vocal": {"r2": "work/mv-weekend/song/vocal.mp3", "start": 15.293},
   "lipsync": {"model": "sync/sync-3/avatar", "price_key": "pika-sync-3"},
   "astra": {"model": "gpt-6.3-astra", "check": true, "check_speed": 0.5},
   "references": [ ...the lead's picture, as in the part's request... ],
   "fix": [{"shot": "S2", "from": 3.766, "to": 9.414, "snap_to_cut": false, "text": "the sung words",
            "frame": "close tracking shot", "camera": "...", "action": "..."}]}

"from"/"to" are the film's seconds; "vocal.start" is the song second where the film starts. With "snap_to_cut" the
nearest real cut within a second is used (part 1 is one 15 s clip whose cuts came up to 0.9 s after the guide's).
Money: the estimate (Sync 3 by the second, rounded up, and Astra's checks) must fit cap_usd, and Pika's balance must
cover Sync 3, before anything is paid. Each job id is saved in R2 first, so a run again never pays twice. A refused
lip sync keeps the shot as it was. The report (reports/motion-film/<slug>.json) carries the part's own costs as
"earlier_run" lines, so the music video adds up the whole spend.
"""
import json, math, os, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motion_film as mf  # noqa: E402

SUNG_SPEECH = ('Its only sound is the singer\'s own voice from the song, heard through the whole clip (0 to {b:.1f} s): '
               '"{words}". He sings: his lips must form the sung words while the voice is heard, open on the long notes, '
               'and rest where the voice pauses. Lips that stay still while he is heard, or move out of time, are faults.')


def scene_scores(film, a, b):
    """[(film second, scene score)] of every frame in [a, b): a high score is a cut."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(film),
                        "-vf", "select='gte(scene,0)',metadata=print", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    out, when = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m:
            when = a + float(m.group(1))
        m = re.search(r"lavfi\.scene_score=([\d.]+)", line)
        if m and when is not None:
            out.append((round(when, 3), round(float(m.group(1)), 3)))
    return out


def find_cut(film, t, window=1.0, threshold=0.2, top=None):
    """The real cut nearest to t (within window seconds), or t when there is none: the frame with the highest scene
    score. One clip for several shots puts the cuts late (part 1: up to 0.9 s after the guide). `top` (a list) gets
    the five highest scores, for the report."""
    scores = scene_scores(film, max(0.0, t - window), t + window)
    if top is not None:
        top.extend(sorted(scores, key=lambda x: -x[1])[:5])
    best = max(scores, key=lambda x: x[1], default=(t, 0))
    return best[0] if best[1] > threshold else t


def cut_picture(film, a, b, out, fps=24):
    """Frames [a, b) of the film, picture only, frame-exact."""
    mf.ff("-i", film, "-vf", f"fps={fps},trim=start_frame={int(round(a * fps))}:end_frame={int(round(b * fps))},"
          "setpts=PTS-STARTPTS", "-an", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", out)
    return Path(out)


def splice(film, fixes, out, fps=24):
    """The film with each synced shot put back on its own frames; everything else, and the sound, as it was."""
    w, h = mf.frame_size(film)
    total = int(round(mf.seconds_of(film) * fps))
    inputs, chains, labels, pos = ["-i", str(film)], [], [], 0
    k = 0
    for i, f in enumerate(sorted(fixes, key=lambda x: x["a"])):
        a, b = int(round(f["a"] * fps)), int(round(f["b"] * fps))
        if a > pos:
            chains.append(f"[0:v]fps={fps},trim=start_frame={pos}:end_frame={a},setpts=PTS-STARTPTS,setsar=1[k{k}]")
            labels.append(f"[k{k}]"); k += 1
        inputs += ["-i", str(f["synced"])]
        n = len(inputs) // 2 - 1
        chains.append(f"[{n}:v]fps={fps},tpad=stop_mode=clone:stop_duration=1,trim=end_frame={b - a},setpts=PTS-STARTPTS,"
                      f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1[k{k}]")
        labels.append(f"[k{k}]"); k += 1
        pos = b
    if pos < total:
        chains.append(f"[0:v]fps={fps},trim=start_frame={pos},setpts=PTS-STARTPTS,setsar=1[k{k}]")
        labels.append(f"[k{k}]"); k += 1
    has_audio = bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                                     "-of", "csv=p=0", str(film)], capture_output=True, text=True).stdout.strip())
    mf.ff(*inputs, "-filter_complex", ";".join(chains) + ";" + "".join(labels) + f"concat=n={len(labels)}:v=1:a=0[v]",
          "-map", "[v]", *(["-map", "0:a", "-c:a", "copy"] if has_audio else []), "-c:v", "libx264", "-crf", "18",
          "-pix_fmt", "yuv420p", "-movflags", "+faststart", out)
    return Path(out)


def run(request_path, out_dir, dry_run=False, r2mod=None, astra=None, lip_maker=None, balance=None):
    req = json.loads(Path(request_path).read_text())
    slug, cap = req["slug"], float(req["cap_usd"])
    dry_run = dry_run or bool(req.get("dry_run"))
    out_r2 = req.get("out_r2", f"work/{slug}/").rstrip("/") + "/"
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    if r2mod is None:
        import r2 as r2mod
    base = json.loads((mf.REPO / req["base_report"]).read_text())
    film_key = (base.get("r2") or {}).get("film")
    if not film_key:
        raise SystemExit(f"{req['base_report']}: no film in the report")
    lips = req.get("lipsync") or {}
    model = lips.get("model", "sync/sync-3/avatar")
    price = float(mf.MODELS[lips.get("price_key", "pika-sync-3")]["usd_per_second"]["default"])
    a_cfg = req.get("astra") or {}
    check, speed, astra_model = bool(a_cfg.get("check", True)), float(a_cfg.get("check_speed", 0.5)), \
        a_cfg.get("model", "gpt-6.3-astra")
    rpath = Path(os.environ.get("MOTION_REPORTS", mf.REPORTS)) / f"{slug}.json"
    try:
        prev = json.loads(rpath.read_text()) if rpath.exists() else None
    except ValueError:
        prev = None
    if prev and not prev.get("dry_run") and dry_run:
        rpath = rpath.with_name(f"{slug}-dry-run.json")   # a dry run never writes over a paid run's report
    base_costs = [{**c, "earlier_run": True, "from": req["base_report"]} for c in base.get("costs", []) if c.get("usd")]
    mw = dict(base.get("made_with") or {})
    mw["video"] = f"{mw.get('video', '')} + Sync 3 lips ({', '.join(f['shot'] for f in req['fix'])})".strip(" +")
    report = {"slug": slug, "kind": "lip-fix", "request": str(request_path), "dry_run": dry_run, "cap_usd": cap,
              "base_report": req["base_report"], "base_film": film_key, "made_with": mw, "spent_usd": 0.0,
              "fix_spent_usd": 0.0, "costs": list(base_costs), "r2": {}, "problems": [], "shot_checks": {}}
    if prev and not prev.get("dry_run") and not dry_run:   # a run again: this fix's own earlier costs still count
        report["costs"] += [c for c in prev.get("costs", []) if c.get("usd") and not c.get("earlier_run")]

    def save():
        rpath.parent.mkdir(parents=True, exist_ok=True)
        report["spent_usd"] = round(sum(c["usd"] for c in report["costs"]), 4)
        report["fix_spent_usd"] = round(sum(c["usd"] for c in report["costs"] if not c.get("earlier_run")), 4)
        rpath.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")

    def paid(what, usd, **extra):
        report["costs"].append({"what": what, "usd": round(usd, 4), **extra})
        mf.ledger({"film": slug, "what": what, "usd": round(usd, 4), **extra})
        save()

    est_sync = round(sum(math.ceil(float(f["to"]) - float(f["from"]) - 1e-6) for f in req["fix"]) * price, 4)
    est_checks = round(mf.ASTRA_SHOT_CHECK_USD * len(req["fix"]) if check else 0, 4)
    report["estimate_usd"] = {"lip_sync": est_sync, "astra": est_checks, "total": round(est_sync + est_checks, 4)}
    report["balances_usd"] = balance() if balance else mf.balances()
    bal = report["balances_usd"].get("pika")
    film = out / ("base" + Path(film_key).suffix)
    snapped = {}
    if any(f.get("snap_to_cut") for f in req["fix"]):   # free: the film's own cuts, also in a dry run
        r2mod.get(film_key, film)
        report["cut_search"] = {}
        for f in req["fix"]:
            if not f.get("snap_to_cut"):
                continue
            a, b = float(f["from"]), float(f["to"])
            top_a, top_b = [], []
            th = float(f.get("snap_threshold", 0.2))
            a2 = find_cut(film, a, threshold=th, top=top_a)
            b2 = find_cut(film, b, threshold=th, top=top_b) if b < mf.seconds_of(film) - 0.05 else b
            snapped[f["shot"]] = (a2, b2)
            report["cut_search"][f["shot"]] = {"asked": [a, b], "used": [a2, b2], "scores_near_from": top_a,
                                               "scores_near_to": top_b}
            if (a2, b2) != (a, b):
                report["problems"].append(f"{f['shot']}: the film's own cuts are at {a2}-{b2} s (asked {a}-{b} s); used them")
    save()
    if dry_run:
        print(json.dumps({k: report[k] for k in ("estimate_usd", "balances_usd", "problems")}, indent=1))
        return report
    if est_sync + est_checks > cap:
        raise SystemExit(f"estimate ${est_sync + est_checks:.2f} is over the cap ${cap:.2f}; nothing paid")
    if bal is not None and bal < est_sync:
        report["problems"].append(f"pika balance ${bal:.2f} is below Sync 3's ${est_sync:.2f}: top up; nothing paid")
        save()
        raise SystemExit(report["problems"][-1])

    state = mf.State(r2mod, out_r2 + "state.json", out / "state.json")
    if not film.exists():
        r2mod.get(film_key, film)
    vocal = out / ("vocal" + Path(req["vocal"]["r2"]).suffix)
    r2mod.get(req["vocal"]["r2"], vocal)
    images = []
    for ref in req.get("references", []):
        try:
            images.append(str(mf.gather_reference(ref, out, r2mod)))
        except Exception as e:
            report["problems"].append(f"reference {ref.get('id')}: {mf.redact(e)[:200]}")
    refs_named = "; ".join(f"Image {i}: {r['defines']}" for i, r in enumerate(req.get("references", []), 1))
    uploaded = {}

    def up(path):
        if str(path) not in uploaded:
            uploaded[str(path)] = mf.pika_upload(path)
        return uploaded[str(path)]

    done = []
    for f in req["fix"]:
        name = f"{f['shot']}_sync"
        a, b = float(f["from"]), float(f["to"])
        a, b = snapped.get(f["shot"], (a, b))
        length = b - a
        secs = math.ceil(length - 1e-6)
        clip = cut_picture(film, a, b, out / f"{name}-in.mp4")
        voice = mf.audio_slice(vocal, float(req["vocal"].get("start", 0)) + a, length, out / f"{name}-voice.wav")
        entry = {"from": round(a, 3), "to": round(b, 3), "words": f.get("text", "")}
        url = state.get(f"{name}_url")
        if not url:
            if report["fix_spent_usd"] + secs * price + (mf.ASTRA_SHOT_CHECK_USD if check else 0) > cap:
                report["problems"].append(f"{f['shot']}: no lip sync, it would pass the cap; kept as it was")
                report["shot_checks"][f["shot"]] = {**entry, "used": "as it was"}
                save()
                continue
            if lip_maker:
                url = lip_maker(clip, voice)
            else:
                job = state.get(f"{name}_job")
                if not job:
                    try:
                        job = mf.pika_submit(model, {"video_url": up(clip), "audio_url": up(voice), **(lips.get("params") or {})})
                    except RuntimeError as e:   # refused, not charged: the shot stays as it was
                        why = "Pika balance too low" if "insufficient_balance" in str(e) else mf.redact(e)[:200]
                        report["problems"].append(f"{f['shot']}: no lip sync ({why}); kept as it was, run again after a top-up")
                        report["shot_checks"][f["shot"]] = {**entry, "used": "as it was"}
                        save()
                        continue
                    state.set(f"{name}_job", job)
                print(f"waiting for lip sync job {job} ({slug} {f['shot']}) on pika", flush=True)
                url, charged = mf.pika_wait(job)
                if not state.get(f"{name}_paid"):
                    paid(f"sync-3: {slug} {f['shot']}, {secs} s", charged if charged is not None else secs * price,
                         provider="pika", model=model, job=job, charged="settled" if charged is not None else "estimate")
                    state.set(f"{name}_paid", True)
            state.set(f"{name}_url", url)
        synced = out / f"{name}.mp4"
        mf.download(url, synced)
        verdict = state.get(f"{name}_check")
        if check and verdict is None:
            try:
                cv = mf.shot_check_clip(synced, length, voice, out / f"{name}-check.mp4", speed)
                text = mf.SHOT_CHECK_PROMPT.format(
                    name=f"{f['shot']} (lips redone by Sync 3)", speed_word="half" if speed == 0.5 else f"{speed:g}x",
                    clip_len=length / speed, frame=f.get("frame", ""), camera=f.get("camera", ""), refs=refs_named,
                    speech=SUNG_SPEECH.format(b=length / speed, words=f.get("text", "")),
                    action=f.get("action", "") + f" (this clip plays {1 / speed:g} times slower than real time)")
                verdict, usage, usd = (astra or mf.astra_call)(cv, images, text, mf.SHOT_CHECK_SCHEMA, "shot_check",
                                                               astra_model)
                paid(f"astra: check {slug} {f['shot']} after Sync 3", usd, model=astra_model,
                     input_tokens=usage.get("input_tokens", 0), output_tokens=usage.get("output_tokens", 0))
                state.set(f"{name}_check", verdict)
            except Exception as e:
                report["problems"].append(f"Astra could not check {f['shot']}: {mf.redact(e)[:200]}")
        report["shot_checks"][f["shot"]] = {**entry, "used": "sync", "view": url,
                                            "passed": mf.shot_passes(verdict, True) if verdict else None,
                                            **({k: verdict.get(k) for k in ("lips", "lips_notes", "words_heard",
                                                "follows_shot", "looks_like_reference", "looks_real", "problems")}
                                               if verdict else {})}
        done.append({"a": a, "b": b, "synced": synced})
        save()

    fixed = out / Path(film_key).name
    if done:
        splice(film, done, fixed)
    else:
        fixed.write_bytes(film.read_bytes())
        report["problems"].append("no shot was synced: the film is the part as it was")
    r2mod.put(out_r2 + fixed.name, fixed, "video/mp4"); report["r2"]["film"] = out_r2 + fixed.name
    report["film_seconds"] = round(mf.seconds_of(fixed), 3)
    if not lip_maker:
        try:
            report["view"] = {"film": up(fixed)}
        except Exception as e:
            report["problems"].append(f"no view link for the film: {mf.redact(e)[:200]}")
    save()
    print(json.dumps({"spent_usd": report["fix_spent_usd"], "problems": report["problems"],
                      "lips": {k: v.get("lips") for k, v in report["shot_checks"].items()}}, indent=1, ensure_ascii=False))
    return report


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    argv = sys.argv[1:]
    run(argv[0], argv[argv.index("--out") + 1] if "--out" in argv else "out/lip-fix", dry_run="--dry-run" in argv)
