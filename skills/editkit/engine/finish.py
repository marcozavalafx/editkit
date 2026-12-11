"""Finish a version: base + graphics layer + sound effects + music -> the full-quality video and a phone preview in
Studio/Exported, then the checks (loudness, a contact sheet of key moments with the Instagram safe zone)."""
import glob
import json
import os
import re

import ekcore as ek
import gfx as G
import render as R


# ============================================================================================== music
def music(vdir, edit, style, tl, F, total):
    m = edit.get("music")
    if not m:
        return None
    import numpy as np
    md = dict(style["music"])
    md.update(m if isinstance(m, dict) else {"file": m})
    src = ek.resolve_media(md["file"], vdir)
    if not os.path.exists(src):
        alt = os.path.join(ek.brand_dir(), "music", md["file"])
        src = alt if os.path.exists(alt) else src
    if not os.path.exists(src):
        raise ek.EKError(f"Music file not found: {md['file']}")
    key = R.key_of({"m": md, "src": [src, os.path.getsize(src)], "t": float(total),
                    "clips": [[float(i["o0"]), float(i["o1"])] for i in tl if i["seg"].get("type", "take") != "take"],
                    "cards": open(ek.work(vdir, "clip_audio.json")).read() if os.path.exists(ek.work(vdir, "clip_audio.json")) else ""})
    out = ek.work(vdir, f"music_{key}.wav")
    if os.path.exists(out):
        return out
    SR = ek.SR
    x = ek.load_audio(src, SR, channels=2)
    n = int(round(float(total) * SR))
    start = int(float(md.get("start", 0)) * SR)
    seg = x[start:start + n].copy()
    while len(seg) < n:  # loop a short track
        seg = np.concatenate([seg, x[:n - len(seg)]])
    # even out quiet and loud parts so the bed sits at one level under the voice
    w = SR // 2
    rms = np.array([np.sqrt(np.mean(seg[i:i + 2 * w] ** 2) + 1e-12) for i in range(0, n, w)])
    gdb = np.clip(20 * np.log10(np.median(rms) / rms), -6, 4)
    gdb = np.convolve(np.pad(gdb, 3, mode="edge"), np.ones(7) / 7, mode="valid")
    g = np.interp(np.arange(n), np.arange(len(gdb)) * w + w, 10 ** (gdb / 20)).astype(np.float32)
    edge = int(0.015 * SR)
    g[:edge] *= np.linspace(0, 1, edge)
    ramp = int(0.12 * SR)
    silent = [(float(i["o0"]), float(i["o1"])) for i in tl
              if i["seg"].get("type", "take") != "take" and i["seg"].get("audio", True)]
    cap = ek.work(vdir, "clip_audio.json")
    silent += [(float(c["at"]), float(c["until"])) for c in (json.load(open(cap)) if os.path.exists(cap) else [])]
    for a, b in md.get("silent", []):
        silent.append((ek.cue(a, vdir, tl=tl, edit=edit), ek.cue(b, vdir, tl=tl, edit=edit)))
    for a, b in silent:
        ia, ib = max(int((a - 0.02) * SR), 0), min(int((b - 0.02) * SR), n)
        g[ia:ib] = 0
        g[ib:ib + ramp] *= np.linspace(0, 1, len(g[ib:ib + ramp]))
    fade = int(float(md.get("fade_out", 0.6)) * SR)
    if md.get("fade_out", 0.6):
        g[-fade:] *= np.linspace(1, 0, fade)
    y = seg * g[:, None]
    pk = np.abs(y).max()
    if pk > 0:
        y *= 10 ** (float(md["peak_db"]) / 20) / pk
    ek.run([ek.tool("ffmpeg"), "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s16le", out],
           input=y.astype(np.float32).tobytes())
    ek.say(f"music bed ready (peak {md['peak_db']} dB, silent under {len(silent)} clip(s))")
    return out


# ============================================================================================== sound effects
def sound_lib():
    p = os.path.join(ek.brand_dir(), "sounds", "sounds.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


# ============================================================================================== naming
def next_version(title):
    pat = re.compile(re.escape(title) + r" v(\d+)\.mp4$", re.I)
    nums = [int(m.group(1)) for f in os.listdir(ek.exported_dir()) if (m := pat.match(f))]
    return max(nums, default=0) + 1


def preview(master, out):
    """Phone preview under 10 MB (it has to reach a phone through the chat)."""
    rate = 720
    for _ in range(4):
        ek.ffmpeg("-i", master, "-vf", "scale=720:1280:flags=lanczos", "-c:v", "libx264", "-preset", "medium", "-crf", "26",
                  "-maxrate", f"{rate}k", "-bufsize", f"{2 * rate}k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "112k",
                  "-movflags", "+faststart", out)
        if os.path.getsize(out) < 9.6 * 1024 * 1024:
            return out
        rate = int(rate * 0.75)
    return out


def sheet(video, times, out, safe=None, cols=5):
    """Contact sheet: one frame per time, the Instagram safe zone shaded red."""
    times = [t for t in times if t is not None][:30] or [0.5]
    tmpdir = os.path.join(os.path.dirname(out), "_frames")
    os.makedirs(tmpdir, exist_ok=True)
    for old in glob.glob(os.path.join(tmpdir, "*.jpg")):
        os.remove(old)
    sz = safe or ek.load_style()["safe_zone"]
    shade = []
    if sz:
        shade = [f"drawbox=x=0:y=0:w=1080:h={sz['y0']}:color=red@0.12:t=fill",
                 f"drawbox=x=0:y={sz['y1']}:w=1080:h={1920 - sz['y1']}:color=red@0.12:t=fill",
                 f"drawbox=x=0:y={sz['y0']}:w={sz['x0']}:h={sz['y1'] - sz['y0']}:color=red@0.12:t=fill",
                 f"drawbox=x={sz['x1']}:y={sz['y0']}:w={1080 - sz['x1']}:h={sz['y1'] - sz['y0']}:color=red@0.12:t=fill",
                 f"drawbox=x={sz['x0']}:y={sz['y0']}:w={sz['x1'] - sz['x0']}:h={sz['y1'] - sz['y0']}:color=red@0.8:t=3"]
    font = os.path.join(ek.EK_HOME, "fonts", "Inter.ttf")
    ff = f"fontfile={R.esc(font)}:" if os.path.exists(font) else ""
    for k, t in enumerate(times):
        vf = ",".join(["scale=1080:1920"] + shade + ["scale=270:480",
                       f"drawtext={ff}text='{t:.2f}s':x=8:y=8:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6"])
        r = ek.ffmpeg("-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-vf", vf, os.path.join(tmpdir, f"f{k:02d}.jpg"), check=False)
        if r.returncode != 0:  # drawtext needs a font; fall back without the time stamp
            vf = ",".join(["scale=1080:1920"] + shade + ["scale=270:480"])
            ek.ffmpeg("-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-vf", vf, os.path.join(tmpdir, f"f{k:02d}.jpg"))
    n = len(times)
    rows = (n + cols - 1) // cols
    c = min(cols, n)
    ek.ffmpeg("-framerate", "1", "-i", os.path.join(tmpdir, "f%02d.jpg"), "-vf", f"tile={c}x{rows}:padding=6:color=white",
              "-frames:v", "1", out)
    return out


# ============================================================================================== checks
def short_shots(video, F, max_frames=3):
    """Shots in the finished video that last only 1-3 frames: a frame of the next take, or of the speaker just before
    a photo covers them. Found from the picture itself, so it catches every cause."""
    r = ek.run([ek.tool("ffmpeg"), "-hide_banner", "-nostats", "-i", video, "-an", "-vf",
                "scale=270:480,select='gt(scene,0.2)',metadata=print:file=-", "-f", "null", "-"], capture=True, check=False)
    ts = [float(m) for m in re.findall(r"pts_time:([\d.]+)", r.stdout or "")]
    fr = 1 / float(F)
    out = []
    for a, b in zip(ts, ts[1:]):
        n = round((b - a) / fr)
        if 1 <= n <= max_frames:
            out.append((a, n))
    return out


def verify_gfx(master, gmov, vdir, total):
    """Compare the export with the graphics layer at a few moments where graphics are on screen: they must match."""
    import numpy as np
    ts = [t for t in G.snapshot_times(vdir) if 0.2 < t < float(total) - 0.2][:6]
    worst = 0.0
    for t in ts:
        g = ek.run([ek.tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", gmov, "-frames:v", "1", "-vf", "scale=270:480",
                    "-f", "rawvideo", "-pix_fmt", "rgba", "-"], binary=True, check=False).stdout
        m = ek.run([ek.tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", master, "-frames:v", "1", "-vf", "scale=270:480",
                    "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], binary=True, check=False).stdout
        if len(g) != 270 * 480 * 4 or len(m) != 270 * 480 * 3:
            continue
        g = np.frombuffer(g, np.uint8).reshape(-1, 4).astype(np.float32)
        m = np.frombuffer(m, np.uint8).reshape(-1, 3).astype(np.float32)
        solid = g[:, 3] > 245
        if solid.sum() < 400:
            continue
        diff = float(np.abs(g[solid, :3] - m[solid]).mean())
        worst = max(worst, diff)
    return worst < 40


# ============================================================================================== finish
def finish(vdir, note=None):
    edit = ek.load_edit(vdir)
    style = ek.load_style()
    tl, F, total = ek.timeline(edit, vdir)
    vid, wav = R.base(vdir)
    gmov = G.render(vdir)
    mus = music(vdir, edit, style, tl, F, total)
    cues = json.load(open(ek.work(vdir, "sfx_cues.json"))) if os.path.exists(ek.work(vdir, "sfx_cues.json")) else []
    lib = sound_lib()
    title = ek.slug(edit.get("title") or os.path.basename(vdir))
    N = next_version(title)
    master = os.path.join(ek.exported_dir(), f"{title} v{N}.mp4")
    prev = os.path.join(ek.exported_dir(), f"{title} v{N} (phone preview).mp4")
    args = ["-i", vid, "-i", wav]
    nxt = 2
    chains = []
    if gmov:
        args += ["-i", gmov]
        # no setpts on the layer: with it, the layer's frames were sometimes placed at the wrong times (v1 of a test
        # edit showed graphics playing about twice as fast); verify_gfx() below checks every export
        chains.append(f"[{nxt}:v]format=yuva444p10le[g]")
        chains.append("[0:v][g]overlay=0:0:format=auto:eof_action=pass,format=yuv420p[v]")
        nxt += 1
    else:
        chains.append("[0:v]format=yuv420p[v]")
    mix = ["[1:a]"]
    if mus:
        args += ["-i", mus]
        chains.append(f"[{nxt}:a]aformat=sample_rates={ek.SR}:channel_layouts=stereo[mus]")
        mix.append("[mus]")
        nxt += 1
    # video cards that play their own sound, set to the voice's loudness
    voice_t = float(dict(style["voice"], **edit.get("voice", {}))["target_lufs"])
    cap = ek.work(vdir, "clip_audio.json")
    for k, ca in enumerate(json.load(open(cap)) if os.path.exists(cap) else []):
        d = max(float(ca["until"]) - float(ca["at"]), 0.05)
        lufs, _ = R.loudness(ca["file"], float(ca["from"]), d)
        g = (voice_t - lufs if lufs > -60 else 0.0) + float(ca.get("gain_db", 0))
        ms = int(round(float(ca["at"]) * 1000))
        args += ["-i", ca["file"]]
        chains.append(f"[{nxt}:a:0]aformat=sample_rates={ek.SR}:channel_layouts=stereo,atrim=start={float(ca['from']):.4f}:"
                      f"duration={d:.4f},asetpts=PTS-STARTPTS,volume={g:.2f}dB,afade=t=in:d=0.01,"
                      f"afade=t=out:st={max(d - 0.012, 0):.4f}:d=0.012,adelay={ms}|{ms}[ca{k}]")
        mix.append(f"[ca{k}]")
        nxt += 1
    missing = set()
    files = {}
    for k, c in enumerate(cues):
        s = lib.get(c["name"])
        if not s or not os.path.exists(os.path.join(ek.brand_dir(), "sounds", s["file"])):
            missing.add(c["name"])
            continue
        p = os.path.join(ek.brand_dir(), "sounds", s["file"])
        # every cue gets its own input: when several cues shared one input, a copy could play at the wrong time
        # (a test reel had a whoosh on its last word with no cue there)
        files[p] = nxt
        args += ["-i", p]
        nxt += 1
        lead = 0.0 if c.get("align") == "start" or s.get("align") == "start" else min(float(s.get("hit", 0.0)), 0.35)
        ms = int(round(max(c["t"] - lead + s.get("offset", 0.0), 0) * 1000))
        gain = float(s.get("target_peak_db", style["sfx_peak_db"])) - float(s.get("peak_db", -1.0)) + float(c.get("gain_db", 0))
        chains.append(f"[{files[p]}:a]aformat=sample_rates={ek.SR}:channel_layouts=stereo,volume={gain:.2f}dB,adelay={ms}|{ms}[s{k}]")
        mix.append(f"[s{k}]")
    tp = float(style["final"]["true_peak_db"])
    # 0.5 dB of headroom: the AAC encode adds a few tenths on top of the limiter (exports measured -2.7 at a -3 limit)
    chains.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=first,aresample=192000,"
                  f"alimiter=limit={10 ** ((tp - 0.5) / 20):.4f}:attack=1:release=40:level=false,aresample={ek.SR}[a]")
    ek.say(f"mixing version {N}...")
    # mix the sound on its own first, then put it with the picture: with the video in the same graph, ffmpeg could put a
    # stray sound effect where none was placed; the sound-only mix of the same inputs is clean
    vch = [c for c in chains if "[v]" in c or "[g]" in c]
    ach = [c for c in chains if c not in vch]
    mixwav = ek.work(vdir, "final_mix.wav")
    ek.ffmpeg(*args, "-filter_complex", ";".join(ach), "-map", "[a]", "-c:a", "pcm_f32le", "-t", f"{float(total):.4f}", mixwav)
    vin = args[:4] + (args[4:6] if gmov else [])
    args = vin + ["-i", mixwav]
    chains = vch
    ek.ffmpeg(*args, "-filter_complex", ";".join(chains), "-map", "[v]", "-map", f"{len(vin) // 2}:a", "-c:v", "libx264", "-preset", "slow",
              "-crf", "17", "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", ek.fps_str(F),
              "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
              "-c:a", "aac", "-b:a", "320k", "-t", f"{float(total):.4f}", "-movflags", "+faststart", master)
    preview(master, prev)
    os.makedirs(os.path.join(vdir, "versions"), exist_ok=True)
    snap = dict(edit, _exported=master, _note=note, _made=ek.stamp())
    json.dump(snap, open(os.path.join(vdir, "versions", f"edit_v{N}.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    # checks
    I, TP = R.loudness(master)
    chk = os.path.join(vdir, "checks")
    os.makedirs(chk, exist_ok=True)
    flashes = short_shots(master, F)
    times = G.snapshot_times(vdir) or [float(total) * k / 6 for k in range(1, 6)]
    times = sorted(set(times + [round(a + 0.01, 2) for a, _ in flashes]))
    sh = sheet(master, times, os.path.join(chk, f"sheet_v{N}.jpg"))
    gfx_ok = verify_gfx(master, gmov, vdir, total) if gmov else True
    import audio as A
    cj = ek.work(vdir, "check.json")
    stale = not os.path.exists(cj) or json.load(open(cj)).get("hash") != A.seg_hash(edit)
    for a, n in flashes:
        ek.say(f"FLASH at {a:.2f}s: a shot only {n} frame(s) long (a frame of something before something else). "
               f"Look at it on the check sheet; usually a graphic should start on the cut, or a piece is too short.")
    if not gfx_ok:
        ek.say("WARNING: GRAPHICS MAY BE OUT OF TIME in this export (they don't match the graphics layer). "
               "Look at the check sheet closely before sending; re-run 'ek finish'.")
    if stale:
        ek.say("NOTE: the cut changed since the last 'ek check'. Run it before sending (it listens to every cut).")
    if missing:
        ek.say(f"WARNING: no sound file for {', '.join(sorted(missing))} (add them with 'ek sound add'); those cues were skipped")
    ek.say(f"loudness {I:.1f} LUFS, true peak {TP:.1f} dB (target about {style['final']['target_lufs']} LUFS, peak at most {tp} dB)")
    ek.say(f"CHECK SHEET: {sh}")
    ek.say(f"PREVIEW: {prev} ({os.path.getsize(prev) / 1048576:.1f} MB)")
    ek.say(f"MASTER: {master}")
    return master, prev


def frames(vdir, times, version=None):
    edit = ek.load_edit(vdir)
    title = ek.slug(edit.get("title") or os.path.basename(vdir))
    N = version or next_version(title) - 1
    master = os.path.join(ek.exported_dir(), f"{title} v{N}.mp4")
    if not os.path.exists(master):
        raise ek.EKError(f"No exported version {N} of '{title}' yet.")
    out = os.path.join(vdir, "checks", f"frames_v{N}.jpg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tl, _, _ = ek.timeline(edit, vdir)
    ts = [ek.cue(t, vdir, tl=tl, edit=edit) for t in times]
    ek.say(f"FRAMES: {sheet(master, ts, out)}")
