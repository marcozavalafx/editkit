---
description: Set up EditKit on this computer, or check it after an update
---
Use the editkit skill. Run EditKit's setup in the background with a log, following the skill's `docs/SETUP.md`:
Windows `powershell -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/skills/editkit/setup/setup.ps1"`,
Mac `sh "${CLAUDE_PLUGIN_ROOT}/skills/editkit/setup/setup.sh"`. First read `~/.editkit/config.json` (or
`$EDITKIT_HOME/config.json`): if it names a Studio folder that exists, this is a re-run or an update, so keep that
folder: don't ask, don't pass `-Studio` / `--studio` (setup keeps it by itself), and say which Studio it's using.
Only on a first setup (no config, or its Studio folder is gone), ask once where the Studio folder should go (default:
"EditKit Studio" in their home folder; not a folder that syncs to the cloud) and pass it with `-Studio` / `--studio`.
Never move someone's Studio unless they ask. Tell the creator in plain words what it's doing while it runs (the first time takes 10 to 20
minutes). If a line says MISSING, do the fix it prints and run the setup again. When it prints READY, say so in one
line. Then, if their style is still the empty template, the next step is building their style (/editkit-style); don't
ask for footage yet. If they already have a style, ask what they want to edit first.
