"""Speech: transcribe the raw footage, find every take of every line, and get exact word times for the edit.

transcribe  every source file -> work/transcript_<key>.json (+ .txt to read)
takes       finds each attempt at each script line (or, with no script, each sentence and its retakes);
            --apply writes the picked takes into edit.json as segments
words       re-transcribes each chosen segment on its own short window -> work/words.json (edit time, numbered,
            used for captions and graphic cues)
"""
import json
import os
import re
from difflib import SequenceMatcher

import ekcore as ek

NUM = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
       "eight": "8", "nine": "9", "ten": "10", "first": "1st", "second": "2nd", "third": "3rd"}


def norm(tok):
    t = re.sub(r"[^\w']", "", tok.lower().replace("’", "'"))
    return NUM.get(t, t)


def model(kind):
    """kind = 'fast' (finding takes, reference reels) or 'accurate' (final word times)."""
    from faster_whisper import WhisperModel
    st = ek.load_style()
    lang = st.get("language", "en")
    size = st.get("whisper", {}).get(kind, "small" if kind == "fast" else "medium")
    name = f"{size}.en" if lang == "en" and size in ("tiny", "base", "small", "medium") else size
    return WhisperModel(name, device="cpu", compute_type="int8"), (None if lang == "auto" else lang)


def audio16k(vdir, key, src):
    out = ek.work(vdir, f"{key}_16k.wav")
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(src):
        ek.ffmpeg("-i", src, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", out)
    return out


def speech_regions(x, sr=16000):
    """Where someone is talking: louder than the room by ~12 dB, gaps under 0.45 s merged."""
    import numpy as np
    env = ek.envelope_db(x, sr, 10, 20)
    if not len(env):
        return []
    floor = np.percentile(env, 10)
    peak = np.percentile(env, 97)
    thr = max(floor + 12, peak - 35)
    on = env > thr
    regions, start = [], None
    for i, v in enumerate(on):
        if v and start is None:
            start = i
        elif not v and start is not None:
            regions.append([start / 100, i / 100])
            start = None
    if start is not None:
        regions.append([start / 100, len(on) / 100])
    merged = []
    for r in regions:
        if merged and r[0] - merged[-1][1] < 0.45:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    dur = len(x) / sr
    return [[max(a - 0.2, 0), min(b + 0.25, dur)] for a, b in merged if b - a > 0.25]


def transcribe(vdir, only=None):
    edit = ek.load_edit(vdir)
    m, lang = model("fast")
    for key, path in edit["sources"].items():
        if only and key not in only:
            continue
        src = ek.resolve_media(path, vdir)
        ek.say(f"transcribing {key}: {src}")
        wav = audio16k(vdir, key, src)
        x = ek.load_audio(wav)
        words = []
        regions = speech_regions(x)
        for a, b in regions:
            # each stretch of talking on its own: Whisper's word times drift over long multi-take recordings
            segs, _ = m.transcribe(x[int(a * 16000):int(b * 16000)], word_timestamps=True, language=lang,
                                   condition_on_previous_text=False, vad_filter=False)
            for s in segs:
                for w in s.words or []:
                    words.append({"w": w.word.strip(), "s": round(a + w.start, 3), "e": round(a + w.end, 3),
                                  "p": round(w.probability, 2)})
        json.dump({"source": src, "words": words, "regions": regions},
                  open(ek.work(vdir, f"transcript_{key}.json"), "w", encoding="utf-8"), indent=0)
        lines = utterances(words)
        with open(ek.work(vdir, f"transcript_{key}.txt"), "w", encoding="utf-8") as f:
            for u in lines:
                f.write(f"[{u[0]['s']:8.2f} - {u[-1]['e']:8.2f}] {' '.join(w['w'] for w in u)}\n")
        ek.say(f"  {len(words)} words, {len(lines)} sentences -> work/transcript_{key}.txt")


def load_transcript(vdir, key):
    p = ek.work(vdir, f"transcript_{key}.json")
    if not os.path.exists(p):
        raise ek.EKError("Transcribe first: ek transcribe <video>.")
    return json.load(open(p, encoding="utf-8"))


def utterances(words, gap=0.55):
    """Sentences: split where the speaker pauses, or ends a sentence and pauses a little."""
    out, cur = [], []
    for w in words:
        if cur:
            pause = w["s"] - cur[-1]["e"]
            if pause > gap or (cur[-1]["w"][-1:] in ".?!" and pause > 0.2):
                out.append(cur)
                cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def chunks(words):
    """Attempts: split at pauses over 0.45 s, at sentence ends, and where the speaker trails off ('...')."""
    out, cur = [], []
    for w in words:
        if cur:
            last = cur[-1]["w"]
            if w["s"] - cur[-1]["e"] > 0.45 or last.endswith(("...", "…")) or (last[-1:] in ".?!" and w["s"] - cur[-1]["e"] > 0.08):
                out.append(cur)
                cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def stutters(ws):
    """Repeated words or restarts inside a take ('the the', 'so we so we')."""
    toks = [norm(w["w"]) for w in ws]
    hits = []
    for i in range(1, len(toks)):
        if toks[i] and toks[i] == toks[i - 1] and toks[i] not in ("that", "had", "very", "really", "no", "yes"):
            hits.append(f"'{ws[i]['w']}' repeated at {ws[i]['s']:.2f}")
        if i >= 3 and toks[i - 1:i + 1] == toks[i - 3:i - 1] and toks[i]:
            hits.append(f"'{ws[i - 1]['w']} {ws[i]['w']}' repeated at {ws[i - 1]['s']:.2f}")
    return hits


def inner_retakes(ws):
    """A restart inside one take ('if you guessed option two, if you guessed option two again...'): keep only the last
    attempt. Returns runs of word indices to keep (one segment each) and the number of restarts removed."""
    toks = [norm(w["w"]) for w in ws]
    keep = list(range(len(ws)))
    cuts = 0
    changed = True
    while changed:
        changed = False
        t = [toks[k] for k in keep]
        for i in range(len(t) - 3):
            for j in range(len(t) - 3, i + 2, -1):
                if t[i:i + 3] == t[j:j + 3] and all(t[i:i + 3]):
                    keep = keep[:i] + keep[j:]
                    cuts += 1
                    changed = True
                    break
            if changed:
                break
    runs = []
    for k in keep:
        if runs and k == runs[-1][-1] + 1:
            runs[-1].append(k)
        else:
            runs.append([k])
    return runs, cuts


def script_lines(text):
    lines = []
    for raw in text.splitlines():
        raw = raw.strip().strip("-*•").strip()
        if not raw or raw.startswith("#") or raw.startswith("[") and raw.endswith("]"):
            continue
        # long paragraphs -> sentences
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"“])", raw) if len(raw.split()) > 22 else [raw]
        lines += [p.strip() for p in parts if norm(p.strip())]
    return lines


def find_line(L, T, words, used):
    """Every place in the transcript tokens T where line tokens L were said (fuzzy), best first."""
    n = len(L)
    cands = []
    heads = set(L[:3])
    for i, t in enumerate(T):
        if t not in heads:
            continue
        best = None
        for extra in range(-max(1, n // 4), max(3, n // 3)):
            j = min(i + n + extra, len(T))
            if j <= i:
                continue
            r = SequenceMatcher(None, L, T[i:j], autojunk=False).ratio()
            if not best or r > best[2] + 1e-6:
                best = (i, j, r)
        if best and best[2] >= 0.5:
            cands.append(best)
    cands.sort(key=lambda c: -c[2])
    picked = []
    for i, j, r in cands:
        if any(i < b and a < j for a, b, _ in picked):
            continue
        picked.append((i, j, r))
    picked.sort()
    out = []
    for i, j, r in picked:
        ws = words[i:j]
        # the take must end on a word of the line (trim stray words picked up at the end)
        while len(ws) > 1 and norm(ws[-1]["w"]) not in L:
            ws = ws[:-1]
        out.append(take_entry(ws, r))
    return out


def take_entry(ws, r):
    runs, cuts = inner_retakes(ws)
    kept = [ws[k] for run in runs for k in run]
    return {"s": ws[0]["s"], "e": ws[-1]["e"], "ratio": round(r, 2), "complete": r >= 0.8,
            "text": " ".join(w["w"] for w in kept), "stutter": stutters(kept),
            "pieces": [[ws[run[0]]["s"], ws[run[-1]]["e"]] for run in runs], "restarts_removed": cuts}


def takes(vdir, apply=False, previews=None):
    edit = ek.load_edit(vdir)
    key = next(iter(edit["sources"]))
    tr = load_transcript(vdir, key)
    words = tr["words"]
    T = [norm(w["w"]) for w in words]
    sp = edit.get("script")
    result = {"source": key, "lines": []}
    if sp:
        text = open(ek.resolve_media(sp, vdir), encoding="utf-8").read()
        lines = script_lines(text)
        Ls = [[norm(t) for t in line.split() if norm(t)] for line in lines]
        ch = chunks(words)
        # candidate spans: 1-3 neighbouring attempts with no long pause between them
        cands = []
        for a in range(len(ch)):
            for b in range(a, min(a + 3, len(ch))):
                if b > a and ch[b][0]["s"] - ch[b - 1][-1]["e"] > 1.0:
                    break
                ws = [w for c in ch[a:b + 1] for w in c]
                runs, _ = inner_retakes(ws)
                toks = [norm(ws[k]["w"]) for run in runs for k in run]
                scores = [SequenceMatcher(None, L, toks, autojunk=False).ratio() for L in Ls]
                best = max(range(len(Ls)), key=lambda n: scores[n])
                if scores[best] >= 0.6:
                    aborted = ws[-1]["w"].endswith(("...", "…", "-"))
                    cands.append((scores[best] - (0.15 if aborted else 0), a, b, best, ws, scores[best], aborted))
        cands.sort(key=lambda c: (-c[0], c[1]))
        used = set()
        per_line = {n: [] for n in range(len(Ls))}
        for adj, a, b, n, ws, r, aborted in cands:
            if any(k in used for k in range(a, b + 1)):
                continue
            used.update(range(a, b + 1))
            e = take_entry(ws, r)
            if aborted:
                e["complete"] = False
            e["complete"] = e["complete"] and r >= 0.85
            per_line[n].append(e)
        for n, line in enumerate(lines):
            ts = sorted(per_line[n], key=lambda t: t["s"])
            complete = [t for t in ts if t["complete"] and not t["stutter"]]
            pick = (complete or [t for t in ts if t["complete"]] or sorted(ts, key=lambda t: t["ratio"])[-1:] or [None])[-1]
            result["lines"].append({"n": n, "text": line, "takes": ts, "pick": ts.index(pick) if pick else None})
    else:
        us = utterances(words)
        keep = []
        for k, u in enumerate(us):
            toks = [norm(w["w"]) for w in u]
            later = us[k + 1:k + 7]
            redo = None
            trailing = u[-1]["w"].endswith("...") or u[-1]["w"].endswith("…")
            for m2 in later:
                t2 = [norm(w["w"]) for w in m2]
                r = SequenceMatcher(None, toks, t2[:len(toks) + 2], autojunk=False).ratio()
                same_start = len(toks) >= 3 and t2[:3] == toks[:3]
                if r >= 0.6 or same_start or (len(toks) <= 4 and t2[:len(toks)] == toks):
                    redo = m2
                    break
            entry = take_entry(u, 1.0)
            if redo:
                entry["retake_of_later"] = f"{redo[0]['s']:.2f}"
            elif trailing or (len(toks) <= 2 and toks[0] in ("okay", "ok", "so", "um", "uh", "alright")):
                entry["retake_of_later"] = "trailing off / filler"
            keep.append(entry)
        n = 0
        for e in keep:
            if "retake_of_later" in e:
                continue
            result["lines"].append({"n": n, "text": e["text"], "takes": [e], "pick": 0})
            n += 1
        result["dropped_retakes"] = [e for e in keep if "retake_of_later" in e]
    json.dump(result, open(ek.work(vdir, "takes.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for ln in result["lines"]:
        ek.say(f"\nLINE {ln['n']}: {ln['text']}")
        if not ln["takes"]:
            ek.say("   (no take found - check the transcript, the line may have been said differently)")
        for k, t in enumerate(ln["takes"]):
            mark = ">>" if k == ln["pick"] else "  "
            flags = ("" if t["complete"] else " [incomplete]") + (f" [stutter: {'; '.join(t['stutter'])}]" if t["stutter"] else "") \
                + (f" [{t['restarts_removed']} restart(s) cut out]" if t.get("restarts_removed") else "")
            ek.say(f" {mark} take {k}: {t['s']:8.2f}-{t['e']:8.2f} match {t['ratio']:.2f}{flags} | {t['text']}")
        if ln["takes"] and not any(t["complete"] and not t["stutter"] for t in ln["takes"]):
            ek.say("   !! no clean, complete take of this line: let the client choose before the first render "
                   "('ek takes <video> --previews')")
    if result.get("dropped_retakes"):
        ek.say(f"\nLeft out ({len(result['dropped_retakes'])}): earlier tries of a line said again later, and fragments:")
        for e in result["dropped_retakes"]:
            ek.say(f"   {e['s']:8.2f} {e['text'][:70]}  ({e['retake_of_later']})")
    if previews is not None:
        take_previews(vdir, result, previews or None)
    if apply:
        segs = []
        for ln in result["lines"]:
            if ln["pick"] is None:
                continue
            t = ln["takes"][ln["pick"]]
            for a, b in t.get("pieces") or [[t["s"], t["e"]]]:
                # small pads only: 'ek tighten' finds the real edges on the waveform, limited by the neighbouring words
                segs.append({"src": key, "start": round(max(a - 0.02, 0), 3), "end": round(b + 0.05, 3),
                             "line": ln["n"], "note": f"take {ln['pick']} of line {ln['n']}"})
        edit["segments"] = segs
        ek.save_edit(vdir, edit)
        ek.say(f"\nwrote {len(segs)} segments into edit.json (rough edges; run 'ek tighten' next)")


def words(vdir):
    """Exact word times in edit time: the edit's own voice is put together exactly as it will play and transcribed in
    one pass, so every word that is heard is there once (none lost at a cut)."""
    import numpy as np
    edit = ek.load_edit(vdir)
    tl, F, total = ek.timeline(edit, vdir)
    m, lang = model("accurate")
    cache = {}
    parts = []
    for item in tl:
        seg = item["seg"]
        n = int(round(float(item["n"] / F) * 16000))
        if seg.get("type", "take") != "take" or seg.get("mute"):
            parts.append(np.zeros(n, np.float32))
            continue
        key = seg.get("src", "A")
        if key not in cache:
            cache[key] = ek.load_audio(audio16k(vdir, key, ek.resolve_media(edit["sources"][key], vdir)))
        a = int(round((float(item["s0"]) + ek.audio_delay(edit, key)) * 16000))
        piece = cache[key][a:a + n].copy()
        if len(piece) < n:
            piece = np.concatenate([piece, np.zeros(n - len(piece), np.float32)])
        parts.append(piece)
    x = np.concatenate(parts) if parts else np.zeros(16000, np.float32)
    ek.say(f"transcribing the edit ({float(total):.0f}s of voice)...")
    segs, _ = m.transcribe(x, word_timestamps=True, language=lang, condition_on_previous_text=False, vad_filter=False)
    bounds = [(float(i["o0"]), float(i["o1"]), i["i"]) for i in tl]
    fixes = word_fixes(edit)
    out, lines_txt = [], []
    shown = 0
    for sg in segs:
        if sg.end - shown >= 20:
            shown = sg.end
            ek.say(f"  {sg.end:.0f}s of {float(total):.0f}s")
        for w in sg.words or []:
            mid = (w.start + w.end) / 2
            if w.end - w.start < 0.08 and w.probability < 0.4:
                continue  # a made-up word in silence (Whisper does this at the very end)
            seg_i = next((k for a, b, k in bounds if a <= mid < b), bounds[-1][2])
            out.append({"w": fix_word(w.word.strip(), fixes), "s": round(w.start, 3), "e": round(w.end, 3), "seg": seg_i})
    for k, w in enumerate(out):
        gap = f"   <- {w['s'] - out[k - 1]['e']:.2f}s pause" if k and w["seg"] == out[k - 1]["seg"] and w["s"] - out[k - 1]["e"] > 0.3 else ""
        rep = "   <- repeated" if k and norm(w["w"]) == norm(out[k - 1]["w"]) else ""
        lines_txt.append(f"w{k:<4} {w['s']:7.2f}-{w['e']:7.2f}  seg{w['seg']:<3} {w['w']}{gap}{rep}")
    json.dump(out, open(ek.work(vdir, "words.json"), "w", encoding="utf-8"), indent=0, ensure_ascii=False)
    open(ek.work(vdir, "words.txt"), "w", encoding="utf-8").write("\n".join(lines_txt) + "\n")
    ek.say(f"{len(out)} words over {float(total):.2f}s -> work/words.txt (cue graphics with @word, e.g. \"at\": \"@ryan\")")


def word_fixes(edit):
    """Misheard words, fixed every time: style.json and edit.json "captions": {"fix": {"leaks": "leads"}}."""
    st = ek.load_style()
    f = dict(st.get("captions", {}).get("fix", {}))
    f.update((edit.get("captions") or {}).get("fix", {}))
    return {norm(k): v for k, v in f.items()}


def fix_word(word, fixes):
    if not fixes:
        return word
    m = re.match(r"^(\W*)(.*?)(\W*)$", word)
    lead, core, trail = m.groups()
    new = fixes.get(norm(core))
    if new is None:
        return word
    if core[:1].isupper() and new[:1].islower():
        new = new[:1].upper() + new[1:]
    return lead + new + trail


def take_previews(vdir, result, only=None):
    """A small phone video of each take of the lines that need the client's choice (no clean complete take, or
    asked for), in checks/takes/, so the client can hear them and pick."""
    edit = ek.load_edit(vdir)
    out_dir = os.path.join(vdir, "checks", "takes")
    os.makedirs(out_dir, exist_ok=True)
    made = []
    for ln in result["lines"]:
        clean = [t for t in ln["takes"] if t["complete"] and not t["stutter"]]
        if only is not None:
            if ln["n"] not in only:
                continue
        elif clean or not ln["takes"]:
            continue
        for k, t in enumerate(ln["takes"]):
            key = result["source"]
            src = ek.resolve_media(edit["sources"][key], vdir)
            a, b = max(t["s"] - 0.3, 0), t["e"] + 0.4
            out = os.path.join(out_dir, f"line {ln['n']:02d} take {k}.mp4")
            ek.ffmpeg("-ss", f"{a:.3f}", "-i", src, "-t", f"{b - a:.3f}", "-vf", "scale=-2:640", "-c:v", "libx264",
                      "-preset", "veryfast", "-crf", "28", "-c:a", "aac", "-b:a", "96k", "-ac", "2", out)
            made.append(f"  line {ln['n']} take {k} ({t['s']:.1f}s): {t['text'][:70]}  -> {out}")
    if made:
        ek.say("TAKE PREVIEWS (show these to the client and let them pick):")
        for m_ in made:
            ek.say(m_)
    else:
        ek.say("every line has a clean complete take; no previews needed")
