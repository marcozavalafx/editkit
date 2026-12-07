# Reference reels and examples

## Reference reels (inspiration links, the original video of a script)

`ek ref <link> [<link> ...] --video "<video>"`:
- downloads the reel only to study it (public Instagram, TikTok, YouTube; no account), uses YouTube's own captions when
  it has them, otherwise transcribes it with the fast model (seconds to a minute)
- saves six frames so you can read the on-screen text (some hooks are only text; some reels are music only): look at
  them and write the on-screen text into the reference's notes
- keeps the link, transcript, caption and frames (in `Studio/.cache/refs`, plus a note in the video's `refs/` folder,
  or in `Brand/references/` during the style step); a file the client sent works too (`ek ref "<file>"`);
  deletes the downloaded video; never processes the same link twice
- if it prints BLOCKED (private account, a login wall): open the reel in Claude in Chrome, where the client is signed
  in, and read it there; or ask the client for the file

Do all the links at the start, while reading the script.

## Examples inside a video

When a line is clearer with an example (another creator's reel, a famous brand, a real app):
1. **Fit:** it speaks to the client's audience (ICP in `style.md`): the right kind of people, the right setting.
2. **Clarity:** it makes this exact point obvious at a glance. Non-negotiable.
3. **Familiarity:** the most widely known option first: names from `style.md`, then the biggest names in that space.
4. **Performance:** only matters when the line is about results; show numbers (views, revenue) only when they are the proof.
Reusing an example from an earlier video is fine. Don't force an example where it doesn't help.

To use another creator's reel as a card or clip: `ek clip <link> --video "<video>" [--from 2 --dur 8] --name hook1`
saves that part into the video's `clips/` folder (works where plain yt-dlp fails on a certificate error). Then use
`clips/hook1.mp4` as the card's `file`. If it's blocked, ask the client for the file. Download enough to cover the
whole time the card is on screen.

## Apify (optional, never required)

Don't mention Apify during setup. Bring it up only when a job needs it, in one plain sentence: "This is faster with a
free Apify account. Want to set it up, or should I do it the slower way in the browser?" It helps with:
- searching Instagram for other creators' reels by keyword or hashtag (Instagram's own search mostly shows popular posts)
- view counts for a reel far down a creator's grid
- finding small accounts on purpose (a "this got 41 views" example)
- identifying a song
- a reel that won't download any other way
Most clients (teaching their own expertise to camera) won't need it.
