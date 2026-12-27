# C64 Den

A cozy Commodore 64 corner for your PC. Pick a game from a blue C64-style menu and it plays on a 1970s TV with twinkling lights around it. Or click PROGRAM and write BASIC like it's 1985.

by Brian Yonek

![The Den menu beside the retro TV](docs/hero.png)

## What it does

- **A menu, and a TV for a screen.** The Den is where you choose what to do. Everything you run (a game, or your own program) plays on a retro TV with rounded corners and no window border. It opens *beside* the Den and never on top of it. Drag it anywhere, resize it, or send it full screen on a second display or a real TV.
- **It switches on like a real set.** A bright line, a flash of static, a click, then the C64 starts up on screen (`LOAD"*",8,1`, `RUN`) and your game appears.
- **Disk drives.** A little 1541 drive sits beside the TV for each disk drive the game uses. Click its lever to swap disks, add up to four drives, and the Den remembers them for each game.
- **Twinkling lights.** Holiday lights around the TV on the right days, in six bulb shapes, with a COLOR knob that changes their color. Or turn them on any day of the year.
- **Program it yourself.** Click PROGRAM for a real blue READY. screen. Save your work to a file in a folder you can find.
- **A library, not just a launcher.** Searchable list of your games with a "where I left off" notes box for each one, and last played dates.
- **Find games and coding books from inside the app.** Search the Internet Archive for C64 software, and for old C64 programming books and manuals.
- **A built-in guide.** Click HELP.
- **Unzip and run.** No installer, no Python. The emulator ([VICE](https://vice-emu.sourceforge.io/)) is included. Your games, programs and notes all live in the one folder.

## Get it

1. Download `C64Den.zip` from the [latest release](../../releases/latest).
2. Unzip it anywhere. Keep the folder together (`C64Den.exe`, `VICE/`, `assets/`).
3. Run `C64Den.exe`.

Windows, 64-bit. Built and tested on Windows 11. The exe isn't code-signed, so Windows SmartScreen may say "Windows protected your PC". Choose **More info**, then **Run anyway**.

### Antivirus warnings

C64 Den is a Python program packaged into an exe with PyInstaller, and the exe isn't code-signed. A few antivirus engines flag that kind of package on sight, whatever is inside it. So you may see a warning, and the exe may be flagged on a scan.

I've scanned several builds on VirusTotal, and the results are nearly the same every time. Only 2 to 4 engines out of roughly 55 to 60 flag the exe, and it's mostly the same few (Bkav Pro, CrowdStrike Falcon, SecureAge, and sometimes DeepInstinct). Every label is a generic malware or machine-learning guess, and none has ever named a malware family. I'm confident these are machine-learning false alarms caused by the PyInstaller packaging, not by anything in the code. Perform a local scan on the full folder, don't just take my word for it:

- All of the code is in this repo (`c64den.pyw`, one file you can read).
- The exe is built on GitHub's servers by the public workflow in `.github/workflows/build-exe.yml`, and the VICE download is checked against a fixed hash.
- You can build it yourself (see "Build it yourself" below), or skip the exe and run `c64den.pyw` with Python.
- You can scan the exe yourself: unzip the release and upload `C64Den.exe` to [VirusTotal](https://www.virustotal.com).

Every build makes a different exe, so a scan only describes the build it was run on. I've stopped posting a score for each build, because it would say the same thing each time.

## Quick start

![The Den menu](docs/screen-den.png)

- **Add games.** Click **FIND GAMES**, or click **GAMES FOLDER**, drop in your own `.d64 .d71 .d81 .g64 .t64 .tap .prg .crt` files (subfolders are fine) and click **REFRESH**.
- **Play.** Pick one and click **RUN** (or double-click it, or press Enter). The TV opens beside the Den. Move the mouse over the TV and your keyboard goes to the game. **F12** opens VICE's own menu for joystick settings and more. For disks, use the drive beside the TV (see Disk drives below). **STOP**, or the TV's red power button, closes the game.
- **Notes.** Type in the *where I left off* box. They save on their own. They're reminders, not game saves.

## The TV

![The same TV with six kinds of holiday lights](docs/tv-lights.png)

The lights come on by themselves on the right days: little warm-white bulbs in December, hearts in early February, shamrocks to St. Patrick's Day, Easter eggs in the two weeks before Easter, stars in early July, pumpkins in October. They twinkle.

- Click the TV's **COLOR knob** to change their color (holiday colors, warm white, multicolor, red, green, blue). It remembers.
- Prefer them all year? **OPTIONS > TV LIGHTS > ALWAYS ON** turns them on any day, and **OPTIONS > LIGHT STYLE** picks the bulb shape whatever the date (hearts in July is allowed).

| Do this | To get this |
| --- | --- |
| Drag the TV's frame | Move it (to another monitor, even) |
| Mouse wheel over the frame, or drag the bottom-right corner | Resize it. The shape stays fixed |
| Double-click the frame | Full screen on whichever monitor it's on. Double-click again to go back |
| Right-click the frame | Menu: turn off, full screen, bigger, smaller, keep on top, light color and style, twinkle on or off |
| Click the red **POWER** button | Turn the TV off. This closes the game, so save your work first |

## Disk drives

![The TV with three disk drives beside it](docs/drives.png)

A game that starts from a disk puts a 1541 drive beside the TV, with that disk in it. The label across the top shows the file name and its folder. The drive follows the TV around.

- **Click a drive** to pick a disk. The list shows the other disks from the same game folder (Disk 1, Disk 2, Side B...), **PICK ANOTHER FILE** finds any disk on your computer, and **TAKE THE DISK OUT** empties the drive. Press RETURN in the game if it asks.
- **+ ADD A DRIVE** adds drive 9, 10 or 11 (a few games use more than one drive). The small **x** on a drive takes it away again.
- The Den remembers your drives for each game. Drive 8 always starts with the disk you ran, the others come back as you left them.
- The red light blinks and stays lit for random stretches for a few seconds after a disk goes in. That's a show. With real disk speed on, **OPTIONS > REAL DRIVE LIGHTS** makes it follow the drive's real light instead, at the cost of slowing the game by up to a fifth.

When a game starts, the TV shows the C64 starting up before your game takes over:

![The C64 start-up screen on the TV](docs/boot.png)

## Program it yourself

Click **PROGRAM** and move the mouse over the TV. You're at a real C64's READY. prompt. Type BASIC like it's 1985:

```
10 PRINT "HELLO"
20 GOTO 10
RUN
```

Save your work with `SAVE"MYGAME",8`. That makes a plain file called `mygame` in the `programs` folder next to the app (the C64 doesn't add `.prg`), so your programs are just files you can back up, copy or share. `LOAD"MYGAME",8` brings one back, and `LOAD"$",8` then `LIST` shows everything you've saved. Your programs also appear in the game list as **MY: NAME**; double-click one to load and run it. A sample called HELLO is there to start with.

HELP > PROGRAMMING has a one-page cheat sheet, and OPTIONS > OPEN THE PROGRAMS FOLDER opens the folder.

## Find games

![Find games](docs/screen-find.png)

Click **FIND GAMES**, type a name, and press **SEARCH** (or just press it to see the most popular games). Click a game to put a check in the box, then **DOWNLOAD**.

- Titles with adult words in them are hidden. It goes by the title only, so it's a blunt filter: it can miss some, and may hide an odd harmless one. Adults who want them can untick **HIDE ADULT TITLES IN FIND GAMES** in OPTIONS.
- Up to **3 games** can be checked at a time, and results come **10 to a page**, so it never hammers anything.
- Files download **one at a time** with a progress bar. Files bigger than 25 MB are skipped.
- Each game goes into its own folder under `games/` and shows up in your list.
- Everything you've downloaded is remembered. **MY DOWNLOADS** lists it all, flags any whose files you've deleted, and lets you check one to get it again.

## Coding help

![Coding help](docs/screen-coding.png)

Stuck? Click **CODING HELP**. It searches the Internet Archive's C64 books and manuals (the Programmer's Reference Guide, assembly books, graphics and sound books and more). Pick one and press **READ ONLINE** to open it in your browser, or **DOWNLOAD** to keep a copy in the `books` folder (it shows you the file there; you open it yourself).

The **ASK THE WEB** buttons take whatever you typed to C64-Wiki, Codebase64, a full-text search *inside* the archive's books, or a general web search, all in your normal browser. Only get books you're comfortable having; the archive hosts scans of out-of-print titles.

## Help

![Help](docs/screen-help.png)

**HELP** is a built-in guide with a page for each topic: getting started, finding games, playing (including VICE's handy keys like warp speed and quick save), the TV, programming, coding help, options, troubleshooting and about. It also covers the "Windows protected your PC" prompt.

## Options

The OPTIONS button has:

- **Old TV screen look (CRT):** soft scan lines and glow, like a real tube. On by default.
- **Real disk speed:** no fast-forward. You watch the LOAD, the SEARCHING and the drive noise, and you wait, like in 1985. Off by default, so games start fast.
- **Real drive lights:** only for real disk speed. The red light on each drive follows the drive's actual light, so you see it work as the game reads the disk. Checking the light stops the game for a moment, about four times a second, which slows the game by up to a fifth, so it's off by default. Without it, the red light blinks and stays lit for random stretches for a few seconds after a disk goes in. In the default fast mode VICE never runs the drive at all, so there is no real light to follow.
- **TV sounds:** a quiet click and hum when the TV turns on and off, and a soft bit of drive noise while a game starts. On by default.
- **TV lights** and **light style:** see above.
- **How to program the C64**, **find VICE** (only if the Den can't find it) and **open the programs folder**.

The screen and loading choices count from the next game you run.

## About the games

C64 Den **does not include any games**. The FIND GAMES search reads the Internet Archive's public C64 software collection, which holds a huge mix: free software, public domain disks, demos, and also commercial titles whose rights holders may not have approved their release. The app can't tell which is which. **Only download and play games you own or that were released for free**, and check the rules where you live. The first time you download, the app asks you to confirm that, and the FIND GAMES window says it too. This project isn't affiliated with the Internet Archive or the VICE team.

**Trademarks.** Commodore, Commodore 64, C64 and related names and logos are trademarks of their respective owners. They're used here only to say what this app works with. C64 Den is an independent hobby project and isn't affiliated with, sponsored by or endorsed by any owner of those trademarks.

## Build it yourself

You need Python 3.13 on Windows. Tkinter ships with it; the only extra package is Pillow (for the TV picture and lights).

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

**Build with GitHub Actions.** The workflow in `.github/workflows/build-exe.yml` builds the exe on a Windows runner, downloads VICE, packages `C64Den.zip` and publishes it as a release. Run it from the Actions tab (**Build Windows exe**, then **Run workflow**). It keeps only the newest two releases. To change the VICE version, edit the two `VICE_` lines at the top of the file.

## How it works

The whole app is one Python file, `c64den.pyw`, plus the TV and disk drive pictures in `assets/`.

- VICE is a separate program. The Den finds its window by process id, strips the title bar and re-parents it into the glass of the TV using Win32 calls through `ctypes`. The SDL2 build of VICE is used on purpose: the GTK build insists on its own size and position and doesn't embed well.
- The TV is a normal Tk window with its title bar stripped and a see-through colour key for the rounded corners. The picture is clipped to a rounded region to match the tube. Windows doesn't hand the keyboard to a window living inside another program's frame, so the Den hands it back whenever the TV is active.
- The disk drives are a second borderless window that sits beside the TV and follows it. Each drive is a photo with two lever poses and drawn-on lights. The window is a no-activate tool window, so clicking it never takes the keyboard from the game. To change a disk the Den starts VICE with its remote monitor listening on a free port on `127.0.0.1` only (this computer, nothing from outside), then sends `attach` and `detach` commands to it. Drives 9 to 11 are switched on the same way. Each game's drives are saved in `den_data.json`.
- The lights are small PIL-drawn sprites placed along a path around the TV and flipped between lit and dim. They're hard-edged on purpose: the window's colour key can't do partial transparency.
- The power-on and start-up screens are drawn over the glass. The start-up text is rendered with the C64's own character ROM that ships with VICE.
- Programming mode starts VICE with drive 8 pointed at the `programs` folder (a host-file-system drive), so `SAVE"NAME",8` writes a real file.
- Game and book search use the Internet Archive's public search and metadata endpoints. No account or key needed. The limits (3 checked, 10 per page, 25 MB, one file at a time) are constants near the top of the file.
- Everything the app remembers is in `den_data.json` next to the exe. A damaged file is renamed to `den_data.bad.json` instead of being silently thrown away.

## Known rough edges

- Windows only. The TV needs Win32 window embedding.
- Multi-disk games show each disk as its own entry. Swap disks by clicking the drive beside the TV.
- Only the disk in drive 8 starts automatically. Drives 9 to 11 matter only to the few games that use more than one drive. Most multi-disk games just want you to swap the disk in drive 8.
- The drive's red light is a show for a few seconds after a disk goes in, unless you turn on OPTIONS > REAL DRIVE LIGHTS (real disk speed only, slows the game by up to a fifth).
- Archive items that hold only a zip file aren't downloadable yet.
- Two games with the same file name in different folders look identical in the list.
- Renaming a game file loses its notes.
- The TV doesn't remember its position or size between runs, and it doesn't move out of the way if you drag the Den over it afterward.

## Credits and licenses

C64 Den's own code is released under the [MIT License](LICENSE). VICE and the games you play are not covered by it.

- The TV picture (`assets/tv.jpg`) and the disk drive pictures (`assets/drive_*.png`, `assets/led_*.png`) were created by Brian Yonek using Google Gemini.
- Emulation by [VICE](https://vice-emu.sourceforge.io/), the Versatile Commodore Emulator, which is free software under the GNU GPL. The release zip bundles an unmodified VICE build along with its license (`VICE/COPYING`). The VICE source code for that exact version (3.10) is at [github.com/VICE-Team/svn-mirror](https://github.com/VICE-Team/svn-mirror/releases/tag/3.10.0), and the build comes from the same project's official release.
- [Pillow](https://python-pillow.org/) draws and scales the TV picture and lights.
- Games and books found through the app belong to their respective authors and publishers.
