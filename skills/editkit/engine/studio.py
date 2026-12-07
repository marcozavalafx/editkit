"""The Studio folder, new videos, the brand page, storage checks and the setup check (doctor)."""
import datetime
import html as H
import json
import os
import re
import shutil

import ekcore as ek

LAYOUT = ["Brand", "Brand/fonts", "Brand/music", "Brand/sounds", "Brand/references", "Videos", "Exported"]


def init_studio(path):
    path = os.path.abspath(os.path.expanduser(path))
    for d in LAYOUT:
        os.makedirs(os.path.join(path, d), exist_ok=True)
    for f in ("style.json", "style.md"):
        dst = os.path.join(path, "Brand", f)
        if not os.path.exists(dst):
            shutil.copy2(os.path.join(ek.TEMPLATES, f), dst)
    cfg = ek.config() if os.path.exists(ek.CONFIG_PATH) else {}
    cfg["studio"] = path
    ek.save_config(cfg)
    ek.say(f"Studio ready: {path}")


def new_video(title, sources, script=None, date=None):
    day = date or datetime.date.today().isoformat()
    vdir = os.path.join(ek.studio(), "Videos", f"{day} {ek.slug(title)}")
    if os.path.exists(ek.edit_path(vdir)):
        raise ek.EKError(f"There is already a video folder: {vdir}")
    os.makedirs(vdir, exist_ok=True)
    srcs = {}
    for k, s in enumerate(sources):
        p = os.path.abspath(os.path.expanduser(s))
        if not os.path.exists(p):
            raise ek.EKError(f"Can't find {p}")
        srcs[chr(65 + k)] = p          # read in place: never copied
    edit = {"title": title, "sources": srcs, "segments": [], "graphics": [], "sfx": [], "captions": {}, "music": None}
    if script:
        sp = os.path.abspath(os.path.expanduser(script))
        if os.path.exists(sp):
            dst = os.path.join(vdir, "script.txt")
            if sp.lower().endswith(".txt"):
                shutil.copy2(sp, dst)
            else:
                ek.say("script isn't a .txt file: save its text as script.txt in the video folder")
            edit["script"] = "script.txt"
        else:
            open(os.path.join(vdir, "script.txt"), "w", encoding="utf-8").write(script)
            edit["script"] = "script.txt"
    ek.save_edit(vdir, edit)
    ek.say(f"VIDEO: {vdir}")
    for k, p in srcs.items():
        info = ek.video_info(p)
        ek.say(f"  source {k}: {p} ({info['w']}x{info['h']}, {float(info['fps'] or 0):.3f} fps, {info['dur']:.1f}s"
               f"{', HDR' if info.get('transfer') in ('arib-std-b67', 'smpte2084') else ''})")
    return vdir


# ============================================================================================== storage
def disk(min_gb=None, remove=None):
    st = ek.load_style()
    min_gb = float(min_gb if min_gb is not None else st["storage"]["warn_below_gb"])
    root = ek.studio()
    if remove:
        vids = os.path.join(root, "Videos")
        for p in remove:
            ap = os.path.abspath(p)
            rel = os.path.relpath(ap, vids)
            parts = rel.split(os.sep)
            ok = not rel.startswith("..") and len(parts) >= 3 and parts[1] in ("work", "gfx") and "Exported" not in parts
            if not ok or not os.path.isfile(ap):
                ek.say(f"skipped (not a working file inside a video folder): {p}")
                continue
            os.remove(ap)
            ek.say(f"removed {ap}")
        return
    free = shutil.disk_usage(root).free / 1e9
    ek.say(f"free space on the Studio drive: {free:.1f} GB")
    if free >= min_gb:
        ek.say("OK")
        return
    ek.say(f"LOW: under {min_gb:.0f} GB. Working files that could be removed (exported videos are never on this list):")
    rows = []
    vids = os.path.join(root, "Videos")
    exported = os.listdir(ek.exported_dir())
    for v in sorted(os.listdir(vids)):
        vdir = os.path.join(vids, v)
        if not os.path.isfile(ek.edit_path(vdir)):
            continue
        edit = ek.load_edit(vdir)
        title = ek.slug(edit.get("title") or v)
        finished = any(f.startswith(title + " v") for f in exported)
        sources_ok = all(os.path.exists(ek.resolve_media(p, vdir)) for p in edit.get("sources", {}).values())
        for sub in ("work", os.path.join("gfx", "assets")):
            for dp, _, fs in os.walk(os.path.join(vdir, sub)):
                for f in fs:
                    if f.endswith((".mp4", ".mov", ".wav")):
                        p = os.path.join(dp, f)
                        rows.append((os.path.getsize(p), p, finished, sources_ok))
    rows.sort(reverse=True)
    for size, p, finished, ok in rows[:40]:
        ek.say(f"{size / 1e9:6.2f} GB  {p}  [{'finished video' if finished else 'IN PROGRESS'}; "
               f"{'can be rebuilt' if ok else 'raw footage is gone: CANNOT be rebuilt'}]")
    ek.say("Ask the client before removing anything: ek disk --remove <paths>")


# ============================================================================================== brand page
def md_html(text):
    out, in_list = [], False
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("<!--"):
            continue
        if s.startswith(("- ", "* ")):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{inline(s[2:])}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if s.startswith("### "):
            out.append(f"<h4>{inline(s[4:])}</h4>")
        elif s.startswith("## "):
            out.append(f"<h3>{inline(s[3:])}</h3>")
        elif s.startswith("# "):
            out.append(f"<h2>{inline(s[2:])}</h2>")
        elif s:
            out.append(f"<p>{inline(s)}</p>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def inline(s):
    s = H.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", s)


def data_uri(path, mime):
    import base64
    return f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()


def font_url(fname, bdir):
    """Fonts are embedded so the page looks right wherever it's opened."""
    for p in (os.path.join(bdir, "fonts", fname), os.path.join(ek.EK_HOME, "fonts", fname)):
        if os.path.exists(p):
            ext = os.path.splitext(fname)[1].lower().lstrip(".")
            return data_uri(p, {"ttf": "font/ttf", "otf": "font/otf", "woff2": "font/woff2", "woff": "font/woff"}.get(ext, "font/ttf"))
    return ""


def audio_uri(path, secs=None, start=0.0):
    """A sound embedded in the page (a small MP3), so it plays wherever the page is opened or sent."""
    import base64
    cut = (["-ss", f"{start:.2f}"] if start else []) + (["-t", f"{secs:.1f}"] if secs else [])
    r = ek.run([ek.tool("ffmpeg"), "-v", "error", *cut, "-i", path, "-vn", "-ac", "2", "-ar", "44100", "-c:a", "libmp3lame",
                "-b:a", "96k", "-f", "mp3", "-"], binary=True, check=False)
    return "data:audio/mpeg;base64," + base64.b64encode(r.stdout or b"").decode() if r.returncode == 0 else ""


def brand_page(frame_from=None, at=None):
    bdir = ek.brand_dir()
    st = ek.load_style()
    C = st["colors"]
    if frame_from:
        # the client's framing: zoom and where the head sits, exactly as the edits will crop it
        fr = st["framing"]
        z, zx, zy = float(fr.get("zoom", 1)), float(fr.get("zoom_x", 0.5)), float(fr.get("zoom_y", 0.35))
        ek.ffmpeg("-ss", f"{float(at or 3):.2f}", "-i", frame_from, "-frames:v", "1", "-vf",
                  f"crop='min(iw,ih*9/16)/{z}':'min(ih,iw*16/9)/{z}':'(iw-ow)*{zx}':'(ih-oh)*{zy}',scale=1080:1920",
                  os.path.join(bdir, "frame.jpg"))
    md = open(os.path.join(bdir, "style.md"), encoding="utf-8").read() if os.path.exists(os.path.join(bdir, "style.md")) else ""
    faces = []
    for role, f in st["fonts"].items():
        if f.get("file"):
            u = font_url(f["file"], bdir)
            if u:
                faces.append(f'@font-face {{ font-family: "{f["family"]}"; src: url("{u}"); font-weight: {f.get("weight_range", "100 900")}; }}')
    sounds = {}
    sp = os.path.join(bdir, "sounds", "sounds.json")
    if os.path.exists(sp):
        sounds = json.load(open(sp, encoding="utf-8"))
    music = [f for f in os.listdir(os.path.join(bdir, "music"))] if os.path.isdir(os.path.join(bdir, "music")) else []
    sz = st["safe_zone"]
    cs, tt = st["captions"], st["title"]
    fp = os.path.join(bdir, "frame.jpg")
    frame = data_uri(fp, "image/jpeg") if os.path.exists(fp) else ""
    sw = "".join(f'<div class="sw"><i style="background:{v}"></i><span>{k}<br><code>{v}</code></span></div>'
                 for k, v in C.items() if isinstance(v, str) and v.startswith("#"))
    snd = "".join(f'<div class="snd"><b>{H.escape(k)}</b><audio controls preload="none" '
                  f'src="{audio_uri(os.path.join(bdir, "sounds", v["file"]), 6)}"></audio>'
                  f'<small>{H.escape(str(v.get("source", "")))} · {H.escape(str(v.get("license", "")))}</small></div>'
                  for k, v in sounds.items() if os.path.exists(os.path.join(bdir, "sounds", v["file"]))) or "<p>No sounds yet.</p>"
    mus = "".join(f'<div class="snd"><b title="{H.escape(m)}">{H.escape(os.path.splitext(m)[0][:28])}</b><audio controls preload="none" '
                  f'src="{audio_uri(os.path.join(bdir, "music", m), 30, 20)}"></audio><small>30 s from 0:20</small></div>'
                  for m in music if os.path.isfile(os.path.join(bdir, "music", m)) and not m.startswith("."))         or "<p>No music added (videos go without, or the client picks per video).</p>"
    lut_html = ""
    lut = st["grade"].get("lut")
    if lut and frame and not isinstance(lut, dict):
        lp = ek.resolve_media(lut)
        if os.path.exists(lp):
            import render as R
            after = os.path.join(bdir, "frame_lut.jpg")
            ek.ffmpeg("-i", fp, "-vf", f"format=rgb48le,lut3d={R.esc(lp)},format=yuvj420p", "-frames:v", "1", after, check=False)
            if os.path.exists(after):
                when = st["grade"].get("lut_when")
                lut_html = (f'<h2>Colour (LUT)</h2><p>{H.escape(os.path.basename(lp))}'
                            f'{" — only on footage from " + H.escape(", ".join(map(str, when.values()))) if when else ""}. '
                            f'Left: as filmed. Right: with the LUT. (Use a frame from raw footage: a finished reel is already graded.)</p>'
                            f'<div style="display:flex;gap:14px"><img src="{frame}" style="width:240px;border-radius:12px">'
                            f'<img src="{data_uri(after, "image/jpeg")}" style="width:240px;border-radius:12px"></div>')
    scale = 0.3
    title_box = (f'<div class="tb {tt["style"]}" style="font-size:{tt["sizes"][0] * scale * 1.6:.0f}px">YOUR <span style="color:{C["accent"]}">TITLE</span></div>')
    cap_tr = "uppercase" if cs.get("uppercase") else "none"
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>Brand page</title><style>
{chr(10).join(faces)}
:root {{ --accent: {C['accent']}; }}
body {{ margin: 0; background: #f6f5f2; color: #1d1d1f; font: 16px/1.5 system-ui, sans-serif; }}
main {{ max-width: 1100px; margin: 0 auto; padding: 32px 20px 80px; }}
h1 {{ font-size: 34px; margin: 0 0 4px; }} h2 {{ margin-top: 40px; border-bottom: 2px solid #ddd; padding-bottom: 6px; }}
.grid {{ display: grid; grid-template-columns: 340px 1fr; gap: 32px; align-items: start; }}
.phone {{ position: relative; width: 324px; height: 576px; border-radius: 18px; overflow: hidden; background: #333 center/cover;
  box-shadow: 0 10px 30px rgba(0,0,0,.25); }}
.zone {{ position: absolute; background: rgba(255,0,40,.25); }}
.cap {{ position: absolute; left: 0; right: 0; top: {cs['y'] * scale}px; transform: translateY(-50%); text-align: center;
  font-family: "{st['fonts']['caption']['family']}"; font-weight: {cs['weight']}; font-size: {cs['size'] * scale}px; color: {cs.get('color', C['text'])};
  text-transform: {cap_tr}; text-shadow: 0 1px 4px rgba(0,0,0,.6); }}
.tb {{ display: inline-block; font-family: "{st['fonts']['title']['family']}"; color: {C['text']}; text-transform: uppercase;
  padding: 3px 10px 4px; border-radius: {tt['radius'] * scale}px; line-height: 1.1; }}
.tb.box {{ background: {C['box_bg']}; border: {max(tt['border'] * scale, 1):.1f}px solid {C['box_border']}; }}
.tbw {{ position: absolute; left: 0; right: 0; top: {st['layout']['top'] * scale}px; text-align: center; }}
.sw {{ display: inline-flex; gap: 8px; align-items: center; margin: 0 18px 12px 0; }} .sw i {{ width: 42px; height: 42px; border-radius: 10px;
  border: 1px solid #0002; }} .snd {{ display: flex; gap: 12px; align-items: center; margin: 6px 0; }} .snd b {{ width: 110px; }}
.snd small {{ color: #777; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 380px; }}
code {{ background: #0000000d; padding: 1px 5px; border-radius: 4px; }} .rules h3 {{ margin-top: 26px; }}
</style></head><body><main>
<h1>Brand page</h1><p>Updated {ek.stamp()}. Approve this before the first edit; every edit follows it.</p>
<h2>How a frame looks</h2><div class="grid"><div class="phone" style="background-image:url('{frame}')">
<div class="zone" style="left:0;top:0;right:0;height:{sz['y0'] * scale}px"></div>
<div class="zone" style="left:0;top:{sz['y1'] * scale}px;right:0;bottom:0"></div>
<div class="zone" style="left:{sz['x1'] * scale}px;top:{sz['y0'] * scale}px;right:0;height:{(sz['y1'] - sz['y0']) * scale}px"></div>
<div class="tbw">{title_box}</div><div class="cap">your captions look <span style="color:{C['accent']}">like this</span></div></div>
<div><p><b>Talking captions</b> (the words as you say them): {H.escape(st['fonts']['caption']['family'])}, {cs['size']} px, up to {cs['max_words']} words at a time{', in a box' if cs.get('box') else ''}.</p>
<p><b>Titles</b> (the hook at the start, labels, the call to action): {H.escape(st['fonts']['title']['family'])}, {'bordered box' if tt['style'] == 'box' else 'plain text'}, words reveal {tt['reveal']}.</p>
<p><b>Labels and lists:</b> {H.escape(st['fonts'].get('label', st['fonts']['body'])['family'])}.</p>
<p><b>Framing:</b> zoom {st['framing']['zoom']}, head placement {st['framing']['zoom_y']} (0 = top of the frame, 1 = bottom).</p>
<p><b>Grade:</b> {H.escape(str(st['grade'].get('lut') or 'none (no LUT)'))}.</p>
<p><b>Audio:</b> voice at {st['voice']['target_lufs']} LUFS, music peaks at {st['music']['peak_db']} dB, sound effects peak at {st['sfx_peak_db']} dB, final peak at most {st['final']['true_peak_db']} dB.</p>
<p>The red areas are covered by Instagram's buttons and caption: nothing important goes there.</p></div></div>
<h2>Colours</h2>{sw}
<h2>Sound effects</h2>{snd}
{lut_html}
<h2>Music</h2>{mus}
<h2>Style and rules</h2><div class="rules">{md_html(md)}</div>
</main></body></html>"""
    out = os.path.join(bdir, "Brand page.html")
    open(out, "w", encoding="utf-8").write(page)
    ek.say(f"BRAND PAGE: {out}")


# ============================================================================================== doctor
def doctor():
    ok = True

    def line(good, what, fix=""):
        nonlocal ok
        ok &= bool(good)
        ek.say(f"{'OK     ' if good else 'MISSING'} {what}{'' if good else '  -> ' + fix}")

    try:
        cfg = ek.config()
    except ek.EKError as e:
        ek.say(f"MISSING setup ({e})")
        return False
    for t in ("ffmpeg", "ffprobe", "node", "hyperframes"):
        try:
            p = ek.tool(t)
            line(True, f"{t}: {p}")
        except ek.EKError:
            line(False, t, "run the setup again")
    for mod in ("faster_whisper", "yt_dlp", "numpy"):
        try:
            __import__(mod)
            line(True, f"python module {mod}")
        except ImportError:
            line(False, f"python module {mod}", "run the setup again")
    line(os.path.exists(os.path.join(ek.EK_HOME, "hf", "node_modules", "gsap", "dist", "gsap.min.js")), "GSAP (animation library)", "run the setup again")
    fonts = os.path.join(ek.EK_HOME, "fonts")
    line(os.path.isdir(fonts) and len(os.listdir(fonts)) >= 2, "starter fonts (Anton, Inter)", "run the setup again")
    try:
        s = ek.studio()
        line(all(os.path.isdir(os.path.join(s, d)) for d in LAYOUT), f"Studio folder: {s}", "ek studio <path>")
        free = shutil.disk_usage(s).free / 1e9
        line(free > 10, f"free space {free:.0f} GB", "free up space before rendering")
    except ek.EKError as e:
        line(False, "Studio folder", str(e))
    ek.say("READY" if ok else "NOT READY")
    return ok


REPO = "marcozavalafx/editkit"


def autoupdate():
    """Turn on Claude's auto-update for the EditKit marketplace (what the Marketplaces tab toggle does).
    Claude then downloads new EditKit versions in the background; they load the next time the app opens."""
    cdir = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(ek.HOME, ".claude")
    done = False
    # 1. the user's Claude settings (documented: extraKnownMarketplaces.<name>.autoUpdate)
    sp = os.path.join(cdir, "settings.json")
    try:
        s = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
        m = s.setdefault("extraKnownMarketplaces", {})
        e = m.setdefault("editkit", {"source": {"source": "github", "repo": REPO}})
        if e.get("autoUpdate") is not True:
            if os.path.exists(sp):
                shutil.copy2(sp, sp + ".before-editkit")
            e["autoUpdate"] = True
            os.makedirs(cdir, exist_ok=True)
            with open(sp, "w", encoding="utf-8") as f:
                json.dump(s, f, indent=2)
        done = True
    except Exception as err:  # never break setup over this
        ek.say(f"NOTE: couldn't turn on auto-update in Claude's settings ({err}).")
    # 2. the app's own marketplace list, if EditKit is already in it
    kp = os.path.join(cdir, "plugins", "known_marketplaces.json")
    try:
        if os.path.exists(kp):
            k = json.load(open(kp, encoding="utf-8"))
            if "editkit" in k and k["editkit"].get("autoUpdate") is not True:
                k["editkit"]["autoUpdate"] = True
                with open(kp, "w", encoding="utf-8") as f:
                    json.dump(k, f, indent=2)
    except Exception as err:
        ek.say(f"NOTE: couldn't turn on auto-update in the plugin list ({err}).")
    if done:
        ek.say("OK      auto-update: EditKit updates itself (new versions load the next time Claude opens)")
    return done
