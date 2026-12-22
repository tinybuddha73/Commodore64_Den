# C64 Den: Handoff

**Owner:** Brian Yonek
**Date:** December 22, 2026

## What this is

A personal wind-down project. I wanted to play the old text games from my Commodore 64 days, so this is a small retro library app that plays them in VICE, inside its own window. It's for fun, not work. Keep it simple.

## Where it stands

Version 2 is built as a single exe: `C64Den.exe`. No Python needed to run it, no console window. VICE is included. It has not been tried with a real game yet.

```
C64Den/
  C64Den.exe    the app (built from c64den.pyw)
  c64den.pyw    the source (Python 3, tkinter, Pillow for the TV picture)
  VICE/         VICE 3.10 SDL2 build for Windows (x64sc.exe), GPL, COPYING inside
  assets/       tv.jpg, the retro TV picture
  games/        my game files go here
  README.txt    setup and play steps
  HANDOFF.md    this file
```

The exe, `VICE/` and `assets/` have to stay together in one folder.

What it does now:

- Blue C64-style screen with a searchable list of games
- Picks up `.d64 .d71 .d81 .g64 .t64 .tap .prg .crt` in `games/`, including subfolders
- RUN, double-click or Enter starts `x64sc -autostart <file>` and shows the C64 screen inside the Den window, with the notes box beside it
- BACK (or quitting VICE) closes the game and returns to the list
- POP OUT lifts the game into a free-floating retro TV: no title bar or border, rounded corners, the desktop shows around it. Drag the TV to move it, mouse wheel or the bottom-right corner to resize (shape stays fixed), double-click the frame for full screen on whichever monitor it's on, right-click the frame for a menu. Clicking the TV's red POWER button (or POP IN) turns it off and puts the game back in the Den; the game keeps running
- Finds `VICE/x64sc.exe` by itself. FIND VICE is only a fallback for a different copy of VICE
- If VICE's window can't be captured within about 20 seconds, VICE just opens in its own window and the status line says so
- FIND GAMES opens a search of archive.org's C64 software (no account or key). Results are 10 a page, most popular first. Click a game to check it, up to 3 at a time, then DOWNLOAD. Files download one at a time with a progress bar. Each game lands in its own folder under `games/`, and the list refreshes by itself
- Downloads are remembered in `den_data.json` (`downloads`). MY DOWNLOADS lists them, flags ones whose files are gone, and lets me check them to download again
- Tracks last played date and a "where I left off" note per game
- Stores everything in `den_data.json` next to the exe. A damaged file gets renamed to `den_data.bad.json` instead of being silently lost

## How FIND GAMES works (so it doesn't surprise me later)

- Search is archive.org's public advancedsearch API, limited to `mediatype:software` in `collection:softwarelibrary_c64`. Each item there is one game.
- It reads the item's file list and downloads only game image types (`.d64 .d71 .d81 .g64 .t64 .tap .prg .crt`) of 25 MB or less. Items that only hold a zip are not handled yet and say "NO GAME FILE".
- Sizes are checked after download. A wrong-size file is thrown away.
- The limits (3 checked, 10 per page, 25 MB, one file at a time) are constants near the top of `c64den.pyw`.
- The archive's C64 library is huge and unfiltered. It includes commercial games and some adult titles. The app can't tell what's free, so the "only games I own or released free" rule is on me. The window says so at the top.

## How embedding works (so it doesn't surprise me later)

- The TV is a normal Tk window with its title bar stripped via Win32 (not overrideredirect, so it keeps taskbar and focus) and a see-through colour key (`#010101`) for the corners. Tk keeps counting the removed title bar, so the app measures that padding once and subtracts it from every size it asks for.
- VICE gets the keyboard back whenever the TV (or the play area, with the mouse over it) is the active window. Windows doesn't do that by itself for a window that lives inside another program's frame.

VICE is a separate program. The app finds its window by process id, strips the title bar and re-parents it into a frame (Windows only, via ctypes). Things to know:

- The SDL2 build is used on purpose. The GTK3 build fought the embedding: it forced its own minimum size and position. Don't swap it back.
- Click the game screen once so keystrokes go to it. F12 opens VICE's own menu (joystick, disk swap, save states).
- While a game is running, search and REFRESH are off. BACK first.
- VICE keeps its own settings in `%APPDATA%\vice`, not in the Den folder.

## Rebuilding the exe

From the folder with `c64den.pyw`, with Python 3 and `pip install pyinstaller pillow`:

```
python -m PyInstaller --onefile --windowed --name C64Den --add-data "assets;assets" c64den.pyw
```

Copy `dist\C64Den.exe` next to `VICE\` and `assets\`. Close the running app first or the copy fails. Run builds in a scratch folder so `build/`, `dist/` and the `.spec` file stay out of the project.

## Testing so far

Done on this Windows PC (Python 3.13): the exe starts with no console and creates `games/` and `den_data.json` beside itself. The app code was driven in an isolated copy with a made-up one-line test program: RUN embedded VICE, POP OUT put it in the TV and the program ran, POP IN and BACK both worked and left no VICE process behind. The earlier Linux test (stand-in script, empty sample files, search, notes surviving a search change) also passed.

Also tested: FIND GAMES against the live archive.org (searches, the 3-game cap, a real download that was tracked and appeared in the list), and the downloaded River Raid disk played inside the Den with its title screen showing.

**Not tested yet:** long play sessions, sound, joystick or keyboard play for any length of time, a multi-disk game, reopening the app and finding notes still there, and the installed exe's buttons clicked by hand.

## Decisions

- Use VICE for emulation. We are not writing our own emulator.
- Bundle VICE with the exe so it's self-contained, the same way my other tools are packaged.
- Lives at `D:\C64 Games\C64Den`. That D: folder is approved for this project. GitHub is fine too.
- Only games that were released for free or that I own.

## Known rough edges

- Multi-disk games show each disk separately (they do share one folder now). Swapping disks means F12 in VICE
- Two games with the same filename in different folders look identical in the list
- Renaming a game file orphans its notes
- Notes save when I switch games, search, run, go BACK or close. A crash while typing loses the latest text
- REFRESH goes back to the top of the list
- Downloaded games show their archive file name in the list (like `RIVER_RAID_1984_ACTIVISION`), not a tidy title
- Zip-only archive items aren't downloadable yet
- The TV doesn't remember its position or size between runs
- Leave TV full screen with a double-click or right-click on the frame (keys go to VICE, not the TV)
- A full-screen TV comes out 22 px taller than the monitor (Windows does this to a window exactly as tall as the screen). The extra hangs off the bottom edge

## Next steps

1. Play a game for a while. Fix whatever breaks (sound, keys, focus)
2. Then pick from these ideas if I feel like it:
   - Desktop shortcut and icon
   - Favorites
   - Multi-disk grouping
   - Autosave notes while typing
   - Remember the TV window position

## Repo and automatic builds

Repo: https://github.com/tinybuddha73/Commodore64_Den (branch `main`).

- `.gitignore` keeps out `games/`, `den_data.json`, `den_data.bad.json`, `VICE/` and build output. My games and notes never go to GitHub.
- `VICE/` is not in the repo. The workflow downloads the VICE 3.10 SDL2 zip from the VICE team's GitHub release and puts it in the package.
- Workflow `.github/workflows/build-exe.yml` ("Build Windows exe") runs by hand from the Actions tab. It builds the exe on a Windows runner, packages `C64Den.zip` (exe, VICE, assets, README, empty games folder), publishes it as release `build-<run number>`, then deletes every release except the newest two, tags included. So the current build and one previous build are always there and nothing older.
- To update VICE, change the two `VICE_*` lines at the top of the workflow.
- The workflow has not been run yet. First run: Actions tab, Build Windows exe, Run workflow, and check the release zip.

## How to work with me on this

Casual and plain. No em dashes. This is supposed to be relaxing, so small steps I can try right away beat big rebuilds.

## Starter prompt

> Read HANDOFF.md and c64den.pyw. I've put a real game in games/. Help me play it in C64 Den and fix whatever breaks, one step at a time. Don't add features until it plays properly.
