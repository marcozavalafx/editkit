# EditKit

**Get it here: https://github.com/marcozavalafx/editkit**

Edit your talking-head videos with Claude, in your own style. Send the raw footage (and your script, if you have one).
EditKit picks your last good take of every line, cuts with zero silence between lines, keeps your voice natural, adds
captions, graphics, sound effects and music, and gives you a full-quality video plus a preview you can watch on your
phone.

## What you need

- A Mac or Windows computer with about 10 GB free
- The Claude desktop app (claude.ai/download), signed in, on a plan that includes Claude Code
- About 30 minutes the first time (mostly downloads you don't have to watch)

## Step 1: Add EditKit to Claude

1. Open the Claude desktop app and click the **Code** tab.
2. Pick a folder for the session (any folder is fine, for example your Documents).
3. In the message box, type this and press Enter:
   ```
   /plugin marketplace add marcozavalafx/editkit
   ```
   A window opens with that filled in: click **Add**.
4. Then type this and press Enter:
   ```
   /plugin install editkit@editkit
   ```
5. Quit the Claude app completely and open it again.

On a Mac, if a window asks to install "command line developer tools" (Claude needs them to download EditKit), click
**Install**, wait for it to finish, then type the command again.

To check it worked: Settings → Plugins → search "EditKit". It shows the version you have.

## Step 2: Set up your computer

In a Code tab, type:
```
/editkit-setup
```
Claude installs everything EditKit needs (no admin password) and makes your **Studio folder**, where your style and
videos live. It asks once where to put it; the default is fine. The first time takes 10 to 20 minutes. When it says
**READY**, you're set.

## Step 3: Build your style

```
/editkit-style
```
Claude asks you a few things in one message: what you do and who your videos are for, 2 or 3 videos whose look you
love, your logo, colours and fonts, the captions you like, your music and sound effects, how you film, and whether
photos and clips can come from the whole web or only copyright-free sites. Skip anything you don't care about.

It builds your **brand page**: your colours, fonts, captions and sounds on one page. Tell it what to change until you
like it, then approve it. Every edit follows it.

## Step 4: Edit your first video

```
/editkit-edit
```
Send the raw footage (straight from the camera or phone, not an edited video) and your script if you have one. You
can also give it a link or just tell it what the video is about.

You get two things back:
- a **phone preview** you can play right in the chat
- the **full-quality video**, saved in your Studio's `Exported` folder (the path is shown so you can copy it)

## Step 5: Ask for changes

Just say what you want in plain words: "cut the pause after the hook", "make the captions bigger", "add a photo of
the house when I say 'listing'". Every version is kept, so you can always go back.

When you want something in every video from now on, say **"make that a rule"** (or type `/editkit-rule`).

## Updating

When there's a new version of EditKit:

1. In a Code tab, ask Claude: **"update the EditKit marketplace"**. (The app keeps its own copy of the listing and
   doesn't always refresh it, so it can say you're on the latest version when you aren't.)
2. Quit the Claude app completely and open it again.
3. Settings → Plugins → EditKit → **⋯** → **Update**. If it still says it's on the latest version, uninstall it there
   and type `/plugin install editkit@editkit` again.
4. Type `/editkit-setup`. It only adds what's new (usually a minute) and keeps your style, rules and videos.

## If something doesn't work

- **The "Add marketplace" window won't take it:** ask Claude to "add the EditKit marketplace (marcozavalafx/editkit)
  to my Claude settings". It adds it to `~/.claude/settings.json`. Restart the app.
- **Using Claude in a terminal (`claude`) instead of the app:** the same `/plugin` commands work there.
- **Setup prints MISSING:** Claude does the fix it prints and runs setup again. If it gets stuck, send it a screenshot.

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
