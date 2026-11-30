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
- the captions they want (or a video whose captions they like); if they don't care, the default
- music they like (files go in `Brand/music`; their own licensed tracks only) and any sound-effect site or folder they
  already use (otherwise Pixabay)
- how they film: phone or camera, and whether the footage is flat/grey and needs their LUT (only if they have one)
- Instagram safe-zone guide, if they have their own

## 2. Study what they sent

- **Links:** `ek ref <link> [<link> ...]` gives the transcript, caption and six frames of each. Look at the frames
  (on-screen text, caption style, how often the shot changes, where graphics sit). Keep the link + what you learned, not
  the video. If a link is blocked, open it in Claude in Chrome (signed in) or ask for the file.
- **Their own files:** read them where they are; grab one still for the brand page:
  `ek brand-page --frame "<their video>" --at 5`.
- Note for each reference: what to take from it (pacing, caption look, graphic style, music feel) in `style.md`.

## 3. Write the style

- `style.md`: fill every section from their answers. Keep their words. "How I record" always says the last take wins.
- `style.json`: only what differs from the defaults (the engine merges it over `templates/style.json`). Key settings:
  - `colors.accent` / `accent2` / `text` / `box_bg` / `box_border`
  - `fonts.title` / `body` / `caption`: `{"family": "...", "file": "<file in Brand/fonts>"}`
  - `captions`: `y`, `size`, `weight`, `max_words` (1-3), `uppercase`, `box`, `stroke`, `highlight`
  - `title`: `style` ("box" = bordered box, "plain"), `sizes`, `reveal` ("words", "pop", "rise", "cut")
  - `framing`: `zoom` (1.0 = whole frame; 1.2 = a bit closer), `zoom_y` (0 keeps the top of the frame = most headroom;
    0.5 = centred). Aim: eyes in the upper third, head fully in frame, never cut off.
  - `grade.lut`: a path in `Brand/` only if they sent a LUT; otherwise none.
  - `safe_zone`: from their guide if they sent one.
  - `voice.cleanup` (free noise reduction, off) and `voice.level` ("none": voice untouched; see docs/SOUND.md), `editing.overlap_ms` (L-cut, 80), `music.peak_db` (-20), `sfx_peak_db` (-14)

## 4. Starter sound effects (Pixabay)

Unless they use their own site or folder, add about 20 sounds that fit their style, once:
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
sound effects with players; music; and the whole `style.md`. Open it for the client (built-in browser, or tell them
where it is), walk them through it in a few lines, apply their changes, rebuild, and wait for a clear approval before
the first edit.

## Making a rule

When the client says "make this a rule", or gives a correction they clearly want every time:
1. add one line under **Rules** in `style.md`: the rule, then `Why:` with their reason (their words)
2. change `style.json` too if the rule is a number (caption size, music level...)
3. `ek brand-page` and confirm in one line ("Saved as a rule: ...")

Rules can be listed, changed or removed when asked: edit the same lines.

## Updating the style

Small changes: edit `style.md` / `style.json`, rebuild the brand page. Old videos keep the style they were made with
(their `versions/edit_vN.json` and exported files don't change).
