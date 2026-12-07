# Graphics

Everything on top of the picture (captions, titles, cards, lists, mock-ups) is one transparent layer rendered by
HyperFrames from `edit.json`'s `"graphics"` list. The look comes from the client's `style.json`.

## How to pick a visual

1. **Clarity first.** A visual is there to emphasize and clarify what is said at that moment. For each line ask "why does
   this matter to the viewer?" (and again, up to five times) until the visual is obvious. If nothing makes the point
   clearer, use no visual: the face and the captions are enough. Not every line needs one.
2. **Most widely known first.** For an example, pick the most famous, most relatable thing in that space, from the
   names in the client's style file first (especially early in the video).
3. **Real things look real.** If a visual stands in for something real (an app screen, a website, a document, a
   message, a graph, a stat), it looks as close to the real one as possible: real layout, real colours, real fonts, real
   numbers that make sense. Graphs and stats must be believable. Screenshot the real thing in the browser when you can.
4. **Eye trace.** One thing holds attention at a time. A new graphic appears where the eye already is: near the face,
   or where the last graphic was. Nothing important goes in a corner or far from the face. Graphics never compete with
   each other or with the captions (hide the captions while a title says the same thing). Nothing covers the face.
5. **Safe zone.** Keep text out of Instagram's covered areas: top ~210 px, bottom below ~1520 px, right edge past
   ~960 px (the check sheet shades them red).
6. **Motion and sound.** Things cut or pop in quickly; every move has its sound, hitting on the frame it moves.

## Positions

`"pos"`: `"top"` / `"above_head"` (the band above the head, the usual place), `"center"`, `"chest"` (below the face),
`"caption"` (the caption line), or `[x, y]` = the centre point in a 1080x1920 frame. `"dx"` / `"dy"` nudge it. Check
the client's framing: in a tight shot there's less room above the head; put things beside the head or at chest level.

## Components

Every component takes `"at"` (when it appears) and usually `"until"` (when it goes; default: the end of the line it
appears in), `"sfx"` (a sound name, or `null` for none; default per type from the style), and `"id"`.
Text markup: `[word]` accent colour, `{word}` second accent colour, `~word~` gets crossed out at `"strike_at"`.

| type | use it for | main fields |
|---|---|---|
| `title` | a short headline (bordered box or plain bold) | `lines` (list; a line can be `{"text", "size", "at"}` to reveal later), `style` box/plain, `reveal` words/pop/rise/cut, `pos` (a named place, or `[x, y]` = its centre anywhere), `hide_captions`, `strike_at` |
| `label` | a small tag | `text`, `style` pill/glass/plain, `pos` |
| `image` | a photo or screenshot card | `file`, `w` (px), `h`, `pos`, `frame: "window"`, `label`, `radius`, `appear` pop/rise/slide/cut |
| `video` | a clip card (an example reel) | `file`, `from` (start in the clip, s), `w`, `pos`, `play_at`, `sound: true` (plays its own sound, at the voice's level, `gain_db`; music drops out), `freeze_at` (a cue: the clip stops and holds that frame, e.g. when the speaker starts talking), `loop`, `appear`, `badge` (`"1.2M"` or `{"text", "at", "icon": "eye"}`) |
| `list` | points that appear one by one | `items` (`{"text", "at"}`), `check: true` (a check lands on each), `pos` |
| `stat` | a big number that counts up | `value` ("$12,400", "87%"), `label`, `count`, `pos` |
| `fullscreen` | an image or clip over the whole frame while the voice continues | `file`, `from`, `fit` cover/contain, `loop` |
| `custom` | anything else (real-app look-alikes, special moments) | `html`, `css`, `js`, `sounds`, `hide_captions`, optional `at`/`until` + `box: [x0, y0, x1, y1]` (so overlaps are checked) |

(Older plans used `"in"` for both the clip start and the appear style; both still work, but use `from` and `appear`.)

**Starting on a cut:** a graphic that should replace or cover the speaker (a full-screen photo, a card the moment a new
shot starts) starts ON the cut: cue it `#id` / `seg3`, not the first word (the word often starts a few frames after
the cut, and those frames show as a flash of the speaker). Starts and ends within 3 frames of a cut snap to it
automatically (`"snap": false` to keep an exact time).

Example:
```json
"graphics": [
  {"type": "title", "lines": ["STOP [GUESSING]", "WHAT TO POST"], "at": "w3", "until": "seg1e"},
  {"type": "video", "file": "refs/example.mp4", "in": 0.5, "at": "w10", "w": 240, "badge": {"text": "2.1M", "at": "w14"}},
  {"type": "list", "items": [{"text": "Hook", "at": "w40"}, {"text": "Format", "at": "w44"}], "check": true, "at": "w40", "until": "seg8e"},
  {"type": "fullscreen", "file": "D:/broll/desk.mp4", "in": 2, "at": "w60", "until": "w66e"}
]
```

## Finding photos and clips

**Where they may come from** is asked once, in the style questions (`docs/STYLE.md`). If the style has no answer
yet (an older style), ask before the first search: "For photos and clips, can I search the whole web (Google, YouTube, Instagram), or only
copyright-free sites? The whole web finds the real thing; copyright-free sites are safer but more limited and look
more like stock." Save the answer as a rule in `Brand/style.md` (as `docs/STYLE.md` says for rules) and never ask again.

**Whole web:** don't limit the search to copyright-free or stock sites. Find the
actual thing the line names: a web image search (Google or Bing Images, in Claude in Chrome or the built-in browser), a
screenshot of the real app, site or post, or a frame from a YouTube video. **Copyright-free only:** search free sites
(Pexels, Unsplash, Pixabay, Wikimedia Commons), the client's own photos, and screenshots of their own accounts.

Either way: pick the most widely known version first (the famous person, the real logo, the actual product). Prefer
a candid, real-looking photo to a posed stock one, and a big, sharp file (at least 1000 px on its short side). Save
each one into the video's `gfx/assets/` with a plain name (`tesla_cybertruck.jpg`) and use it in an `image` card
(beside the speaker, never on their face) or a `fullscreen` cutaway starting on a cut. Look at every photo before
using it: right subject, no watermark, nothing that would embarrass the client.

**Clips:** when a moving clip shows the point better than a photo (a real ad, an interview, a news moment, another
creator's reel), download just the seconds needed: `ek clip <link> --video "<video>" --from 12 --dur 4 --name ad1`
(YouTube, Instagram, TikTok links; saved in the video's `clips/`). Use it in a `video` card (muted, or `"sound": true`
to hear it) or a `fullscreen` cutaway. Watch it before using it. Copyright-free only: the client's own clips or free
stock video sites.

## Custom pieces

`custom` puts your own HTML into the layer and your own GSAP animation on its timeline `tl`. Write any time as
`{{@ryan}}`, `{{@city:e+0.2}}`, `{{#hook2:e}}`: it becomes seconds. Elements need `position: absolute` coordinates in the
1080x1920 frame and start hidden (`tl.set('#id', {opacity: 0}, 0)`), then appear with
`tl.fromTo(..., {..., immediateRender: false}, {{w12}})`. Fonts available: the style's fonts by family name. Put
images in the video's `gfx/assets/` folder and refer to them as `assets/<file>`. Add their sounds with `"sounds":
[{"name": "pop", "at": "w12"}]`. Use the HyperFrames skills (hyperframes, hyperframes-registry) for ready-made blocks.

## Checking

`ek gfx "<video>" --build-only` builds the layer without rendering (fast; catches mistakes in times and files) and
prints OVERLAP for two graphics (or a graphic and the captions) in the same place at the same time.
`ek finish` renders it. Then look at `checks/sheet_vN.jpg` before sending.
