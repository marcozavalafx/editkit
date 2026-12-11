# Delivery and storage

## Every version

`ek finish` writes two files to `Studio/Exported/`:
- `<title> vN.mp4`: the full-quality video (1080x1920, never 4K)
- `<title> vN (phone preview).mp4`: 720p, under 10 MB, so it can reach a phone through the chat

Send them like this, every time, without being asked:
1. **One playable phone preview:** send the preview file as a file card (in Claude Code: the SendUserFile tool with
   display "render"; if it's listed as deferred, load it first). Never a link instead of the card: a link opens the
   file pane, not a player. Never send the full-quality file as a preview, and never send a second file card. The
   app only plays files inside the session's folder, so this works when the session is in the Studio folder.
   **In Codex:** a markdown link to the preview file's full path shows as a player in the chat; send one, nothing else.
2. **Where the full-quality file is,** in two parts:
   - the folder, in plain words: `Full quality: <Studio folder name> → Exported`
   - the file name alone in its own code block (it gets a copy button), with "paste it into Finder's search box (or
     File Explorer's search box on Windows)". A pasted name finds the file there; a pasted path does nothing.

   ```
   Morning routine v3.mp4
   ```
3. A short plain list of what changed in this version (for revisions).

Don't upload to Google Drive for them (the connector stops at 10 MB); the client uploads the full-quality file
themselves if they want it there.

## Before sending

- `checks/sheet_vN.jpg`: no text in the red areas, nothing on the face, one thing to look at at a time.
- Loudness about -14 LUFS, peak no higher than -3 dB (printed by `ek finish`).
- Watch the changed moments (`ek frames`) after a revision.

## Storage

- **Keep every version.** Old exports, old edit plans (`versions/edit_vN.json`) and working files stay, so any old
  version can be rebuilt. Nothing is deleted automatically.
- Raw footage is never copied: it stays where the client keeps it. If it's on a card or in Downloads, it needs to stay
  there until the video is done.
- Before rendering, `ek disk` checks free space. When it says LOW, it lists the working files that could go (biggest
  first; exported videos are never on the list) and says whether each can be rebuilt (it can't once the raw footage is
  gone). Show the client the specific files and sizes and ask; then `ek disk --remove <files>`. Never remove anything
  without a clear yes.
