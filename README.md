# EditKit

Edit your talking-head videos with Claude, in your own style. Send the raw footage (and your script, if you have one);
EditKit picks your last good take of every line, cuts with zero silence between lines, keeps your voice natural, adds
captions, graphics, sound effects and music, and gives you a full-quality video plus a preview you can watch on your
phone.

## Install

You type these yourself (Claude can't run them for you).

**Claude desktop app:** in the Code tab, type this in the message box and press Enter:
```
/plugin marketplace add marcozavalafx/editkit
```
A window called "Add marketplace" opens with that filled in: click **Add**. Then type:
```
/plugin install editkit@editkit
```
The box only takes a GitHub repository (`owner/name`) or a Git link, not a folder on your computer.

**Terminal (`claude`):** the same two commands. From a folder on your computer instead, put the full path in quotes:
`/plugin marketplace add "C:\Users\you\Downloads\EditKit"`.

**If the window won't take it:** ask Claude to "add the EditKit marketplace (marcozavalafx/editkit) to my Claude
settings": it adds `extraKnownMarketplaces` and `enabledPlugins` to `~/.claude/settings.json`. Restart the app.

Then type `/editkit-setup`. It installs everything EditKit needs on your computer (10-20 minutes the first time, no
admin password) and makes your Studio folder.

## Updating

When there's a new version of EditKit:

1. **Refresh the EditKit listing.** The Claude app keeps its own copy of the listing and doesn't always refresh it,
   so it can say you're on the latest version when you aren't. In a Code tab, ask Claude: "update the EditKit
   marketplace". It runs `git pull` in `~/.claude/plugins/marketplaces/editkit`.
   (Terminal: `/plugin marketplace update editkit`.)
2. **Quit the Claude app completely and reopen it.**
3. **Update the plugin.** Go to Settings → Plugins, search for EditKit, click **⋯** and choose **Update**. If it
   still says it's on the latest version, uninstall it there, then type `/plugin install editkit@editkit` in a Code
   tab message box.
4. **Type `/editkit-setup`.** It only adds what the new version needs (usually a minute). Your style, brand page,
   rules and videos are kept.

To check which version you have: Settings → Plugins → EditKit.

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

Sound effects come from Pixabay (free, no credit needed) unless you use your own: a sound library you subscribe to
(Epidemic Sound, Artlist...) works through its Claude connector when you have one. Music is yours: only tracks you
have the right to use.
