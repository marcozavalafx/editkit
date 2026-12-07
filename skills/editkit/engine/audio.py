"""Cut edges on the audio itself (the silence rule).

tighten: every take segment gets its start and end set from the waveform, not from Whisper's word times:
  start = the first real voice of the line (50 ms or longer, so a lip smack doesn't count), keeping a soft lead-in
          ("s", "f", "h") of up to 160 ms; a longer soft run into the word is an in-breath and only 40 ms of it stays
  end   = follow the voice as it tapers down after the last word and cut just before it reaches the room's silence,
          so the last word fully finishes (quiet end sounds like "t", "k", "s" kept); a sound that never fades to
          silence within 300 ms is an out-breath and is cut at its quietest point, and voice that starts more than
          0.1 s after the transcript's last word (a breath, a sigh) doesn't extend the line
  pauses inside a segment (silence or a breath, no voice) longer than max_pause are cut out too (the segment is split)
Neighbouring words of the raw recording limit how far an edge may move, so a cut never picks up a word from a
different take. Edges land on whole frames.
"""
import json
import math
import os

import ekcore as ek

HOP = 5  # ms


def levels(x):
    import numpy as np
    env = ek.envelope_db(x, 16000, HOP, 10)
    floor = float(np.percentile(env, 10))
    voiced = env[env > floor + 10]
    pk = float(np.percentile(voiced, 95)) if len(voiced) else floor + 30
    return env, floor, pk


def runs(mask):
    out, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i))
            start = None
    if start is not None:
        out.append((start, len(mask)))
    return out


def lead_in(v, a, soft, floor_i=0, max_ms=160, gap_ms=30, breath_keep_ms=40):
    """From the first voiced frame, walk back over the soft start of the word ('s', 'f', 'h'), allowing dips of up
    to gap_ms (a quiet consonant before the vowel), at most max_ms; then 10 ms of air so nothing is clipped.
    Soft sound that runs straight into the word for longer than max_ms is an in-breath, not a consonant: only
    breath_keep_ms of it is kept."""
    start = a
    i = a - 1
    gap = 0
    ended = False
    while i >= floor_i and (a - i) * HOP <= max_ms:
        if v[i] > soft:
            start = i
            gap = 0
        else:
            gap += HOP
            if gap > gap_ms:
                ended = True
                break
        i -= 1
    if not ended and i >= floor_i:
        # still soft sound just past the limit (a breath has small dips too): it's an in-breath
        look = v[max(i - gap_ms // HOP, floor_i):i + 1]
        if len(look) and (look > soft).any():
            return max(a - breath_keep_ms // HOP, floor_i)
    return max(start - 10 // HOP, floor_i)


def first_voice(v, voiced, min_ms=50, after=0):
    """First run of real voice at least min_ms long (a lip smack or click is shorter)."""
    n = max(min_ms // HOP, 1)
    for r0, r1 in runs(v[after:] > voiced):
        if r1 - r0 >= n:
            return after + r0
    return None


def taper_end(v, b, tail, stop_i=None, reach_ms=300, free_ms=40, look_ms=150):
    """From the last voiced frame, follow the word as it fades and cut just before it reaches the room's silence
    (a final 's', 't', 'k' fades out within reach_ms and is kept whole).
    If the sound never gets down to silence within reach_ms, something else runs on after the word (an out-breath,
    a sigh, movement): then the cut goes at the quietest moment between free_ms and look_ms after the voice."""
    import numpy as np
    stop_i = len(v) - 1 if stop_i is None else min(stop_i, len(v) - 1)
    for i in range(b + 1, min(b + reach_ms // HOP, stop_i) + 1):
        if v[i] <= tail:
            return i
    if b + reach_ms // HOP > stop_i:
        return stop_i  # the window ended first: nothing more to look at
    i0, i1 = b + free_ms // HOP, min(b + look_ms // HOP, stop_i)
    if i1 <= i0:
        return min(b + 1, stop_i)
    return i0 + int(np.argmin(v[i0:i1 + 1]))


def source_levels(edit, vdir, key, cache):
    """Loudness envelope, room floor, speech peak and transcript words of one source (cached)."""
    from speech import audio16k, load_transcript
    if key not in cache:
        x = ek.load_audio(audio16k(vdir, key, ek.resolve_media(edit["sources"][key], vdir)))
        env, floor, pk = levels(x)
        try:
            words = load_transcript(vdir, key)["words"]
        except ek.EKError:
            words = []
        cache[key] = (env, floor, pk, words)
    return cache[key]


def thresholds(floor, pk):
    return {"VOICED": pk - 20, "LOUD": pk - 30, "SOFT": max(floor + 8, pk - 38), "TAIL": max(floor + 6, pk - 45)}


def plan_segment(seg, src, max_pause, overlap, F, d=0.0):
    """Where the waveform puts one segment's edges. src = source_levels(...); d = the source's audio delay (the
    segment's times are picture times; the sound sits d seconds later). Returns (parts, pieces, info) or None."""
    import numpy as np  # noqa: F401
    env, floor, pk, words = src
    T = thresholds(floor, pk)
    VOICED, LOUD, SOFT, TAIL = T["VOICED"], T["LOUD"], T["SOFT"], T["TAIL"]
    s, e = seg["start"] + d, seg["end"] + d   # in sound time from here on
    # neighbours in the raw recording that are not part of this segment
    inside = [w for w in words if s - 0.05 <= (w["s"] + w["e"]) / 2 < e]
    first_s = inside[0]["s"] if inside else s
    last_e = inside[-1]["e"] if inside else e
    prev_e = max([w["e"] for w in words if w["e"] <= first_s - 0.01 and (w["s"] + w["e"]) / 2 < s - 0.05] or [-1])
    next_s = min([w["s"] for w in words if w["s"] >= last_e + 0.01 and (w["s"] + w["e"]) / 2 >= e] or [1e9])
    lo = max(s - 0.25, prev_e + 0.03, 0)
    hi = min(e + 0.35, next_s - 0.03)
    i_lo, i_hi = int(lo * 1000 / HOP), min(int(hi * 1000 / HOP), len(env) - 1)
    v = env[i_lo:i_hi]
    if len(v) < 6:
        return None
    # start: the first real voice of the line (not a lip smack), anchored near the transcript's first word
    first_i = max(int((first_s - 0.15 - lo) * 1000 / HOP), 0) if inside else 0
    a = first_voice(v, VOICED, after=first_i)
    if a is None:
        a = first_voice(v, VOICED)
    if a is None:
        return None
    a = lead_in(v, a, SOFT)
    # end: the last voiced run that belongs to the last word (an out-breath after it does not count),
    # then follow the word's fade down
    last_i = int((last_e + 0.10 - lo) * 1000 / HOP) if inside else len(v)
    voiced = [r for r in runs(v > VOICED) if r[1] - r[0] >= 3 and r[0] <= last_i and r[0] >= a]
    if not voiced:
        voiced = [r for r in runs(v > LOUD) if r[1] - r[0] >= 3 and r[0] >= a]
    b = voiced[-1][1] - 1 if voiced else len(v) - 1
    bv = b + 1  # where the voice itself ends (the fade comes after)
    b = taper_end(v, b, TAIL)
    # pauses inside the line longer than max_pause come out
    pieces = []
    cur_a = a
    # a pause is any stretch with no voice in it (silence or a breath), longer than max_pause
    quiet = [r for r in runs(v[a:b] < VOICED) if (r[1] - r[0]) * HOP / 1000 > max_pause]
    for q0, q1 in quiet:
        q0, q1 = q0 + a, q1 + a
        # end of the first part: follow its fade down (within the pause), stop at an out-breath
        end_i = taper_end(v, max(q0 - 1, a), TAIL, stop_i=q1 - 1)
        start_i = lead_in(v, q1, SOFT, floor_i=end_i + 1)
        pieces.append((cur_a, min(end_i + 1, q1), q0))
        cur_a = max(start_i, end_i + 1)
    pieces.append((cur_a, b, bv))
    out_parts = []
    for pa, pb, pv in pieces:
        ns = lo + pa * HOP / 1000 - d   # back to picture time
        ne = lo + pb * HOP / 1000 - d
        f0 = math.floor(ns * F + 1e-6)
        if overlap > 0:
            # L-cut: the picture cuts where the voice ends (at most `overlap` before the fade is over); the
            # fade itself (a soft 's', the end of the word) plays on under the start of the next line
            nv = lo + pv * HOP / 1000 - d
            f1 = max(round(max(nv, ne - overlap) * F), f0 + 1)
            tail = min(max(ne - f1 / F, 0.0), overlap)
        else:
            f1 = max(round(ne * F), f0 + 1)
            tail = 0.0
        part = dict(seg, start=round(f0 / F + 1e-5, 4), end=round(f1 / F + 1e-5, 4))
        part.pop("tail", None)
        if tail >= 0.01:
            part["tail"] = round(tail, 3)
        out_parts.append(part)
    return out_parts, pieces, {"lo": lo, "floor": floor}


def tighten(vdir, max_pause=None, dry=False):
    import numpy as np
    edit = ek.load_edit(vdir)
    st = ek.load_style()
    max_pause = float(max_pause if max_pause is not None else edit.get("max_pause", st["editing"]["max_pause"]))
    overlap = float(edit.get("overlap_ms", st["editing"].get("overlap_ms", 80))) / 1000
    F = ek.output_fps(edit, vdir)
    cache = {}
    new_segs = []
    report = []
    locked = 0
    for idx, seg in enumerate(edit["segments"]):
        if seg.get("type", "take") != "take" or seg.get("mute"):
            new_segs.append(seg)
            continue
        if seg.get("locked"):
            locked += 1
            new_segs.append(seg)
            continue
        key = seg.get("src", "A")
        d = ek.audio_delay(edit, key)
        src = source_levels(edit, vdir, key, cache)
        res = plan_segment(seg, src, max_pause, overlap, F, d)
        if res is None:
            new_segs.append(seg)
            report.append(f"seg{idx}: no clear speech found, left as is")
            continue
        out_parts, pieces, info = res
        env, floor = src[0], src[1]
        new_segs += out_parts
        lead = (out_parts[0]["start"] - seg["start"]) * 1000
        a_end = out_parts[-1]["end"] + out_parts[-1].get("tail", 0)
        tail = (seg["end"] + seg.get("tail", 0) - a_end) * 1000
        end_lvl = env[min(int((a_end + d) * 1000 / HOP), len(env) - 1)] - floor
        report.append(f"seg{idx}: start {'+' if lead >= 0 else ''}{lead:.0f} ms, end {'-' if tail >= 0 else '+'}{abs(tail):.0f} ms"
                      f" (level at the cut {end_lvl:+.0f} dB over room tone)"
                      + (f", fade overlaps the next line by {out_parts[-1]['tail'] * 1000:.0f} ms" if out_parts[-1].get("tail") else "")
                      + (f", {len(pieces) - 1} pause(s) over {max_pause:.2f}s cut out" if len(pieces) > 1 else ""))
    # lines said back to back in one breath: share one cut point (the quietest moment between them), never overlap
    for k in range(len(new_segs) - 1):
        A, B = new_segs[k], new_segs[k + 1]
        if A.get("type", "take") != "take" or B.get("type", "take") != "take" or A.get("src", "A") != B.get("src", "A"):
            continue
        if A.get("locked") or B.get("locked"):
            continue
        a_end = A["end"] + A.get("tail", 0)
        if not (A["start"] < B["start"] and B["start"] < a_end + 0.12):
            continue
        A.pop("tail", None)
        key = A.get("src", "A")
        d = ek.audio_delay(edit, key)
        env = source_levels(edit, vdir, key, cache)[0]
        lo_t, hi_t = min(a_end, B["start"]) - 0.06 + d, max(a_end, B["start"]) + 0.06 + d
        i0, i1 = int(lo_t * 1000 / HOP), int(hi_t * 1000 / HOP)
        cut = (i0 + int(np.argmin(env[i0:i1]))) * HOP / 1000 - d if i1 > i0 else B["start"]
        f = round(cut * F)
        A["end"] = B["start"] = round(f / F + 1e-5, 4)
        report.append(f"seg{k}/seg{k + 1} were said in one breath: one shared cut at {cut:.2f}s (no overlap)")
    # the fade only overlaps another line of the speaker: not into an inserted clip, not past the end of the video
    for k, A in enumerate(new_segs):
        if "tail" in A and (k == len(new_segs) - 1 or new_segs[k + 1].get("type", "take") != "take"):
            # keep its whole fade in the picture instead (rounded to a frame by the timeline)
            A["end"] = round(A["end"] + A.pop("tail"), 4)
    for r in report:
        ek.say(r)
    if locked:
        ek.say(f"{locked} locked segment(s) left as they are: 'ek check' compares their edges with the waveform")
    if dry:
        return
    json.dump(edit, open(ek.work(vdir, "edit_before_tighten.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    edit["segments"] = new_segs
    ek.save_edit(vdir, edit)
    tl, _, total = ek.timeline(edit, vdir)
    ek.say(f"edit.json updated: {len(new_segs)} segments, {float(total):.2f}s (old plan saved in work/edit_before_tighten.json)")


def gaps(vdir):
    """Check every join: how much near-silence sits on each side of each cut in the finished voice."""
    edit = ek.load_edit(vdir)
    tl, F, total = ek.timeline(edit, vdir)
    cache = {}
    for k in range(len(tl) - 1):
        A, B = tl[k], tl[k + 1]
        if A["seg"].get("type", "take") != "take" or B["seg"].get("type", "take") != "take":
            continue
        out = []
        for item, side in ((A, "end"), (B, "start")):
            key = item["seg"].get("src", "A")
            env, floor, pk, _ = source_levels(edit, vdir, key, cache)
            d = ek.audio_delay(edit, key)
            t = float(item["s1"] + item["seg"].get("tail", 0) if side == "end" else item["s0"]) + d
            i = int(t * 1000 / HOP)
            win = env[max(i - 20, 0):i] if side == "end" else env[i:i + 20]
            quiet = sum(1 for x in (win[::-1] if side == "end" else win) if x < floor + 6) * HOP
            out.append(f"{side} {quiet:3d} ms near-silent")
        ek.say(f"cut {k}->{k + 1} at {float(A['o1']):7.2f}s: " + ", ".join(out))


# ============================================================================================== ek check
def seg_hash(edit):
    import hashlib
    keep = {"segments": edit["segments"], "delay": edit.get("audio_delay"), "vf": edit.get("voice_files")}
    return hashlib.sha1(json.dumps(keep, sort_keys=True).encode()).hexdigest()[:12]


def _voiced_edges(env, T, t0, t1):
    """First and last moment of real voice (vowel energy) between t0 and t1 (sound time), or None."""
    i0, i1 = max(int(t0 * 1000 / HOP), 0), min(int(t1 * 1000 / HOP), len(env))
    if i1 <= i0:
        return None
    on = [r for r in runs(env[i0:i1] > T["VOICED"]) if r[1] - r[0] >= 6]
    if not on:
        return None
    return (i0 + on[0][0]) * HOP / 1000, (i0 + on[-1][1]) * HOP / 1000


def _fragment(env, T, t0, t1, at_start=True, max_len=0.30, min_gap=0.12):
    """A short separate burst of voice at the very start (or end) of a stretch: a syllable from another attempt, a
    click, a word that was started and dropped. Returns (length, gap) or None."""
    i0, i1 = max(int(t0 * 1000 / HOP), 0), min(int(t1 * 1000 / HOP), len(env))
    if i1 - i0 < 10:
        return None
    on = [r for r in runs(env[i0:i1] > T["VOICED"]) if r[1] - r[0] >= 4]
    # merge dips shorter than 40 ms (inside one word)
    merged = []
    for r in on:
        if merged and (r[0] - merged[-1][1]) * HOP < 40:
            merged[-1] = (merged[-1][0], r[1])
        else:
            merged.append(r)
    if len(merged) < 2:
        return None
    if at_start:
        first, nxt = merged[0], merged[1]
        ln, gap = (first[1] - first[0]) * HOP / 1000, (nxt[0] - first[1]) * HOP / 1000
    else:
        first, nxt = merged[-1], merged[-2]
        ln, gap = (first[1] - first[0]) * HOP / 1000, (first[0] - nxt[1]) * HOP / 1000
    return (ln, gap) if ln <= max_len and gap >= min_gap else None


def check(vdir, hear=True):
    """Every cut, checked the way a viewer sees and hears it. Flags (each worth a look and a listen before sending):
    - a short separate sound at the very start or end of a line: a syllable from another attempt, a dropped word
      (found on the waveform: the transcript's word times can be off by a few tenths, so they aren't trusted here)
    - a pause you would hear between lines (a soft ending plus a soft start add up even when no part is silent)
    - a segment so short it reads as a flash
    - hand-placed (locked) segments with silence or a breath left at an edge (tighten doesn't touch them)
    With listening on, it also transcribes the sound across every cut into work/joins.txt and flags a doubled word."""
    import numpy as np
    from speech import audio16k, norm
    edit = ek.load_edit(vdir)
    st = ek.load_style()
    tl, F, total = ek.timeline(edit, vdir)
    max_pause = float(edit.get("max_pause", st["editing"]["max_pause"]))
    overlap = float(edit.get("overlap_ms", st["editing"].get("overlap_ms", 80))) / 1000
    cache, raw = {}, {}
    flags, joins = [], []
    m = lang = None
    if hear:
        from speech import model
        ek.say("listening across every cut...")
        m, lang = model("fast")

    def pcm(key):
        if key not in raw:
            raw[key] = ek.load_audio(audio16k(vdir, key, ek.resolve_media(edit["sources"][key], vdir)))
        return raw[key]

    for it in tl:
        k, seg = it["i"], it["seg"]
        if seg.get("type", "take") != "take" or seg.get("mute"):
            continue
        key = seg.get("src", "A")
        d = ek.audio_delay(edit, key)
        src = source_levels(edit, vdir, key, cache)
        env, floor, pk, _ = src
        T = thresholds(floor, pk)
        a0, a1 = float(it["s0"]) + d, float(it["s1"]) + seg.get("tail", 0) + d
        dur = float(it["o1"] - it["o0"])
        n = int(it["n"])
        if dur < 0.5:
            flags.append(f"seg{k} at {float(it['o0']):.2f}s: only {n} frames on screen, it will read as a flash. "
                         f"Join it to its neighbour or drop it.")
        voice = _voiced_edges(env, T, a0, a1)
        if voice is None:
            continue  # no speech in it (a silent reaction): nothing to check by ear
        fr = _fragment(env, T, a0, min(a0 + 0.9, a1), True)
        if fr:
            flags.append(f"seg{k} at {float(it['o0']):.2f}s: a separate {fr[0] * 1000:.0f} ms sound at the start, then "
                         f"{fr[1] * 1000:.0f} ms of no voice before the line: likely a syllable from another attempt "
                         f"(or a click). Start the segment after it.")
        fr = _fragment(env, T, max(a1 - 0.9, a0), a1, False)
        if fr:
            flags.append(f"seg{k} at {float(it['o1']):.2f}s: a separate {fr[0] * 1000:.0f} ms sound at the end, after "
                         f"{fr[1] * 1000:.0f} ms of no voice: likely the start of the next attempt. End the segment before it.")
        if seg.get("locked"):
            lead = voice[0] - a0
            trail = a1 - voice[1]
            if 0.15 < lead < 0.8:
                flags.append(f"seg{k} (placed by hand) at {float(it['o0']):.2f}s: {lead:.2f}s before the voice starts "
                             f"(silence or a breath at the start)")
            if 0.25 < trail < 0.8 and not seg.get("tail"):
                flags.append(f"seg{k} (placed by hand) at {float(it['o1']):.2f}s: {trail:.2f}s after the voice ends "
                             f"(silence or a breath at the end)")
    # joins: a pause the ear hears, and what is said across the cut
    for A, B in zip(tl, tl[1:]):
        if A["seg"].get("type", "take") != "take" or B["seg"].get("type", "take") != "take":
            continue
        if A["seg"].get("mute") or B["seg"].get("mute"):
            continue
        ka, kb = A["seg"].get("src", "A"), B["seg"].get("src", "A")
        da, db = ek.audio_delay(edit, ka), ek.audio_delay(edit, kb)
        ea, eb = source_levels(edit, vdir, ka, cache), source_levels(edit, vdir, kb, cache)
        a_end = float(A["s1"]) + A["seg"].get("tail", 0) + da
        b_start = float(B["s0"]) + db
        va = _voiced_edges(ea[0], thresholds(ea[1], ea[2]), max(a_end - 1.5, float(A["s0"]) + da), a_end)
        vb = _voiced_edges(eb[0], thresholds(eb[1], eb[2]), b_start, min(b_start + 1.5, float(B["s1"]) + db))
        if va and vb:
            gap = (a_end - A["seg"].get("tail", 0) - va[1]) + (vb[0] - b_start)
            if gap > 0.30:
                flags.append(f"cut seg{A['i']}->seg{B['i']} at {float(A['o1']):.2f}s: {gap:.2f}s between the voice of one "
                             f"line and the next; it can sound like a pause. Listen there.")
        if hear and va and vb:
            xa, xb = pcm(ka), pcm(kb)
            left = xa[int(max(a_end - 1.6, float(A["s0"]) + da) * 16000):int(a_end * 16000)]
            right = xb[int(b_start * 16000):int(min(b_start + 1.6, float(B["s1"]) + db) * 16000)]
            x = np.ascontiguousarray(np.concatenate([left, right]), dtype=np.float32)
            cut_t = len(left) / 16000
            segs, _ = m.transcribe(x, language=lang, word_timestamps=True, condition_on_previous_text=False, vad_filter=False)
            ws = [w for sg in segs for w in (sg.words or []) if norm(w.word)]
            before = [w.word.strip() for w in ws if (w.start + w.end) / 2 < cut_t]
            after = [w.word.strip() for w in ws if (w.start + w.end) / 2 >= cut_t]
            joins.append(f"cut seg{A['i']}->seg{B['i']} at {float(A['o1']):7.2f}s: ...{' '.join(before[-5:])} | "
                         f"{' '.join(after[:5])}...")
            if before and after and norm(before[-1]) == norm(after[0]) and len(norm(after[0])) > 1:
                flags.append(f"cut seg{A['i']}->seg{B['i']} at {float(A['o1']):.2f}s: '{after[0]}' is heard on both sides "
                             f"of the cut (a doubled word?). Listen there.")
    if joins:
        open(ek.work(vdir, "joins.txt"), "w", encoding="utf-8").write("\n".join(joins) + "\n")
    json.dump({"hash": seg_hash(edit), "flags": flags, "heard": hear}, open(ek.work(vdir, "check.json"), "w"), indent=1)
    for f in flags:
        ek.say("FLAG " + f)
    ek.say(f"{len(flags)} thing(s) to look at and listen to" if flags else "every cut looks and sounds clean")
    if joins:
        ek.say("what is heard across each cut: work/joins.txt (read it: a doubled, missing or stray word means a bad cut)")
