# EditKit

Edit your talking-head videos with Claude, in your own style. Send the raw footage (and your script, if you have one);
EditKit picks your last good take of every line, cuts with zero silence between lines, cleans up your voice, adds
captions, graphics, sound effects and music, and gives you a full-quality video plus a preview you can watch on your
phone.

## Install

In Claude Code (desktop app or terminal):
```
/plugin marketplace add <the EditKit folder, or its GitHub repository>
/plugin install editkit@editkit
```
Then type `/editkit-setup`. It installs everything EditKit needs on your computer (10-20 minutes the first time, no
admin password) and makes your Studio folder.

## Use it

| Command | What it does |
|---|---|
| `/editkit-setup` | sets up this computer (run again after an update) |
| `/editkit-style` | builds your style: your brand, your audience, the look you like; ends with a brand page you approve |
| `/editkit-edit` | edits a video: drop in your footage and script (or just talk to Claude) |
| `/editkit-rule` | saves something as a rule every edit follows |

You can also just ask: "edit this video", "make the captions bigger", "make that a rule".

## Your Studio folder

- `Brand/`: your style, brand page, fonts, music, sound effects
- `Videos/`: one folder per video (the edit plan and working files)
- `Exported/`: every finished version and its phone preview

Your raw footage is never copied: it stays where you keep it. Every version is kept; nothing is deleted without asking.

## What it installs

ffmpeg, Python (with Whisper for transcription and yt-dlp for links), Node.js and HyperFrames (graphics, pinned to
one version), and two free fonts (Anton, Inter: SIL Open Font License), all inside `~/.editkit`.

Sound effects come from Pixabay (free, no credit needed) unless you use your own. Music is yours: only tracks you have
the right to use.
