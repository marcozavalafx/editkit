"""A processed voice (an outside enhancer such as Adobe Podcast, Descript, Auphonic) that survives every re-cut.

export  writes the voice of one source as a WAV with the source's own timing (the mic on both sides; with --used,
        silence everywhere the edit doesn't use, for enhancers with a length limit)
use     takes the enhancer's file back: checks it lines up with the original (and corrects a small shift, e.g. the
        silence an MP3 adds at the start), then every render uses it for that source. Because it keeps the source's
        timing, changing the cut later never drops it.
"""
import os

import ekcore as ek


def export(vdir, key="A", used=False):
    import numpy as np
    edit = ek.load_edit(vdir)
    src = ek.resolve_media(edit["sources"][key], vdir)
    import render as R
    fix = R.mono_fix(src)
    out = os.path.join(vdir, f"voice_{key}_for_enhancer.wav")
    # mono (half the upload): the mic is on one side of many cameras anyway
    ek.ffmpeg("-i", src, "-map", "0:a:0", "-vn", "-af", f"aformat=channel_layouts=stereo{fix},pan=mono|c0=0.5*c0+0.5*c1",
              "-ar", str(ek.SR), "-c:a", "pcm_s16le", out)
    if used:
        x = ek.load_audio(out, ek.SR)
        keep = np.zeros(len(x), bool)
        d = ek.audio_delay(edit, key)
        for s in edit["segments"]:
            if s.get("type", "take") == "take" and s.get("src", "A") == key:
                a = max(int((s["start"] + d - 0.5) * ek.SR), 0)
                b = int((s["end"] + s.get("tail", 0) + d + 0.5) * ek.SR)
                keep[a:b] = True
        x = x * keep
        ek.run([ek.tool("ffmpeg"), "-v", "error", "-y", "-f", "f32le", "-ar", str(ek.SR), "-ac", "1", "-i", "-",
                "-c:a", "pcm_s16le", out], input=x.astype(np.float32).tobytes())
    mb = os.path.getsize(out) / 1048576
    ek.say(f"VOICE FILE: {out} ({mb:.0f} MB). Run it through the enhancer, download the result (WAV if it offers it), "
           f"then: ek voice use <video> <file> --src {key}")
    return out


def lag(ref, x, sr, max_s=0.5):
    """How much later x is than ref (seconds), by cross-correlating their loudness envelopes."""
    import numpy as np
    hop = sr // 1000  # 1 ms
    n = min(len(ref), len(x))

    def envl(a):
        a = np.abs(a[:n])
        m = len(a) // hop
        return a[:m * hop].reshape(m, hop).mean(axis=1)
    e1, e2 = envl(ref), envl(x)
    e1, e2 = e1 - e1.mean(), e2 - e2.mean()
    L = int(max_s * 1000)
    best, bl = -1e30, 0
    for k in range(-L, L + 1):
        a, b = (e1[:len(e1) - k], e2[k:]) if k >= 0 else (e1[-k:], e2[:len(e2) + k])
        c = float(np.dot(a, b))
        if c > best:
            best, bl = c, k
    return bl / 1000


def use(vdir, path, key="A"):
    import numpy as np
    edit = ek.load_edit(vdir)
    path = os.path.abspath(path)
    if not os.path.exists(path):
        raise ek.EKError(f"No file at {path}")
    src = ek.resolve_media(edit["sources"][key], vdir)
    sr = 8000
    checks = []
    dur = ek.video_info(src)["dur"]
    for t in (min(5.0, dur * 0.1), dur * 0.5, max(dur - 35, 0)):
        a = ek.load_audio(src, sr, start=t, dur=30)
        b = ek.load_audio(path, sr, start=t, dur=30)
        if len(a) > sr and len(b) > sr and np.abs(b).max() > 1e-4:
            checks.append(lag(a, b, sr))
    if not checks:
        raise ek.EKError("That file is silent or too short to line up with the original.")
    shift = float(np.median(checks))
    spread = max(checks) - min(checks)
    out = os.path.join(vdir, f"voice_{key}_processed.wav")
    # put it back on the source's timing (an MP3 usually starts a few ms late), as a lossless WAV
    af = f"atrim=start={shift:.4f},asetpts=PTS-STARTPTS" if shift > 0 else f"adelay={int(round(-shift * 1000))}:all=1"
    ek.ffmpeg("-i", path, "-vn", "-af", f"aformat=channel_layouts=stereo,{af}", "-ar", str(ek.SR), "-c:a", "pcm_s24le", out)
    vf = dict(edit.get("voice_files") or {})
    vf[key] = os.path.relpath(out, vdir)
    edit["voice_files"] = vf
    ek.save_edit(vdir, edit)
    ek.say(f"processed voice lined up ({shift * 1000:+.0f} ms, checked at {len(checks)} points"
           f"{', WARNING: the points disagree by ' + format(spread * 1000, '.0f') + ' ms, listen for drift' if spread > 0.01 else ''})")
    if path.lower().endswith((".mp3", ".m4a", ".aac")):
        ek.say("note: the enhancer gave a compressed file; use its WAV download if it has one (full quality)")
    ek.say(f"every render now uses it for source {key}. To go back: remove \"voice_files\" from edit.json.")
