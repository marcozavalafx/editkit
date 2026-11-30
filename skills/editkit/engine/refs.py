"""Reference reels (inspiration links, the original video of a script): transcript + on-screen text, no account needed.

yt-dlp downloads it (public Instagram, TikTok, YouTube), YouTube's own captions are used when it has them, otherwise
the audio goes through local Whisper (fast model). Six frames are saved so the on-screen text (hooks that are only
text, music-only reels) can be read. The downloaded video is deleted; the link, transcript and frames are kept, and the
same link is never processed twice.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import sys

import ekcore as ek


def ytdlp(args, capture=True, check=True):
    base = [sys.executable, "-m", "yt_dlp", "--no-warnings", "--no-update"]
    if ek.config().get("ca_bundle"):
        base += ["--compat-options", "no-certifi"]
    return ek.run(base + args, capture=capture, check=check)


def vtt_text(path):
    lines, last = [], None
    for ln in open(path, encoding="utf-8", errors="replace"):
        ln = ln.strip()
        if not ln or "-->" in ln or ln.startswith(("WEBVTT", "Kind:", "Language:")) or ln.isdigit():
            continue
        ln = re.sub(r"<[^>]+>", "", ln)
        if ln != last:
            lines.append(ln)
            last = ln
    return " ".join(lines)


def process(url, vdir=None):
    cache_root = os.path.join(ek.studio(), ".cache", "refs")
    h = hashlib.sha1(url.strip().encode()).hexdigest()[:12]
    cdir = os.path.join(cache_root, h)
    rj = os.path.join(cdir, "ref.json")
    if os.path.exists(rj):
        ref = json.load(open(rj, encoding="utf-8"))
        ek.say(f"already have this one ({ref.get('title', '')[:60]})")
    else:
        os.makedirs(cdir, exist_ok=True)
        r = ytdlp(["-j", "--skip-download", url], check=False)
        if r.returncode != 0:
            ek.say(f"BLOCKED: couldn't open {url} without signing in ({(r.stderr or '').strip()[-200:]}). "
                   "Open it in the signed-in browser instead, or ask the client to send the video file.")
            return None
        meta = json.loads(r.stdout.splitlines()[0])
        ref = {"url": url, "title": meta.get("title") or meta.get("description", "")[:80], "creator": meta.get("uploader") or meta.get("channel"),
               "duration": meta.get("duration"), "views": meta.get("view_count"), "site": meta.get("extractor_key"),
               "caption": (meta.get("description") or "")[:600], "transcript": "", "words": [], "frames": []}
        text = ""
        if (meta.get("extractor_key") or "").lower().startswith("youtube"):
            ytdlp(["--skip-download", "--write-subs", "--write-auto-subs", "--sub-langs", "en.*,en", "--sub-format", "vtt",
                   "-o", os.path.join(cdir, "sub"), url], check=False)
            subs = glob.glob(os.path.join(cdir, "sub*.vtt"))
            if subs:
                text = vtt_text(subs[0])
                for s in subs:
                    os.remove(s)
        media = os.path.join(cdir, "media.%(ext)s")
        r = ytdlp(["-f", "b[height<=720]/bv*[height<=720]+ba/b", "-o", media, url], check=False)
        got = [p for p in glob.glob(os.path.join(cdir, "media.*")) if not p.endswith(".part")]
        if got:
            mp = got[0]
            dur = ek.video_info(mp)["dur"]
            ref["duration"] = ref.get("duration") or round(dur, 1)
            for k in range(6):
                t = dur * (k + 0.5) / 6
                fp = os.path.join(cdir, f"frame{k + 1}.jpg")
                ek.ffmpeg("-ss", f"{t:.2f}", "-i", mp, "-frames:v", "1", "-vf", "scale=540:-2", fp, check=False)
                if os.path.exists(fp):
                    ref["frames"].append(fp)
            if not text:
                from speech import model
                m, lang = model("fast")
                wav = os.path.join(cdir, "a16k.wav")
                ek.ffmpeg("-i", mp, "-vn", "-ac", "1", "-ar", "16000", wav)
                segs, _ = m.transcribe(wav, word_timestamps=False, language=lang)
                parts = []
                for s in segs:
                    parts.append(f"[{s.start:5.1f}s] {s.text.strip()}")
                text = "\n".join(parts)
                os.remove(wav)
            os.remove(mp)
        ref["transcript"] = text.strip() or "(no speech found - read the on-screen text in the frames)"
        json.dump(ref, open(rj, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    if vdir:
        rd = os.path.join(vdir, "refs")
        os.makedirs(rd, exist_ok=True)
        name = re.sub(r"[^\w-]+", "-", (ref.get("creator") or "ref") + "-" + h)[:60]
        md = os.path.join(rd, f"{name}.md")
        with open(md, "w", encoding="utf-8") as f:
            f.write(f"# {ref.get('title') or 'Reference'}\n\nLink: {ref['url']}\nCreator: {ref.get('creator')}\n"
                    f"Length: {ref.get('duration')} s\n\n## Transcript\n\n{ref['transcript']}\n\n## Frames (read the on-screen text)\n\n")
            for fp in ref["frames"]:
                f.write(f"- {fp}\n")
            f.write("\n## On-screen text\n\n(fill in after looking at the frames)\n")
        ek.say(f"REF: {md}")
    return ref
