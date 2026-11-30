# Sound: voice, sound effects, music

## Voice

By default the voice is left exactly as recorded and only set to its loudness target (`cleanup` off, `level`
"none"): on a decent recording it sounds better than the free processing does. Turn the options below on only when a
recording needs it (a noisy room, a very uneven delivery) or the client asks.

Settings in `style.json` `"voice"` (one video can override them with a `"voice"` block in its edit.json):
- `cleanup`: free noise reduction (rumble cut + FFmpeg's `afftdn`). It can make a clean recording sound watery, so
  only use it when the room is noisy. `denoise` (0-20, default 10) sets how strong.
- `level`: "even" (compressor + auto-volume, every word at the same loudness), "gentle" (lighter), or "none" (the
  voice as recorded).
- `target_lufs` (-16): the voice is always set to this loudness, whatever the settings above.
Clips inserted with their own sound are matched to the voice's loudness. A mic recorded on one side only is put on
both sides automatically.

## Sound effects

- They live in `Brand/sounds/` with `sounds.json` (name, file, where it came from, licence). Pixabay is the main source
  unless the client uses their own site or folder (theirs come first). See `docs/STYLE.md` for the starter set.
- Add one: `ek sound add <Pixabay sound page | direct link | file> --name <name>`. It trims silence at the start and
  warns about a hidden second hit (`--first-hit` keeps only the first). `ek sound list` shows them all.
- Each sound is placed so its loudest moment lands on its cue: a pop starts on the frame the card appears, a whoosh
  swells into the moment a title lands. (`"align": "start"` on a cue starts it exactly there instead.)
- Every graphic plays its type's default sound (`style.json` `"sfx_defaults"`; `"sfx": null` on a graphic for none,
  `"sfx": "<name>"` for another). Extra sounds: `edit.json` `"sfx": [{"name": "ding", "at": "w40", "gain_db": -2}]`.
- Level: each sound peaks at `sfx_peak_db` (-14 dB), well under the voice; a sound's own `target_peak_db` in
  `sounds.json` overrides it; `gain_db` on a cue nudges one use.
- Match the mood: soft ticks for small reveals, a whoosh for titles, a boom and a beat of silence for a dramatic line.
  Don't stack two sounds on the same move.

## Music

- Only the client's own tracks or ones they have the right to use (`Brand/music/`, or a path). Never download
  copyrighted music. No music unless the client wants it (style or per video).
- `edit.json`: `"music": {"file": "Brand/music/track.mp3", "start": 18.0, "peak_db": -20}`: `start` is where in the
  track to begin (skip a slow intro), `peak_db` defaults to -20 (well under the voice), `fade_out` (0.6 s),
  `silent: [["w40", "w52e"]]` drops it out for a moment (a key line landing).
- It is levelled so quiet and loud parts of the track sit at one level, drops out under inserted clips that play
  their own sound, and fades at the end.

## Final mix

Voice + clip sound + sound effects + music, then a limiter so the final peak never passes -3 dB. `ek finish` prints
the loudness (aim about -14 LUFS).
