"""EditKit engine. Run with EditKit's own Python (the launcher ~/.editkit/ek does that for you).

  ek doctor                         check the setup (prints READY)
  ek studio <path>                  create / move the Studio folder
  ek autoupdate                     turn on Claude's auto-update for EditKit (setup does this)
  ek new "<title>" <video> [<video> ...] [--script file.txt | --script-text "..."]
                                    a new video folder (raw files are read where they are, never copied)
  ek transcribe <video>             transcribe the raw footage
  ek takes <video> [--apply] [--previews [N ...]]
                                    find every take of every line; --apply puts the picked takes into edit.json;
                                    --previews makes a short video of each take of lines that need the client's choice
  ek tighten <video> [--max-pause 0.35] [--dry]
                                    set every cut on the waveform (the silence rule)
  ek check <video> [--quick]        listen to every cut: leftover syllables, clipped words, audible pauses, flashes,
                                    hand-placed cuts off the waveform (--quick: no listening)
  ek gaps <video>                   how much silence is left at each cut
  ek words <video>                  exact word times in edit time (cues w0, w1, ... for graphics)
  ek base <video> [--force]         render the cut picture + cleaned voice
  ek gfx <video> [--build-only]     build (and render) captions + graphics
  ek finish <video> [--note "..."]  final mix -> Exported/<title> vN.mp4 + phone preview + check sheet
  ek frames <video> <time> [...] [--version N]   contact sheet of moments from an exported version
  ek sound add <pixabay page | link | file> --name <name> [--first-hit] [--peak -14] [--source "..."] [--license "..."]
  ek sound list
  ek sound remove <name>            takes it off the list (the file moves to Brand/sounds/removed, nothing deleted)
  ek voice export <video> [--src A] [--used]    the voice as a WAV for an outside enhancer
  ek voice use <video> <file> [--src A]         use the enhancer's file from now on (lined up automatically)
  ek clip <link> --video <video> [--from 0] [--dur 10] [--name x]   download part of a reel into the video's clips/
  ek ref <link | file> [...] [--video <video>]   transcript + frames of a reference reel
  ek disk [--min-gb 20] [--remove <file> ...]    free space; lists working files that could go (asks first)
  ek brand-page [--frame <video> --at <seconds>] build Studio/Brand/Brand page.html
  ek info <video>                   the edit at a glance (segments, length, graphics)
<video> is a video folder name in Studio/Videos (or part of it), or a full path.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ekcore as ek  # noqa: E402


def info(vdir):
    edit = ek.load_edit(vdir)
    tl, F, total = ek.timeline(edit, vdir)
    ek.say(f"{edit.get('title')}  ({float(total):.2f}s, {len(tl)} segments, {float(F):.3f} fps)")
    for it in tl:
        s = it["seg"]
        what = (f"{s.get('src', 'A')} {float(it['s0']):8.2f}-{float(it['s1']):8.2f}" if s.get("type", "take") == "take"
                else f"clip {os.path.basename(s['file'])} from {s.get('in', 0)}")
        ek.say(f"  seg{it['i']:<3} {float(it['o0']):7.2f}-{float(it['o1']):7.2f}  {what}  {s.get('note', '')}")
    ek.say(f"graphics: {len(edit.get('graphics', []))}, extra sounds: {len(edit.get('sfx', []))}, music: {edit.get('music')}")


def main():
    ap = argparse.ArgumentParser(prog="ek", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    sub.add_parser("autoupdate")
    p = sub.add_parser("studio"); p.add_argument("path")
    p = sub.add_parser("new"); p.add_argument("title"); p.add_argument("sources", nargs="+")
    p.add_argument("--script"); p.add_argument("--script-text"); p.add_argument("--date")
    for name in ("transcribe", "words", "gaps", "info"):
        p = sub.add_parser(name); p.add_argument("video")
    p = sub.add_parser("check"); p.add_argument("video"); p.add_argument("--quick", action="store_true")
    p = sub.add_parser("takes"); p.add_argument("video"); p.add_argument("--apply", action="store_true")
    p.add_argument("--previews", nargs="*", type=int)
    p = sub.add_parser("voice"); vs = p.add_subparsers(dest="sub", required=True)
    q = vs.add_parser("export"); q.add_argument("video"); q.add_argument("--src", default="A"); q.add_argument("--used", action="store_true")
    q = vs.add_parser("use"); q.add_argument("video"); q.add_argument("file"); q.add_argument("--src", default="A")
    p = sub.add_parser("clip"); p.add_argument("link"); p.add_argument("--video", required=True)
    p.add_argument("--from", dest="start", type=float, default=0.0); p.add_argument("--dur", type=float); p.add_argument("--name")
    p = sub.add_parser("tighten"); p.add_argument("video"); p.add_argument("--max-pause", type=float); p.add_argument("--dry", action="store_true")
    p = sub.add_parser("base"); p.add_argument("video"); p.add_argument("--force", action="store_true")
    p = sub.add_parser("gfx"); p.add_argument("video"); p.add_argument("--build-only", action="store_true"); p.add_argument("--force", action="store_true")
    p = sub.add_parser("finish"); p.add_argument("video"); p.add_argument("--note")
    p = sub.add_parser("frames"); p.add_argument("video"); p.add_argument("times", nargs="+"); p.add_argument("--version", type=int)
    p = sub.add_parser("sound"); ss = p.add_subparsers(dest="sub", required=True)
    q = ss.add_parser("add"); q.add_argument("src"); q.add_argument("--name", required=True); q.add_argument("--page")
    q.add_argument("--first-hit", action="store_true"); q.add_argument("--peak", type=float); q.add_argument("--license")
    q.add_argument("--source")
    ss.add_parser("list")
    q = ss.add_parser("remove"); q.add_argument("name")
    p = sub.add_parser("ref"); p.add_argument("links", nargs="+"); p.add_argument("--video")
    p = sub.add_parser("disk"); p.add_argument("--min-gb", type=float); p.add_argument("--remove", nargs="+")
    p = sub.add_parser("brand-page"); p.add_argument("--frame"); p.add_argument("--at", type=float)
    a = ap.parse_args()

    if a.cmd == "doctor":
        import studio
        sys.exit(0 if studio.doctor() else 1)
    if a.cmd == "autoupdate":
        import studio
        return studio.autoupdate()
    if a.cmd == "studio":
        import studio
        return studio.init_studio(a.path)
    if a.cmd == "new":
        import studio
        return studio.new_video(a.title, a.sources, a.script or a.script_text, a.date)
    if a.cmd == "sound":
        import sounds
        if a.sub == "add":
            return sounds.add(a.src, a.name, a.page, a.first_hit, a.peak, a.license, a.source)
        return sounds.remove(a.name) if a.sub == "remove" else sounds.listing()
    if a.cmd == "ref":
        import refs
        vdir = ek.video_dir(a.video) if a.video else None
        for link in a.links:
            refs.process(link, vdir)
        return
    if a.cmd == "clip":
        import refs
        return refs.clip(a.link, ek.video_dir(a.video), a.start, a.dur, a.name)
    if a.cmd == "disk":
        import studio
        return studio.disk(a.min_gb, a.remove)
    if a.cmd == "brand-page":
        import studio
        return studio.brand_page(a.frame, a.at)
    vdir = ek.video_dir(a.video)
    if a.cmd == "info":
        return info(vdir)
    if a.cmd == "transcribe":
        import speech
        return speech.transcribe(vdir)
    if a.cmd == "takes":
        import speech
        return speech.takes(vdir, a.apply, a.previews)
    if a.cmd == "words":
        import speech
        return speech.words(vdir)
    if a.cmd == "tighten":
        import audio
        return audio.tighten(vdir, a.max_pause, a.dry)
    if a.cmd == "check":
        import audio
        return audio.check(vdir, hear=not a.quick)
    if a.cmd == "voice":
        import voice
        return voice.export(vdir, a.src, a.used) if a.sub == "export" else voice.use(vdir, a.file, a.src)
    if a.cmd == "gaps":
        import audio
        return audio.gaps(vdir)
    if a.cmd == "base":
        import render
        return render.base(vdir, a.force)
    if a.cmd == "gfx":
        import gfx
        return gfx.build(vdir) if a.build_only else gfx.render(vdir, a.force)
    if a.cmd == "finish":
        import finish
        return finish.finish(vdir, a.note)
    if a.cmd == "frames":
        import finish
        return finish.frames(vdir, a.times, a.version)


if __name__ == "__main__":
    ek.main_guard(main)
