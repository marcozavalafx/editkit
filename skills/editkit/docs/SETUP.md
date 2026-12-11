# Setup

One time per computer, about 10-20 minutes (mostly downloads). No admin password. Everything goes into `~/.editkit`
(the tools) and the Studio folder (the client's work).

## Run it

- **Windows:** `powershell -ExecutionPolicy Bypass -File "<this skill folder>/setup/setup.ps1"`
- **Mac:** `sh "<this skill folder>/setup/setup.sh"`

Options: `-Studio "<path>"` / `--studio "<path>"` sets the Studio folder. On a first setup it's the folder the Claude
session (or Codex chat) was opened in (the folder the client made for their videos): Brand, Videos and Exported go straight into it,
and the app can only play previews of files inside the session's folder. Without the option, setup uses the folder it
runs in (`EditKit Studio` in the home folder if that's the home folder itself). Pick a drive with space (each video keeps 1-5 GB of working files), and avoid a folder that syncs to
the cloud (OneDrive / iCloud Documents): big video files would upload all day.

**Running it again (after an update):** if `~/.editkit/config.json` already names a Studio folder that exists, run
setup without `-Studio` / `--studio`: it keeps that folder, with the client's style, brand page, rules and videos.
Passing a path moves EditKit to that folder, and an empty one would ask the client to build their style again.

Run it in the background with a log (it takes a while) and tell the client in plain words what it's doing:
reading certificates, installing Python, the transcription tools, ffmpeg, Node.js, HyperFrames, fonts, then the
transcription models (about 2 GB). It ends with `ek doctor`, which prints one line per item and READY.

If a line says MISSING, do what it says and run the setup again; it only fetches what's missing.

## What it installs and why

| Tool | Purpose |
|---|---|
| uv + Python 3.11 (`~/.editkit/venv`) | runs the engine |
| faster-whisper + models small.en / medium.en | transcription with a time on every word (fast model to find takes and for reference reels, accurate model for final word times) |
| yt-dlp | downloads linked reels to study them (Instagram, TikTok, YouTube) |
| ffmpeg + ffprobe | cutting, framing, grade, voice cleanup, mixing, export |
| Node.js + HyperFrames (pinned version) + GSAP | renders captions and graphics as a transparent layer |
| Anton + Inter fonts (free, SIL Open Font License) | default title and caption fonts |

HyperFrames is pinned (`HF_VERSION` in the setup script) so every video renders the same; update it only after testing
a new version on an old project. HyperFrames also downloads its own headless Chrome the first time it renders.

## Antivirus that inspects HTTPS (Norton, Avast, some company laptops)

Downloads fail with certificate errors when antivirus intercepts secure connections. The setup handles it: it combines
the computer's own trusted certificates with the standard list into `~/.editkit/ca-bundle.pem`, and the engine passes it
to every tool. If downloads still fail, run the setup again (it re-reads the certificates).

## After the setup

- No style yet: build it (`docs/STYLE.md`). Don't ask for footage before the brand page is approved.
- Claude in Chrome (optional; in Codex, the ChatGPT Chrome extension): lets you read script comments, open reels that
  need the client's sign-in, and use an outside voice enhancer. See "Browser steps" in SKILL.md.

## Claude and Codex on one computer

Each app installs its own copy of EditKit. Setup notices which one it's running from (a copy inside a `.codex` folder is
Codex's) and writes that app's launcher: `ek` for Claude, `ek-codex` for Codex, with `engine` / `engine_codex` in
`config.json`. Setting up one app never points the other at its copy. The tools, the Studio and the style are shared.

## Updating

**Codex:** move the installed `editkit` and `editkit-*` folders out of Codex's skills folder (to the Trash/Recycle Bin;
they hold only EditKit's own files), install again from `marcozavalafx/editkit` with the same paths (SKILL.md, "Running
in Codex"), then run the setup again. The Studio, style and videos aren't touched.

**Claude:**

Setup also turns on Claude's auto-update for EditKit (`ek autoupdate`: `"autoUpdate": true` on the `editkit` entry of
`extraKnownMarketplaces` in `~/.claude/settings.json`, a backup saved next to it first). The desktop app doesn't reliably run
auto-update, so clients update by hand: Settings → Plugins → Add → Manage marketplaces → ⋯ next to editkit → Check for
updates, then restart the app. When the plugin has updated, run the setup again (SKILL.md checks
this at the start of a session): it keeps the Studio folder and the style, and only changes tools.
