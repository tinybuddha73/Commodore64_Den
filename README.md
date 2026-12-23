# C64 Den

A cozy little game library for your Commodore 64 collection. Pick a game from a blue C64-style screen, and it plays on a free-floating 1970s TV that opens beside the Den, like you're back in the living room.

by Brian Yonek

![C64 Den main screen](docs/screen-den.png)

## What it does

- **A library, not a launcher.** Searchable list of your games, with a "where I left off" notes box for each one (a map, a password, the thing you meant to try next). Last played dates are kept too.
- **Plays in the window.** The emulator ([VICE](https://vice-emu.sourceforge.io/)) runs inside the Den. No second window, no setup.
- **A TV for a screen.** The Den is just the menu where you pick what to do. Games and your own programs play on a retro TV with rounded corners and no window border, which opens beside the Den and never on top of it. Drag it anywhere, resize it, or send it full screen on a second display or a real TV.
- **Find games from inside the app.** Search the Internet Archive's C64 software collection, check a few games, and download them straight into your library.
- **Unzip and run.** No installer and no Python needed. Your games, notes and the emulator all live in the one folder (VICE keeps its own settings in your AppData folder).

![The TV pop-out](docs/screen-tv.png)

## Get it

1. Download `C64Den.zip` from the [latest release](../../releases/latest).
2. Unzip it anywhere. Keep the folder together (`C64Den.exe`, `VICE/`, `assets/`).
3. Run `C64Den.exe`.

Windows, 64-bit. Built and tested on Windows 11. The exe isn't code-signed, so Windows SmartScreen may say "Windows protected your PC". Choose **More info**, then **Run anyway**.

## Using it

**Add games.** Click **GAMES FOLDER** and drop in your own `.d64 .d71 .d81 .g64 .t64 .tap .prg .crt` files, then click **REFRESH**. Subfolders are fine. Or use **FIND GAMES** (below).

**Play.** Pick a game and click **RUN** (or double-click it, or press Enter). The TV opens beside the Den. Click the TV once so your keyboard goes to it. **F12** opens VICE's own menu for joystick settings, disk swapping, save states and so on. **STOP** (or the TV's power button) closes the game.

**Notes.** Type in the *where I left off* box. They save on their own. Notes are not a game save; they're your reminders.

### Find games

![Find games](docs/screen-find.png)

Click **FIND GAMES**, type a name, and press **SEARCH** (or just press it to see the most popular games). Click a game to put a check in the box, then **DOWNLOAD**.

- Up to **3 games** can be checked at a time, and results come **10 to a page**, so it never hammers anything.
- Files download **one at a time** with a progress bar. Files bigger than 25 MB are skipped.
- Each game goes into its own folder under `games/` and shows up in your list.
- Everything you've downloaded is remembered. **MY DOWNLOADS** lists it all, flags any whose files you've deleted, and lets you check one to get it again.

### The TV

The TV opens by itself whenever you run a game or click **PROGRAM**. It warms up like a real set, then the C64 starts up on screen (`LOAD"*",8,1`, `RUN`) before your game appears.

| Do this | To get this |
| --- | --- |
| Drag the TV's frame | Move it (to another monitor, even) |
| Mouse wheel over the frame, or drag the bottom-right corner | Resize it. The shape stays fixed |
| Double-click the frame | Full screen on whichever monitor it's on. Double-click again to go back |
| Right-click the frame | Menu: turn off, full screen, bigger, smaller, keep on top, next light color, twinkle lights |
| Click the red **POWER** button | Turn the TV off. This closes the game, so save your work first |

The TV wears holiday lights on the right days, and they twinkle: hearts in early February, shamrocks to St. Patrick's Day, Easter eggs in the two weeks before Easter, stars in early July, pumpkins in October, and the little warm-white bulbs in December. Click the TV's COLOR knob to change their color (holiday colors, warm white, multicolor, red, green, blue), and turn them off or on from the right-click menu (TWINKLE LIGHTS). Your choice is remembered; on an ordinary day they're off until you turn them on. Prefer them all year? OPTIONS > TV LIGHTS > ALWAYS ON turns them on any day, and OPTIONS > LIGHT STYLE picks hearts, shamrocks, eggs, stars, pumpkins or Christmas bulbs whatever the date.

The TV also switches on like the old ones did: a bright line, a flash of static, then the picture, with a click and a thump. The red POWER button winks it out the same way in reverse.

### Program it yourself

Click **PROGRAM** and you get the blue READY. screen of a real C64 in the Den (or on the TV). Click the screen once, then type BASIC like it's 1985:

```
10 PRINT "HELLO"
20 GOTO 10
RUN
```

Save your work with `SAVE"MYGAME",8`. That makes a plain file called `mygame` in the `programs` folder next to the app (the C64 doesn't add `.prg`), so your programs are just files you can back up, copy or share. `LOAD"MYGAME",8` brings one back, and `LOAD"$",8` then `LIST` shows everything you've saved. Your programs also appear in the game list as **MY: NAME**; double-click one to load and run it. A sample called HELLO is there to start with. OPTIONS > HOW TO PROGRAM THE C64 has a one-page cheat sheet, and OPTIONS > OPEN THE PROGRAMS FOLDER opens the folder.

### Coding help

Stuck? Click **CODING HELP**. It searches archive.org's collection of old C64 books and manuals (the Programmer's Reference Guide, assembly books, graphics and sound books and more). Pick one and press **READ ONLINE** to open it in your browser, or **DOWNLOAD** to keep a copy in the `books` folder and open it. The **ASK THE WEB** buttons take whatever you typed to C64-Wiki, Codebase64, a full-text search *inside* the archive's books, or a general web search, all in your normal browser. Only get books you're comfortable having; the archive hosts scans of out-of-print titles.

### Help

Click **HELP** in the Den for a built-in guide: getting started, finding games, playing (including VICE's handy keys), the TV, programming, coding help, options, troubleshooting and about. It also covers the "Windows protected your PC" prompt, since the app isn't signed with a paid certificate.

### Options

The OPTIONS button has three switches:

- **Old TV screen look (CRT):** soft scan lines and glow, like a real tube. On by default.
- **Real disk speed:** no fast-forward. You watch the blue READY. screen, the LOAD command, the border stripes and the drive noise, and you wait, like in 1985. Off by default, so games start fast.
- **TV sounds:** a quiet click and hum when the TV turns on and off, and a soft bit of drive noise while a game starts. On by default.

The screen and loading choices count from the next game you run.

The game's own keyboard input works in the TV, in full screen, and everywhere in between.

## About the games

C64 Den **does not include any games**. The FIND GAMES search reads the Internet Archive's public C64 software collection, which holds a huge mix: free software, public domain disks, demos, and also commercial titles whose rights holders may not have approved their release. The app can't tell which is which. **Only download and play games you own or that were released for free**, and check the rules where you live. This project isn't affiliated with the Internet Archive or the VICE team.

## Build it yourself

You need Python 3.13 on Windows. Tkinter ships with it; the only extra package is Pillow (for the TV picture).

```powershell
pip install pillow pyinstaller
```

**Run from source.** Get the Windows **SDL2VICE** zip from the [VICE releases](https://github.com/VICE-Team/svn-mirror/releases), unzip it into a `VICE` folder next to `c64den.pyw` so that `VICE\x64sc.exe` exists, then:

```powershell
python c64den.pyw
```

**Build the exe.**

```powershell
python -m PyInstaller --onefile --windowed --name C64Den --add-data "assets;assets" c64den.pyw
```

Copy `dist\C64Den.exe` next to the `VICE` and `assets` folders.

**Build with GitHub Actions.** The workflow in `.github/workflows/build-exe.yml` builds the exe on a Windows runner, downloads VICE, packages `C64Den.zip` and publishes it as a release. Run it from the Actions tab (**Build Windows exe**, then **Run workflow**). It keeps only the newest two releases and deletes older ones. To change the VICE version, edit the two `VICE_` lines at the top of the file.

## How it works

The whole app is one Python file, `c64den.pyw`, plus the TV picture in `assets/`.

- VICE is a separate program. The Den finds its window by process id, strips the title bar and re-parents it into a frame using Win32 calls through `ctypes`. Moving it into the TV is the same trick with a different frame.
- The SDL2 build of VICE is used on purpose. The GTK build insists on its own minimum size and position and doesn't embed well.
- The TV is a normal Tk window with its title bar stripped and a see-through colour key for the rounded corners. Windows doesn't hand the keyboard to a window living inside another program's frame, so the Den hands it back whenever the TV or play area is active.
- Game search uses the Internet Archive's public search and metadata endpoints. No account or key needed. The limits (3 checked, 10 per page, 25 MB, one file at a time) are constants near the top of the file.
- Everything the app remembers is in `den_data.json` next to the exe. A damaged file is renamed to `den_data.bad.json` instead of being silently thrown away.

## Known rough edges

- Windows only. The game screen needs Win32 window embedding.
- Multi-disk games show each disk as its own entry. Swap disks with F12 in VICE.
- Archive items that hold only a zip file aren't downloadable yet.
- Two games with the same file name in different folders look identical in the list.
- Renaming a game file loses its notes.
- The TV doesn't remember its position or size between runs.

## Credits and licenses

C64 Den's own code is released under the [MIT License](LICENSE). VICE and the games you play are not covered by it.

- The TV picture (`assets/tv.jpg`) was created by Brian Yonek using Google Gemini.
- Emulation by [VICE](https://vice-emu.sourceforge.io/), the Versatile Commodore Emulator, which is free software under the GNU GPL. The release zip bundles an unmodified VICE build along with its license (`VICE/COPYING`). The VICE source code for that exact version (3.10) is at [github.com/VICE-Team/svn-mirror](https://github.com/VICE-Team/svn-mirror/releases/tag/3.10.0), and the build comes from the same project's official release.
- [Pillow](https://python-pillow.org/) draws and scales the TV picture.
- Games found through FIND GAMES belong to their respective authors and publishers.
