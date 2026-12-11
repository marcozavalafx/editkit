---
name: editkit-setup
description: Set up EditKit on this computer, or check it after an update (EditKit edits talking-head videos in the client's style).
---
Use the editkit skill (read its SKILL.md first, including "Running in Codex"). Run EditKit's setup with a log,
following the editkit skill's `docs/SETUP.md`. The setup script is in the editkit skill's folder (next to this one in
Codex's skills folder): Windows `powershell -ExecutionPolicy Bypass -File "<editkit skill folder>/setup/setup.ps1"`,
Mac `sh "<editkit skill folder>/setup/setup.sh"`. It sets up Codex's own launcher (`ek-codex`) by itself.

First read `~/.editkit/config.json` (or `$EDITKIT_HOME/config.json`): if it names a Studio folder that exists, this is
a re-run or an update, so keep that folder: don't ask, don't pass `-Studio` / `--studio` (setup keeps it by itself),
and say which Studio it's using. Only on a first setup (no config, or its Studio folder is gone), the Studio is the
folder this chat is attached to: pass its full path with `-Studio` / `--studio` and don't ask. Brand, Videos and
Exported go straight into it, and previews only play for files inside that folder. If the chat is in the home folder,
a system folder or one that syncs to the cloud (OneDrive, iCloud Drive), ask them to make a folder for their videos
(for example "My Videos" in Documents), attach a new chat to it and run setup there. Never move someone's Studio unless
they ask.

The setup installs tools, so Codex may ask for approval: if it asks for every step, tell them once that "Approve for
me" lets it work without asking each time. Tell them in plain words what it's doing while it runs (the first time takes
10 to 20 minutes). If a line says MISSING, do the fix it prints and run the setup again. When it prints READY, say so
in one line. Then, if their style is still the empty template, the next step is building their style
($editkit-style); don't ask for footage yet. If they already have a style, ask what they want to edit first.
