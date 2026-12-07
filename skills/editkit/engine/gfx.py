"""Graphics layer: captions + every graphic in edit.json, built from reusable components and rendered by HyperFrames
as one transparent layer (1080x1920, the edit's own frame rate).

Components (edit.json "graphics" list, each with "type", "at" and usually "until"; times are seconds or cues like
@word / @two_words / #segment-id / w12 / seg3 / end, with optional +/- offsets; see ekcore.cue):
  title       bordered box or plain bold text; lines with [accent] {accent2} ~struck~ words; word-by-word reveal
  label       a small pill / glass / plain tag
  image       a photo or screenshot card (optional window frame, label under it)
  video       a clip card (muted, or with its own sound: "sound": true; "freeze_at" holds its frame; optional badge)
  list        items that appear one by one (optional check marks)
  stat        a big number that counts up, with a label
  fullscreen  an image or clip covering the whole frame while you keep talking
  custom      your own HTML / CSS / GSAP for one-off pieces (real-app look-alikes); {{w12}} etc. become seconds
Every component can take "sfx" (a sound name from Brand/sounds, or null for none) and "id".
"""
import hashlib
import html as H
import json
import os
import re
import shutil

import ekcore as ek

EYE = ('<svg class="eye" viewBox="0 0 24 24"><path d="M1.8 12.2C4 7.6 7.7 5.4 12 5.4s8 2.2 10.2 6.8" fill="none" stroke="#fff" '
       'stroke-width="2.4" stroke-linecap="round"/><circle cx="12" cy="13.6" r="4.6" fill="#fff"/><circle cx="13.6" cy="12.2" '
       'r="1.5" fill="#000"/></svg>')


class Ctx:
    def __init__(self, vdir):
        self.vdir = vdir
        self.edit = ek.load_edit(vdir)
        self.style = ek.load_style()
        self.tl, self.F, total = ek.timeline(self.edit, vdir)
        self.total = float(total)
        self.words = ek.edit_words(vdir)
        self.html, self.js, self.css = [], [], []
        self.sfx = []
        self.no_caps = []          # spans where talking captions are hidden
        self.boxes = []            # (name, t0, t1, x0, y0, x1, y1): where each graphic sits, to catch overlaps
        self.cap_spans = []        # (t0, t1) when a caption is on screen
        self.clip_audio = []       # video cards that play their own sound
        self.moments = []          # extra times worth a look on the check sheet
        self.gdir = os.path.join(vdir, "gfx")
        self.adir = os.path.join(self.gdir, "assets")
        os.makedirs(self.adir, exist_ok=True)
        self.n = 0

    # ---- time
    def t(self, v, default=None):
        if v is None:
            return default
        return ek.cue(v, self.vdir, self.words, self.tl, self.edit)

    def f(self, t):
        """Edit seconds -> render time on the frame grid (half a frame early, so the change shows on that frame)."""
        n = round(t * float(self.F))
        return f"{max(n - 0.5, 0) / float(self.F):.4f}"

    def seg_end(self, t):
        for item in self.tl:
            if float(item["o0"]) - 1e-6 <= t < float(item["o1"]):
                return float(item["o1"])
        return self.total

    def snap(self, t, frames=3):
        """A time within `frames` frames of a cut moves onto the cut: a graphic that starts 2 frames after the picture
        changes would show those 2 frames of the new shot first (a flash the viewer notices)."""
        if t is None:
            return t
        lim = frames / float(self.F) + 1e-4
        cuts = [float(it["o0"]) for it in self.tl[1:]]
        near = min(cuts, key=lambda c: abs(c - t), default=None)
        return near if near is not None and 0 < abs(near - t) <= lim else t

    def span(self, c):
        t0 = self.t(c.get("at"), 0.0)
        t1 = self.t(c.get("until"), None)
        if t1 is None:
            t1 = self.seg_end(t0 + 0.01) if c.get("type") not in ("stat",) else t0 + 2.5
        if c.get("snap", True):
            t0, t1 = self.snap(t0), self.snap(t1)
        return t0, max(t1, t0 + 0.2)

    # ---- output
    def uid(self, c, prefix):
        self.n += 1
        return re.sub(r"[^\w-]", "", c.get("id") or f"{prefix}{self.n}")

    def add(self, s):
        self.html.append("\n    " + s)

    def tw(self, sel, t, frm, to_, dur=0.3, ease="power2.out", stagger=None):
        st = f", stagger: {stagger}" if stagger else ""
        self.js.append(f'\n  tl.fromTo("{sel}", {{{frm}}}, {{{to_}, duration: {dur}, ease: "{ease}"{st}, immediateRender: false}}, {self.f(t)});')

    def to(self, sel, t, props, dur=0.3, ease="power2.out"):
        self.js.append(f'\n  tl.to("{sel}", {{{props}, duration: {dur}, ease: "{ease}"}}, {self.f(t)});')

    def setv(self, sel, t, props):
        self.js.append(f'\n  tl.set("{sel}", {{{props}}}, {self.f(t)});')

    def appear(self, sel, t, how="pop"):
        self.setv(sel, 0, "opacity: 0")
        if how == "cut":
            self.setv(sel, t, "opacity: 1")
        elif how == "rise":
            self.tw(sel, t, "opacity: 0, y: 14, scale: 0.97, filter: 'blur(8px)'", "opacity: 1, y: 0, scale: 1, filter: 'blur(0px)'",
                    0.34, "power3.out")
        elif how == "slide":
            self.tw(sel, t, "opacity: 0, y: 60", "opacity: 1, y: 0", 0.32, "power3.out")
        else:  # pop: a quick settle, no blur
            self.tw(sel, t, "opacity: 0, scale: 0.92", "opacity: 1, scale: 1", 0.18, "back.out(1.6)")

    def leave(self, sel, t, how="cut"):
        if t >= self.total - 0.01:
            return  # stays to the last frame
        if how == "fade":
            self.to(sel, t - 0.2, "opacity: 0", 0.2)
        else:
            self.setv(sel, t, "opacity: 0")

    def sound(self, c, kind, t):
        name = c.get("sfx", self.style["sfx_defaults"].get(kind)) if "sfx" in c else self.style["sfx_defaults"].get(kind)
        if name:
            self.sfx.append({"name": name, "t": round(t, 4), "gain_db": c.get("sfx_gain_db", 0)})

    # ---- media
    def asset(self, path, w=None, trim=None, hold=0.0, loop=False):
        """Copy only what the edit uses into the graphics project: images resized, clips trimmed and scaled.
        hold = seconds to keep showing the last frame (a frozen clip); loop = repeat a clip shorter than needed."""
        src = ek.resolve_media(path, self.vdir)
        info = ek.video_info(src)
        hkey = hashlib.sha1(f"{src}|{os.path.getsize(src)}|{w}|{trim}|{hold}|{loop}".encode()).hexdigest()[:10]
        base = re.sub(r"[^\w-]", "", os.path.splitext(os.path.basename(src))[0])[:30]
        if info.get("image") or (info["dur"] < 0.1):
            ext = ".png" if src.lower().endswith((".png", ".webp")) else ".jpg"
            out = os.path.join(self.adir, f"{base}_{hkey}{ext}")
            if not os.path.exists(out):
                ek.ffmpeg("-i", src, "-vf", "scale='min(1600,iw)':-2", "-frames:v", "1", out)
            return "assets/" + os.path.basename(out), info, None
        out = os.path.join(self.adir, f"{base}_{hkey}.mp4")
        poster = out[:-4] + ".jpg"
        if not os.path.exists(out):
            a, d = trim or (0.0, min(info["dur"], 60))
            sw = min(1080, int((w or 540) * 2)) // 2 * 2
            vf = f"scale={sw}:-2,fps=30"
            if hold:
                vf += f",tpad=stop_mode=clone:stop_duration={hold + 0.4:.3f}"
            # with a hold, the clip itself stops after d seconds (input side) and its last frame is repeated
            inp = ["-t", f"{d:.3f}"] if hold else []
            ek.ffmpeg(*(["-stream_loop", "-1"] if loop else []), "-ss", f"{a:.3f}", *inp, "-i", src,
                      "-t", f"{d + (hold + 0.4 if hold else 0.4):.3f}", "-vf", vf, "-an",
                      "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-g", "30", "-keyint_min", "30",
                      "-pix_fmt", "yuv420p", "-movflags", "+faststart", out)
            ek.ffmpeg("-i", out, "-frames:v", "1", poster)
        return "assets/" + os.path.basename(out), info, "assets/" + os.path.basename(poster)

    def box(self, name, t0, t1, x0, y0, x1, y1):
        self.boxes.append((name, t0, t1, x0, y0, x1, y1))

    # ---- layout
    def pos(self, c, w=None, h=None):
        """Top-left x, y for a box of w x h from c["pos"]: top | above_head | center | chest | caption | [x, y] (centre point)."""
        L = self.style["layout"]
        p = c.get("pos", "top")
        if isinstance(p, (list, tuple)):
            cx, cy = p
            return round(cx - (w or 0) / 2), round(cy - (h or 0) / 2)
        y = {"top": L["top"], "above_head": L["top"], "center": L["center"] - (h or 0) / 2, "chest": L["chest"],
             "caption": L["caption_y"] - (h or 0) / 2}.get(p, L["top"])
        x = (ek.OUT_W - (w or 0)) / 2 + c.get("dx", 0)
        return round(x), round(y + c.get("dy", 0))


def rich(text):
    """[word] accent, {word} accent2, ~word~ struck; each word its own span for the reveal."""
    words = []   # [html, glued to the previous word]
    for part in re.split(r"(\[[^\]]+\]|\{[^}]+\}|~[^~]+~)", text):
        if not part:
            continue
        cls = "y" if part.startswith("[") else "r" if part.startswith("{") else "s" if part.startswith("~") else ""
        inner = part[1:-1] if cls else part
        glue_first = bool(words) and not part[0].isspace() and not cls
        for k, w in enumerate(inner.split()):
            w = H.escape(w).replace("'", "&rsquo;")
            extra = '<i class="strike"></i>' if cls == "s" else ""
            if k == 0 and glue_first:
                # punctuation right after a marked word ("[SPECIAL]?") stays on that word, in the normal colour
                words[-1] = words[-1][:-len("</span>")] + f'<span class="pn">{w}</span></span>'
                continue
            words.append(f'<span class="w {cls}">{w}{extra}</span>')
    return " ".join(words)


# ============================================================================================== components
def c_title(x, c):
    i = x.uid(c, "title")
    st = x.style["title"]
    t0, t1 = x.span(c)
    look = c.get("style", st["style"])
    sizes = c.get("sizes", st["sizes"])
    lines = c["lines"] if isinstance(c["lines"], list) else [c["lines"]]
    rows = []
    for k, ln in enumerate(lines):
        txt = ln["text"] if isinstance(ln, dict) else ln
        size = (ln.get("size") if isinstance(ln, dict) else None) or sizes[min(k, len(sizes) - 1)]
        rows.append(f'<div class="ln" style="font-size:{size}px">{rich(txt)}</div>')
    L = x.style["layout"]
    p = c.get("pos", "top")
    hgt = sum(int((ln.get("size") if isinstance(ln, dict) else None) or sizes[min(k, len(sizes) - 1)]) * 1.12
              for k, ln in enumerate(lines)) + 26
    if isinstance(p, (list, tuple)):
        # [x, y] = the centre of the title, anywhere in the frame
        x.add(f'<div class="at" style="left:{p[0] + c.get("dx", 0)}px; top:{p[1] + c.get("dy", 0)}px">'
              f'<div class="bx {look}" id="{i}">{"".join(rows)}</div></div>')
        x.box(i, t0, t1, p[0] - 420, p[1] - hgt / 2, p[0] + 420, p[1] + hgt / 2)
    else:
        top = {"top": L["top"], "above_head": L["top"], "center": L["center"] - 80, "chest": L["chest"],
               "caption": L["caption_y"] - 60}.get(p, L["top"]) + c.get("dy", 0)
        x.add(f'<div class="ctr" style="top:{top}px"><div class="bx {look}" id="{i}">{"".join(rows)}</div></div>')
        x.box(i, t0, t1, 120, top, 960, top + hgt)
    how = c.get("reveal", st["reveal"])
    if how == "words":
        x.appear(f"#{i}", t0, "cut")
        x.tw(f"#{i}", t0, "scale: 0.94", "scale: 1", 0.25, "back.out(1.6)")
        for k, ln in enumerate(lines):
            lt = x.t(ln.get("at"), None) if isinstance(ln, dict) else None
            sel = f"#{i} .ln:nth-child({k + 1}) .w"
            x.setv(sel, 0, "opacity: 0")
            x.tw(sel, (lt if lt is not None else t0 + 0.02 + 0.12 * k), "opacity: 0, y: 10, filter: 'blur(7px)'",
                 "opacity: 1, y: 0, filter: 'blur(0px)'", 0.26, "power2.out", 0.06)
    else:
        x.appear(f"#{i}", t0, how)
    if c.get("strike_at"):
        ts = x.t(c["strike_at"])
        x.setv(f"#{i} .strike", 0, "scaleX: 0")
        x.tw(f"#{i} .strike", ts, "scaleX: 0", "scaleX: 1", 0.2, "power2.out")
        x.to(f"#{i} .w.s", ts, "opacity: 0.55", 0.2)
        x.sound(c, "strike", ts)
    x.leave(f"#{i}", t1, c.get("out", "cut"))
    x.sound(c, "title", t0)
    if c.get("hide_captions", p in ("chest", "caption", "center")):
        x.no_caps.append((t0, t1))


def c_label(x, c):
    i = x.uid(c, "label")
    t0, t1 = x.span(c)
    look = c.get("style", "pill")
    px, py = x.pos(c, 0, 0) if not isinstance(c.get("pos"), (list, tuple)) else c["pos"]
    x.add(f'<span class="lbl {look}" id="{i}" style="left:{px}px; top:{py}px">{rich(c["text"])}</span>')
    half = len(re.sub(r"[\[\]{}~]", "", c["text"])) * 10 + 22
    x.box(i, t0, t1, px - half, py, px + half, py + 56)
    x.appear(f"#{i}", t0, c.get("appear", c.get("in", "pop")))
    x.leave(f"#{i}", t1)
    x.sound(c, "label", t0)


def badge(c):
    b = c.get("badge")
    if not b:
        return ""
    if isinstance(b, str):
        b = {"text": b, "icon": "eye"}
    icon = EYE if b.get("icon", "eye") == "eye" else ""
    return f'<span class="vb {b.get("style", "")}">{icon}<b>{H.escape(b["text"])}</b></span>'


def media_from(c):
    """Where in the clip to start: "from" (seconds). An older plan may use a number in "in" for this."""
    if "from" in c:
        return float(c["from"])
    return float(c["in"]) if isinstance(c.get("in"), (int, float)) else 0.0


def appear_how(c, default="pop"):
    """How it appears: "appear" (pop / rise / slide / cut). An older plan may use a word in "in" for this."""
    if "appear" in c:
        return c["appear"]
    return c["in"] if isinstance(c.get("in"), str) else default


def frame_box(x, c, kind):
    i = x.uid(c, kind)
    t0, t1 = x.span(c)
    play = x.t(c.get("play_at"), t0)
    w = int(c.get("w", 300 if kind == "video" else 600))
    med_in = media_from(c)
    freeze = x.snap(x.t(c.get("freeze_at"), None)) if kind == "video" else None
    if freeze is not None and not (play < freeze < t1):
        freeze = None
    if kind == "video":
        play_len = (freeze if freeze is not None else t1) - play
        hold = (t1 - freeze) if freeze is not None else 0.0
        rel, info, poster = x.asset(c["file"], w, (med_in, play_len + (0 if hold else 0.5)), hold, bool(c.get("loop")))
    else:
        rel, info, poster = x.asset(c["file"], w, None)
    ar = info["h"] / info["w"] if info["w"] else 16 / 9
    h = int(c.get("h", round(w * ar)))
    left, top = x.pos(c, w, h)
    chrome = ""
    if c.get("frame") == "window":
        chrome = '<div class="wbar"><i></i><i></i><i></i></div>'
    if kind == "video":
        # the poster is the clip's own first frame (already trimmed), so nothing else shows before it plays
        inner = (f'<img src="{poster}"><video id="{i}_v" src="{rel}" muted playsinline data-start="{x.f(play)}" '
                 f'data-duration="{max(t1 - play, 0.1) + 0.3:.3f}" data-media-start="0"></video>')
        if c.get("sound"):
            src = ek.resolve_media(c["file"], x.vdir)
            if info.get("audio"):
                x.clip_audio.append({"file": src, "from": med_in, "at": round(play, 4),
                                     "until": round(freeze if freeze is not None else t1, 4),
                                     "gain_db": float(c.get("gain_db", 0)), "id": i})
            else:
                ek.say(f"  note: {os.path.basename(src)} has no sound to play")
    else:
        inner = f'<img src="{rel}">'
    lab = f'<span class="cap2">{rich(c["label"])}</span>' if c.get("label") else ""
    radius = c.get("radius", x.style["cards"]["radius"])
    x.add(f'<div class="card {"win" if chrome else ""}" id="{i}" style="left:{left}px; top:{top}px; width:{w}px; height:{h}px">'
          f'{chrome}<div class="gin" style="border-radius:{radius}px">{inner}</div>{badge(c)}{lab}</div>')
    x.box(i, t0, t1, left, top, left + w, top + h + (54 if lab else 0))
    x.appear(f"#{i}", t0, appear_how(c))
    if c.get("badge") and isinstance(c["badge"], dict) and c["badge"].get("at"):
        bt = x.t(c["badge"]["at"])
        x.setv(f"#{i} .vb", 0, "opacity: 0")
        x.tw(f"#{i} .vb", bt, "opacity: 0, scale: 0.8", "opacity: 1, scale: 1", 0.18)
        x.sound(c["badge"], "badge", bt)
    x.leave(f"#{i}", t1)
    x.sound(c, kind, t0)
    if t1 - t0 > 2.5:
        x.moments.append(t1 - 0.3)


def c_image(x, c):
    frame_box(x, c, "image")


def c_video(x, c):
    frame_box(x, c, "video")


def c_list(x, c):
    i = x.uid(c, "list")
    t0, t1 = x.span(c)
    items = c["items"]
    rows = "".join(f'<div class="li"><span class="ck"></span><span class="lt">{rich(it["text"] if isinstance(it, dict) else it)}</span></div>'
                   for it in items)
    L = x.style["layout"]
    top = x.pos(c, 0, 0)[1] if c.get("pos") else L["top"]
    x.add(f'<div class="ctr" style="top:{top}px"><div class="lst {"chk" if c.get("check") else ""}" id="{i}">{rows}</div></div>')
    x.box(i, t0, t1, 240, top, 840, top + 44 + 58 * len(items))
    x.appear(f"#{i}", t0, "cut")
    for k, it in enumerate(items):
        at = x.t(it.get("at"), t0 + 0.4 * k) if isinstance(it, dict) else t0 + 0.4 * k
        sel = f"#{i} .li:nth-child({k + 1})"
        x.setv(sel, 0, "opacity: 0")
        x.tw(sel, at, "opacity: 0, x: -24", "opacity: 1, x: 0", 0.26, "power3.out")
        x.sound(it if isinstance(it, dict) else {}, "list_item", at)
        if c.get("check"):
            ct = x.t(it.get("check_at"), at + 0.25) if isinstance(it, dict) else at + 0.25
            x.setv(f"{sel} .ck", ct, "attr: {class: 'ck on'}")
            x.tw(f"{sel} .ck", ct, "scale: 0.5", "scale: 1", 0.25, "back.out(2.4)")
    x.leave(f"#{i}", t1)


def c_stat(x, c):
    i = x.uid(c, "stat")
    t0, t1 = x.span(c)
    val = str(c["value"])
    m = re.match(r"^([^\d-]*)(-?[\d,]*\.?\d+)(.*)$", val)
    top = x.pos(c, 0, 0)[1]
    lab = f'<div class="sl">{rich(c["label"])}</div>' if c.get("label") else ""
    x.add(f'<div class="ctr" style="top:{top}px"><div class="stat" id="{i}"><div class="sv"><span id="{i}_n">{H.escape(val)}</span></div>{lab}</div></div>')
    x.box(i, t0, t1, 240, top, 840, top + 210)
    x.appear(f"#{i}", t0, appear_how(c))
    if m and c.get("count", True):
        pre, num, post = m.groups()
        dec = len(num.split(".")[1]) if "." in num else 0
        target = float(num.replace(",", ""))
        dur = float(c.get("count_secs", 0.9))
        x.js.append(f'\n  (function(){{ const o = {{v: 0}}, el = document.getElementById("{i}_n");'
                    f' tl.to(o, {{v: {target}, duration: {dur}, ease: "power2.out", onUpdate: () => {{ el.textContent = '
                    f'"{pre}" + o.v.toLocaleString("en-US", {{minimumFractionDigits: {dec}, maximumFractionDigits: {dec}}}) + "{post}"; }}}}, {x.f(t0)}); }})();')
    x.leave(f"#{i}", t1)
    x.sound(c, "stat", t0)


def c_fullscreen(x, c):
    i = x.uid(c, "full")
    t0, t1 = x.span(c)
    rel, info, poster = x.asset(c["file"], 540, (media_from(c), t1 - t0 + 0.5), 0.0, bool(c.get("loop")))
    fit = c.get("fit", "cover")
    if poster:
        inner = (f'<img src="{poster}" style="object-fit:{fit}"><video src="{rel}" muted playsinline style="object-fit:{fit}" '
                 f'data-start="{x.f(t0)}" data-duration="{t1 - t0 + 0.3:.3f}" data-media-start="0"></video>')
    else:
        inner = f'<img src="{rel}" style="object-fit:{fit}">'
    x.add(f'<div class="full" id="{i}">{inner}</div>')
    x.appear(f"#{i}", t0, appear_how(c, "cut"))
    x.leave(f"#{i}", t1)
    x.sound(c, "fullscreen", t0)
    if c.get("hide_captions", True):
        x.no_caps.append((t0, t1))


def c_custom(x, c):
    def sub(s):
        return re.sub(r"\{\{\s*([^}]+?)\s*\}\}", lambda m: f"{x.t(m.group(1)):.4f}", s or "")
    x.add(sub(c.get("html", "")))
    if c.get("css"):
        x.css.append(sub(c["css"]))
    if c.get("js"):
        x.js.append("\n  " + sub(c["js"]))
    for s in c.get("sounds", []):
        x.sfx.append({"name": s["name"], "t": round(x.t(s["at"]), 4), "gain_db": s.get("gain_db", 0)})
    if c.get("hide_captions"):
        x.no_caps.append((x.t(c["hide_captions"][0]), x.t(c["hide_captions"][1])))
    if c.get("box") and c.get("at"):
        # optional: where it sits ([x0, y0, x1, y1]) and when ("at" / "until"), so overlaps get caught
        t0, t1 = x.span(c)
        x.box(c.get("id", "custom"), t0, t1, *c["box"])


COMPONENTS = {"title": c_title, "label": c_label, "image": c_image, "video": c_video, "list": c_list, "stat": c_stat,
              "fullscreen": c_fullscreen, "custom": c_custom}


# ============================================================================================== captions
def captions(x):
    cs = dict(x.style["captions"])
    cs.update(x.edit.get("captions", {}))
    if not cs.get("on", True) or not x.words:
        return 0
    hidden = list(x.no_caps)
    for a, b in cs.get("skip", []):
        hidden.append((x.t(a), x.t(b)))
    if cs.get("off_from") is not None:
        hidden.append((x.t(cs["off_from"]), x.total + 1))
    hl = {re.sub(r"[^\w']", "", h.lower()) for h in cs.get("highlight", [])}
    from speech import fix_word, word_fixes
    fixes = word_fixes(x.edit)
    seg_end = {it["i"]: float(it["o1"]) for it in x.tl}
    chunks, cur = [], []
    for w in x.words:
        if cur and (len(cur) >= cs["max_words"] or w["s"] - cur[-1]["e"] > 0.25 or w["seg"] != cur[-1]["seg"]
                    or sum(len(c["w"]) for c in cur) + len(w["w"]) > cs["max_chars"] or cur[-1]["w"][-1:] in ".,?!:;"):
            chunks.append(cur)
            cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    n = 0
    for k, ch in enumerate(chunks):
        t0 = ch[0]["s"]
        nxt = chunks[k + 1][0]["s"] if k + 1 < len(chunks) else x.total + 1
        t1 = min(nxt, ch[-1]["e"] + 0.45) if k + 1 < len(chunks) else x.total + 1
        # never carry a caption into the next shot
        t1 = min(t1, max(seg_end.get(ch[-1]["seg"], t1), ch[-1]["e"]))
        t0 = x.snap(t0)
        if any(a - 0.01 <= t0 < b for a, b in hidden):
            continue
        for a, b in hidden:
            if t0 < a < t1:
                t1 = a
        parts = []
        for w in ch:
            word = re.sub(r"[,?!;:]+$", "", fix_word(w["w"], fixes))
            word = re.sub(r"(?<!\d)\.$", "", word)
            key = re.sub(r"[^\w']", "", word.lower())
            e = H.escape(word).replace("'", "&rsquo;")
            parts.append(f'<span class="y">{e}</span>' if key in hl else e)
        txt = " ".join(parts)
        inner = f'<span class="bx cbx">{txt}</span>' if cs.get("box") else txt
        x.add(f'<div class="cap" id="c{k}">{inner}</div>')
        x.setv(f"#c{k}", 0, "opacity: 0")
        if cs.get("anim", "fade") == "pop":
            x.tw(f"#c{k}", t0, "opacity: 0, scale: 0.9", "opacity: 1, scale: 1", 0.12)
        elif cs.get("anim") == "cut":
            x.setv(f"#c{k}", t0, "opacity: 1")
        else:
            x.tw(f"#c{k}", t0, "opacity: 0", "opacity: 1", 0.08, "none")
        x.setv(f"#c{k}", t1, "opacity: 0")
        x.cap_spans.append((t0, t1))
        n += 1
    return n


# ============================================================================================== page
def font_faces(x):
    out = []
    fdir = os.path.join(x.adir, "fonts")
    os.makedirs(fdir, exist_ok=True)
    seen = set()
    for role, f in x.style["fonts"].items():
        fam, fname = f["family"], f.get("file")
        if not fname or (fam, fname) in seen:
            continue
        seen.add((fam, fname))
        src = None
        for d in (os.path.join(ek.brand_dir(), "fonts"), os.path.join(ek.EK_HOME, "fonts")):
            if os.path.exists(os.path.join(d, fname)):
                src = os.path.join(d, fname)
                break
        if not src:
            ek.say(f"  note: font file {fname} not found (Brand/fonts or the EditKit fonts folder); {fam} falls back")
            continue
        shutil.copy2(src, os.path.join(fdir, fname))
        wt = f.get("weight_range", "100 900")
        out.append(f'@font-face {{ font-family: "{fam}"; src: url("assets/fonts/{fname}"); font-weight: {wt}; }}')
    return "\n    ".join(out)


def css(x):
    st, C = x.style, x.style["colors"]
    cs = dict(st["captions"])
    cs.update(x.edit.get("captions", {}))
    ff = dict(st["fonts"])
    ff.setdefault("label", ff["body"])
    lab_fam = ff["label"]["family"]

    def wt(role, want):
        """A font with one weight (Anton) is shown at that weight, not a fake bold."""
        rng = str(ff[role].get("weight_range", "100 900")).split()
        return rng[0] if len(rng) == 1 else want
    lw = wt("label", 700)
    up = "uppercase" if st["title"].get("uppercase", True) else "none"
    cap_up = "uppercase" if cs.get("uppercase") else "none"
    stroke = cs.get("stroke", 0)
    cap_shadow = (f"-webkit-text-stroke: {stroke}px {cs.get('stroke_color', '#000')}; paint-order: stroke fill;" if stroke else "") + \
        ("text-shadow: 0 0 4px rgba(0,0,0,.55), 0 2px 14px rgba(0,0,0,.6), 0 1px 3px rgba(0,0,0,.5);" if cs.get("shadow", True) else "")
    return f"""
    {font_faces(x)}
    #root {{ position: absolute; inset: 0; background: transparent; font-family: "{ff['body']['family']}", sans-serif; }}
    #root > * {{ position: absolute; }}
    .y {{ color: {C['accent']}; }} .r {{ color: {C['accent2']}; }} .pn {{ color: {C['text']}; }}
    .ctr {{ left: 0; right: 0; display: flex; justify-content: center; z-index: 9; }}
    .bx {{ position: relative; display: inline-block; padding: 10px 30px 13px; border-radius: {st['title']['radius']}px; text-align: center;
      white-space: nowrap; font-family: "{ff['title']['family']}", sans-serif; text-transform: {up}; color: {C['text']};
      line-height: 1.08; letter-spacing: .4px; }}
    .bx.box {{ background: {C['box_bg']}; border: {st['title']['border']}px solid {C['box_border']};
      box-shadow: 0 14px 34px rgba(0,0,0,.40), inset 0 1px 0 rgba(255,255,255,.12); }}
    .bx.plain {{ text-shadow: 0 0 6px rgba(0,0,0,.5), 0 3px 18px rgba(0,0,0,.55); }}
    .bx .w {{ display: inline-block; position: relative; }}
    .strike {{ position: absolute; left: -4%; right: -4%; top: 52%; height: 7px; border-radius: 4px; background: {C['accent2']};
      transform-origin: left center; }}
    .lbl {{ display: inline-block; transform: translateX(-50%); padding: 8px 20px 10px; border-radius: 14px; white-space: nowrap; z-index: 9;
      font: {lw} 34px "{lab_fam}", sans-serif; color: {C['text']}; }}
    .lbl.pill {{ background: {C['accent']}; color: {C['on_accent']}; box-shadow: 0 6px 16px rgba(0,0,0,.4); }}
    .lbl.glass {{ background: rgba(24,24,28,.62); border: 1.5px solid rgba(255,255,255,.55); box-shadow: 0 10px 28px rgba(0,0,0,.3); }}
    .lbl.plain {{ text-shadow: 0 2px 12px rgba(0,0,0,.6); }}
    .card {{ position: absolute; z-index: 7; }}
    .card .gin {{ position: absolute; inset: 0; overflow: hidden; box-shadow: 0 14px 32px rgba(0,0,0,.45); background: #111; }}
    .card img, .card video, .full img, .full video {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
    .card video, .full video {{ z-index: 1; }}
    .card.win .gin {{ top: 34px; border-top-left-radius: 0 !important; border-top-right-radius: 0 !important; }}
    .wbar {{ position: absolute; left: 0; right: 0; top: 0; height: 34px; background: #ECECEC; border-radius: 12px 12px 0 0;
      display: flex; gap: 8px; align-items: center; padding-left: 14px; }}
    .wbar i {{ width: 12px; height: 12px; border-radius: 50%; background: #FF5F57; }} .wbar i:nth-child(2) {{ background: #FEBC2E; }}
    .wbar i:nth-child(3) {{ background: #28C840; }}
    .vb {{ position: absolute; left: 50%; bottom: -19px; transform: translateX(-50%); z-index: 5; display: flex; align-items: center; gap: 7px;
      padding: 5px 13px 6px 11px; border-radius: 9px; background: rgba(0,0,0,.88); color: #fff; font: {wt("label", 600)} 24px "{lab_fam}";
      white-space: nowrap; box-shadow: 0 4px 12px rgba(0,0,0,.35); }}
    .vb .eye {{ width: 24px; height: 24px; }} .vb.red {{ background: {C['accent2']}; }}
    .cap2 {{ position: absolute; left: 50%; bottom: -54px; transform: translateX(-50%); white-space: nowrap; padding: 6px 16px 8px;
      border-radius: 12px; background: {C['accent']}; color: {C['on_accent']}; font: {lw} 26px "{lab_fam}"; z-index: 6; }}
    .lst {{ display: flex; flex-direction: column; gap: 14px; padding: 22px 30px; border-radius: 22px; min-width: 560px;
      background: rgba(18,18,20,.78); border: 1.5px solid rgba(255,255,255,.22); box-shadow: 0 18px 40px rgba(0,0,0,.4); }}
    .li {{ display: flex; align-items: center; gap: 18px; font: {lw} 42px "{lab_fam}"; color: {C['text']}; white-space: nowrap; }}
    .li .ck {{ display: none; }}
    .lst.chk .li .ck {{ display: block; flex: none; width: 40px; height: 40px; border-radius: 10px; border: 3px solid rgba(255,255,255,.6); }}
    .lst.chk .li .ck.on {{ background: {C['good']}; border-color: {C['good']}; }}
    .lst.chk .li .ck.on::after {{ content: "✓"; display: block; text-align: center; color: #fff; font: 700 30px/34px "{ff['body']['family']}"; }}
    .stat {{ text-align: center; }}
    .sv {{ font: 400 150px/1 "{ff['title']['family']}"; color: {C['accent']}; text-shadow: 0 6px 30px rgba(0,0,0,.5); }}
    .sl {{ margin-top: 8px; font: {lw} 40px "{lab_fam}"; color: {C['text']}; text-shadow: 0 2px 12px rgba(0,0,0,.6); }}
    .full {{ left: 0; top: 0; width: 1080px; height: 1920px; z-index: 8; background: #000; overflow: hidden; }}
    .at {{ transform: translate(-50%, -50%); z-index: 9; }}
    .cap {{ left: {cs.get('x0', 40)}px; width: {cs.get('x1', 1040) - cs.get('x0', 40)}px; top: {cs['y']}px; transform: translateY(-50%);
      text-align: {cs.get('align', 'center')}; z-index: 10; white-space: {'normal' if cs.get('wrap') else 'nowrap'};
      font-family: "{ff['caption']['family']}", sans-serif; font-weight: {cs['weight']}; font-size: {cs['size']}px; line-height: 1.05;
      letter-spacing: {cs.get('letter_spacing', -1)}px; color: {cs.get('color', C['text'])}; text-transform: {cap_up}; {cap_shadow} }}
    .cap .bx.cbx {{ font-size: inherit; background: {C['box_bg']}; border: {st['title']['border']}px solid {C['box_border']}; padding: 6px 22px 9px; }}
"""


def overlaps(x):
    """Warn when two graphics (or a graphic and the captions) are on screen at the same time in the same place."""
    cs = dict(x.style["captions"])
    cs.update(x.edit.get("captions", {}))
    cy, ch = cs["y"], cs["size"] * 0.75
    cap_box = (cs.get("x0", 40), cy - ch, cs.get("x1", 1040), cy + ch)
    found = []
    B = x.boxes
    for p in range(len(B)):
        n1, a0, a1, *r1 = B[p]
        for q in range(p + 1, len(B)):
            n2, b0, b1, *r2 = B[q]
            t0, t1 = max(a0, b0), min(a1, b1)
            if t1 - t0 > 0.05 and r1[0] < r2[2] and r2[0] < r1[2] and r1[1] < r2[3] and r2[1] < r1[3]:
                found.append((t0, f"'{n1}' and '{n2}' overlap on screen {t0:.2f}-{t1:.2f}s"))
        for c0, c1 in x.cap_spans:
            t0, t1 = max(a0, c0), min(a1, c1)
            if t1 - t0 > 0.05 and r1[0] < cap_box[2] and cap_box[0] < r1[2] and r1[1] < cap_box[3] and cap_box[1] < r1[3]:
                found.append((t0, f"'{n1}' covers the captions {t0:.2f}-{t1:.2f}s (move it, or hide_captions)"))
                break
    for t, msg in sorted(found):
        ek.say("OVERLAP " + msg)
        x.moments.append(t + 0.1)
    return found


def build(vdir):
    x = Ctx(vdir)
    for c in x.edit.get("graphics", []):
        fn = COMPONENTS.get(c.get("type"))
        if not fn:
            raise ek.EKError(f"Unknown graphic type '{c.get('type')}'. Types: {', '.join(COMPONENTS)}")
        fn(x, c)
    ncap = captions(x)
    overlaps(x)
    for s in x.edit.get("sfx", []):
        x.sfx.append({"name": s["name"], "t": round(x.t(s["at"]), 4), "gain_db": s.get("gain_db", 0)})
    dur = x.total + 0.5
    gsap_src = os.path.join(ek.EK_HOME, "hf", "node_modules", "gsap", "dist", "gsap.min.js")
    if not os.path.exists(gsap_src):
        raise ek.EKError("GSAP is missing from the EditKit tools. Run the setup again (/editkit-setup).")
    shutil.copy2(gsap_src, os.path.join(x.gdir, "gsap.min.js"))
    body = "".join(x.html)
    gfx = f"""<template>
  <style>{css(x)}
    {chr(10).join(x.css)}
  </style>
  <div id="root" data-composition-id="gfx" data-width="1080" data-height="1920" data-layout-allow-overflow data-layout-allow-overlap>{body}
  </div>
  <script>
  const tl = gsap.timeline({{ paused: true }});{''.join(x.js)}
  window.__timelines["gfx"] = tl;
  </script>
</template>
"""
    index = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: 1080px; height: 1920px; overflow: hidden; background: transparent; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{dur:.4f}" data-width="1080" data-height="1920">
      <div id="gfx" data-composition-id="gfx" data-composition-src="compositions/gfx.html" data-start="0"
           data-duration="{dur:.4f}" data-track-index="1" data-track-kind="graphics" data-width="1080" data-height="1920"></div>
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""
    os.makedirs(os.path.join(x.gdir, "compositions"), exist_ok=True)
    open(os.path.join(x.gdir, "compositions", "gfx.html"), "w", encoding="utf-8").write(gfx)
    open(os.path.join(x.gdir, "index.html"), "w", encoding="utf-8").write(index)
    json.dump(sorted(x.sfx, key=lambda s: s["t"]), open(ek.work(vdir, "sfx_cues.json"), "w"), indent=1)
    json.dump(x.clip_audio, open(ek.work(vdir, "clip_audio.json"), "w"), indent=1)
    json.dump(sorted(set(round(t, 2) for t in x.moments)), open(ek.work(vdir, "gfx_moments.json"), "w"))
    ek.say(f"graphics built: {len(x.edit.get('graphics', []))} graphics, {ncap} captions, {len(x.sfx)} sound cues")
    return x


def gfx_key(vdir):
    h = hashlib.sha1()
    gdir = os.path.join(vdir, "gfx")
    for root, _, files in os.walk(gdir):
        if os.sep + "renders" in root or ".hyperframes" in root:
            continue
        for f in sorted(files):
            p = os.path.join(root, f)
            h.update(os.path.relpath(p, gdir).encode())
            h.update(str(os.path.getsize(p)).encode())
            if f.endswith(".html"):
                h.update(open(p, "rb").read())
    return h.hexdigest()[:10]


def render(vdir, force=False):
    x = build(vdir)
    key = gfx_key(vdir)
    out = ek.work(vdir, f"gfx_{key}.mov")
    meta = ek.work(vdir, "gfx.json")
    if not x.html:
        json.dump({"key": key, "video": None}, open(meta, "w"))
        ek.say("no graphics or captions in this edit")
        return None
    if os.path.exists(out) and not force:
        ek.say(f"graphics layer is up to date (work/gfx_{key}.mov)")
    else:
        hf = ek.tool("hyperframes")
        workers = str(max(1, min(4, (os.cpu_count() or 4) // 3)))
        ek.say(f"rendering the graphics layer ({x.total:.1f}s) with HyperFrames...")
        ek.run([hf, "render", x.gdir, "--format", "mov", "--fps", ek.fps_str(x.F), "-o", out, "--quiet", "-w", workers,
                "--player-ready-timeout", "120000"], cwd=x.gdir)
    json.dump({"key": key, "video": out}, open(meta, "w"), indent=1)
    return out


def snapshot_times(vdir):
    """Moments worth looking at: just after each graphic appears."""
    x = Ctx(vdir)
    ts = []
    for c in x.edit.get("graphics", []):
        try:
            t0, t1 = x.span(c)
        except ek.EKError:
            continue
        ts.append(min(t0 + 0.45, (t0 + t1) / 2))
    mp = ek.work(vdir, "gfx_moments.json")
    if os.path.exists(mp):
        ts += json.load(open(mp))
    return sorted(set(round(t, 2) for t in ts))
