"""Sound effects library in Studio/Brand/sounds (sounds.json lists each sound's name, file and where it came from).

add: a Pixabay sound page, a direct audio link, or a file (the client's own, or one downloaded through a sound
  library's connector, e.g. Epidemic Sound: pass --source and --license). Every new sound is checked once:
  - silence at the start is trimmed, so the hit lands on the frame its visual moves
  - a hidden second hit (some files hold two) is reported; --first-hit keeps only the first
"""
import json
import os
import re
import tempfile
import urllib.request

import ekcore as ek

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


def lib_path():
    d = os.path.join(ek.brand_dir(), "sounds")
    os.makedirs(d, exist_ok=True)
    return d, os.path.join(d, "sounds.json")


def load():
    d, p = lib_path()
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def fetch(url, dest):
    import ssl
    ctx = None
    ca = ek.config().get("ca_bundle")
    if ca and os.path.exists(ca):
        ctx = ssl.create_default_context(cafile=ca)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://pixabay.com/"})
    with urllib.request.urlopen(req, context=ctx, timeout=60) as r:
        data = r.read()
    if dest:
        open(dest, "wb").write(data)
    return data


def resolve_url(url):
    """A Pixabay sound page -> its direct audio link."""
    if "pixabay.com" in url and "cdn.pixabay.com" not in url:
        try:
            page = fetch(url, None).decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            raise ek.EKError(f"Pixabay blocked the page download ({e}). Open the page in the browser, copy the link of its "
                             f"audio file (cdn.pixabay.com/...mp3) and run this again with that link.")
        m = re.search(r"https://cdn\.pixabay\.com/download/audio/[^\"'\s\\]+\.mp3[^\"'\s\\]*", page)
        if not m:
            raise ek.EKError("Couldn't find the audio link on that Pixabay page. Open it in the browser and use the "
                             "cdn.pixabay.com/...mp3 link instead.")
        return m.group(0).replace("&amp;", "&"), url
    return url, None


def analyse(x, sr):
    """(start trim s, peak dB, second hit time or None, end of first hit s)."""
    import numpy as np
    mono = x.mean(axis=1) if x.ndim > 1 else x
    env = ek.envelope_db(mono, sr, 5, 10)
    if not len(env):
        return 0.0, -90.0, None, len(mono) / sr
    pk = float(env.max())
    on = int(np.argmax(env > pk - 30))
    start = max(on * 0.005 - 0.004, 0)
    ipk = int(np.argmax(env))
    after = np.where(env[ipk:] < pk - 20)[0]
    second, first_end = None, len(mono) / sr
    if len(after):
        drop = ipk + int(after[0])
        first_end = drop * 0.005 + 0.03
        later = np.where(env[drop:] > pk - 8)[0]
        if len(later) and (drop + later[0] - ipk) * 0.005 > 0.12:
            second = (drop + int(later[0])) * 0.005
    peak_db = float(20 * np.log10(np.abs(x).max() + 1e-9))
    return start, peak_db, second, first_end


def add(src, name, page=None, first_hit=False, target_peak_db=None, license_note=None, source_note=None):
    import numpy as np
    d, p = lib_path()
    name = re.sub(r"[^\w-]", "-", name.strip().lower())
    tmp = None
    source_url = None
    if re.match(r"^https?://", src):
        url, pg = resolve_url(src)
        page = page or pg
        source_url = url
        tmp = os.path.join(tempfile.mkdtemp(prefix="ek_snd_"), "in" + os.path.splitext(url.split("?")[0])[1])
        fetch(url, tmp)
        path = tmp
    else:
        path = os.path.abspath(src)
        if not os.path.exists(path):
            raise ek.EKError(f"No file at {path}")
    sr = ek.SR
    x = ek.load_audio(path, sr, channels=2)
    start, peak, second, first_end = analyse(x, sr)
    a = int(start * sr)
    b = int(first_end * sr) if (first_hit and second) else len(x)
    y = x[a:b].copy()
    fade = min(int(0.02 * sr), len(y) // 4)
    if b < len(x) and fade:
        y[-fade:] *= np.linspace(1, 0, fade)[:, None]
    mono = y.mean(axis=1)
    henv = ek.envelope_db(mono, sr, 5, 10)
    hit = float(np.argmax(henv)) * 0.005 if len(henv) else 0.0
    out = os.path.join(d, f"{name}.wav")
    ek.run([ek.tool("ffmpeg"), "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-", "-c:a", "pcm_s16le", out],
           input=y.astype(np.float32).tobytes())
    lib = load()
    lib[name] = {"file": f"{name}.wav", "source": source_note or page or source_url or os.path.basename(path),
                 "license": license_note or ("Pixabay Content License" if (page or source_url or "").find("pixabay") >= 0 else "client's own"),
                 "peak_db": round(peak, 2), "target_peak_db": target_peak_db if target_peak_db is not None else ek.load_style()["sfx_peak_db"],
                 "duration": round(len(y) / sr, 3), "second_hit": None if (first_hit or not second) else round(second - start, 3),
                 # the loudest moment lands on the cue (a whoosh swells into it; a pop starts on it)
                 "hit": round(hit, 3)}
    json.dump(lib, open(p, "w", encoding="utf-8"), indent=1)
    if tmp:
        try:
            os.remove(tmp)
        except OSError:
            pass
    msg = f"added sound '{name}' ({lib[name]['duration']:.2f}s, trimmed {start * 1000:.0f} ms of silence at the start)"
    if second and not first_hit:
        msg += f"\nWARNING: it has a second hit {second - start:.2f}s in. Use --first-hit to keep only the first, or pick another sound."
    elif second:
        msg += f" (second hit removed)"
    ek.say(msg)


def remove(name):
    """Take a sound off the list. Its file is moved to Brand/sounds/removed (never deleted)."""
    import shutil
    d, p = lib_path()
    lib = load()
    key = re.sub(r"[^\w-]", "-", name.strip().lower())
    if key not in lib:
        raise ek.EKError(f"No sound called '{name}'. 'ek sound list' shows them.")
    f = os.path.join(d, lib[key]["file"])
    if os.path.exists(f):
        os.makedirs(os.path.join(d, "removed"), exist_ok=True)
        shutil.move(f, os.path.join(d, "removed", lib[key]["file"]))
    del lib[key]
    json.dump(lib, open(p, "w", encoding="utf-8"), indent=1)
    ek.say(f"removed '{key}' from the sound list (file kept in Brand/sounds/removed)")


def listing():
    lib = load()
    if not lib:
        ek.say("No sounds yet. Add some with: ek sound add <pixabay page or file> --name <name>")
    for k, v in lib.items():
        warn = f"  [second hit at {v['second_hit']}s]" if v.get("second_hit") else ""
        ek.say(f"{k:16} {v['duration']:5.2f}s  {v['source']}{warn}")
