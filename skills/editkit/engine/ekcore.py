"""Shared helpers for the EditKit engine: config, paths, running ffmpeg, the edit plan and time cues."""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from fractions import Fraction

HOME = os.path.expanduser("~")
EK_HOME = os.environ.get("EDITKIT_HOME", os.path.join(HOME, ".editkit"))
CONFIG_PATH = os.path.join(EK_HOME, "config.json")
ENGINE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(ENGINE)
TEMPLATES = os.path.join(SKILL, "templates")
WIN = os.name == "nt"

OUT_W, OUT_H = 1080, 1920
SR = 48000


class EKError(Exception):
    pass


# ----------------------------------------------------------------------------------------------- config + tools
def config():
    if not os.path.exists(CONFIG_PATH):
        raise EKError("EditKit isn't set up on this computer yet. Run the setup first (/editkit-setup).")
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_config(cfg):
    os.makedirs(EK_HOME, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def tool(name):
    """Path of ffmpeg / ffprobe / node / npm / hyperframes, from the config (set by setup) or PATH."""
    try:
        p = config().get("tools", {}).get(name)
    except EKError:
        p = None
    if p and os.path.exists(p):
        return p
    found = shutil.which(name)
    if not found:
        raise EKError(f"{name} not found. Run the setup again (/editkit-setup).")
    return found


def env():
    """Environment for every tool we start: the certificate bundle (antivirus that inspects HTTPS breaks downloads
    without it) and our tools folder on PATH."""
    e = dict(os.environ)
    try:
        cfg = config()
    except EKError:
        cfg = {}
    ca = cfg.get("ca_bundle")
    if ca and os.path.exists(ca):
        for k in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "NODE_EXTRA_CA_CERTS", "PIP_CERT"):
            e[k] = ca
    extra = [os.path.dirname(p) for p in cfg.get("tools", {}).values() if p]
    if extra:
        e["PATH"] = os.pathsep.join(dict.fromkeys(extra)) + os.pathsep + e.get("PATH", "")
    e.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    return e


def run(args, capture=False, check=True, cwd=None, binary=False, input=None):
    """Run a tool. capture=True returns its output (text, or bytes with binary=True / bytes input)."""
    args = [str(a) for a in args]
    as_bytes = binary or isinstance(input, (bytes, bytearray))
    # stdin is closed unless we feed it: ffmpeg otherwise reads (and eats) the caller's input, e.g. a loop of commands
    r = subprocess.run(args, env=env(), cwd=cwd, input=input, text=not as_bytes,
                       stdin=None if input is not None else subprocess.DEVNULL,
                       capture_output=capture or as_bytes, encoding=None if as_bytes else "utf-8",
                       errors=None if as_bytes else "replace")
    if check and r.returncode != 0:
        err = r.stderr if isinstance(r.stderr, str) else (r.stderr or b"").decode("utf-8", "replace")
        raise EKError(f"{os.path.basename(args[0])} failed (exit {r.returncode}). {(err or '')[-3000:]}")
    return r


def ffmpeg(*args, capture=False, check=True):
    return run([tool("ffmpeg"), "-hide_banner", "-y", "-v", "error", *args], capture=capture, check=check)


def load_audio(path, sr=16000, start=None, dur=None, channels=1):
    """Decode audio to float32 numpy (mono by default)."""
    import numpy as np
    cut = (["-ss", f"{start:.4f}"] if start is not None else []) + (["-t", f"{dur:.4f}"] if dur is not None else [])
    r = run([tool("ffmpeg"), "-v", "error", *cut, "-i", path, "-vn", "-f", "f32le", "-ac", str(channels), "-ar", str(sr), "-"],
            binary=True)
    x = np.frombuffer(r.stdout, dtype=np.float32)
    return x.reshape(-1, channels) if channels > 1 else x


def envelope_db(x, sr=16000, hop_ms=5, win_ms=10):
    """Loudness every hop_ms (dBFS, RMS over win_ms)."""
    import numpy as np
    hop, win = int(sr * hop_ms / 1000), int(sr * win_ms / 1000)
    n = max((len(x) - win) // hop, 0)
    if n == 0:
        return np.zeros(0)
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    return 20 * np.log10(np.sqrt(np.mean(x[idx] ** 2, axis=1)) + 1e-9)


def probe(path):
    r = run([tool("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path], capture=True)
    return json.loads(r.stdout)


def video_info(path):
    """Width/height as displayed (rotation applied), frame rate, duration, colour transfer, has audio."""
    if not os.path.exists(path):
        raise EKError(f"Can't find {path}. If it was on a card or in Downloads, check it's still there.")
    p = probe(path)
    v = next((s for s in p["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in p["streams"] if s["codec_type"] == "audio"), None)
    dur = float(p["format"].get("duration", 0) or 0)
    if not v:
        return {"w": 0, "h": 0, "fps": None, "dur": dur, "audio": bool(a), "image": False}
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    rot = int(v.get("tags", {}).get("rotate", rot) or rot)
    if abs(rot) % 180 == 90:
        w, h = h, w
    rate = v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1"
    try:
        fps = Fraction(rate)
    except (ValueError, ZeroDivisionError):
        fps = Fraction(0)
    if fps == 0:
        fps = Fraction(v.get("r_frame_rate", "30/1"))
    image = v.get("codec_name") in ("png", "mjpeg", "webp", "bmp", "tiff") and dur < 0.1
    return {"w": w, "h": h, "fps": fps, "dur": dur, "audio": bool(a), "transfer": v.get("color_transfer", ""),
            "pix_fmt": v.get("pix_fmt", ""), "image": image}


def snap_fps(fps):
    """Common rates written exactly (29.97 = 30000/1001); over 31 fps is halved for a reel."""
    common = [Fraction(24000, 1001), Fraction(24), Fraction(25), Fraction(30000, 1001), Fraction(30),
              Fraction(50), Fraction(60000, 1001), Fraction(60)]
    best = min(common, key=lambda c: abs(float(c) - float(fps or 30)))
    if float(best) > 31:
        best = best / 2
    return best


def fps_str(fps):
    return f"{fps.numerator}/{fps.denominator}"


# ----------------------------------------------------------------------------------------------- studio + videos
def studio():
    s = config().get("studio")
    if not s or not os.path.isdir(s):
        raise EKError("The Studio folder is missing. Run the setup again (/editkit-setup).")
    return s


def brand_dir():
    return os.path.join(studio(), "Brand")


def exported_dir():
    d = os.path.join(studio(), "Exported")
    os.makedirs(d, exist_ok=True)
    return d


def slug(s, keep_spaces=True):
    s = re.sub(r"[<>:\"/\\|?*\x00-\x1f]", "", s).strip().rstrip(".")
    if not keep_spaces:
        s = re.sub(r"\s+", "-", s).lower()
    return s[:80] or "video"


def video_dir(name):
    """A video's folder: an absolute path, or a folder name inside Studio/Videos (exact, or the newest that contains it)."""
    if os.path.isabs(name) and os.path.isdir(name):
        return name
    if os.path.isdir(name) and os.path.exists(os.path.join(name, "edit.json")):
        return os.path.abspath(name)  # "." or a relative path to the video folder
    root = os.path.join(studio(), "Videos")
    exact = os.path.join(root, name)
    if os.path.isdir(exact):
        return exact
    hits = [d for d in os.listdir(root) if name.lower() in d.lower()] if os.path.isdir(root) else []
    if not hits:
        raise EKError(f"No video folder matching '{name}' in {root}.")
    return os.path.join(root, sorted(hits)[-1])


def edit_path(vdir):
    return os.path.join(vdir, "edit.json")


def load_edit(vdir):
    with open(edit_path(vdir), encoding="utf-8") as f:
        return json.load(f)


def save_edit(vdir, edit):
    with open(edit_path(vdir), "w", encoding="utf-8") as f:
        json.dump(edit, f, indent=2, ensure_ascii=False)


def work(vdir, *parts):
    d = os.path.join(vdir, "work")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, *parts)


def load_style():
    p = os.path.join(brand_dir(), "style.json")
    base = json.load(open(os.path.join(TEMPLATES, "style.json"), encoding="utf-8"))
    if os.path.exists(p):
        merge(base, json.load(open(p, encoding="utf-8")))
    return base


def merge(a, b):
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            merge(a[k], v)
        else:
            a[k] = v
    return a


def resolve_media(path, vdir=None):
    """Media paths in the plan may be absolute, relative to the video folder, or relative to the Studio."""
    if not path:
        return path
    if os.path.isabs(path):
        return path
    for base in ([vdir] if vdir else []) + [studio()]:
        cand = os.path.join(base, path)
        if os.path.exists(cand):
            return cand
    return os.path.join(vdir or studio(), path)


def stamp():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


# ----------------------------------------------------------------------------------------------- the edit timeline
def output_fps(edit, vdir=None):
    if edit.get("fps"):
        return Fraction(edit["fps"])
    first = next((s for s in edit["segments"] if s.get("type", "take") == "take"), None)
    if first:
        src = resolve_media(edit["sources"][first.get("src", "A")], vdir)
        return snap_fps(video_info(src)["fps"])
    return Fraction(30)


def timeline(edit, vdir=None):
    """Every segment placed on the output frame grid: (index, out_start, out_end, src_start, src_end, frames, seg).
    Cuts land on exact frames, and the audio uses the same frame-exact times, so nothing drifts."""
    F = output_fps(edit, vdir)
    out, t = [], 0
    for i, seg in enumerate(edit["segments"]):
        if seg.get("type", "take") == "take":
            f0, f1 = round(seg["start"] * F), round(seg["end"] * F)
            n = max(f1 - f0, 1)
            s0 = f0 / F
        else:
            n = max(round(seg["dur"] * F), 1)
            s0 = Fraction(seg.get("in", 0.0)).limit_denominator(100000)
        out.append({"i": i, "o0": t, "o1": t + Fraction(n) / F, "s0": s0, "s1": s0 + Fraction(n) / F, "n": n, "seg": seg})
        t += Fraction(n) / F
    return out, F, t


def edit_words(vdir):
    p = work(vdir, "words.json")
    if not os.path.exists(p):
        return []
    return json.load(open(p, encoding="utf-8"))


CUE_RE = re.compile(r"^\s*(?:(w)(\d+)|(seg)(\d+))(e)?\s*([+-]\s*\d*\.?\d+)?\s*$")
TEXT_CUE_RE = re.compile(r"^\s*@([\w']+)(?:\.(\d+))?(:e)?\s*([+-]\s*\d*\.?\d+)?\s*$")
SEG_CUE_RE = re.compile(r"^\s*#([\w-]+)(:e)?\s*([+-]\s*\d*\.?\d+)?\s*$")
CUE_HELP = ("Use seconds, @word / @two_words (.2 = its 2nd time, :e = where it ends), #segment-id (:e), w12, w12e, "
            "seg3, seg3e or end, each with an optional +/- offset.")


def _tok(w):
    from speech import norm
    return norm(w)


def find_phrase(words, phrase, nth=1):
    """(start, end) of the nth time a phrase is said (words joined by _), from words.json."""
    want = [_tok(t) for t in phrase.split("_") if _tok(t)]
    toks = [_tok(w["w"]) for w in words]
    hits = [i for i in range(len(toks) - len(want) + 1) if toks[i:i + len(want)] == want]
    if len(hits) < nth:
        said = f"{len(hits)} time(s)" if hits else "not at all"
        raise EKError(f"'{phrase.replace('_', ' ')}' is said {said} in this edit (looking for time {nth}). "
                      f"Check work/words.txt (run 'ek words' after changing the cut).")
    i = hits[nth - 1]
    return float(words[i]["s"]), float(words[i + len(want) - 1]["e"])


def cue(value, vdir, words=None, tl=None, edit=None):
    """A time in edit seconds from a number, or a cue:
    @ryan            the first time "ryan" is said (@famous_influencer = a phrase, @ryan.2 = the second time)
    @ryan:e          where it ends
    #hook2 / #hook2:e  the start / end of the segment with "id": "hook2"
    w12 / w12e       word number 12 starts / ends (numbers shift when the cut changes: prefer @word)
    seg3 / seg3e     segment number 3 starts / ends (shifts when segments are added: prefer #id)
    end              the last frame
    each with an optional offset like @ryan+0.1."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    v = str(value).strip()
    if v == "end":
        if tl is None:
            tl, _, total = timeline(edit or load_edit(vdir), vdir)
        else:
            total = tl[-1]["o1"]
        return float(total)
    try:
        return float(v)
    except ValueError:
        pass
    m = TEXT_CUE_RE.match(v)
    if m:
        words = words if words is not None else edit_words(vdir)
        a, b = find_phrase(words, m.group(1), int(m.group(2) or 1))
        off = float(m.group(4).replace(" ", "")) if m.group(4) else 0.0
        return (b if m.group(3) else a) + off
    m = SEG_CUE_RE.match(v)
    if m:
        if tl is None:
            tl, _, _ = timeline(edit or load_edit(vdir), vdir)
        hit = next((it for it in tl if str(it["seg"].get("id", "")) == m.group(1)), None)
        if not hit:
            raise EKError(f"No segment has \"id\": \"{m.group(1)}\" (cue '{value}'). Add the id to that segment in edit.json.")
        off = float(m.group(3).replace(" ", "")) if m.group(3) else 0.0
        return float(hit["o1"] if m.group(2) else hit["o0"]) + off
    m = CUE_RE.match(v)
    if not m:
        raise EKError(f"Can't read the time '{value}'. {CUE_HELP}")
    off = float(m.group(6).replace(" ", "")) if m.group(6) else 0.0
    ends = bool(m.group(5))
    if m.group(1):
        words = words if words is not None else edit_words(vdir)
        k = int(m.group(2))
        if k >= len(words):
            raise EKError(f"There is no word {k} (the video has {len(words)} words). Run 'ek words' again?")
        return float(words[k]["e" if ends else "s"]) + off
    if tl is None:
        tl, _, _ = timeline(edit or load_edit(vdir), vdir)
    k = int(m.group(4))
    return float(tl[k]["o1" if ends else "o0"]) + off


# ----------------------------------------------------------------------------------------------- sound of a source
def audio_delay(edit, key):
    """How late the sound is behind the picture in source `key`, in seconds (a wireless mic is often ~1 frame late).
    edit.json: "audio_delay": {"A": 0.042}. The engine then reads the sound that much later, so lips and voice match."""
    return float((edit.get("audio_delay") or {}).get(key, 0.0))


def voice_file(edit, key, vdir):
    """The sound to use for source `key`: a processed copy of it (an enhancer's output, set with 'ek voice use') or the
    source itself. A processed copy has the source's own timing, so it survives any change to the cut."""
    p = (edit.get("voice_files") or {}).get(key)
    if p:
        rp = resolve_media(p, vdir)
        if os.path.exists(rp):
            return rp
        say(f"  note: processed voice {p} is missing; using the camera's sound for {key}")
    return resolve_media(edit["sources"][key], vdir)


def camera_of(path):
    """Camera maker and model of a raw file, from its tags or a Sony sidecar (C0001M01.XML next to C0001.MP4)."""
    out = {"make": "", "model": ""}
    try:
        tags = {k.lower(): str(v) for k, v in probe(path)["format"].get("tags", {}).items()}
    except EKError:
        tags = {}
    for k, v in tags.items():
        if k.endswith("make") and not out["make"]:
            out["make"] = v
        if k.endswith("model") and not out["model"]:
            out["model"] = v
    stem = os.path.splitext(path)[0]
    for side in (stem + "M01.XML", stem + "M01.xml"):
        if os.path.exists(side):
            txt = open(side, encoding="utf-8", errors="replace").read()
            mk = re.search(r'manufacturer="([^"]+)"', txt)
            md = re.search(r'modelName="([^"]+)"', txt)
            out["make"] = out["make"] or (mk.group(1) if mk else "")
            out["model"] = out["model"] or (md.group(1) if md else "")
            break
    if not out["make"] and "xavc" in " ".join(tags.values()).lower():
        out["make"] = "Sony"
    return out


def say(*a):
    print(*a, flush=True)


def main_guard(fn):
    try:
        fn()
    except EKError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(2)
