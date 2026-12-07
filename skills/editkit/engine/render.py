"""Base render: the cut, framed, graded picture plus the voice (and any inserted clip's own sound).

Each segment is encoded on its own, straight from the raw file (only the parts used are decoded), then the pieces are
joined without re-encoding. Graphics, sound effects and music are added later by 'ek finish', so changing them never
re-runs this step. Results are cached by a hash of everything that affects them.
"""
import concurrent.futures as cf
import hashlib
import json
import os

import ekcore as ek

_FILTERS = None


def has_filter(name):
    global _FILTERS
    if _FILTERS is None:
        r = ek.run([ek.tool("ffmpeg"), "-hide_banner", "-filters"], capture=True, check=False)
        _FILTERS = r.stdout or ""
    return f" {name} " in _FILTERS


def esc(path):
    return "'" + path.replace("\\", "/").replace(":", "\\:").replace("'", "\\'") + "'"


def picture_chain(info, seg, style, edit, vdir, fit="cover"):
    """Filters from a raw frame to a 1080x1920 graded frame."""
    fr = dict(style["framing"])
    fr.update(edit.get("framing", {}))
    z = float(seg.get("zoom", fr.get("zoom", 1.0)))
    ax = float(seg.get("zoom_x", fr.get("zoom_x", 0.5)))
    ay = float(seg.get("zoom_y", fr.get("zoom_y", 0.35)))
    chain = []
    if info.get("transfer") in ("arib-std-b67", "smpte2084"):
        if has_filter("zscale") and has_filter("tonemap"):
            # phone HDR (HLG / Dolby Vision) to normal video, so it doesn't look washed out
            chain.append("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
                         "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
        else:
            ek.say("  note: HDR footage and this ffmpeg can't convert it; colours may look flat")
    W, H = info["w"], info["h"]
    if fit == "cover":
        if W / H > 9 / 16:
            ch = H / z
            cw = ch * 9 / 16
        else:
            cw = W / z
            ch = cw * 16 / 9
        cw, ch = min(cw, W), min(ch, H)
        chain.append(f"crop={int(cw) // 2 * 2}:{int(ch) // 2 * 2}:{(W - cw) * ax:.1f}:{(H - ch) * ay:.1f}")
        chain.append(f"scale={ek.OUT_W}:{ek.OUT_H}:flags=lanczos")
    grade = dict(style.get("grade", {}))
    grade.update(edit.get("grade", {}))
    lut = pick_lut(seg, edit, grade, vdir)
    if lut:
        chain.append(f"format=rgb48le,lut3d={esc(ek.resolve_media(lut, vdir))}")
    if grade.get("filters") and seg.get("type", "take") == "take":
        chain.append(grade["filters"])
    return chain


def pick_lut(seg, edit, grade, vdir):
    """The LUT for one segment. A clip uses only its own "lut". A take uses the edit's "lut" or the style's grade.lut;
    either can be per source ({"A": "Brand/luts/x.cube", "B": null}). grade.lut_when (optional, e.g. {"make": "Canon"}) limits the
    style's LUT to footage from that camera (read from the file's tags or its sidecar)."""
    if seg.get("type", "take") != "take":
        return seg.get("lut")
    key = seg.get("src", "A")
    lut = edit["lut"] if "lut" in edit else grade.get("lut")
    if isinstance(lut, dict):
        return lut.get(key)
    when = grade.get("lut_when")
    if lut and when and "lut" not in edit:
        cam = camera_of_cached(ek.resolve_media(edit["sources"][key], vdir))
        if not all(str(v).lower() in cam.get(k, "").lower() for k, v in when.items()):
            return None
    return lut


_CAM = {}


def camera_of_cached(p):
    if p not in _CAM:
        _CAM[p] = ek.camera_of(p)
        when = ", ".join(v for v in _CAM[p].values() if v) or "unknown camera"
        ek.say(f"  {os.path.basename(p)}: {when}")
    return _CAM[p]


def piece_cmd(item, edit, style, vdir, F, out):
    seg = item["seg"]
    kind = seg.get("type", "take")
    n = item["n"]
    if kind == "take":
        src = ek.resolve_media(edit["sources"][seg.get("src", "A")], vdir)
        info = video_info_cached(src)
        ss = max(float(item["s0"]) - 0.25 / float(F), 0)
        inp = ["-ss", f"{ss:.5f}", "-i", src]
        chain = picture_chain(info, seg, style, edit, vdir)
        vf = ",".join(chain + [f"fps={ek.fps_str(F)}", "setsar=1", "format=yuv420p"])
        fc = None
    else:
        src = ek.resolve_media(seg["file"], vdir)
        info = video_info_cached(src)
        if info.get("image"):
            inp = ["-loop", "1", "-framerate", ek.fps_str(F), "-i", src]
        else:
            inp = ["-ss", f"{float(seg.get('in', 0)):.4f}", "-i", src]
        fit = seg.get("fit", "cover")
        if fit == "contain":
            # whole clip visible, a blurred copy of it filling the frame behind
            fc = (f"[0:v]split[a][b];[a]{','.join(picture_chain(info, dict(seg, zoom=1.0, type='clip'), style, edit, vdir))},"
                  f"boxblur=30:2,eq=brightness=-0.12[bg];[b]scale={ek.OUT_W}:{ek.OUT_H}:force_original_aspect_ratio=decrease,"
                  f"setsar=1[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,fps={ek.fps_str(F)},setsar=1,format=yuv420p[v]")
            vf = None
        else:
            vf = ",".join(picture_chain(info, dict(seg, type="clip"), style, edit, vdir)
                          + [f"fps={ek.fps_str(F)}", "setsar=1", "format=yuv420p"])
            fc = None
    args = [*inp]
    if fc:
        args += ["-filter_complex", fc, "-map", "[v]"]
    else:
        args += ["-vf", vf, "-map", "0:v:0"]
    args += ["-frames:v", str(n), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
             "-pix_fmt", "yuv420p", "-r", ek.fps_str(F), "-video_track_timescale", str(F.numerator * 10), out]
    return args


_INFO = {}


def video_info_cached(p):
    if p not in _INFO:
        _INFO[p] = ek.video_info(p)
    return _INFO[p]


_PAN = {}


def mono_fix(p):
    """Cameras often record the mic on one side only (left or right channel silent). If one channel is 20 dB or more
    quieter than the other, use the live one on both sides. Returns a filter to add after aformat ('' if fine)."""
    if p in _PAN:
        return _PAN[p]
    import re
    r = ek.run([ek.tool("ffmpeg"), "-hide_banner", "-nostats", "-t", "180", "-i", p, "-map", "0:a:0", "-vn",
                "-af", "astats=measure_overall=none:measure_perchannel=RMS_level", "-f", "null", "-"],
               capture=True, check=False)
    lv = [float(x) if x not in ("-inf", "inf") else -200.0
          for x in re.findall(r"RMS level dB:\s+(-?inf|-?[\d.]+)", r.stderr or "")]
    fix = ""
    if len(lv) >= 2 and abs(lv[0] - lv[1]) >= 20:
        live = 0 if lv[0] > lv[1] else 1
        fix = f",pan=stereo|c0=c{live}|c1=c{live}"
        ek.say(f"  {os.path.basename(p)}: voice is only on the {'left' if live == 0 else 'right'} channel "
               f"({lv[0]:.0f} / {lv[1]:.0f} dB), using it on both sides")
    _PAN[p] = fix
    return fix


def key_of(obj):
    return hashlib.sha1(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:10]


def src_stamp(edit, vdir):
    out = {}
    for k, p in edit["sources"].items():
        rp = ek.resolve_media(p, vdir)
        out[k] = [rp, os.path.getsize(rp) if os.path.exists(rp) else None]
    return out


def voice_stamp(edit, vdir):
    out = {}
    for k in edit["sources"]:
        p = ek.voice_file(edit, k, vdir)
        out[k] = [p, os.path.getsize(p) if os.path.exists(p) else None]
    return out


def base(vdir, force=False):
    edit = ek.load_edit(vdir)
    style = ek.load_style()
    tl, F, total = ek.timeline(edit, vdir)
    if not tl:
        raise ek.EKError("edit.json has no segments yet.")
    voice = dict(style["voice"])
    voice.update(edit.get("voice", {}))
    bkey = key_of({"seg": edit["segments"], "src": src_stamp(edit, vdir), "F": str(F), "framing": edit.get("framing"),
                   "lut": edit.get("lut"), "grade": [style.get("grade"), edit.get("grade")], "sf": style["framing"],
                   "voice": voice, "delay": edit.get("audio_delay"), "vf": voice_stamp(edit, vdir)})
    vid, wav = ek.work(vdir, f"base_{bkey}.mp4"), ek.work(vdir, f"base_{bkey}.wav")
    meta_p = ek.work(vdir, "base.json")
    if not force and os.path.exists(vid) and os.path.exists(wav):
        ek.say(f"base is up to date (work/base_{bkey}.mp4)")
        json.dump({"key": bkey, "video": vid, "audio": wav, "total": float(total), "fps": ek.fps_str(F)},
                  open(meta_p, "w"), indent=1)
        return vid, wav
    pdir = ek.work(vdir, "pieces")
    os.makedirs(pdir, exist_ok=True)
    jobs = []
    for item in tl:
        pk = key_of({"seg": item["seg"], "s0": str(item["s0"]), "n": item["n"], "F": str(F), "src": src_stamp(edit, vdir),
                     "framing": [style["framing"], edit.get("framing")], "lut": edit.get("lut"),
                     "grade": [style.get("grade"), edit.get("grade")]})
        out = os.path.join(pdir, f"p_{pk}.mp4")
        jobs.append((item, out))
    todo = [(it, o) for it, o in jobs if force or not os.path.exists(o)]
    ek.say(f"rendering {len(todo)} of {len(jobs)} pieces ({float(total):.1f}s at {float(F):.3f} fps)")

    def do(job):
        item, out = job
        tmp = out[:-4] + ".tmp.mp4"
        ek.ffmpeg(*piece_cmd(item, edit, style, vdir, F, tmp))
        os.replace(tmp, out)
        return item["i"]

    workers = max(1, min(3, (os.cpu_count() or 4) // 4))
    with cf.ThreadPoolExecutor(workers) as pool:
        for k, i in enumerate(pool.map(do, todo)):
            ek.say(f"  piece {i} done ({k + 1}/{len(todo)})")
    lst = ek.work(vdir, "pieces.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for _, out in jobs:
            f.write(f"file '{out.replace(chr(92), '/')}'\n")
    ek.ffmpeg("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", vid)
    build_audio(edit, style, voice, tl, F, total, vdir, wav)
    json.dump({"key": bkey, "video": vid, "audio": wav, "total": float(total), "fps": ek.fps_str(F)}, open(meta_p, "w"), indent=1)
    ek.say(f"base ready: {float(total):.2f}s -> work/base_{bkey}.mp4 + .wav")
    return vid, wav


def loudness(path, start=None, dur=None):
    cut = (["-ss", f"{start:.3f}"] if start is not None else []) + (["-t", f"{dur:.3f}"] if dur is not None else [])
    r = ek.run([ek.tool("ffmpeg"), "-hide_banner", "-nostats", *cut, "-i", path, "-vn", "-af", "ebur128=peak=true",
                "-f", "null", "-"], capture=True, check=False)
    import re
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr or "")
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr or "")
    return (float(i[-1]) if i else -70.0), (float(tp[-1]) if tp else -70.0)


def build_audio(edit, style, voice, tl, F, total, vdir, out):
    inputs, idx = [], {}

    def inp(path):
        if path not in idx:
            idx[path] = len(inputs)
            inputs.append(path)
        return idx[path]

    FADE = 0.012
    chains, cat = [], []
    clip_mix, clip_chains = [], []
    tails = []
    pos = 0  # output position in samples (sum of the pieces, so tails land exactly where their line ends)
    for item in tl:
        seg, k = item["seg"], item["i"]
        dur = float(item["n"] / F)
        ns = round(dur * ek.SR)
        if seg.get("type", "take") == "take":
            key = seg.get("src", "A")
            src = ek.voice_file(edit, key, vdir)
            j = inp(src)
            a0 = round((float(item["s0"]) + ek.audio_delay(edit, key)) * ek.SR)
            a1 = a0 + ns
            mute = ",volume=0" if seg.get("mute") else ""
            tail = round(float(seg.get("tail", 0)) * ek.SR) if not seg.get("mute") else 0
            # with an L-cut the line's fade continues as its own piece, so the line itself doesn't fade out
            out_fade = "" if tail else f",afade=t=out:st={max(dur - FADE, 0):.4f}:d={FADE}"
            chains.append(f"[{j}:a:0]aformat=sample_rates={ek.SR}:channel_layouts=stereo{mono_fix(src)},atrim=start_sample={a0}:end_sample={a1},"
                          f"asetpts=PTS-STARTPTS,afade=t=in:d={FADE}{out_fade}{mute}[t{k}]")
            if tail:
                # the fade of the last word (L-cut), under the start of the next line, eased out to nothing
                td = tail / ek.SR
                p1 = pos + ns
                chains.append(f"[{j}:a:0]aformat=sample_rates={ek.SR}:channel_layouts=stereo{mono_fix(src)},"
                              f"atrim=start_sample={a1}:end_sample={a1 + tail},asetpts=PTS-STARTPTS,"
                              f"afade=t=out:st=0:d={td:.4f}:curve=qsin,adelay=delays={p1}S|{p1}S[l{k}]")
                tails.append(f"[l{k}]")
        else:
            chains.append(f"anullsrc=r={ek.SR}:cl=stereo,atrim=end_sample={ns}[t{k}]")
            src = ek.resolve_media(seg["file"], vdir)
            info = video_info_cached(src)
            if seg.get("audio", True) and info.get("audio"):
                j = inp(src)
                lufs, _ = loudness(src, float(seg.get("in", 0)), dur)
                gain = voice["target_lufs"] - lufs + float(seg.get("gain_db", 0))
                ms = int(round(float(item["o0"]) * 1000))
                clip_chains.append(f"[{j}:a:0]aformat=sample_rates={ek.SR}:channel_layouts=stereo{mono_fix(src)},atrim=start={float(seg.get('in', 0)):.4f}:"
                              f"duration={dur:.4f},asetpts=PTS-STARTPTS,volume={gain:.2f}dB,afade=t=in:d=0.02,"
                              f"afade=t=out:st={max(dur - 0.06, 0):.3f}:d=0.06,adelay={ms}|{ms}[c{k}]")
                clip_mix.append(f"[c{k}]")
        cat.append(f"[t{k}]")
        pos += ns
    if tails:
        chains.append(f"{''.join(cat)}concat=n={len(cat)}:v=0:a=1[vcat]")
        chains.append(f"[vcat]{''.join(tails)}amix=inputs={len(tails) + 1}:normalize=0:duration=first[vraw]")
    else:
        chains.append(f"{''.join(cat)}concat=n={len(cat)}:v=0:a=1[vraw]")
    clean = []
    if voice.get("cleanup", False):
        # optional free cleanup: rumble cut + FFmpeg's noise reduction (can sound watery on a clean recording)
        clean.append("highpass=f=80")
        clean.append(f"afftdn=nr={voice.get('denoise', 10)}:nf=-40:tn=1")
    level = voice.get("level", "even")
    if level == "gentle":
        clean.append("acompressor=threshold=-24dB:ratio=2.5:attack=8:release=120:makeup=2,dynaudnorm=f=150:g=7:p=0.60:m=4:b=1")
    elif level == "even":
        clean.append("acompressor=threshold=-30dB:ratio=5:attack=4:release=70:makeup=3,dynaudnorm=f=120:g=5:p=0.70:m=5:b=1")
    # level "none": the voice as recorded, only set to its loudness target below
    chains.append(f"[vraw]{','.join(clean) or 'anull'}[vclean]")
    # set the voice to its loudness target in a second pass (measured below)
    tmp = out[:-4] + ".voice.wav"
    args = []
    for p in inputs:
        args += ["-i", p]
    ek.ffmpeg(*args, "-filter_complex", ";".join(chains), "-map", "[vclean]", "-c:a", "pcm_s24le", "-t", f"{float(total):.4f}", tmp)
    lufs, _ = loudness(tmp)
    vg = voice["target_lufs"] - lufs if lufs > -60 else 0.0
    if clip_mix:
        # voice at target, clips mixed in
        chains2 = chains + clip_chains + [f"[vclean]volume={vg:.2f}dB[vlev]"]
        chains2.append(f"[vlev]{''.join(clip_mix)}amix=inputs={len(clip_mix) + 1}:normalize=0:duration=first[aout]")
        ek.ffmpeg(*args, "-filter_complex", ";".join(chains2), "-map", "[aout]", "-c:a", "pcm_s24le",
                  "-t", f"{float(total):.4f}", out)
    else:
        ek.ffmpeg("-i", tmp, "-af", f"volume={vg:.2f}dB", "-c:a", "pcm_s24le", out)
    os.remove(tmp)
    ek.say(f"  voice levelled to {voice['target_lufs']} LUFS ({vg:+.1f} dB)")
