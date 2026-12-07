# Editing a video

`ek` below means `~/.editkit/ek` (Windows: `%USERPROFILE%\.editkit\ek.cmd`). Long steps (transcribe, base, gfx,
finish) can take minutes: run them in the background with a log, tell the client what's happening in plain words, and
don't poll more than you need to.

## 0. Before anything

- Read `Brand/style.md` and `Brand/style.json`. If the style is still the empty template, build it first (`docs/STYLE.md`).
- `ek disk`: if it says LOW, show the client the list it prints and ask before removing anything.

## 1. Take everything in

The client sends (in any order): the raw footage (dropped in, or a path such as a camera card), the script (text, a
Google Doc / Notion page, or none), an inspiration or reference link, and notes.
- **Footage is read where it is. Never copy it.** If a file is on a card or in Downloads, it must stay there until the
  video is finished (say so once).
- **Script comments:** if the script is a Google Doc or Notion page, read its comments (Claude in Chrome or the
  connector). Each comment that asks for a visual goes on its line.
- **Reference / original video links:** `ek ref <link> --video "<video>"` (transcript + frames, see `docs/RESEARCH.md`).

## 2. Create the video

`ek new "<short title>" "<raw file>" ["<second raw file>" ...] --script "<script.txt>"` (or `--script-text "..."`; for a
doc, save its text as `script.txt` in the video folder). It prints the folder and each file's size, frame rate and
whether it's phone HDR (converted automatically).

## 3. Transcribe and find the takes

1. `ek transcribe "<video>"`: transcribes everything (about half the raw file's length in time). Read
   `work/transcript_A.txt` to get a feel for the recording.
2. `ek takes "<video>"`: lists every take of every script line, marks the pick (>>), and flags incomplete takes,
   stutters and restarts that were cut out.
   - **Rule:** the LAST complete take of each line; if it has a mistake, fall back one take at a time.
   - Restarts inside a take ("if you guessed option two, if you guessed option two again...") keep only the last try.
   - **No script:** each sentence is listed once with earlier retakes and fragments left out (also listed). Put the
     sentences in the order that makes the most sense: hook first, best takes, no repeats. Tell the client the order.
   - Lines the client changed while filming (a new ending, a better wording) win over the script.
   - **"!! no clean, complete take"** under a line (every attempt restarts, or two lines were run together): don't
     guess. `ek takes "<video>" --previews` makes a small video of each take of those lines in `checks/takes/`. Send
     them to the client with one plain line each ("take 1: stops after 'instantly'; take 2: ..."), say where you'd
     cut, and let them choose before the first render. Lines said in one breath can't be judged one line at a time:
     offer the take that runs them together too.
   - **Silent takes** (a reaction, a smile before talking) aren't in the transcript. If the client wants them, find
     them by looking at frames of the gaps (`ek frames`), and add them as segments by hand.
3. `ek takes "<video>" --apply` writes the picks into `edit.json`. Then fix anything by editing `edit.json` directly
   (Edit/Write tools, never a shell JSON round-trip): change a segment's `start`/`end`, reorder, delete, add.

## 4. Cut on the waveform (the silence rule)

`ek tighten "<video>"` sets every segment's start and end on the audio:
- the start is the first real voice (a lip smack doesn't count) plus the soft beginning of the word ("s", "f", "h",
  up to 160 ms); an in-breath running into the word is cut down to 40 ms
- the end follows the voice as it tapers after the last word and cuts just before it reaches the room's silence; if
  the sound never gets to silence within 300 ms (an out-breath, a sigh, movement), it cuts at the quietest point
  right after the word instead
- pauses inside a line (silence or a breath, no voice) longer than `max_pause` (0.35 s by default) are cut out
- lines said back to back in one breath share one cut (no overlap, nothing repeated)
- **L-cut:** the picture cuts where the voice ends, and the fade of the last word (a soft "s", the end of the word)
  plays on under the first frames of the next line, at most `overlap_ms` (80 ms by default, about 2 frames; set
  `"editing": {"overlap_ms": 0}` to turn it off). It is stored as `"tail"` on the segment. Not used into an
  inserted clip or at the very end of the video, where the whole fade stays in the picture.

It reports each change; "level at the cut" much above room tone is normal mid-sentence, but at the end of a line it
means check that segment.

**Segments you place by hand** (`"locked": true`, so tighten leaves them alone): put each edge on the waveform, not on
the transcript. Whisper's word times can be off by 0.2-0.4 s, and a word it lists can really be a leftover syllable
of a different attempt. Before trusting a hand cut, transcribe a short piece starting exactly there on its own.

## 4b. Check every cut: `ek check "<video>"` (always, before every delivery)

It looks at every cut the way a viewer sees and hears it (about a minute):
- **a separate short sound at the start or end of a line**: a syllable from another attempt, a dropped word. Move
  the edge past it.
- **a pause you'd hear** between two lines (a soft ending plus a soft start add up, even with no silent frame)
- **a flash**: a segment under 0.5 s on screen (reads as a glitch). Join or drop it; never keep a 3-frame segment
  to fix the sound. Fix the sound with a different take instead.
- **hand-placed edges** with silence or a breath left in
- `work/joins.txt`: what is heard across each cut, e.g. `...grabs you instantly | then he hits you...`. Read every
  line: a doubled word, a missing word or a stray syllable means a bad cut.
`ek finish` reminds you if the cut changed since the last check. `ek gaps` (near-silence at each cut) still exists.

**One-sided audio:** many cameras record the mic on one channel only. The render checks every source and clip, and
when one side is 20 dB or more quieter it puts the live side on both (it prints "voice is only on the right
channel"). Nothing to do by hand.

**Voice a little late (lips and sound out of sync):** a wireless mic is often about a frame behind the picture. If the
client says the sound is out of sync, compare lip movement with the sound on a few hard consonants ("p", "b") in the
raw file. Then set `"audio_delay": {"A": 0.042}` in edit.json (seconds the sound is late; negative if early). Every
step (cuts, words, the render) uses it. Run `tighten` once per new set of segments: it starts from the current edges (to redo it, restore
`work/edit_before_tighten.json`).

**One-sided audio:** many cameras record the mic on one channel only. The render checks every source and clip, and
when one side is 20 dB or more quieter it puts the live side on both (it prints "voice is only on the right
channel"). Nothing to do by hand. Run `tighten` once per new set of segments: it starts from the current edges (to redo it, restore
`work/edit_before_tighten.json`).

## 5. Word times

`ek words "<video>"` transcribes the edit exactly as it will play and writes `work/words.txt`: every word with its
time in the edit. These time the captions and graphics. Check it reads like the script: a missing or doubled word
means a cut is wrong.

**Cue graphics by the words, not by numbers:** `"at": "@ryan"` (the first time "Ryan" is said), `"@famous_influencer"`
(a phrase), `"@ryan.2"` (the second time), `"@city:e"` (where it ends), `+0.1` offsets. They stay right when the cut
changes. Give segments an `"id"` ("hook2") and cue them with `#hook2` / `#hook2:e`. Word numbers (`w12`) and segment
numbers (`seg3`) shift whenever words or segments change: use them only for a quick test.

**A misheard word in the captions** ("leaks" for "leads", a name): add it to `"captions": {"fix": {"leaks": "leads"}}`
in edit.json (or style.json for every video). It survives every re-run of `ek words`.

## 6. Visuals, sound, music

Plan visuals line by line (`docs/GRAPHICS.md`): for each line ask why it matters to the viewer, and add a visual only
where it makes the point clearer. Put them in `edit.json` under `"graphics"`.

**How many:** the first edit has photos or visuals on most lines, something new on screen every 3-5 seconds (titles
and captions don't count), above all wherever a line names a real thing (a person, a brand, an app, a place, a
number). Don't ask the client about it, and don't hold back because their reference videos are sparse: they should
never have to ask for photos, and a first edit with only titles and captions is not done. Show fewer only if the
client has said so (a rule in `Brand/style.md`). When a line has nothing to show, a different framing
of the speaker counts as the change. Get the photos (`docs/GRAPHICS.md`, "Finding photos") before writing the graphics. Extra sounds go in `"sfx"`, music in
`"music"` (`docs/SOUND.md`). Captions are automatic from the words; settings in `"captions"`.

## 7. Render and check

`ek finish "<video>" --note "<what this version is>"`. It renders only what changed (the base picture, the graphics
layer), mixes everything and writes `Exported/<title> vN.mp4`, its phone preview, and `checks/sheet_vN.jpg`.
Before sending:
- **Look at the check sheet:** a frame just after each graphic appears and just before a long one ends, every moment two
  things overlap, and every FLASH, with Instagram's covered areas in red. No text in the red, nothing on the face, one
  thing to look at at a time. A graphic on screen for a long time (the speaker moves) needs more than one look:
  `ek frames` at its start, middle and end.
- **FLASH lines** (a shot only 1-3 frames long in the export): fix every one. Usually a graphic or photo should start
  exactly on the cut (`#id` or `seg` cue), or a segment is too short.
- **OVERLAP lines** (printed by the graphics step): two graphics, or a graphic and the captions, in the same place at
  the same time. Move one, end one earlier, or hide the captions there.
- **"GRAPHICS MAY BE OUT OF TIME"**: the export doesn't match the graphics layer. Re-run `ek finish` and look again.
- **Loudness** is printed: around -14 LUFS, peak no higher than -3 dB.
- `ek frames "<video>" w12 31.5 seg7` for any other moment you want to see.
Then deliver (`docs/DELIVERY.md`).

## Revisions

Change `edit.json` (or the style), then `ek finish` again. Only what changed re-renders:
- graphics, captions, sounds, music only: the base picture is reused (fast)
- a segment's start/end/order/zoom: only those pieces re-render
- re-run `ek words` and `ek check` after any change to segments (cues by `@word` and `#id` stay right; any `w12` or
  `seg3` cue must be checked: numbers shift when words or segments are added or removed)
- an outside voice enhancer (`ek voice use`, `docs/SOUND.md`) keeps working after any change to the cut
Check the changed moments with `ek frames`, then send the new version with a plain list of what changed.
If a raw file has disappeared since the last version (card removed, Downloads cleared), say so and ask for it before
changing anything that needs it.

## The edit plan (`edit.json`)

```json
{
  "title": "Morning routine",
  "sources": {"A": "D:/CLIP/C0001.MP4"},
  "script": "script.txt",
  "segments": [
    {"src": "A", "start": 12.34, "end": 15.80, "line": 0, "note": "take 3 of line 0"},
    {"src": "A", "start": 40.10, "end": 42.00, "zoom": 1.25, "zoom_y": 0.3},
    {"type": "clip", "file": "D:/clips/reaction.mp4", "in": 3.2, "dur": 1.5, "audio": true, "fit": "cover"}
  ],
  "framing": {"zoom": 1.0, "zoom_y": 0.35},
  "graphics": [ ... ],
  "sfx": [{"name": "ding", "at": "w40"}],
  "captions": {"highlight": ["million"], "skip": [["w50", "w58e"]], "off_from": "w90"},
  "music": {"file": "Brand/music/track.mp3", "start": 18.0, "peak_db": -20},
  "max_pause": 0.35
}
```
- A segment can override `zoom`, `zoom_x`, `zoom_y` (a closer shot on one line: zoom 1.2-1.5, head fully in frame),
  `mute` (picture only), `locked` (tighten leaves it alone), `id` (a name for cues: `#hook2`).
- `"audio_delay": {"A": 0.042}`: the sound of source A is that many seconds late (a wireless mic).
- `"voice_files": {"A": "voice_A_processed.wav"}`: set by `ek voice use` (an outside enhancer's version of the voice).
- `"lut": {"A": "Brand/luts/x.cube", "B": null}`: a LUT per source for this video (overrides the style).
- `"type": "clip"` inserts another video full screen with its own sound (a reaction, an example playing out loud); the
  voice is silent there and the music drops out under it. `fit`: `cover` (fill) or `contain` (whole clip on a blurred copy).
- Times anywhere: seconds, or cues `@word` / `@two_words` (`.2` = the 2nd time, `:e` = where it ends), `#id` / `#id:e`
  (a segment), `w12` / `w12e`, `seg3` / `seg3e`, `end`, with offsets like `@ryan+0.1`.
