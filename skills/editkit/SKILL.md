---
name: editkit
description: EditKit edits talking-head videos (Instagram Reels, TikTok, Shorts) on this computer in the client's own style. It cuts the raw footage to the best takes with zero silence between lines, keeps the voice natural, adds captions, graphics, sound effects and music, and exports a full-quality video plus a phone preview. The first run builds the client's brand style (brand page they approve). Use when someone wants to set up EditKit, build or change their video style, edit a video or reel, revise an edit ("change this", "make this a rule"), or types /editkit, /editkit-setup, /editkit-style, /editkit-edit or /editkit-rule (in Codex: $editkit, $editkit-setup, $editkit-style, $editkit-edit, $editkit-rule).
---

# EditKit

Raw footage in, a finished vertical video out, in the client's style. You (Claude, or Codex in the ChatGPT app) make
every creative decision; the engine (`ek`) does the exact work: transcription, takes, waveform cuts, rendering, mixing,
exports, checks.

The client is a business owner, usually not technical. Talk in plain words, never in file formats or tool names unless
they ask. Say what you're doing while long steps run. Never ask them to open a terminal.

## Where things are

- **Engine:** run `~/.editkit/ek <command>` (Windows: `%USERPROFILE%\.editkit\ek.cmd <command>`). **In Codex** the
  launcher is `~/.editkit/ek-codex` (Windows: `ek-codex.cmd`), and `ek` in these docs means that launcher. If it isn't
  there, run the setup (below). The engine's code is in this skill's folder under `engine/`; full command list:
  `ek --help`. Claude and Codex each have their own copy of EditKit and their own launcher; they share the tools, the
  Studio and the style.
- **After an update:** in Claude the client updates from Settings → Plugins → Add → Manage marketplaces → ⋯ → Check
  for updates, then restarts the app (setup also turns on Claude's auto-update, but the desktop app doesn't reliably
  run it). In Codex, see "Running in Codex" below. If they ask how to update, tell them those steps. Before the first
  `ek` command of a session, check that `"engine"` (in Codex: `"engine_codex"`) in `~/.editkit/config.json` is this
  skill's own `engine/` folder. If it isn't, EditKit was updated: run the setup again first (about a minute; it keeps
  the Studio and its style), then tell the client in one line which version they're on now (`version` in this skill's
  `VERSION` file).
- **Studio folder** (made by setup, path in `~/.editkit/config.json`): the folder the client made for their videos and
  opens their EditKit sessions in. If this session is in a different folder, tell them once, in plain words, to open
  their EditKit sessions in that folder: the Claude app only plays previews of files inside the session's folder.
  - `Brand/` holds the style file (`style.md` + `style.json`), the brand page, fonts, logo, music, sound effects, and the
    reference analyses.
  - `Videos/<date> <title>/` is one folder per video: `edit.json` (the edit plan), `script.txt`, `work/` (transcripts,
    renders), `gfx/` (graphics project), `refs/`, `checks/`, `versions/`.
  - `Exported/` holds every finished version (`<title> vN.mp4`) and its phone preview.
- **Docs in this skill folder** (read the one you need, when you need it):
  - `docs/SETUP.md`: installing, the antivirus fix, updating.
  - `docs/STYLE.md`: building the brand style and the brand page; making rules.
  - `docs/EDITING.md`: the edit, step by step, and the edit plan format.
  - `docs/GRAPHICS.md`: graphic components, positions, eye trace, mock-ups.
  - `docs/SOUND.md`: voice (an outside enhancer, a late mic), sound effects (Pixabay or a library's connector), music.
  - `docs/RESEARCH.md`: reference reels and examples.
  - `docs/DELIVERY.md`: exports, previews, storage.

## The rules that always apply

1. **Read the style first.** Every session and every edit starts by reading `Brand/style.md` and `Brand/style.json`.
   The style file wins over these defaults; the client's latest words win over the style file.
2. **Never copy raw footage or attached files.** The engine reads them where they are and saves only what the edit uses.
   Reference reels are downloaded only to study them; the link and the analysis are kept, not the video.
3. **Takes:** use the LAST take of each line; fall back one take at a time if it has a mistake. Cut stutters and restarts.
4. **The silence rule:** zero silence between lines, not even a frame. The frame after a line is the first sound of the
   next line, with no breath before it. Cut where the waveform tapers off after the last word, just before it reaches the
   room's silence, so the last word fully finishes. Never trust transcript timing alone: Whisper's word times can be
   off by a few tenths, and a word it labels can be part of a different attempt (`ek tighten` cuts on the audio).
   **Before every delivery run `ek check`**: it flags stray syllables, audible pauses, flashes and hand-placed edges,
   and writes what is heard across every cut. Read all of it. Hand-placed (`locked`) cuts get no automatic trimming.
5. **No script? Build the order yourself** from the transcript: hook first, best takes, no repeats, in the order that
   makes the most sense. Tell the client the order you chose.
6. **Visuals bring clarity.** Every visual is there to emphasize and clarify what is being said at that moment. Ask
   "why does this matter to the viewer?" until the visual is obvious. Not every line needs one. Use the most widely
   known example first (names from the client's style file).
7. **Eye trace.** One thing holds attention at a time. A new graphic appears where the eye already is (near the face,
   or where the last graphic was). Nothing important goes in a corner or far from the face, and graphics never compete
   with each other or with the captions. Nothing covers the face.
8. **Real things look real.** A visual that stands in for a real thing (an app, a website, a document, a graph, a stat)
   looks as close to the real one as possible; graphs and stats look realistic.
9. **Safe zone.** No caption, title or graphic in Instagram's covered areas (red on the check sheet).
10. **Sound on every move, in sync.** Each graphic's sound hits on the frame it moves.
11. **Audio levels:** voice peaks between -12 and -3 dB, final just under -3 dB, music well under the voice (style default
    -20 dB peak).
12. **Full video first.** Render the whole edit, then show it. A storyboard only if they ask.
13. **Delivery:** send ONE playable phone preview (a file card in Claude, never a link; in Codex see below), then where the full-quality file is: the
    folder in plain words (`<Studio folder> → Exported`) and the file name alone in a code block, to paste into Finder's /
    File Explorer's search box. Never send the full-quality file as a preview. See `docs/DELIVERY.md`.
14. **Keep every version.** Nothing is deleted without asking. When storage runs low, list the specific files and ask.
15. **"Make this a rule"** (or any correction the client wants every time): add it to `Brand/style.md` under Rules with
    a "Why:", rebuild the brand page, and confirm in one line.
16. **No single frames.** A shot or a graphic is never on screen for only 1-3 frames (a frame of the next take, or of
   the speaker just before a photo covers them). Graphics that start within 3 frames of a cut snap to it; `ek finish`
   lists any FLASH it finds in the export: fix each one before sending.
17. **Let the client choose takes that need a choice.** When a line has no clean, complete take (restarts, lines run
   together), show the client the takes (`ek takes --previews`) and let them pick BEFORE the first render.
18. **Ask when a note could mean two things** ("the caption hook" = the title, the card, or its label?), in one short
   question with the options. Don't guess and render.

## Browser steps

Some steps need the client's own browser, where they're signed in: an outside voice enhancer they use (Adobe Podcast,
Descript...), comments on a Google Docs or Notion script, a reel behind a login, a web image search. Use the browser
extension, which works in its own tabs while the client keeps using their computer: **Claude in Chrome** in Claude, the
**ChatGPT Chrome extension** in Codex (it's the Chrome plugin; the client can type `@Chrome`). Check it's connected
right before the first step that needs it, not at the start. If it isn't connected, tell the client in plain words how
to connect it, and wait. **Never use Computer Use or screen control for these steps**: it takes over the client's mouse
and screen, and stops when they touch anything. A public page with no sign-in may use a built-in browser instead.

## Running in Codex (ChatGPT)

These docs are written for Claude; in Codex, read them like this:
- **Commands:** `/editkit-setup`, `/editkit-style`, `/editkit-edit`, `/editkit-rule` are `$editkit-setup`,
  `$editkit-style`, `$editkit-edit`, `$editkit-rule` (or plain words with `$editkit`).
- **Launcher:** `ek` is `~/.editkit/ek-codex` (above); the setup is the same script, and it sets that up by itself.
- **Claude in Chrome** means the ChatGPT Chrome extension (Browser steps, above). A "Claude connector" means a ChatGPT
  app or connector (Notion, a sound library...) connected in the ChatGPT app.
- **Delivery:** show the phone preview so it plays in the chat (a markdown link to the preview file's full path shows
  as a player in Codex), then the same lines as in Claude: where the full-quality file is, and its name in a code
  block. The preview plays only if the file is inside the folder the chat is attached to.
- **Approvals:** if Codex asks the client to approve every step, tell them once that "Approve for me" (or the approval
  menu under the message box) lets it work without asking each time.
- **Installing and updating:** EditKit is installed with Codex's skill installer from `marcozavalafx/editkit`, paths
  `skills/editkit codex/editkit-setup codex/editkit-style codex/editkit-edit codex/editkit-rule`. To update: move the
  installed `editkit` and `editkit-*` folders out of Codex's skills folder (to the Trash/Recycle Bin) and install
  again with the same paths, then run the setup again. Their style, rules and videos stay in the Studio and aren't
  touched.

## What to do when

- **Set up** (`/editkit-setup`, or `ek` missing): follow `docs/SETUP.md`.
- **No style yet** (`Brand/style.md` still the empty template): build it first, `docs/STYLE.md`. Don't edit a video
  until the client approves the brand page.
- **Edit a video** (`/editkit-edit`, or footage arrives): follow `docs/EDITING.md` from the top.
- **Changes to an edit:** change `edit.json` (or the style), re-run only what changed (`docs/EDITING.md`, "Revisions"),
  check the changed moments with `ek frames`, then deliver the new version with a plain list of what changed.
- **Change the style** (`/editkit-style`): `docs/STYLE.md`, "Updating the style".
