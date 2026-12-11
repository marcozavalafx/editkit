# EditKit

**Get it here: https://github.com/marcozavalafx/editkit**

Edit your talking-head videos with Claude, in your own style. Send the raw footage (and your script, if you have one).
EditKit picks your last good take of every line, cuts with zero silence between lines, keeps your voice natural, adds
captions, graphics, sound effects and music, and gives you a full-quality video plus a preview you can watch on your
phone.

**Using ChatGPT instead of Claude?** EditKit also works in Codex, inside the ChatGPT desktop app. See
"Using ChatGPT (Codex)" at the end.

## What you need

- A Mac or Windows computer with about 10 GB free
- The Claude desktop app (claude.ai/download), signed in, on a plan that includes Claude Code
- About 30 minutes the first time (mostly downloads you don't have to watch)

## Step 1: Add EditKit to Claude

You don't download anything yourself: Claude does it.

1. Open the Claude desktop app and go to **Settings → Plugins** (or type `/plugin` in the Code tab's message box).
2. Click **Add** (top right), then **Add marketplace**.
3. Choose **Add from a repository**.
4. In the **URL** box, type `marcozavalafx/editkit`, click **Use "marcozavalafx/editkit"** just below it, and confirm.
5. EditKit now shows up in your plugins: click **Install**.
6. Quit the Claude app completely and open it again.

On a Mac, if a window asks to install "command line developer tools" (Claude needs them to download EditKit), click
**Install**, wait for it to finish, then add EditKit again.

**Using Claude in a terminal (`claude`)?** Type `/plugin marketplace add marcozavalafx/editkit`, then
`/plugin install editkit@editkit`.

To check it worked: Settings → Plugins → search "EditKit". It shows the version you have.

## Step 2: Set up your computer

1. **Make a folder for your videos**, for example "My Videos" in your Documents. Not on the Desktop or in a folder that
   syncs to the cloud (OneDrive, iCloud Drive): video files are big.
2. In the Claude app, start a new **Code** session and pick that folder for it. Always open your EditKit sessions in
   this folder: it's where your videos go, and Claude can only play your previews from there.
3. Type:
   ```
   /editkit-setup
   ```

Claude installs everything EditKit needs (no admin password) and sets up your folder. The first time takes 10 to 20
minutes. When it says **READY**, you're set.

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
- the **full-quality video**, saved in your folder's `Exported` folder, with its file name in a copy box

## Step 5: Ask for changes

Just say what you want in plain words: "cut the pause after the hook", "make the captions bigger", "add a photo of
the house when I say 'listing'". Every version is kept, so you can always go back.

When you want something in every video from now on, say **"make that a rule"** (or type `/editkit-rule`).

## Updating

When there's a new version of EditKit:

1. Settings → Plugins → **Add** (top right) → **Manage marketplaces**.
2. Click the **⋯** next to **editkit**, choose **Check for updates**, then **Done**.
3. Quit the Claude app completely and open it again.

The first time you edit after an update, Claude finishes setting it up (about a minute) and tells you which version
you're on. To see your version: Settings → Plugins → EditKit.

## If something doesn't work

- **The "Add marketplace" window won't take it:** ask Claude to "add the EditKit marketplace (marcozavalafx/editkit)
  to my Claude settings". It adds it to `~/.claude/settings.json`. Restart the app.
- **Setup prints MISSING:** Claude does the fix it prints and runs setup again. If it gets stuck, send it a screenshot.

## Where your videos are

Everything is in the folder you made in Step 2:

- `Exported/`: every finished video and its phone preview
- `Videos/`: one folder per video (the edit plan and working files)
- `Brand/`: your style, brand page, fonts, music, sound effects

Each finished video comes with a preview you can play right in the chat, and its file name in a box with a copy
button: paste it into Finder's search box (Mac) or File Explorer's search box (Windows) and the video comes up.

Your raw footage is never copied: it stays where you keep it. Every version is kept; nothing is deleted without asking.

## What it installs

ffmpeg, Python (with Whisper for transcription and yt-dlp for links), Node.js and HyperFrames (graphics, pinned to
one version), and two free fonts (Anton, Inter: SIL Open Font License), all inside `~/.editkit`.

Sound effects come from Pixabay (free, no credit needed) unless you use your own: a sound library you subscribe to
(Epidemic Sound, Artlist...) works through its Claude connector when you have one. Music is yours: only tracks you
have the right to use.

## Using ChatGPT (Codex)

EditKit works the same way in Codex, inside the ChatGPT desktop app (a Plus or Pro plan). Before you start: add the
official ChatGPT extension to Chrome and turn it on in the ChatGPT app (Settings → Computer Use → Google Chrome), so
EditKit can use your browser in its own tabs without taking over your screen. If your scripts are in Notion, connect
Notion in the ChatGPT app too.

Then make a folder for your videos, start a Codex chat attached to it, and send:

```
Install EditKit with your skill installer from the GitHub repo marcozavalafx/editkit, paths skills/editkit codex/editkit-setup codex/editkit-style codex/editkit-edit codex/editkit-rule.
```

Start a new chat in the same folder and type `$editkit-setup`. After that: `$editkit-style` to build your style,
`$editkit-edit` with your footage, `$editkit-rule` to save a rule. If ChatGPT asks to approve every step, click
**Approve for me**.

**Updating in Codex:** send this in a Codex chat, then run `$editkit-setup` in a new chat:

```
Update EditKit: move the editkit, editkit-setup, editkit-style, editkit-edit and editkit-rule folders from your skills folder to the Recycle Bin (Trash on Mac), then install them again from marcozavalafx/editkit with the same paths.
```

Your style, rules and videos stay in your folder and aren't touched.
