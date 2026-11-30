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


def tighten(vdir, max_pause=None, dry=False):
    import numpy as np
    from speech import audio16k, load_transcript
    edit = ek.load_edit(vdir)
    st = ek.load_style()
    max_pause = float(max_pause if max_pause is not None else edit.get("max_pause", st["editing"]["max_pause"]))
    overlap = float(edit.get("overlap_ms", st["editing"].get("overlap_ms", 80))) / 1000
    F = ek.output_fps(edit, vdir)
    cache = {}
    new_segs = []
    report = []
    for idx, seg in enumerate(edit["segments"]):
        if seg.get("type", "take") != "take" or seg.get("locked") or seg.get("mute"):
            new_segs.append(seg)
            continue
        key = seg.get("src", "A")
        if key not in cache:
            x = ek.load_audio(audio16k(vdir, key, ek.resolve_media(edit["sources"][key], vdir)))
            env, floor, pk = levels(x)
            try:
                words = load_transcript(vdir, key)["words"]
            except ek.EKError:
                words = []
            cache[key] = (env, floor, pk, words)
        env, floor, pk, words = cache[key]
        VOICED, LOUD = pk - 20, pk - 30
        SOFT = max(floor + 8, pk - 38)
        TAIL = max(floor + 6, pk - 45)
        SIL = max(floor + 6, pk - 35)
        s, e = seg["start"], seg["end"]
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
            new_segs.append(seg)
            continue
        # start: the first real voice of the line (not a lip smack), anchored near the transcript's first word
        first_i = max(int((first_s - 0.15 - lo) * 1000 / HOP), 0) if inside else 0
        a = first_voice(v, VOICED, after=first_i)
        if a is None:
            a = first_voice(v, VOICED)
        if a is None:
            new_segs.append(seg)
            report.append(f"seg{idx}: no clear speech found, left as is")
            continue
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
        t_old = (s, e)
        out_parts = []
        for pa, pb, pv in pieces:
            ns = lo + pa * HOP / 1000
            ne = lo + pb * HOP / 1000
            f0 = math.floor(ns * F + 1e-6)
            if overlap > 0:
                # L-cut: the picture cuts where the voice ends (at most `overlap` before the fade is over); the
                # fade itself (a soft 's', the end of the word) plays on under the start of the next line
                nv = lo + pv * HOP / 1000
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
        new_segs += out_parts
        lead = (out_parts[0]["start"] - t_old[0]) * 1000
        a_end = out_parts[-1]["end"] + out_parts[-1].get("tail", 0)
        tail = (t_old[1] + seg.get("tail", 0) - a_end) * 1000
        end_lvl = env[min(int(a_end * 1000 / HOP), len(env) - 1)] - floor
        report.append(f"seg{idx}: start {'+' if lead >= 0 else ''}{lead:.0f} ms, end {'-' if tail >= 0 else '+'}{abs(tail):.0f} ms"
                      f" (level at the cut {end_lvl:+.0f} dB over room tone)"
                      + (f", fade overlaps the next line by {out_parts[-1]['tail'] * 1000:.0f} ms" if out_parts[-1].get("tail") else "")
                      + (f", {len(pieces) - 1} pause(s) over {max_pause:.2f}s cut out" if len(pieces) > 1 else ""))
    # lines said back to back in one breath: share one cut point (the quietest moment between them), never overlap
    for k in range(len(new_segs) - 1):
        A, B = new_segs[k], new_segs[k + 1]
        if A.get("type", "take") != "take" or B.get("type", "take") != "take" or A.get("src", "A") != B.get("src", "A"):
            continue
        a_end = A["end"] + A.get("tail", 0)
        if not (A["start"] < B["start"] and B["start"] < a_end + 0.12):
            continue
        A.pop("tail", None)
        env, floor, pk, _ = cache[A.get("src", "A")]
        lo_t, hi_t = min(a_end, B["start"]) - 0.06, max(a_end, B["start"]) + 0.06
        i0, i1 = int(lo_t * 1000 / HOP), int(hi_t * 1000 / HOP)
        cut = (i0 + int(np.argmin(env[i0:i1]))) * HOP / 1000 if i1 > i0 else B["start"]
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
    from speech import audio16k
    cache = {}
    for k in range(len(tl) - 1):
        A, B = tl[k], tl[k + 1]
        if A["seg"].get("type", "take") != "take" or B["seg"].get("type", "take") != "take":
            continue
        out = []
        for item, side in ((A, "end"), (B, "start")):
            key = item["seg"].get("src", "A")
            if key not in cache:
                x = ek.load_audio(audio16k(vdir, key, ek.resolve_media(edit["sources"][key], vdir)))
                cache[key] = levels(x)
            env, floor, pk = cache[key]
            t = float(item["s1"] + item["seg"].get("tail", 0) if side == "end" else item["s0"])
            i = int(t * 1000 / HOP)
            win = env[max(i - 20, 0):i] if side == "end" else env[i:i + 20]
            quiet = sum(1 for x in (win[::-1] if side == "end" else win) if x < floor + 6) * HOP
            out.append(f"{side} {quiet:3d} ms near-silent")
        ek.say(f"cut {k}->{k + 1} at {float(A['o1']):7.2f}s: " + ", ".join(out))
