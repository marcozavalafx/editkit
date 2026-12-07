# The brand style

The style lives in the client's `Studio/Brand/` folder: `style.md` (who they are, their rules, in words) and `style.json`
(the look in numbers: colours, fonts, captions, framing, levels). Never in Claude's memory: memory belongs to one chat
project, the style file goes with the client's work. The brand page (`Brand/Brand page.html`) shows both; the client
approves it before the first edit.

## 1. Ask for everything in one message

Ask once, in a short friendly list (they can skip anything):
- what they do and how their videos should feel (3 words)
- who the videos are for (their ICP), and who they'd never want to sound like
- famous people, companies, apps or brands their audience knows (used first for examples)
- 2-3 videos they love the look of (links), and 2-3 of their own videos (links or files)
- logo, brand colours, fonts (font files go in `Brand/fonts`)
- the captions they want: **talking captions** (the words as they speak) and **titles** (the hook text at the start,
  labels, the call to action), each with its font (or a video whose captions they like); if they don't care, the default
- **how much should be on screen besides them:** photos and visuals on most lines (something new every 3-5 seconds),
  on some lines, or mostly just them talking. And where photos should come from: real photos of the actual thing
  (web image search, screenshots of the real app or site, YouTube frames), their own photos, or stock. Ask this
  directly: the videos they send don't always show it, and it decides how full every first edit is.
- music they like (files go in `Brand/music`) and any sound-effect site, subscription (Epidemic Sound, Artlist...) or
  folder they already use (otherwise Pixabay)
- how they film: phone or camera (which camera), and **"do you use a LUT or colour preset on your footage?"** (ask it
  this directly: "is your footage flat?" gets a "no" from people who do use one). If it's for one camera only, note which.
- one short raw clip (straight from the camera, before any edit) for the brand page sample frame. A finished reel
  already has captions, graphics and colour baked in.
- Instagram safe-zone guide, if they have their own

## 2. Study what they sent

- **Links and files:** `ek ref <link or file> [...]` gives the transcript, caption and six frames of each (a note in
  `Brand/references/`). Look at the frames
  (on-screen text, caption style, how often the shot changes, where graphics sit). Keep the link + what you learned, not
  the video. If a link is blocked, open it in Claude in Chrome (signed in) or ask for the file.
- **Their own files:** read them where they are; grab one still for the brand page:
  `ek brand-page --frame "<their video>" --at 5`.
- Note for each reference: what to take from it (pacing, caption look, graphic style, music feel) in `style.md`.

## 3. Write the style

- `style.md`: fill every section from their answers. Keep their words. "How I record" always says the last take wins.
- `style.json`: only what differs from the defaults (the engine merges it over `templates/style.json`). Key settings:
  - `colors.accent` / `accent2` / `text` / `box_bg` / `box_border`
  - `fonts.title` (the hook box, titles, CTA) / `caption` (talking captions) / `label` (labels, list items, pills,
    stat labels) / `body`: `{"family": "...", "file": "<file in Brand/fonts>", "weight_range": "400"}` (a font with one
    weight, like Anton, gets `"400"` so it's never shown as a fake bold)
  - `captions`: `y`, `size`, `weight`, `max_words` (1-3), `uppercase`, `box`, `stroke`, `highlight` (empty = no
    coloured words), `anim` ("fade", "pop", or "cut" = no fade in or out), `x0` / `x1` (the left and right edges of
    the caption area, inside the safe zone; `align`, `wrap`), `fix` (misheard words: `{"leaks": "leads"}`)
  - `title`: `style` ("box" = bordered box, "plain"), `sizes`, `reveal` ("words", "pop", "rise", "cut")
  - `framing`: `zoom` (1.0 = whole frame; 1.2 = a bit closer), `zoom_y` (0 keeps the top of the frame = most headroom;
    0.5 = centred). Aim: eyes in the upper third, head fully in frame, never cut off.
  - `grade.lut`: a path in `Brand/luts/` only if they sent a LUT; otherwise none. It goes on all their footage.
    Only if they say it's for one camera (and they also film on another, e.g. a phone), add `grade.lut_when` with
    that camera's maker, e.g. `{"make": "Canon"}`: footage from other cameras then stays as filmed.
  - `safe_zone`: from their guide if they sent one.
  - `voice.cleanup` (free noise reduction, off) and `voice.level` ("none": voice untouched; see docs/SOUND.md), `editing.overlap_ms` (L-cut, 80), `music.peak_db` (-20), `sfx_peak_db` (-14)

## 4. Starter sound effects

**If they use a sound library (Epidemic Sound, Artlist, ...), check for its Claude connector first** (tools for
searching and downloading sound effects). With one: search, pick about 20 that fit, download each into
`Brand/sounds/<library> originals/`, then `ek sound add "<file>" --name <name> --source "Epidemic Sound, id 12345"
--license "Epidemic Sound subscription (client's account)"`. Without a connector, their signed-in browser, one at a
time. Their library replaces Pixabay. `ek sound remove <name>` takes one off the list (the file is kept).

Otherwise (Pixabay), add about 20 sounds that fit their style, once:
- Search in the browser: `https://pixabay.com/sound-effects/search/<word>/` (pop, whoosh, click, swipe, ding, riser,
  boom, typing, camera shutter, notification, cash register, paper, error...). Prefer short, clean, modern sounds;
  match the feel (playful vs serious).
- Add each: `ek sound add <sound page link> --name <name>`. Use these names for the defaults: `whoosh` (titles), `pop`
  (cards, labels, stats, badges), `click` (list items), `swipe` (cross-outs). Add others under their own names.
- Each sound is checked once: silence at the start is trimmed (so it hits on the frame its visual moves) and a hidden
  second hit is reported. If one has a second hit, add it again with `--first-hit` or pick another.
- If Pixabay blocks the page download, open the page in the browser, copy its `cdn.pixabay.com/...mp3` link and pass
  that instead (`--page <page link>` keeps the source in the list). If that fails too, give the client the links to
  download (one click each) into `Brand/sounds/`, then `ek sound add <file> --name <name>`.
- Their own sounds or another site: same command with their files; they come first.

## 5. The brand page

`ek brand-page` builds `Brand/Brand page.html`: a sample frame with captions, title box and the safe zone; colours;
the LUT before and after on the sample frame; sound effects and music with players (embedded, so they play wherever
the page is opened or sent); and the whole `style.md`. Open it for the client (built-in browser, or tell them
where it is), walk them through it in a few lines, apply their changes, rebuild, and wait for a clear approval before
the first edit.

## Music they like but may not hold a licence for

A well-known song (a film score, a chart track) can get a reel muted or blocked on Instagram. Keep it in
`Brand/music/` as "the feel they want", write that in `style.md`, and for each video find a similar track in their
licensed library; use the song itself only if they say so for that video.

## Making a rule

When the client says "make this a rule", or gives a correction they clearly want every time:
1. add one line under **Rules** in `style.md`: the rule, then `Why:` with their reason (their words)
2. change `style.json` too if the rule is a number (caption size, music level...)
3. `ek brand-page` and confirm in one line ("Saved as a rule: ...")

Rules can be listed, changed or removed when asked: edit the same lines.

## Updating the style

Small changes: edit `style.md` / `style.json`, rebuild the brand page. Old videos keep the style they were made with
(their `versions/edit_vN.json` and exported files don't change).
