"""C64 Den - a little game library that launches your games in VICE.
Author: Brian Yonek
"""
import io
import json
import math
import os
import random
import queue
import re
import socket
import struct
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.parse
import urllib.request
import wave
import webbrowser
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox
from tkinter import font as tkfont

if getattr(sys, "frozen", False):
    # Built exe: use the folder the exe sits in, not PyInstaller's temp folder
    HERE = Path(sys.executable).resolve().parent
else:
    HERE = Path(__file__).resolve().parent
GAMES = HERE / "games"
BOOKS = HERE / "books"        # manuals and books you download from the CODING HELP window
PROGRAMS = HERE / "programs"  # where the programs you write on the C64 are saved (drive 8 is this folder)
DATA = HERE / "den_data.json"
def free_port():
    """A spare port on this computer for VICE's remote monitor."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


DISK_TYPES = {".d64", ".d71", ".d81", ".g64"}  # what the SWAP DISK list offers
TYPES = {".d64", ".d71", ".d81", ".g64", ".t64", ".tap", ".prg", ".crt"}
BLUE, LIGHT, FONT = "#40318D", "#A5A5FF", ("Courier New", 12, "bold")


try:
    from PIL import Image, ImageDraw, ImageFilter, ImageTk
except ImportError:  # the TV frame is optional; without Pillow the TV window is plain black
    Image = ImageTk = None

# Where the TV picture's glass is, as fractions of the image (left, top, right, bottom)
TV_GLASS = (195 / 1152, 205 / 864, 796 / 1152, 665 / 864)
TV_RATIO = 1152 / 864
TV_GLASS_RADIUS = 34  # how round the picture's corners are, in photo pixels
# The floating TV: the part of the photo that is the TV, its rounded body (the rest is see-through),
# and the colour Windows treats as "see-through".
TV_CROP = (46, 52, 1106, 812)  # the body plus a margin for the lights to hang in
TV_BODY = (88, 94, 1064, 770)
TV_RADIUS = 42
# The light colours the TV's COLOR knob cycles through. The first one is the holiday's own colours.
LIGHT_SETS = [("HOLIDAY", None),
              ("WARM WHITE", ["#ffcf7a"]),
              ("MULTICOLOR", ["#ff3b30", "#2fd24f", "#3d7bff", "#ffd028", "#ff8a1f"]),
              ("RED", ["#ff3030"]), ("GREEN", ["#31d64e"]), ("BLUE", ["#4a82ff"])]
# Each holiday: the shape of its bulbs and their usual colours.
HOLIDAYS = {"candle": ["#ffcf7a"],
            "heart": ["#ff3b5c", "#ff8fb1", "#ffe6ee"],
            "shamrock": ["#2fd24f", "#9dff9d"],
            "egg": ["#ff9ec4", "#9fd8ff", "#fff08a", "#b8f5b0"],
            "star": ["#ff3030", "#ffffff", "#4a82ff"],
            "pumpkin": ["#ff8a1f", "#9b5cff"]}


def easter(year):
    """Easter Sunday (the usual calendar sum for the Gregorian calendar)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e, f = b // 4, b % 4, (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    n = h + l - 7 * m + 114
    return date(year, n // 31, n % 31 + 1)


def holiday(today=None):
    """Which holiday's lights is it? Returns a key of HOLIDAYS, or None on an ordinary day."""
    t = today or date.today()
    if t.month == 12:
        return "candle"
    if t.month == 10:
        return "pumpkin"
    if t.month == 2 and t.day <= 14:
        return "heart"
    if t.month == 3 and t.day <= 17:
        return "shamrock"
    if 0 <= (easter(t.year) - t).days <= 14:
        return "egg"
    if t.month == 7 and t.day <= 7:
        return "star"
    return None


# ---- the TV's sounds, made up on the spot (no sound files to ship)
SOUND_RATE = 22050


def make_sound(kind):
    """A tiny WAV as bytes: 'on' (click, thump, a swell of static), 'off' (click, falling tone, tick)
    or 'tick' (the knob)."""
    rnd = random.Random(5)
    out = []

    def add(seconds, fn):
        for i in range(int(SOUND_RATE * seconds)):
            out.append(fn(i / SOUND_RATE, i / (SOUND_RATE * seconds)))
    click = lambda t, u: rnd.uniform(-1, 1) * (1 - u) ** 3 * 0.8
    if kind == "load":  # a disk drive getting going: a soft motor hum with the head stepping now and then
        motor = lambda t, u: (math.sin(2 * math.pi * 88 * t) * 0.5 + rnd.uniform(-1, 1) * 0.25) * min(1, u * 8, (1 - u) * 6) * 0.3
        t = 0.0
        while t < 1.5:
            gap = rnd.uniform(0.05, 0.16)
            add(gap, motor)
            add(0.014, lambda t, u: rnd.uniform(-1, 1) * (1 - u) ** 2 * 0.7 + math.sin(2 * math.pi * 210 * t) * (1 - u) * 0.3)
            t += gap + 0.014
    elif kind == "tick":
        add(0.012, click)
    elif kind == "on":
        add(0.02, click)
        add(0.14, lambda t, u: math.sin(2 * math.pi * 62 * t) * (1 - u) ** 2 * 0.55)
        add(0.35, lambda t, u: rnd.uniform(-1, 1) * math.sin(math.pi * u) ** 2 * 0.16)
    else:
        add(0.02, click)
        add(0.3, lambda t, u: math.sin(2 * math.pi * (1500 * t - 2600 * t * t)) * (1 - u) ** 1.5 * 0.35)
        add(0.012, click)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SOUND_RATE)
        gain = 0.14 if kind == "load" else 0.4  # kept quiet on purpose
        w.writeframes(b"".join(int(max(-1, min(1, v * gain)) * 32000).to_bytes(2, "little", signed=True) for v in out))
    return buf.getvalue()


TV_KNOB = (1013, 454, 22)  # the COLOR knob in the photo: centre x, y and how far from it still counts
TV_KEY = "#010101"
TV_POWER = (896, 498, 940, 522)  # the red POWER button in the photo (clicking it turns the TV off)
TV_CW, TV_CH = TV_CROP[2] - TV_CROP[0], TV_CROP[3] - TV_CROP[1]


def sample_prg():
    """A tiny tokenized BASIC program (what the C64 keeps in memory), so there is something to LOAD on day one:
    10 PRINT CHR$(147);"HELLO FROM MY C64 DEN"
    20 FOR I=0 TO 15:POKE 53280,I:FOR J=1 TO 150:NEXT J,I
    30 GOTO 20"""
    lines = [(10, b'\x99\xc7(147);"HELLO FROM MY C64 DEN"'),
             (20, b"\x81I\xb20\xa415:\x9753280,I:\x81J\xb21\xa4150:\x82J,I"),
             (30, b"\x8920")]
    out, addr = bytearray(b"\x01\x08"), 0x0801
    for number, text in lines:
        addr += 5 + len(text)
        out += addr.to_bytes(2, "little") + number.to_bytes(2, "little") + text + b"\x00"
    return bytes(out + b"\x00\x00")


HELP_TEXT = """PROGRAMMING THE C64, THE OLD WAY

Click PROGRAM. You get the blue READY. screen.
Move the mouse over the TV, then just type.

  10 PRINT "HELLO"
  20 GOTO 10
  RUN          start it     (Esc is the RUN/STOP key)
  LIST         show your program
  NEW          wipe it and start over

SAVE YOUR WORK (it becomes a file in the PROGRAMS folder):
  SAVE"MYGAME",8        makes a file called mygame in the
                        PROGRAMS folder (the C64 adds no .prg)
  SAVE"@0:MYGAME",8     saves over an older one
LOAD IT BACK:
  LOAD"MYGAME",8        then type RUN
SEE WHAT YOU HAVE SAVED:
  LOAD"$",8             then type LIST
  (the sample program is called HELLO)

Your saved programs also show up in the game list
as MY: NAME, so you can run one with a double-click.

KEYS: Esc = RUN/STOP, Home = HOME, Backspace = DEL,
F1 to F8 are the C64's function keys.
F12 opens VICE's own menu.

STUCK? Click CODING HELP for old C64 books and manuals
(Programmer's Reference Guide and more) and web searches."""

DOWNLOAD_NOTICE = """C64 Den doesn't include or host any games. The Internet Archive's C64 library holds free software and public domain disks, but also commercial games that are still under copyright.

Only download games you own a license for, or that were released for free. What you download is your responsibility, and the rules where you live apply.

Do you want to go ahead?"""

# The HELP window: (topic name, text). The programming page is HELP_TEXT above.
HELP_TOPICS = (
    ("GETTING STARTED", """C64 DEN IN A MINUTE

The Den is your menu. Pick something in the list and click RUN
(or double-click it). It plays on a little retro TV that opens
beside the Den.

No games yet? Click FIND GAMES. Or click GAMES FOLDER, drop in
your own disk, tape or cartridge files (.d64 .d71 .d81 .g64
.t64 .tap .prg .crt), then click REFRESH.

Want to write your own program? Click PROGRAM.

Stuck on something? Click CODING HELP for old C64 books, or
read the other pages in this guide.

Everything lives in the folder next to C64Den.exe, so you can
move that folder or back it up and take it all with you."""),
    ("FINDING GAMES", """FIND GAMES

It searches archive.org's C64 software library. Type part of a
name and press SEARCH, or just press SEARCH to see the most
popular. Click a game to check it (up to 3 at a time), then
press DOWNLOAD. It shows up in your list when it's done.

MY DOWNLOADS lists everything you got before, so you can get a
game again if you deleted its files.

The search hides titles with adult words in them. It goes by the
title only, so it's a blunt filter: it can miss some, and it may
hide an odd harmless one. If you're an adult and want them, untick
HIDE ADULT TITLES in OPTIONS.

Only download games you own a license for, or that were released
for free. Many titles in the archive are still under copyright.
What you download is your responsibility, and archive.org's own
terms apply. The first time you download, the Den asks you to
confirm that.

Your own game files work too: put them in the GAMES FOLDER."""),
    ("PLAYING", """PLAYING

The TV opens by itself. Move the mouse over it and your keyboard
goes to the game. If a game wants a joystick, plug in a USB
gamepad before you start, or try these:

  Alt+Shift+J   turns the keyboard joystick on or off
  Alt+J         swaps joystick ports (some games want port 1)
  F12           VICE's own menu: joystick keys, sound, disks

HANDY KEYS (these are VICE's)
  Alt+W   warp speed, great for long loads (press again to stop)
  Alt+P   pause
  Alt+F11 quick save   Alt+F10 quick load (like a save state)
  Alt+F9  reset
  Esc     the C64's RUN/STOP key

Text adventures and some games say PRESS SPACE or PRESS RETURN
when they're ready. Click the TV area once if keys do nothing.

DISK DRIVES
Disk drives show up beside the TV. Drive 8 holds the disk you
started. When a game asks for another disk ("PLEASE INSERT SIDE
B"), click the drive's lever: the list shows the other disks from
the same game folder, and PICK ANOTHER FILE finds any disk on your
computer. Press RETURN in the game if it asks.
The + button adds drive 9, 10 and 11 (a few games use more than
one drive). The Den remembers your drives for each game.

STOP (or the TV's red power button) closes the game."""),
    ("THE TV", """THE TV

  Drag the TV            move it, even to another screen
  Mouse wheel on it      bigger or smaller
  Drag the bottom right  resize
  Double-click it        full screen (again to go back)
  Right-click it         turn off, full screen, bigger, smaller,
                         keep on top, light color and style
  Red POWER button       turns it off and closes the game
  COLOR knob             click to change the light color

The TV always opens beside the Den and never on top of it. If
there isn't room on either side the Den slides to the screen
edge to make some.

The lights come on during holidays by themselves (Christmas
candles in December, hearts around Valentine's, and so on).
OPTIONS > TV LIGHTS > ALWAYS ON turns them on any day, and
OPTIONS > LIGHT STYLE picks the bulb shape."""),
    ("PROGRAMMING", None),
    ("CODING HELP", """CODING HELP

Click CODING HELP to find old C64 books and manuals on
archive.org, like the Programmer's Reference Guide, assembly
books, and graphics and sound books.

  FIND BOOKS     search by topic: sprite, sid, assembly, basic
  READ ONLINE    opens the book in your browser
  DOWNLOAD       saves it in the books folder and shows it there
  MY BOOKS       opens the books folder

The ASK THE WEB buttons send whatever you typed to C64-Wiki,
Codebase64, a search inside the archive's books, or a normal
web search. They open in your browser.

Tip: title searches miss a lot. INSIDE THE BOOKS searches the
full text of every book, so try that for things like raster
interrupt."""),
    ("OPTIONS", """OPTIONS

  CRT LOOK            scanlines and a little blur, like a real set
  REAL DISK SPEED     loads the slow, noisy old way, with drive
                      sounds. Off by default so games start fast
  REAL DRIVE LIGHTS   with REAL DISK SPEED on, the red light on each
                      drive follows the real drive light. Checking it
                      slows the game by up to a fifth, so it is off
                      by default. Without it the light flickers for
                      a few seconds after a disk goes in
  TV SOUNDS           the click and hum when the TV switches on
                      and off, and a quiet bit of drive noise
  HIDE ADULT TITLES   keeps adult titles out of FIND GAMES. On by
                      default. Untick it if you want them. They
                      show up on your next search
  TV LIGHTS           holidays only, always on, or off
  LIGHT STYLE         by the date, or pick bulbs, hearts,
                      shamrocks, eggs, stars or pumpkins
  FIND VICE           point the Den at x64sc.exe if it ever can't
                      find the emulator (it normally does)
  OPEN THE PROGRAMS FOLDER

Screen and loading choices count from the next game you run."""),
    ("TROUBLESHOOTING", """IF SOMETHING GOES WRONG

Windows says "protected your PC" when I run it
  C64 Den isn't signed with a paid certificate. Click More info,
  then Run anyway. You can see the source on GitHub.

It says VICE can't be found
  Keep the VICE folder next to C64Den.exe. Or use OPTIONS >
  FIND VICE and pick x64sc.exe yourself.

A game doesn't start or shows the wrong thing
  Try another file for the same game, or a different side of the
  disk. Some need a key press. Some are cracks that just don't
  work. Alt+F9 resets it.

Loading is too fast, or too slow
  OPTIONS > REAL DISK SPEED changes that. Alt+W speeds up a load.

No sound
  Check the Windows volume mixer for x64sc.exe, and OPTIONS > TV
  SOUNDS. F12 has VICE's own sound settings.

The TV is too small or too big
  Mouse wheel over it, or double-click for full screen.

Where are my things?
  Next to C64Den.exe: games, programs, books, and den_data.json
  (your notes and settings)."""),
    ("ABOUT", """ABOUT

C64 Den is a free hobby project, MIT licensed. The retro TV
picture was made by the author in Gemini.

The Commodore 64 is played by VICE, the Versatile Commodore
Emulator (GPL), included with this app. Its source is at
github.com/VICE-Team/svn-mirror (release 3.10.0).

Games and books come from archive.org, a library, and are not
part of this app. They belong to their authors and publishers.

TRADEMARKS
Commodore, Commodore 64, C64 and related names and logos are
trademarks of their respective owners. They're used here only
to say what this app works with. C64 Den is an independent
hobby project. It isn't affiliated with, sponsored by or
endorsed by any owner of those trademarks, the Internet
Archive, or the VICE team.

Source and downloads:
github.com/tinybuddha73/Commodore64_Den"""),
)



def asset(name):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "assets" / name


try:
    import winsound
except ImportError:
    winsound = None
WIN = sys.platform == "win32"
if WIN:
    import ctypes
    from ctypes import wintypes
    U = ctypes.windll.user32
    U.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
    U.SetFocus.argtypes = [wintypes.HWND]
    U.GetFocus.restype = wintypes.HWND
    U.GetForegroundWindow.restype = wintypes.HWND
    U.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    U.GetAncestor.restype = wintypes.HWND
    U.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    U.MonitorFromWindow.restype = wintypes.HANDLE
    U.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    U.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    U.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
    U.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                               ctypes.c_int, ctypes.c_int, wintypes.UINT]
    ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def vice_window(pid):
        """Find the visible top-level window that belongs to this process id."""
        found = []

        def each(hwnd, _):
            owner = wintypes.DWORD()
            U.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == pid and U.IsWindowVisible(hwnd):
                found.append(hwnd)
            return True

        U.EnumWindows(ENUM(each), 0)
        return found[0] if found else None

    def embed_window(hwnd, parent_hwnd):
        """Strip the title bar and borders, then make it a child of parent_hwnd."""
        style = U.GetWindowLongW(hwnd, -16) & 0xFFFFFFFF
        style &= ~(0x00C00000 | 0x00040000 | 0x80000000 | 0x00080000 | 0x00020000 | 0x00010000)
        U.SetWindowLongW(hwnd, -16, style | 0x40000000)
        U.SetParent(hwnd, parent_hwnd)

    def round_corners(widget, w, h, radius):
        """Clip a widget (and anything inside it, like VICE's screen) to a rectangle with rounded corners."""
        gdi = ctypes.windll.gdi32
        gdi.CreateRoundRectRgn.restype = wintypes.HANDLE
        U.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HANDLE, wintypes.BOOL]
        rgn = gdi.CreateRoundRectRgn(0, 0, int(w) + 1, int(h) + 1, int(radius * 2), int(radius * 2))
        U.SetWindowRgn(widget.winfo_id(), rgn, True)  # Windows owns the region from here on

    class _MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    def monitor_rect(widget):
        """(left, top, right, bottom) of the screen this widget's window is mostly on."""
        top = U.GetAncestor(widget.winfo_id(), 2)
        mon = U.MonitorFromWindow(wintypes.HWND(top), 2)
        info = _MONITORINFO()
        info.cbSize = ctypes.sizeof(info)
        U.GetMonitorInfoW(mon, ctypes.byref(info))
        r = info.rcMonitor
        return r.left, r.top, r.right, r.bottom

    def strip_frame(widget):
        """Take the title bar and border off a Tk window. It stays a normal window (taskbar, focus)."""
        top = U.GetAncestor(widget.winfo_id(), 2)
        style = U.GetWindowLongW(top, -16) & 0xFFFFFFFF
        style &= ~(0x00C00000 | 0x00040000 | 0x00080000 | 0x00020000 | 0x00010000)
        U.SetWindowLongW(top, -16, style)
        U.SetWindowPos(top, None, 0, 0, 0, 0, 0x27)  # no move, no size, no z-order, frame changed

    def size_window(hwnd, width, height):
        U.SetWindowPos(hwnd, None, 0, 0, max(width, 1), max(height, 1), 0x4 | 0x40)


def load_data():
    try:
        return json.loads(DATA.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"vice": "", "games": {}}
    except (OSError, ValueError):
        # Keep the damaged file so notes aren't lost for good
        DATA.replace(DATA.with_suffix(".bad.json"))
        return {"vice": "", "games": {}}


# ---- archive.org finder: small, polite, sequential. No account or key needed.
UA = "C64Den/2.0"
SEARCH_URL = "https://archive.org/advancedsearch.php"
PAGE = 10                    # results per page
MAX_PICK = 3                 # games checked per download
MAX_FILE = 25 * 1024 * 1024  # skip any single file bigger than this


def http_open(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30)


# Find Games hides adult titles. The archive's C64 library has some, and there's no flag for them,
# so this is a word list on the title. It's a blunt filter: it can miss some and may hide an odd good game.
ADULT_WORDS = ("sex", "sexy", "porn", "porno", "erotic", "erotica", "nude", "nudes", "adult", "adults",
               "xxx", "playboy", "penthouse", "playgirl", "hardcore", "nympho", "topless", "hentai")
ADULT_FILTER = " AND NOT (title:(" + " OR ".join(ADULT_WORDS) + ') OR title:"strip poker")'


def ia_search(words, page, hide_adult=True):
    """Return (total, [(identifier, title)]) for C64 software on archive.org, most popular first."""
    terms = [t for t in (re.sub(r"[^A-Za-z0-9]", "", w) for w in words.split()) if t]
    q = "mediatype:software AND collection:softwarelibrary_c64"
    if terms:
        q += " AND title:(" + " AND ".join(terms) + ")"
    if hide_adult:
        q += ADULT_FILTER
    params = urllib.parse.urlencode([("q", q), ("fl[]", "identifier"), ("fl[]", "title"),
                                     ("rows", PAGE), ("page", page),
                                     ("sort[]", "downloads desc"), ("output", "json")])
    with http_open(SEARCH_URL + "?" + params) as resp:
        found = json.load(resp)["response"]
    rows = []
    for doc in found["docs"]:
        title = doc.get("title", doc["identifier"])
        rows.append((doc["identifier"], title[0] if isinstance(title, list) else title))
    return found["numFound"], rows


def ia_files(identifier):
    """Game files (disk, tape, cartridge images) inside one archive.org item: [(name, size)]."""
    with http_open("https://archive.org/metadata/" + urllib.parse.quote(identifier)) as resp:
        files = json.load(resp).get("files", [])
    out = []
    for f in files:
        name, size = f.get("name", ""), int(f.get("size") or 0)
        if "/" not in name and Path(name).suffix.lower() in TYPES and 0 < size <= MAX_FILE:
            out.append((name, size))
    return out


def safe_name(text):
    return re.sub(r"[^\w.\-()\[\]+,& ]", "_", text).strip(" .")[:90] or "game"


class Finder:
    """FIND GAMES window: search archive.org, check up to 3 games, download them."""

    def __init__(self, app):
        self.app, self.root = app, app.root
        self.rows, self.picked = [], {}   # rows on screen; checked games {identifier: title}
        self.page, self.total, self.mode, self.busy = 1, 0, "search", False
        self.events = queue.Queue()
        win = self.win = tk.Toplevel(self.root)
        win.title("C64 Den: Find Games")
        win.geometry("820x640")
        win.configure(bg=LIGHT, padx=14, pady=14)
        scr = tk.Frame(win, bg=BLUE, padx=12, pady=8)
        scr.pack(fill="both", expand=True)
        app.label(scr, "**** FIND GAMES ****").pack()
        app.label(scr, "FROM ARCHIVE.ORG. ONLY DOWNLOAD GAMES YOU OWN").pack()
        app.label(scr, "A LICENSE FOR, OR THAT WERE RELEASED FREE.").pack()
        app.label(scr, "WHAT YOU DOWNLOAD IS YOUR RESPONSIBILITY.").pack()
        top = tk.Frame(scr, bg=BLUE)
        top.pack(fill="x", pady=6)
        app.label(top, "SEARCH:").pack(side="left")
        self.query = app.entry(top)
        self.query.pack(side="left", fill="x", expand=True, padx=6)
        self.query.bind("<Return>", lambda _: self.search(1))
        self.btn_search = self.button(top, "SEARCH", lambda: self.search(1))
        self.btn_mine = self.button(top, "MY DOWNLOADS", self.show_mine, pad=(8, 0))
        self.count = app.label(scr, "")
        self.count.pack(anchor="w")
        self.list = tk.Listbox(scr, font=FONT, bg=BLUE, fg=LIGHT, relief="solid", activestyle="none",
                               selectbackground=BLUE, selectforeground=LIGHT, exportselection=False)
        self.list.pack(fill="both", expand=True)
        self.list.bind("<Button-1>", self.click)
        self.list.bind("<space>", lambda _: self.toggle(self.list.index("active")))
        self.bar = tk.Canvas(scr, height=18, bg=BLUE, highlightthickness=1, highlightbackground=LIGHT)
        self.bar.pack(fill="x", pady=(6, 0))
        self.status = app.label(scr, "TYPE A NAME AND PRESS SEARCH, OR JUST PRESS SEARCH FOR THE MOST POPULAR.")
        self.status.pack(anchor="w")
        foot = tk.Frame(scr, bg=BLUE)
        foot.pack(fill="x", pady=(6, 0))
        self.btn_prev = self.button(foot, "PREV", lambda: self.search(self.page - 1), pad=(0, 8))
        self.btn_next = self.button(foot, "NEXT", lambda: self.search(self.page + 1), pad=(0, 8))
        self.btn_get = self.button(foot, "DOWNLOAD", self.download, pad=(0, 8))
        self.button(foot, "CLOSE", self.close, pad=(0, 0))
        win.protocol("WM_DELETE_WINDOW", self.close)
        self.update_buttons()
        self.search(1)

    def button(self, parent, text, cmd, pad=(8, 0)):
        b = tk.Button(parent, text=text, command=cmd, font=FONT, bg=LIGHT, fg=BLUE,
                      relief="flat", padx=10, disabledforeground=BLUE)
        b.pack(side="left", padx=pad)
        return b

    def close(self):
        self.app.finder = None
        self.win.destroy()

    def have(self, ident):
        rec = self.app.data.get("downloads", {}).get(ident)
        if not rec:
            return ""
        ok = all((GAMES / f).is_file() for f in rec["files"])
        return "  <DOWNLOADED>" if ok else "  <DOWNLOADED, FILES GONE>"

    def draw(self):
        self.list.delete(0, "end")
        for ident, title in self.rows:
            self.list.insert("end", ("[X] " if ident in self.picked else "[ ] ") + title + self.have(ident))
        self.count["text"] = f"CHECKED: {len(self.picked)} OF {MAX_PICK}"
        self.update_buttons()

    def update_buttons(self):
        pages = max(1, -(-self.total // PAGE))
        search = self.mode == "search"
        idle = not self.busy
        state = lambda ok: "normal" if ok else "disabled"
        self.btn_search["state"] = state(idle)
        self.btn_mine["state"] = state(idle)
        self.btn_prev["state"] = state(idle and search and self.page > 1)
        self.btn_next["state"] = state(idle and search and self.page < pages)
        self.btn_get["state"] = state(idle and bool(self.picked))
        self.btn_get["text"] = f"DOWNLOAD {len(self.picked)}" if self.picked else "DOWNLOAD"

    def click(self, event):
        self.toggle(self.list.nearest(event.y))
        return "break"

    def toggle(self, i):
        if self.busy or not 0 <= i < len(self.rows):
            return
        ident, title = self.rows[i]
        if ident in self.picked:
            del self.picked[ident]
        elif len(self.picked) >= MAX_PICK:
            self.status["text"] = f"ONLY {MAX_PICK} AT A TIME. UNCHECK ONE OR PRESS DOWNLOAD."
            return
        else:
            self.picked[ident] = title
        top = self.list.yview()[0]
        self.draw()
        self.list.yview_moveto(top)

    def show_mine(self):
        mine = self.app.data.get("downloads", {})
        self.mode = "mine"
        self.rows = sorted(((i, r["title"]) for i, r in mine.items()), key=lambda r: r[1].lower())
        self.total = len(self.rows)
        self.status["text"] = (f"{len(self.rows)} GAMES DOWNLOADED BEFORE. CHECK ANY TO GET THEM AGAIN."
                               if self.rows else "NOTHING DOWNLOADED YET.")
        self.draw()

    # ---- network work runs on a thread; it only talks to the screen through self.events
    def run_thread(self, job):
        self.busy = True
        self.update_buttons()
        threading.Thread(target=job, daemon=True).start()
        self.root.after(100, self.poll)

    def poll(self):
        try:
            while True:
                kind, *args = self.events.get_nowait()
                getattr(self, "on_" + kind)(*args)
        except queue.Empty:
            pass
        if self.busy and self.win.winfo_exists():
            self.root.after(100, self.poll)

    def search(self, page):
        if self.busy:
            return
        self.mode, words = "search", self.query.get()
        hide_adult = self.app.opts["hide_adult"].get()
        self.status["text"] = "SEARCHING ARCHIVE.ORG..."
        self.set_bar(0)

        def job():
            try:
                total, rows = ia_search(words, page, hide_adult)
                self.events.put(("results", page, total, rows))
            except Exception as err:
                self.events.put(("fail", "CAN'T REACH ARCHIVE.ORG: " + str(err)[:60]))
        self.run_thread(job)

    def on_results(self, page, total, rows):
        self.busy, self.page, self.total, self.rows = False, page, total, rows
        pages = max(1, -(-total // PAGE))
        self.status["text"] = (f"{total} GAMES FOUND. PAGE {page} OF {pages}. CLICK A GAME TO CHECK IT."
                               if rows else "NOTHING FOUND. TRY A SHORTER NAME.")
        self.draw()

    def on_fail(self, text):
        self.busy = False
        self.status["text"] = text
        self.draw()

    def confirm_rights(self):
        """Ask once, the first time anything is downloaded, and remember the answer."""
        if self.app.data.get("ack_downloads"):
            return True
        yes = messagebox.askyesno("C64 Den: before you download", DOWNLOAD_NOTICE, parent=self.win)
        if yes:
            self.app.data["ack_downloads"] = True
            self.app.save()
        return yes

    def download(self):
        if self.busy or not self.picked:
            return
        if not self.confirm_rights():
            self.status["text"] = "OK. NOTHING DOWNLOADED."
            return
        picks = list(self.picked.items())

        def job():
            results = []
            try:
                for n, (ident, title) in enumerate(picks, 1):
                    self.events.put(("status", f"GAME {n} OF {len(picks)}: LOOKING UP {title.upper()[:40]}"))
                    files = ia_files(ident)
                    if not files:
                        self.events.put(("status", f"NO GAME FILE IN {title.upper()[:40]}. SKIPPING."))
                        continue
                    folder = GAMES / safe_name(ident)
                    folder.mkdir(parents=True, exist_ok=True)
                    got = []
                    for k, (name, size) in enumerate(files, 1):
                        dest = folder / safe_name(name)
                        self.events.put(("status", f"GAME {n} OF {len(picks)}: FILE {k} OF {len(files)}: {name[:40]}"))
                        self.fetch(f"https://archive.org/download/{urllib.parse.quote(ident)}/{urllib.parse.quote(name)}",
                                   dest, size)
                        got.append(dest.relative_to(GAMES).as_posix())
                    results.append((ident, title, got))
                self.events.put(("done", results))
            except Exception as err:
                self.events.put(("fail", "DOWNLOAD STOPPED: " + str(err)[:60]))
        self.run_thread(job)

    def fetch(self, url, dest, size):
        part = dest.with_suffix(dest.suffix + ".part")
        done = 0
        with http_open(url) as resp, open(part, "wb") as out:
            while True:
                chunk = resp.read(64 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                self.events.put(("bar", done / size))
        if part.stat().st_size != size:
            part.unlink()
            raise OSError("FILE CAME DOWN THE WRONG SIZE")
        part.replace(dest)

    def set_bar(self, fraction):
        self.bar.delete("all")
        self.bar.create_rectangle(0, 0, int(self.bar.winfo_width() * min(fraction, 1)), 18, fill=LIGHT, width=0)

    def on_bar(self, fraction):
        self.set_bar(fraction)

    def on_status(self, text):
        self.status["text"] = text

    def on_done(self, results):
        self.busy = False
        stamp = datetime.now().strftime("%b %d %Y").upper()
        for ident, title, files in results:
            self.app.data.setdefault("downloads", {})[ident] = {"title": title, "files": files, "date": stamp}
        self.app.save()
        self.app.scan()
        self.picked.clear()
        self.set_bar(1)
        count = sum(len(f) for _, _, f in results)
        self.status["text"] = (f"GOT {len(results)} GAMES, {count} FILES. THEY'RE IN YOUR LIST NOW."
                               if results else "NOTHING DOWNLOADED.")
        self.draw()


BOOK_COLLECTIONS = "(collection:commodore_c64_books OR collection:commodore_c64_manuals)"
WEB_SEARCHES = (  # name, URL with {} for what you typed (opens in your normal browser)
    ("C64-WIKI", "https://www.c64-wiki.com/index.php?search={}"),
    ("CODEBASE64", "https://codebase64.net/doku.php?do=search&q={}"),
    ("INSIDE THE BOOKS", "https://archive.org/search?query={}+collection%3Acommodore_c64_books&sin=TXT"),
    ("WEB SEARCH", "https://duckduckgo.com/?q=c64+{}"),
)


def ia_books(words, page):
    """Return (total, [(identifier, title)]) for C64 books and manuals on archive.org, most popular first."""
    terms = [t for t in (re.sub(r"[^A-Za-z0-9]", "", w) for w in words.split()) if t]
    q = "mediatype:texts AND " + BOOK_COLLECTIONS
    if terms:
        both = " AND ".join(terms)
        q += f" AND (title:({both}) OR subject:({both}) OR description:({both}))"
    params = urllib.parse.urlencode([("q", q), ("fl[]", "identifier"), ("fl[]", "title"),
                                     ("rows", PAGE), ("page", page),
                                     ("sort[]", "downloads desc"), ("output", "json")])
    with http_open(SEARCH_URL + "?" + params) as resp:
        found = json.load(resp)["response"]
    rows = []
    for doc in found["docs"]:
        title = doc.get("title", doc["identifier"])
        rows.append((doc["identifier"], title[0] if isinstance(title, list) else title))
    return found["numFound"], rows


def ia_book_file(identifier):
    """The best file to read from one archive.org book: its smallest PDF, else an EPUB. Returns (name, size) or None."""
    with http_open("https://archive.org/metadata/" + urllib.parse.quote(identifier)) as resp:
        files = json.load(resp).get("files", [])
    for ext in (".pdf", ".epub"):
        found = [(int(f.get("size") or 0), f["name"]) for f in files
                 if "/" not in f.get("name", "") and f["name"].lower().endswith(ext) and int(f.get("size") or 0) > 0]
        if found:
            size, name = min(found)
            return name, size
    return None


class CodingHelp:
    """CODING HELP window: find C64 programming books on archive.org, or search the web for C64 answers."""

    def __init__(self, app):
        self.app, self.root = app, app.root
        self.rows, self.page, self.total, self.busy = [], 1, 0, False
        self.events = queue.Queue()
        win = self.win = tk.Toplevel(self.root)
        win.title("C64 Den: Coding Help")
        win.geometry("960x660")
        win.configure(bg=LIGHT, padx=14, pady=14)
        scr = tk.Frame(win, bg=BLUE, padx=12, pady=8)
        scr.pack(fill="both", expand=True)
        app.label(scr, "**** CODING HELP ****").pack()
        app.label(scr, "BOOKS AND MANUALS FROM ARCHIVE.ORG, OR ASK THE WEB").pack()
        app.label(scr, "THEY'RE SCANS OF OLD BOOKS. KEEP ONLY WHAT YOU'RE ALLOWED TO.").pack()
        top = tk.Frame(scr, bg=BLUE)
        top.pack(fill="x", pady=6)
        app.label(top, "SEARCH:").pack(side="left")
        self.query = app.entry(top)
        self.query.pack(side="left", fill="x", expand=True, padx=6)
        self.query.bind("<Return>", lambda _: self.search(1))
        self.btn_search = self.button(top, "FIND BOOKS", lambda: self.search(1))
        web = tk.Frame(scr, bg=BLUE)
        web.pack(fill="x", pady=(0, 6))
        app.label(web, "ASK THE WEB:").pack(side="left")
        for name, url in WEB_SEARCHES:
            self.button(web, name, lambda u=url: self.web(u), pad=(8, 0))
        self.count = app.label(scr, "")
        self.count.pack(anchor="w")
        self.list = tk.Listbox(scr, font=FONT, bg=BLUE, fg=LIGHT, relief="solid", activestyle="none",
                               selectbackground=LIGHT, selectforeground=BLUE, exportselection=False)
        self.list.pack(fill="both", expand=True)
        self.list.bind("<Double-Button-1>", lambda _: self.read_online())
        self.list.bind("<<ListboxSelect>>", lambda _: self.update_buttons())
        self.bar = tk.Canvas(scr, height=18, bg=BLUE, highlightthickness=1, highlightbackground=LIGHT)
        self.bar.pack(fill="x", pady=(6, 0))
        self.status = app.label(scr, "PRESS FIND BOOKS FOR THE MOST POPULAR, OR TYPE A TOPIC LIKE SPRITES OR ASSEMBLY.")
        self.status.pack(anchor="w")
        foot = tk.Frame(scr, bg=BLUE)
        foot.pack(fill="x", pady=(6, 0))
        self.btn_prev = self.button(foot, "PREV", lambda: self.search(self.page - 1), pad=(0, 8))
        self.btn_next = self.button(foot, "NEXT", lambda: self.search(self.page + 1), pad=(0, 8))
        self.btn_read = self.button(foot, "READ ONLINE", self.read_online, pad=(0, 8))
        self.btn_get = self.button(foot, "DOWNLOAD", self.download, pad=(0, 8))
        self.button(foot, "MY BOOKS", self.open_books, pad=(0, 8))
        self.button(foot, "CLOSE", self.close, pad=(0, 0))
        win.protocol("WM_DELETE_WINDOW", self.close)
        self.update_buttons()
        self.search(1)

    def button(self, parent, text, cmd, pad=(8, 0)):
        b = tk.Button(parent, text=text, command=cmd, font=FONT, bg=LIGHT, fg=BLUE,
                      relief="flat", padx=10, disabledforeground=BLUE)
        b.pack(side="left", padx=pad)
        return b

    def close(self):
        self.app.library = None
        self.win.destroy()

    def picked(self):
        sel = self.list.curselection()
        return self.rows[sel[0]] if sel and sel[0] < len(self.rows) else None

    def update_buttons(self):
        pages = max(1, -(-self.total // PAGE))
        state = lambda ok: "normal" if ok else "disabled"
        idle = not self.busy
        self.btn_search["state"] = state(idle)
        self.btn_prev["state"] = state(idle and self.page > 1)
        self.btn_next["state"] = state(idle and self.page < pages)
        self.btn_read["state"] = state(self.picked() is not None)
        self.btn_get["state"] = state(idle and self.picked() is not None)

    def web(self, template):
        words = self.query.get().strip() or "programming"
        webbrowser.open(template.format(urllib.parse.quote_plus(words)))
        self.status["text"] = "OPENED IN YOUR BROWSER."

    def read_online(self):
        pick = self.picked()
        if pick:
            webbrowser.open("https://archive.org/details/" + urllib.parse.quote(pick[0]))
            self.status["text"] = "OPENED IN YOUR BROWSER."

    def open_books(self):
        BOOKS.mkdir(exist_ok=True)
        if hasattr(os, "startfile"):
            os.startfile(BOOKS)
        else:
            messagebox.showinfo("C64 Den", str(BOOKS))

    def draw(self):
        self.list.delete(0, "end")
        for ident, title in self.rows:
            have = "  <DOWNLOADED>" if any(BOOKS.glob(safe_name(ident) + ".*")) else ""
            self.list.insert("end", title + have)
        self.update_buttons()

    # ---- network work runs on a thread; it only talks to the screen through self.events
    def run_thread(self, job):
        self.busy = True
        self.update_buttons()
        threading.Thread(target=job, daemon=True).start()
        self.root.after(100, self.poll)

    def poll(self):
        try:
            while True:
                kind, *args = self.events.get_nowait()
                getattr(self, "on_" + kind)(*args)
        except queue.Empty:
            pass
        if self.busy and self.win.winfo_exists():
            self.root.after(100, self.poll)

    def search(self, page):
        if self.busy:
            return
        words = self.query.get()
        self.status["text"] = "SEARCHING ARCHIVE.ORG..."
        self.set_bar(0)

        def job():
            try:
                total, rows = ia_books(words, page)
                self.events.put(("results", page, total, rows))
            except Exception as err:
                self.events.put(("fail", "CAN'T REACH ARCHIVE.ORG: " + str(err)[:60]))
        self.run_thread(job)

    def on_results(self, page, total, rows):
        self.busy, self.page, self.total, self.rows = False, page, total, rows
        pages = max(1, -(-total // PAGE))
        self.count["text"] = f"{total} BOOKS AND MANUALS. PAGE {page} OF {pages}."
        self.status["text"] = ("CLICK ONE, THEN READ ONLINE OR DOWNLOAD." if rows
                               else "NOTHING FOUND. TRY ONE WORD, OR USE INSIDE THE BOOKS ABOVE.")
        self.draw()

    def on_fail(self, text):
        self.busy = False
        self.status["text"] = text
        self.draw()

    def download(self):
        pick = self.picked()
        if self.busy or not pick:
            return
        ident, title = pick

        def job():
            try:
                self.events.put(("status", "LOOKING UP " + title.upper()[:50]))
                best = ia_book_file(ident)
                if not best:
                    self.events.put(("fail", "NO PDF OR EPUB FOR THAT ONE. TRY READ ONLINE."))
                    return
                name, size = best
                BOOKS.mkdir(exist_ok=True)
                dest = BOOKS / (safe_name(ident) + Path(name).suffix.lower())
                part = dest.with_suffix(dest.suffix + ".part")
                done = 0
                self.events.put(("status", f"DOWNLOADING {size // 1048576 + 1} MB..."))
                url = f"https://archive.org/download/{urllib.parse.quote(ident)}/{urllib.parse.quote(name)}"
                with http_open(url) as resp, open(part, "wb") as out:
                    while True:
                        chunk = resp.read(64 * 1024)
                        if not chunk:
                            break
                        out.write(chunk)
                        done += len(chunk)
                        self.events.put(("bar", done / size))
                if part.stat().st_size != size:
                    part.unlink()
                    raise OSError("FILE CAME DOWN THE WRONG SIZE")
                part.replace(dest)
                self.events.put(("done", dest))
            except Exception as err:
                self.events.put(("fail", "DOWNLOAD STOPPED: " + str(err)[:60]))
        self.run_thread(job)

    def set_bar(self, fraction):
        self.bar.delete("all")
        self.bar.create_rectangle(0, 0, int(self.bar.winfo_width() * min(fraction, 1)), 18, fill=LIGHT, width=0)

    def on_bar(self, fraction):
        self.set_bar(fraction)

    def on_status(self, text):
        self.status["text"] = text

    def on_done(self, dest):
        self.busy = False
        self.set_bar(1)
        self.status["text"] = "SAVED IN THE BOOKS FOLDER. DOUBLE-CLICK IT TO READ."
        self.draw()
        # Show the file in its folder rather than opening it for you: it came from the internet,
        # so you choose when to open it.
        if WIN:
            subprocess.Popen(["explorer", "/select," + str(dest)])


class DriveRack:
    """The disk drives beside the TV: a picture of a 1541 for each drive, stacked. Click one to pick its disk."""
    ART_W, ART_H = 1080, 585  # the drive pictures' own size
    STRIP = (54, 82, 1026, 192)  # the label across the top, in the picture's own pixels
    GREEN, RED = (81, 463), (285, 460)  # the two lights, and each light picture's radius:
    LED_R = {"led_green_on": 44, "led_red_on": 30}
    X_AT, X_R = (1018, 44), 34  # the little x that takes a drive away
    GAP, PLUS_H = 8, 30

    def __init__(self, app):
        self.app, self.w, self.cache, self.imgs, self.lit, self.job = app, 300, {}, {}, {}, None
        self.blink = {}
        self.art = {name: Image.open(asset(name + ".png")).convert("RGBA")
                    for name in ("drive_up", "drive_down", "led_red_on", "led_green_on")}
        self.shown = None  # (count, width) the window was last laid out for
        win = self.win = tk.Toplevel(app.root)
        win.title("C64 Den Drives")
        win.configure(bg=TV_KEY)
        self.canvas = tk.Canvas(win, bg=TV_KEY, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<Motion>", self.hover)
        self.dw = self.dh = 0
        win.geometry("300x100+0+0")
        win.update()
        if WIN:
            strip_frame(win)
            top = U.GetAncestor(win.winfo_id(), 2)  # never take the keyboard from the game; no taskbar button
            U.SetWindowLongW(top, -20, (U.GetWindowLongW(top, -20) & 0xFFFFFFFF) | 0x08000000 | 0x00000080)
            win.attributes("-transparentcolor", TV_KEY)
            win.geometry("300x100+0+0")
            win.update()
            self.dw, self.dh = win.winfo_width() - 300, win.winfo_height() - 100
        self.update_view()
        self.pulse()

    def drive_h(self):
        return round(self.w * self.ART_H / self.ART_W)

    def count(self):
        return len(self.app.drive_disks)

    def size(self):
        n, step = self.count(), self.drive_h() + self.GAP
        return self.w, n * step + (self.PLUS_H if n < 4 else 0) - (self.GAP if n == 4 else 0)

    def photo(self, down, red):
        key = (self.w, down, red)
        if key not in self.cache:
            s, size = self.w / self.ART_W, (self.w, self.drive_h())
            base = self.art["drive_down" if down else "drive_up"].resize(size, Image.LANCZOS)

            def put(name, centre):
                side = max(2, round(2 * self.LED_R[name] * s))
                patch = self.art[name].resize((side, side), Image.LANCZOS)
                base.paste(patch, (round(centre[0] * s) - side // 2, round(centre[1] * s) - side // 2), patch)
            put("led_green_on", self.GREEN)  # the power light: on whenever the drive is there
            if red:
                put("led_red_on", self.RED)
            out = Image.new("RGB", size, TV_KEY)
            rgb = base.convert("RGB").point(lambda v: 2 if v == 1 else v)  # no pixel may match the see-through colour
            out.paste(rgb, (0, 0), base.getchannel("A").point(lambda a: 255 if a >= 128 else 0))
            self.cache[key] = ImageTk.PhotoImage(out)
        return self.cache[key]

    @staticmethod
    def fit(prefix, body, font, room, tail=True):
        """prefix + body, shortened in the middle (or the front) with ... until it fits."""
        if font.measure(prefix + body) <= room:
            return prefix + body
        while len(body) > 1 and font.measure(prefix + "..." + body) > room:
            body = body[1:] if tail else body[:-1]
        return prefix + "..." + body

    def removable(self, n):
        return not (n == 8 and self.app.boot_disk)

    def layout(self):
        """Draw every drive (and the + button) again."""
        c, app = self.canvas, self.app
        c.delete("all")
        self.imgs = {}
        slots = sorted(app.drive_disks)
        w, step, s = self.w, self.drive_h() + self.GAP, self.w / self.ART_W
        px = max(10, round(12 * w / 300))
        big = tkfont.Font(root=app.root, family=FONT[0], size=-px, weight="bold")
        small = tkfont.Font(root=app.root, family=FONT[0], size=-(px - 2), weight="bold")
        x0, y0, x1, y1 = (round(v * s) for v in self.STRIP)
        room = x1 - x0 - 12
        for i, n in enumerate(slots):
            top, disk = i * step, app.drive_disks[n]
            self.imgs[n] = c.create_image(0, top, image=self.photo(disk is not None, self.lit.get(n, False)),
                                         anchor="nw")
            if disk:
                c.create_text(x0 + 8, top + y0 + (y1 - y0) * 0.30, anchor="w", font=big, fill="#EADFB4",
                              text=self.fit(f"{n}: ", disk.name, big, room))
                c.create_text(x0 + 8, top + y0 + (y1 - y0) * 0.74, anchor="w", font=small, fill="#A89F85",
                              text=self.fit("", str(disk.parent), small, room))
            else:
                c.create_text(x0 + 8, top + (y0 + y1) / 2, anchor="w", font=big, fill="#9A8F86", text=f"{n}: NO DISK")
            if self.removable(n):
                cx, cy, r = round(self.X_AT[0] * s), top + round(self.X_AT[1] * s), max(6, round(self.X_R * s))
                c.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#8A7458", outline="#3A2E22")
                c.create_text(cx, cy - 1, text="x", font=small, fill="#2B2118")
        if len(slots) < 4:
            top = len(slots) * step
            c.create_rectangle(1, top + 1, w - 2, top + self.PLUS_H - 2, fill=BLUE, outline=LIGHT, width=2)
            c.create_text(w / 2, top + self.PLUS_H / 2, text="+ ADD A DRIVE", font=big, fill=LIGHT)

    def update_view(self):
        self.layout()
        self.sync(force=True)

    def sync(self, force=False):
        """Sit beside the TV (right side, or left if the screen runs out) and follow it around."""
        app, win = self.app, self.win
        tv = app.tv
        if not tv:
            return
        if app.tv_full:
            win.withdraw()
            return
        tx, ty, tw, th = tv.winfo_x(), tv.winfo_y(), tv.winfo_width(), tv.winfo_height()
        want = max(220, min(340, round(tw * 0.36)))
        if want != self.w:
            self.w, self.cache = want, {}
            self.layout()
        w, h = self.size()
        left, top, right, bottom = monitor_rect(tv) if WIN else (0, 0, tv.winfo_screenwidth(), tv.winfo_screenheight())
        x = tx + tw + 6
        if x + w > right:
            x = tx - 6 - w
        x = max(left, min(x, right - w))
        y = max(top, min(ty + max(0, (th - h) // 2), bottom - h - 40))
        win.geometry(f"{w - self.dw}x{h - self.dh}+{x}+{y}")
        if win.state() != "normal":
            win.deiconify()
        win.attributes("-topmost", bool(app.tv_keep_top.get()))

    def pulse(self):
        """Each drive's red light blinks and stays lit for random stretches while the drive is busy. Busy means the
        real light is on (REAL DRIVE LIGHTS) or a disk went in a moment ago."""
        app, now = self.app, time.time()
        for n, img in self.imgs.items():
            active = app.led_on.get(n, False) if app.led_port else app.busy_until.get(n, 0) > now
            state = self.blink.setdefault(n, [False, 0.0])  # [lit, until when]
            if not active:
                state[:] = [False, 0.0]
            elif now >= state[1]:
                state[0] = not state[0]
                if state[0]:  # lit: usually a short blink, sometimes it stays on a while
                    state[1] = now + (random.uniform(0.8, 1.8) if random.random() < 0.15 else random.uniform(0.1, 0.55))
                else:
                    state[1] = now + random.uniform(0.05, 0.35)
            lit = state[0]
            if lit != self.lit.get(n, False):
                self.lit[n] = lit
                self.canvas.itemconfig(img, image=self.photo(self.app.drive_disks.get(n) is not None, lit))
        self.job = self.win.after(60, self.pulse)

    def where(self, event):
        """Which drive (and the spot on its picture) was the mouse over? (None, None) for the + button."""
        step, slots = self.drive_h() + self.GAP, sorted(self.app.drive_disks)
        i = event.y // step
        if i < len(slots) and event.y - i * step < self.drive_h():
            s = self.w / self.ART_W
            return slots[i], (event.x / s, (event.y - i * step) / s)
        if i == len(slots) and len(slots) < 4:
            return None, "plus"
        return None, None

    def hover(self, event):
        n, spot = self.where(event)
        self.canvas.config(cursor="hand2" if (n or spot == "plus") else "")

    def click(self, event):
        n, spot = self.where(event)
        if spot == "plus":
            self.app.drive_add()
        elif n:
            ox, oy = self.X_AT
            if self.removable(n) and (spot[0] - ox) ** 2 + (spot[1] - oy) ** 2 <= (self.X_R + 8) ** 2:
                self.app.drive_remove(n)
            else:
                self.app.drive_menu(n, event)

    def destroy(self):
        if self.job:
            self.win.after_cancel(self.job)
            self.job = None
        self.win.destroy()


class Den:
    def __init__(self, root):
        self.root, self.data = root, load_data()
        self.files, self.shown, self.current = [], [], None
        self.proc, self.hwnd, self.tries, self.old_size = None, None, 0, None
        self.mon_port = self.boot_disk = self.rack = None  # VICE's remote monitor port, the started disk, the drives
        self.led_port, self.led_stop, self.led_on = None, None, {}  # the real-light port, its stop flag, what it saw
        self.mon_lock, self.drive_disks, self.busy_until, self.missing_disks = threading.Lock(), {}, {}, []
        self.tv = self.tv_canvas = self.tv_stage = self.tv_photo = self.tv_art = None
        self.target = None  # the frame VICE currently lives in
        self.finder = self.library = None
        self.today = None  # tests set this to pretend it's another day
        self.sounds = {}
        self.tv_shade = self.anim_job = None
        self.tv_off = False
        saved = self.data.setdefault("options", {})
        self.opts = {name: tk.BooleanVar(value=saved.get(name, name not in ("real_load", "real_light"))) for name in ("crt", "real_load", "real_light", "sounds", "hide_adult")}
        GAMES.mkdir(exist_ok=True)
        first_time = not PROGRAMS.exists()
        PROGRAMS.mkdir(exist_ok=True)
        if first_time:
            (PROGRAMS / "hello").write_bytes(sample_prg())  # the C64 saves files with no extension
        self.basic = False  # True while the C64 is running for programming, not a game
        self.lights_mode = tk.StringVar(value={None: "auto", True: "on", False: "off"}[
            self.data.get("lights") if isinstance(self.data.get("lights"), bool) else None])
        self.light_style = tk.StringVar(value=self.data.get("light_style", "auto"))
        root.title("C64 Den")
        root.geometry("760x640")
        root.configure(bg=LIGHT, padx=18, pady=18)
        screen = tk.Frame(root, bg=BLUE, padx=14, pady=10)
        screen.pack(fill="both", expand=True)

        self.label(screen, "**** C64 DEN ****").pack()
        self.label(screen, "64K RAM SYSTEM  38911 BASIC BYTES FREE").pack()

        self.query = tk.StringVar()
        self.query.trace_add("write", lambda *_: self.show())
        top = tk.Frame(screen, bg=BLUE)
        top.pack(fill="x", pady=8)
        self.label(top, "SEARCH:").pack(side="left")
        self.search = self.entry(top, textvariable=self.query)
        self.search.pack(side="left", fill="x", expand=True, padx=6)

        buttons = tk.Frame(screen, bg=BLUE)
        buttons.pack(side="bottom", fill="x", pady=(8, 0))
        self.buttons = {}
        names = (("RUN", self.run), ("PROGRAM", lambda: self.run(basic=True)), ("STOP", self.leave_play),
                 ("FIND GAMES", self.open_finder), ("CODING HELP", self.open_library),
                 ("GAMES FOLDER", self.open_folder), ("REFRESH", self.scan), ("HELP", self.show_help),
                 ("OPTIONS", self.options_menu))
        for i, (text, cmd) in enumerate(names):  # three to a row; everything you do plays on the TV
            self.buttons[text] = tk.Button(buttons, text=text, command=cmd, font=FONT, bg=LIGHT,
                                           fg=BLUE, relief="flat", padx=6)
            self.buttons[text].grid(row=i // 3, column=i % 3, sticky="ew", padx=4, pady=3)
            buttons.columnconfigure(i % 3, weight=1, uniform="b")
        self.status = self.label(screen, "READY.")
        self.status.pack(side="bottom", anchor="w")

        body = tk.Frame(screen, bg=BLUE)
        body.pack(fill="both", expand=True)
        self.list = tk.Listbox(body, width=34, font=FONT, bg=BLUE, fg=LIGHT, relief="solid",
                               selectbackground=LIGHT, selectforeground=BLUE, exportselection=False)
        self.list.pack(side="top", fill="both", expand=True)
        self.side = side = tk.Frame(body, bg=BLUE)
        side.pack(side="top", fill="x", pady=(8, 0))
        # Black play area where VICE's screen is shown (only packed while a game runs)
        self.stage = tk.Frame(body, bg="black")
        self.stage.bind("<Configure>", lambda _: self.fit())
        self.stage.bind("<Enter>", lambda _: self.focus_vice())
        self.stage_note = tk.Label(self.stage, font=FONT, bg="black", fg=LIGHT, justify="center",
                                   text="PLAYING ON THE TV.\n\nCLICK POP IN TO BRING IT BACK.")
        self.target = self.stage
        self.played = self.label(side, "")
        self.played.pack(anchor="w")
        self.label(side, "WHERE I LEFT OFF:").pack(anchor="w")
        self.notes = tk.Text(side, font=FONT, bg=BLUE, fg=LIGHT, insertbackground=LIGHT,
                             wrap="word", relief="solid", width=30, height=5, undo=True)
        self.notes.pack(fill="x")

        self.list.bind("<<ListboxSelect>>", lambda _: self.select())
        self.list.bind("<Double-Button-1>", lambda _: self.run())
        self.list.bind("<Return>", lambda _: self.run())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.scan()

    def options_menu(self):
        b = self.buttons["OPTIONS"]
        menu = tk.Menu(self.root, tearoff=0, font=FONT, bg=LIGHT, fg=BLUE, activebackground=BLUE,
                       activeforeground=LIGHT)
        menu.add_checkbutton(label="OLD TV SCREEN LOOK (CRT)", variable=self.opts["crt"], command=self.options_changed)
        menu.add_checkbutton(label="REAL DISK SPEED (SLOW, WITH STRIPES)", variable=self.opts["real_load"],
                             command=self.options_changed)
        menu.add_checkbutton(label="REAL DRIVE LIGHTS (REAL DISK SPEED ONLY, SLOWS THE GAME)",
                             variable=self.opts["real_light"], command=self.options_changed)
        menu.add_checkbutton(label="TV SOUNDS", variable=self.opts["sounds"], command=self.options_changed)
        menu.add_checkbutton(label="HIDE ADULT TITLES IN FIND GAMES", variable=self.opts["hide_adult"],
                             command=self.options_changed)
        menu.add_separator()
        lights = tk.Menu(menu, tearoff=0, font=FONT, bg=LIGHT, fg=BLUE, activebackground=BLUE, activeforeground=LIGHT)
        for label, value in (("ONLY ON HOLIDAYS", "auto"), ("ALWAYS ON (ANY DAY OF THE YEAR)", "on"), ("OFF", "off")):
            lights.add_radiobutton(label=label, variable=self.lights_mode, value=value, command=self.set_lights_mode)
        menu.add_cascade(label="TV LIGHTS", menu=lights)
        menu.add_cascade(label="LIGHT STYLE", menu=self.light_style_menu(menu))
        menu.add_separator()
        menu.add_command(label="HOW TO PROGRAM THE C64...", command=lambda: self.show_help("PROGRAMMING"))
        menu.add_command(label="FIND VICE (IF THE DEN CAN'T FIND IT)...", command=self.pick_vice)
        menu.add_command(label="CODING HELP (BOOKS AND WEB SEARCH)...", command=self.open_library)
        menu.add_command(label="OPEN THE PROGRAMS FOLDER", command=self.open_programs)
        menu.add_separator()
        menu.add_command(label="(SCREEN AND LOADING CHOICES COUNT FROM THE NEXT GAME YOU RUN)", state="disabled")
        menu.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def light_style_menu(self, parent):
        sub = tk.Menu(parent, tearoff=0, font=FONT, bg=LIGHT, fg=BLUE, activebackground=BLUE, activeforeground=LIGHT)
        for label, value in (("BY THE DATE", "auto"), ("CHRISTMAS BULBS", "candle"), ("HEARTS", "heart"),
                             ("SHAMROCKS", "shamrock"), ("EASTER EGGS", "egg"), ("STARS", "star"),
                             ("PUMPKINS", "pumpkin")):
            sub.add_radiobutton(label=label, variable=self.light_style, value=value, command=self.set_light_style)
        return sub

    def set_lights_mode(self):
        """TV lights: only on holidays (auto), always on, or off. Takes effect at once if the TV is out."""
        mode = self.lights_mode.get()
        if mode == "auto":
            self.data.pop("lights", None)
        else:
            self.data["lights"] = mode == "on"
        self.save()
        self.refresh_lights(self.lights_wanted())

    def set_light_style(self):
        self.data["light_style"] = self.light_style.get()
        self.save()
        self.refresh_lights()

    def refresh_lights(self, on=None):
        if not self.tv:
            return
        if on is not None:
            self.tv_lights.set(on)
        self.draw_lights()
        if self.tv_lights.get() and not self.lights_job:
            self.twinkle()

    def show_help(self, topic="GETTING STARTED"):
        """The HELP window: topics down the left, the page on the right."""
        if getattr(self, "help_win", None) and self.help_win.winfo_exists():
            self.help_win.lift()
            self.help_pick(topic)
            return
        win = self.help_win = tk.Toplevel(self.root)
        win.title("C64 Den: Help")
        win.geometry("1180x700")
        win.configure(bg=LIGHT, padx=14, pady=14)
        scr = tk.Frame(win, bg=BLUE, padx=12, pady=8)
        scr.pack(fill="both", expand=True)
        self.label(scr, "**** HELP ****").pack()
        body = tk.Frame(scr, bg=BLUE)
        body.pack(fill="both", expand=True, pady=6)
        self.help_list = tk.Listbox(body, width=20, font=FONT, bg=BLUE, fg=LIGHT, relief="solid", activestyle="none",
                                    selectbackground=LIGHT, selectforeground=BLUE, exportselection=False)
        self.help_list.pack(side="left", fill="y")
        for name, _ in HELP_TOPICS:
            self.help_list.insert("end", name)
        self.help_text = tk.Text(body, font=FONT, bg=BLUE, fg=LIGHT, relief="solid", wrap="word", padx=10, pady=6)
        bar = tk.Scrollbar(body, command=self.help_text.yview)
        self.help_text.config(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.help_text.pack(side="left", fill="both", expand=True, padx=(8, 0))
        self.help_list.bind("<<ListboxSelect>>", lambda _: self.help_pick())
        tk.Button(scr, text="CLOSE", command=win.destroy, font=FONT, bg=LIGHT, fg=BLUE, relief="flat",
                  padx=10).pack(anchor="e")
        self.help_pick(topic)

    def help_pick(self, topic=None):
        if topic is None:
            sel = self.help_list.curselection()
            if not sel:
                return
            topic = HELP_TOPICS[sel[0]][0]
        names = [n for n, _ in HELP_TOPICS]
        i = names.index(topic)
        self.help_list.selection_clear(0, "end")
        self.help_list.selection_set(i)
        text = HELP_TOPICS[i][1] or HELP_TEXT
        self.help_text.config(state="normal")
        self.help_text.delete("1.0", "end")
        self.help_text.insert("1.0", text)
        self.help_text.config(state="disabled")

    def open_programs(self):
        if hasattr(os, "startfile"):
            os.startfile(PROGRAMS)
        else:
            messagebox.showinfo("C64 Den", str(PROGRAMS))

    def options_changed(self):
        self.data["options"] = {k: bool(v.get()) for k, v in self.opts.items()}
        self.save()

    def vice_args(self, basic=False):
        """VICE's command-line choices for the options above."""
        args = []
        if self.opts["crt"].get():  # a CRT's soft glow and scan lines
            args += ["-VICIIfilter", "1", "-VICIIcrtscanlineshade", "560", "-VICIIcrtblur", "300"]
        if self.opts["real_load"].get() and not basic:  # no warp speed: real drive, real wait, border stripes, drive noise
            args += ["+autostart-warp", "-drive8truedrive", "-drivesound", "-drivesoundvolume", "500"]
        return args

    def play_sound(self, kind):
        if winsound and self.opts["sounds"].get():
            if kind not in self.sounds:
                self.sounds[kind] = make_sound(kind)
            try:
                winsound.PlaySound(self.sounds[kind], winsound.SND_MEMORY | winsound.SND_ASYNC)
            except RuntimeError:
                pass

    def label(self, parent, text):
        return tk.Label(parent, text=text, font=FONT, bg=BLUE, fg=LIGHT)

    def entry(self, parent, **kw):
        return tk.Entry(parent, font=FONT, bg=BLUE, fg=LIGHT, insertbackground=LIGHT,
                        relief="solid", **kw)

    def game(self, key):
        return self.data["games"].setdefault(key, {"notes": "", "last": ""})

    def save(self):
        if self.current:
            self.game(self.current)["notes"] = self.notes.get("1.0", "end-1c")
        tmp = DATA.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        tmp.replace(DATA)

    def scan(self):
        if self.proc:
            return
        games = [p.relative_to(GAMES).as_posix() for p in GAMES.rglob("*") if p.suffix.lower() in TYPES]
        mine = ["../programs/" + p.name for p in PROGRAMS.iterdir()  # what you wrote yourself
                if p.is_file() and p.suffix.lower() in ("", ".prg")]
        self.files = sorted(games + mine, key=str.lower)
        self.show()
        self.status["text"] = (f"{len(self.files)} GAMES LOADED. READY." if self.files
                               else "NO GAMES YET. DROP SOME IN THE GAMES FOLDER.")

    def show(self):
        self.save()
        words = self.query.get().lower()
        self.shown = [f for f in self.files if words in f.lower()]
        self.list.delete(0, "end")
        for f in self.shown:
            self.list.insert("end", ("MY: " if f.startswith("../programs/") else "") + Path(f).stem.upper())
        self.current = None
        self.notes.delete("1.0", "end")
        self.played["text"] = ""
        if self.shown:
            self.list.selection_set(0)
            self.select()

    def select(self):
        picked = self.list.curselection()
        if not picked:
            return
        self.save()
        self.current = self.shown[picked[0]]
        info = self.game(self.current)
        self.notes.delete("1.0", "end")
        self.notes.insert("1.0", info["notes"])
        self.notes.edit_reset()
        self.played["text"] = "LAST PLAYED: " + (info["last"] or "NEVER")

    def pick_vice(self):
        path = filedialog.askopenfilename(title="Find x64sc.exe in your VICE bin folder",
                                          filetypes=[("VICE C64", "x64sc*"), ("All files", "*.*")])
        if path:
            self.data["vice"] = path
            self.save()
            self.status["text"] = "VICE FOUND. READY."

    def run(self, basic=False, load=None):
        """Start VICE: with the selected game, or (basic=True) at the blue READY. screen for programming.
        load="name" also types LOAD"name",8 and RUN for you (that's how your own programs start from the list)."""
        if self.proc:
            self.status["text"] = "SOMETHING IS ALREADY RUNNING. PRESS STOP FIRST."
            return
        self.mon_port = self.boot_disk = self.led_port = None
        if not (basic or self.current):
            return
        if not basic and self.current.startswith("../programs/"):
            return self.run(basic=True, load=Path(self.current).name)
        if not Path(self.data["vice"]).is_file():
            for bundled in (HERE / "VICE" / "x64sc.exe", HERE / "VICE" / "bin" / "x64sc.exe"):
                if bundled.is_file():
                    self.data["vice"] = str(bundled)
                    break
            else:
                self.pick_vice()
        vice = self.data["vice"]
        if not Path(vice).is_file():
            return
        try:
            if basic:  # drive 8 is the programs folder: SAVE"NAME",8 makes a file in it
                cmd = [vice, *self.vice_args(basic=True), "-busdevice8", "-devicebackend8", "1",
                       "-fs8", str(PROGRAMS), "+drive8truedrive"]
                if load and not any(c in load for c in '"\r\n'):  # a name that could type extra keys is ignored
                    cmd += ["-keybuf", f'load"{load.lower()}",8\nrun\n']
            else:
                self.mon_port = free_port()
                cmd = [vice, *self.vice_args(), "-remotemonitor", "-remotemonitoraddress",
                       f"ip4://127.0.0.1:{self.mon_port}", "-autostart", str(GAMES / self.current)]
                self.drive_load_saved()
                if self.opts["real_load"].get() and self.opts["real_light"].get():  # a second door, only to read the drive lights
                    self.led_port = free_port()
                    cmd += ["-binarymonitor", "-binarymonitoraddress", f"ip4://127.0.0.1:{self.led_port}"]
            proc = subprocess.Popen(cmd, cwd=str(Path(vice).parent))
        except OSError as err:
            messagebox.showerror("C64 Den", f"VICE would not start:\n{err}")
            return
        self.basic = basic
        if not basic:
            info = self.game(self.current)
            info["last"] = datetime.now().strftime("%b %d %Y").upper()
            self.played["text"] = "LAST PLAYED: " + info["last"]
        self.status["text"] = ("LOADING... THE OLD WAY. (OPTIONS TURNS THAT OFF)" if self.opts["real_load"].get()
                               else "LOADING...")
        self.save()
        self.proc, self.hwnd, self.tries = proc, None, 0
        if not basic and not self.opts["real_load"].get():
            self.play_sound("load")  # a quiet bit of drive noise while it starts (real speed has VICE's own)
        if WIN:
            self.enter_play()
            self.root.after(250, self.tick)
        else:
            self.proc = self.mon_port = None  # no embedding off Windows: VICE keeps its own window

    def set_playing(self, playing):
        for name in ("RUN", "PROGRAM"):
            self.buttons[name]["state"] = "disabled" if playing else "normal"

    # ---- Disk drives. The Den keeps a tiny local door open to VICE (its remote monitor, this computer
    # only) and tells it which disk file each drive (8 to 11) should hold. The rack beside the TV shows them.
    def mon_run(self, lines, done=None):
        """Send monitor commands to VICE in the background: one at a time, with a short wait after each."""
        port = self.mon_port
        if not port:
            return

        def work():
            ok = False
            with self.mon_lock:
                sock = None
                for _ in range(100):  # VICE takes a moment to listen again after each visit
                    try:
                        sock = socket.create_connection(("127.0.0.1", port), timeout=2)
                        break
                    except OSError:
                        time.sleep(0.1)
                if sock:
                    try:
                        for line in lines + ["x"]:  # "x" lets the game carry on
                            sock.sendall((line + "\n").encode())
                            sock.settimeout(0.3)
                            try:
                                while sock.recv(4096):
                                    pass
                            except OSError:
                                pass
                        ok = True
                    except OSError:
                        pass
                    finally:
                        sock.close()
            if done:
                self.root.after(0, lambda: done(ok))

        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def drive_lines(n, path):
        """The monitor commands that put a disk in drive n (or take it out). The monitor counts in hex: 10 is a."""
        lines = [f'resourceset "Drive{n}Type" "1542"'] if n > 8 and path else []
        lines.append(f'attach "{path}" {n:x}' if path else f"detach {n:x}")
        return lines

    @staticmethod
    def disk_label(path):
        return path.stem.replace("_", " ").upper()

    def disk_stored(self, path):
        """How a disk is remembered: relative to the games folder if it lives there, so the Den can move."""
        try:
            return path.relative_to(GAMES).as_posix()
        except ValueError:
            return str(path)

    def drive_load_saved(self):
        """Before a game starts: the drives you had last time, with drive 8 holding the disk you started."""
        self.drive_disks, missing = {}, []
        for key, val in self.game(self.current).get("drives", {}).items():
            try:
                n = int(key)
            except ValueError:
                continue
            if n not in (8, 9, 10, 11):
                continue
            path = None
            if val:
                path = Path(val) if Path(val).is_absolute() else GAMES / val
                if not path.is_file() or '"' in str(path):
                    missing.append(path.name)
                    path = None
            self.drive_disks[n] = path
        boot = GAMES / self.current
        self.boot_disk = boot if boot.suffix.lower() in DISK_TYPES else None
        if self.boot_disk:
            self.drive_disks[8] = self.boot_disk
        self.missing_disks = missing

    def drive_save(self):
        self.game(self.current)["drives"] = {str(n): (self.disk_stored(p) if p else "")
                                             for n, p in sorted(self.drive_disks.items())}
        self.save()

    def start_led_poller(self):
        """REAL DRIVE LIGHTS: now and then, ask VICE's second monitor what each drive's red light is doing.
        Every look stops the game for a moment (about 50 ms), which is why this is optional."""
        port = self.led_port
        stop = self.led_stop = threading.Event()
        self.led_on = {}

        def work():
            sock = None
            for _ in range(80):
                if stop.is_set():
                    return
                try:
                    sock = socket.create_connection(("127.0.0.1", port), timeout=2)
                    break
                except OSError:
                    time.sleep(0.25)
            if not sock:
                return

            def take(n):
                data = b""
                while len(data) < n:
                    part = sock.recv(n - len(data))
                    if not part:
                        raise OSError("closed")
                    data += part
                return data
            rid = 0
            try:
                while not stop.wait(0.25):
                    drives = sorted(n for n, path in list(self.drive_disks.items()) if path)
                    if not drives:
                        continue
                    with self.mon_lock:
                        asked, packet = {}, b""
                        for n in drives:  # read byte $1C00 of each drive (bit 3 is its red light)
                            rid += 1
                            body = struct.pack("<BHHBH", 0, 0x1C00, 0x1C00, n - 7, 0)
                            packet += struct.pack("<BBIIB", 2, 2, len(body), rid, 0x01) + body
                            asked[rid] = n
                        rid += 1
                        packet += struct.pack("<BBIIB", 2, 2, 0, rid, 0xAA)  # then let the game carry on
                        sock.sendall(packet)
                        sock.settimeout(2)
                        seen, resumed = {}, False
                        while not (resumed and len(seen) == len(asked)):
                            _, _, size, kind, err, ident = struct.unpack("<BBIBBI", take(12))
                            data = take(size)
                            if ident in asked:
                                seen[asked[ident]] = data[2] if (not err and len(data) >= 3) else None
                            if kind == 0x63:  # "resumed"
                                resumed = True
                    for n, value in seen.items():
                        self.led_on[n] = value is not None and bool(value & 8)
            except (OSError, struct.error):
                pass
            finally:
                sock.close()
        threading.Thread(target=work, daemon=True).start()

    def drive_busy(self, n, secs):
        """Make drive n's red light flicker for a while (the real light isn't something VICE lets us read)."""
        self.busy_until[n] = time.time() + secs

    def attach_saved_drives(self):
        """A few seconds into a game, put the other remembered disks into their drives."""
        if not (self.proc and self.mon_port):
            return
        lines = []
        for n, path in sorted(self.drive_disks.items()):
            if path and not (n == 8 and path == self.boot_disk):
                lines += self.drive_lines(n, path)
                self.drive_busy(n, 3)
        if lines:
            self.mon_run(lines)
        if self.missing_disks:
            self.status["text"] = "COULDN'T FIND: " + ", ".join(self.missing_disks)[:60].upper()
            self.missing_disks = []

    def drive_set(self, n, path):
        """Put a disk in drive n (path=None takes it out)."""
        if not (self.proc and self.mon_port) or (path and (not path.is_file() or '"' in str(path))):
            self.status["text"] = "CAN'T CHANGE THAT DISK RIGHT NOW."
            return
        self.drive_disks[n] = path
        self.drive_save()
        if self.rack:
            self.rack.update_view()
        self.status["text"] = "CHANGING DISK..."

        def done(ok):
            if ok and path:
                self.drive_busy(n, 5)
                self.status["text"] = f"DRIVE {n}: {self.disk_label(path)}. PRESS RETURN IF THE GAME ASKS."
            elif ok:
                self.status["text"] = f"DRIVE {n} IS EMPTY."
            else:
                self.status["text"] = "COULDN'T CHANGE THE DISK. TRY ALT+A IN THE GAME."
        self.mon_run(self.drive_lines(n, path), done)
        self.focus_vice()

    def drive_add(self):
        free = [n for n in (8, 9, 10, 11) if n not in self.drive_disks]
        if free and self.rack:
            self.drive_disks[free[0]] = None
            self.drive_save()
            self.rack.update_view()
            self.status["text"] = f"DRIVE {free[0]} ADDED. CLICK ITS LEVER TO PICK A DISK."

    def drive_remove(self, n):
        if self.drive_disks.pop(n, None):
            self.mon_run(self.drive_lines(n, None))
        self.drive_save()
        if self.rack:
            self.rack.update_view()
        self.focus_vice()

    def drive_menu(self, n, event):
        """The lever was clicked: the other disks from the same folder, any other file, or take it out."""
        disk = self.drive_disks.get(n)
        folder = (disk or (GAMES / self.current)).parent
        menu = tk.Menu(self.rack.win, tearoff=0, font=FONT, bg=LIGHT, fg=BLUE, activebackground=BLUE,
                       activeforeground=LIGHT)
        menu.add_command(label=f"DRIVE {n}: " + (str(disk) if disk else "EMPTY"), state="disabled")
        menu.add_separator()
        if folder != GAMES and folder.is_dir():
            key = lambda p: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", p.name.lower())]
            for path in sorted((q for q in folder.iterdir() if q.suffix.lower() in DISK_TYPES), key=key):
                label = self.disk_label(path)
                label = label if len(label) <= 46 else label[:45] + "..."
                menu.add_command(label=("IN THE DRIVE: " if path == disk else "") + label,
                                 command=lambda p=path: self.drive_set(n, p))
        menu.add_command(label="PICK ANOTHER FILE...", command=lambda: self.drive_browse(n, folder))
        if disk:
            menu.add_command(label="TAKE THE DISK OUT", command=lambda: self.drive_set(n, None))
        menu.tk_popup(event.x_root, event.y_root)

    def drive_browse(self, n, folder):
        path = filedialog.askopenfilename(parent=self.rack.win if self.rack else self.root,
                                          title=f"Pick the disk for drive {n}",
                                          initialdir=str(folder if folder.is_dir() else GAMES),
                                          filetypes=[("Disk images", "*.d64 *.d71 *.d81 *.g64"), ("All files", "*.*")])
        if path:
            self.drive_set(n, Path(path))
        else:
            self.focus_vice()

    def enter_play(self):
        """Something is running: the Den stays a menu, the picture goes on the TV when VICE's window appears."""
        self.set_playing(True)

    def leave_play(self):
        """Stop whatever is running, turn the TV off and go back to the menu."""
        if not (self.proc or self.tv):
            return
        if self.led_stop:
            self.led_stop.set()
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        self.close_tv()
        self.proc = self.hwnd = self.mon_port = self.led_port = None
        self.basic = False
        self.set_playing(False)
        self.status["text"] = "READY."

    def tick(self):
        """Wait for VICE's window, put it in the TV, then watch for it closing."""
        if not self.proc:
            return
        if self.proc.poll() is not None:
            self.leave_play()
            return
        if not self.hwnd:
            self.hwnd = vice_window(self.proc.pid)
            if self.hwnd:
                self.pop_out()
                self.status["text"] = ("PROGRAMMING. SAVE\"NAME\",8 KEEPS YOUR WORK."
                                       if self.basic else "PLAYING: " + Path(self.current).stem.upper())
            else:
                self.tries += 1
                if self.tries > 80:  # ~20 seconds: give up and let VICE use its own window
                    self.proc = self.mon_port = self.led_port = None
                    self.set_playing(False)
                    self.status["text"] = "VICE OPENED IN ITS OWN WINDOW."
                    return
        self.keep_focus()
        self.root.after(250, self.tick)

    def fit(self):
        if self.hwnd:
            size_window(self.hwnd, self.target.winfo_width(), self.target.winfo_height())

    # ---- The TV: the game pops out of the Den into a free-floating retro TV. No title bar,
    # no border: just the TV, rounded like the real thing, with the desktop showing around it.
    def pop_out(self):
        tv = self.tv = tk.Toplevel(self.root)
        tv.title("C64 Den TV")
        tv.configure(bg=TV_KEY)
        self.tv_full, self.tv_restore, self.tv_drag, self.tv_map = False, None, None, None
        self.tv_canvas = tk.Canvas(tv, bg=TV_KEY, highlightthickness=0)
        self.tv_canvas.pack(fill="both", expand=True)
        self.tv_stage = tk.Frame(self.tv_canvas, bg="black")
        self.tv_stage.bind("<Configure>", lambda _: self.fit())
        self.tv_stage.bind("<Enter>", lambda _: self.focus_vice())
        self.tv_art = self.tv_cut = None
        if Image and asset("tv.jpg").is_file():
            self.tv_art = Image.open(asset("tv.jpg")).convert("RGB")
            self.tv_cut = self.make_cutout()
        c = self.tv_canvas
        c.bind("<Configure>", lambda _: self.layout_tv())
        c.bind("<ButtonPress-1>", self.tv_press)
        c.bind("<B1-Motion>", self.tv_motion)
        c.bind("<ButtonRelease-1>", lambda _: setattr(self, "tv_drag", None))
        c.bind("<Motion>", self.tv_hover)
        c.bind("<Double-Button-1>", lambda _: self.tv_fullscreen())
        c.bind("<MouseWheel>", lambda e: self.tv_scale(1.08 if e.delta > 0 else 1 / 1.08))
        c.bind("<Button-3>", self.tv_menu)
        self.tv_keep_top = tk.BooleanVar(value=False)
        self.tv_lights, self.tv_bulbs, self.lights_job = tk.BooleanVar(value=self.lights_wanted()), [], None
        self.sprites, self.sprite_scale = {}, None
        self.light_set = next((i for i, (name, _) in enumerate(LIGHT_SETS) if name == self.data.get("light_color")), 0)
        tv.bind("<FocusIn>", lambda e: self.focus_vice() if e.widget is tv else None)
        tv.protocol("WM_DELETE_WINDOW", self.leave_play)
        self.target = self.tv_stage
        self.tv_dw = self.tv_dh = 0
        width, height, left, top = self.tv_spot()
        tv.geometry(f"{width}x{height}+{left}+{top}")
        tv.update()
        if WIN:
            strip_frame(tv)
            tv.attributes("-transparentcolor", TV_KEY)
            # Tk still counts the title bar we just removed, so the window comes out a little too big.
            # Measure by how much, once, and take it off every size we ask for from here on.
            tv.geometry(f"{width}x{height}+{left}+{top}")
            tv.update()
            self.tv_dw, self.tv_dh = tv.winfo_width() - width, tv.winfo_height() - height
            self.tv_geo(width, height, f"+{left}+{top}")
            tv.update()
        embed_window(self.hwnd, self.tv_stage.winfo_id())
        self.tv_off = False
        self.layout_tv()
        tv.update()
        self.fit()
        self.root.after(300, self.fit)  # VICE takes a moment to settle after it moves house: size it again
        self.root.after(1000, self.fit)
        self.focus_vice()
        if self.tv_lights.get():
            self.twinkle()
        self.power_on()
        if not self.basic and self.mon_port and Image and ImageTk and asset("drive_up.png").is_file():
            self.rack = DriveRack(self)
            self.root.after(200, self.focus_vice)
            tv.bind("<Configure>", lambda e: self.rack and e.widget is tv and self.rack.sync(), add="+")
            self.root.after(7000, self.attach_saved_drives)
            if self.led_port:
                self.start_led_poller()
            elif self.boot_disk:
                self.drive_busy(8, 4)  # the game is loading: the red light flickers

    def tv_spot(self, want=840):
        """Where the TV opens: beside the Den, never on top of it. Right side first, then left; the Den
        slides to the screen's edge if neither side has room. Returns width, height, left, top."""
        root, gap, ratio = self.root, 14, TV_CH / TV_CW
        root.update_idletasks()
        if WIN:
            ml, mt, mr, mb = monitor_rect(root)
        else:
            ml, mt, mr, mb = 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()
        dl, dt, dw, dh = root.winfo_x(), root.winfo_y(), root.winfo_width(), root.winfo_height()
        room = lambda: (mr - (dl + dw) - gap, dl - ml - gap)  # free width on the right, on the left
        if max(room()) < 420:  # no room beside it: tuck the Den against the left edge
            dl = ml + 8
            root.geometry(f"+{dl}+{dt}")
            root.update_idletasks()
        right, left_room = room()
        if right >= min(want, 420) or right >= left_room:
            width, left = min(want, right), dl + dw + gap
        else:
            width = min(want, left_room)
            left = dl - gap - width
        width = max(width, 300)
        width = min(width, round((mb - mt - 40) / ratio))  # and short enough for the screen
        height = round(width * ratio)
        top = max(mt, min(dt, mb - height - 40))
        return width, height, left, top

    def make_cutout(self):
        """The TV from the photo, cropped, with everything outside its rounded body masked off."""
        cx, cy = TV_CROP[0], TV_CROP[1]
        art = self.tv_art.crop(TV_CROP)
        mask = Image.new("L", art.size, 0)
        x0, y0, x1, y1 = TV_BODY
        ImageDraw.Draw(mask).rounded_rectangle((x0 - cx, y0 - cy, x1 - cx, y1 - cy), TV_RADIUS, fill=255)
        return art, mask

    def layout_tv(self):
        """Draw the TV to fit the window and put VICE's screen in the glass."""
        if not self.tv:
            return
        w, h = self.tv_canvas.winfo_width(), self.tv_canvas.winfo_height()
        if w < 50 or h < 50:
            return
        self.tv_canvas.delete("art")
        self.tv_canvas.delete("glass")
        gl, gt, gr, gb = TV_GLASS
        if self.tv_full:  # full screen: the whole photo, its dark backdrop stretched to fill the screen
            tw, th = (w, int(w / TV_RATIO)) if w / h < TV_RATIO else (int(h * TV_RATIO), h)
            ox, oy = (w - tw) // 2, (h - th) // 2
            if self.tv_art:
                art, px, py = self.tv_art.resize((tw, th), Image.BILINEAR), ox, oy
                if tw < w or th < h:  # the widened picture already includes the offset
                    art, px, py = self.extend_backdrop(art, w, h, ox, oy), 0, 0
                self.tv_photo = ImageTk.PhotoImage(art)
                self.tv_canvas.create_image(px, py, image=self.tv_photo, anchor="nw", tags="art")
            gx, gy, gw, gh = ox + gl * tw, oy + gt * th, (gr - gl) * tw, (gb - gt) * th
            self.tv_map = (ox, oy, tw / 1152, th / 864)
        else:  # floating: only the TV itself, rounded, with see-through corners
            if self.tv_cut:
                art, mask = self.tv_cut
                out = Image.new("RGB", (w, h), TV_KEY)
                hard = mask.resize((w, h), Image.BILINEAR).point(lambda p: 255 if p >= 128 else 0)
                out.paste(art.resize((w, h), Image.BILINEAR), (0, 0), hard)
                self.tv_photo = ImageTk.PhotoImage(out)
                self.tv_canvas.create_image(0, 0, image=self.tv_photo, anchor="nw", tags="art")
            cx, cy = TV_CROP[0] / 1152, TV_CROP[1] / 864
            sx, sy = (1152 / TV_CW) * w, (864 / TV_CH) * h
            gx, gy, gw, gh = (gl - cx) * sx, (gt - cy) * sy, (gr - gl) * sx, (gb - gt) * sy
            self.tv_map = (-TV_CROP[0] * w / TV_CW, -TV_CROP[1] * h / TV_CH, w / TV_CW, h / TV_CH)
        self.tv_canvas.create_window(int(gx), int(gy), anchor="nw", width=int(gw), height=int(gh),
                                     window=self.tv_stage, tags="glass")
        if self.tv_shade:  # the power-on / power-off picture sits on top of VICE's screen
            self.tv_canvas.create_window(int(gx), int(gy), anchor="nw", width=int(gw), height=int(gh),
                                         window=self.tv_shade, tags="glass")
        if WIN:  # the tube's corners are round, so the picture's are too
            for glass in (self.tv_stage, self.tv_shade):
                if glass:
                    round_corners(glass, gw, gh, TV_GLASS_RADIUS * (gw / (TV_GLASS[2] - TV_GLASS[0]) / 1152))
        self.draw_lights()

    # ---- Christmas lights: a string of bulbs around the TV's edge that twinkle. On by default in
    # December; the right-click menu turns them on or off, and the choice is remembered.
    def lights_wanted(self):
        """On if you said so; otherwise on during a holiday (see holiday()) and off the rest of the year."""
        saved = self.data.get("lights")
        return holiday(self.today) is not None if saved is None else bool(saved)

    @staticmethod
    def light_path(step=4):
        """Points every few pixels along the TV body's rounded edge (photo coordinates), each with the
        direction pointing out of the TV: (x, y, outward_x, outward_y)."""
        x0, y0, x1, y1 = TV_BODY
        r = TV_RADIUS
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for i in range(25):
                a = math.radians(a0 + i * 90 / 24)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a), math.cos(a), math.sin(a)))
        pts.append(pts[0])
        out = []
        for (ax, ay, nx, ny), (bx, by, _, _) in zip(pts, pts[1:]):
            n = max(1, round(math.hypot(bx - ax, by - ay) / step))
            for k in range(n):
                t = k / n
                u = math.hypot(nx, ny)
                out.append((ax + t * (bx - ax), ay + t * (by - ay), nx / u, ny / u))
        return out

    def light_sprite(self, color, lit, ang, shape="candle"):
        """One little candle-shaped bulb (lit or dim) on its socket, pointing ang degrees clockwise from up.
        Drawn big and shrunk for smooth edges. The socket is at the middle of the picture so turning it
        about its middle turns the bulb about its socket."""
        scale = self.tv_map[2]
        key = (round(scale, 2), color, lit, ang, shape)
        hit = self.sprites.get(key)
        if hit:
            return hit
        SS, half = 4, 36
        n = max(10, int(2 * half * scale))
        N, u = n * SS, n * SS / (2 * half)
        mid = N / 2

        def box(x0, y0, x1, y1):
            return (mid + x0 * u, mid + y0 * u, mid + x1 * u, mid + y1 * u)
        rgb = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
        glow = None
        if lit:
            g = Image.new("RGBA", (N, N), (0, 0, 0, 0))
            ImageDraw.Draw(g).ellipse(box(-9, -26, 9, -3), fill=rgb + (170,))
            glow = g.filter(ImageFilter.GaussianBlur(3 * u)).resize((n, n), Image.LANCZOS).rotate(-ang, Image.BICUBIC)
            # The window's see-through colour can't be half-see-through: a soft edge turns into black.
            # So the glow is made solid instead: bright in the middle, fading to a dim tint of the bulb's
            # own colour, and cut off where it gets faint.
            alpha = glow.getchannel("A")
            tint = Image.new("RGBA", (n, n), rgb + (255,))
            dim = alpha.point(lambda v: min(255, int(v * 1.1)))
            glow = Image.composite(tint, Image.new("RGBA", (n, n), (0, 0, 0, 255)), dim)
            glow.putalpha(alpha.point(lambda v: 255 if v >= 70 else 0))
        im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        body = rgb if lit else tuple(int(v * 0.3) for v in rgb)
        core = tuple(int(v + (255 - v) * 0.7) for v in rgb)
        for k, fill in ((1.0, body), (0.55, core if lit else None)):
            for kind, shape_pts in self.shape_parts(shape, k):
                if fill is None:
                    continue
                if kind == "poly":
                    d.polygon([(mid + x * u, mid + y * u) for x, y in shape_pts], fill=fill + (255,))
                else:
                    d.ellipse(box(*shape_pts), fill=fill + (255,))
        d.rectangle(box(-3.2, -8, 3.2, -3), fill=(38, 52, 44, 255))   # the neck
        d.rectangle(box(-4.2, -4, 4.2, 2), fill=(26, 36, 30, 255))    # the socket
        im = im.resize((n, n), Image.LANCZOS).rotate(-ang, Image.BICUBIC)
        if glow:
            im = Image.alpha_composite(glow, im)
        self.sprites[key] = ImageTk.PhotoImage(im)
        return self.sprites[key]

    @staticmethod
    def shape_parts(shape, k=1.0):
        """What a bulb looks like, in bulb units (the socket at 0,0, the bulb above it), scaled by k
        about the middle of the bulb. A list of ('ellipse', box) and ('poly', points)."""
        cy = -14.0
        sc = lambda x, y: (x * k, cy + (y - cy) * k)
        circ = lambda x, y, r: ("ellipse", (*sc(x - r, y - r), *sc(x + r, y + r)))
        poly = lambda pts: ("poly", [sc(x, y) for x, y in pts])
        if shape == "heart":
            return [circ(-3.6, -17.5, 5.6), circ(3.6, -17.5, 5.6), poly([(-8.8, -15.5), (8.8, -15.5), (0, -3.5)])]
        if shape == "shamrock":
            return [circ(0, -21.5, 5), circ(-5, -15.5, 5), circ(5, -15.5, 5), circ(0, -15.5, 3.5),
                    poly([(-1.3, -14), (1.3, -14), (1.0, -5), (-1.0, -5)])]
        if shape == "star":
            pts = []
            for i in range(10):
                r = 11.5 if i % 2 == 0 else 4.8
                a = math.radians(-90 + i * 36)
                pts.append((r * math.cos(a), cy + r * math.sin(a)))
            return [poly(pts)]
        if shape == "pumpkin":
            return [("ellipse", (*sc(-9.5, -20.5), *sc(9.5, -7))), poly([(-1.6, -23), (1.6, -23), (1.2, -19.5), (-1.2, -19.5)])]
        if shape == "egg":
            return [("ellipse", (*sc(-6.3, -23.5), *sc(6.3, -5.5)))]
        return [("ellipse", (*sc(-5.5, -24), *sc(5.5, -5)))]  # candle

    def draw_lights(self):
        """A string of little candle-shaped lights draped around the TV: a dark wire that swags between
        bulbs, and bulbs hanging off it at all sorts of angles, most pointing outward."""
        c = self.tv_canvas
        c.delete("lights")
        self.tv_bulbs = []
        if not (Image and self.tv_lights.get() and self.tv_map):
            return
        ax, ay, sx, sy = self.tv_map
        if self.sprite_scale != round(sx, 2):
            self.sprites, self.sprite_scale = {}, round(sx, 2)
        style = self.light_style.get()
        shape = style if style in HOLIDAYS else (holiday(self.today) or "candle")
        colors = LIGHT_SETS[self.light_set % len(LIGHT_SETS)][1] or HOLIDAYS[shape]
        rnd = random.Random(11)  # same layout every redraw
        path, gap = self.light_path(), 8
        base = []
        for i in range(0, len(path), gap):
            x, y, nx, ny = path[i]
            off = rnd.uniform(3, 14)
            base.append((x + nx * off, y + ny * off, nx, ny))
        wire = []
        for i, (x, y, nx, ny) in enumerate(base):
            x2, y2, nx2, ny2 = base[(i + 1) % len(base)]
            wire += [(x, y), ((x + x2) / 2 + (nx + nx2) * 4, (y + y2) / 2 + (ny + ny2) * 4)]
        wire.append(wire[0])
        flat = [v for x, y in wire for v in (ax + x * sx, ay + y * sy)]
        c.create_line(*flat, fill="#16201a", width=max(1, round(2.6 * sx)), smooth=True, tags="lights")
        for i, (x, y, nx, ny) in enumerate(base):
            tilt = rnd.uniform(-75, 75)
            ang = round((math.degrees(math.atan2(nx, -ny)) + tilt) / 15) * 15
            color = colors[i % len(colors)]
            item = c.create_image(ax + x * sx, ay + y * sy, image=self.light_sprite(color, True, ang % 360, shape),
                                  tags="lights")
            self.tv_bulbs.append((item, color, ang % 360, shape))

    def twinkle(self):
        """Every so often, flip a few bulbs between bright and dim, like a string with a loose bulb."""
        self.lights_job = None
        if not (self.tv and self.tv_lights.get()):
            return
        for item, color, ang, shape in self.tv_bulbs:
            if random.random() < 0.25:
                self.tv_canvas.itemconfig(item, image=self.light_sprite(color, random.random() < 0.7, ang, shape))
        self.lights_job = self.root.after(random.randint(150, 380), self.twinkle)

    # ---- the TV turning on and off: a bright line, a flash of static, the picture (and the reverse)
    def make_shade(self):
        if not (Image and self.tv):
            return None
        self.tv_shade = tk.Canvas(self.tv_canvas, bg="black", highlightthickness=0)
        self.layout_tv()
        self.tv.update_idletasks()
        w, h = self.tv_shade.winfo_width(), self.tv_shade.winfo_height()
        return (w, h) if w > 50 and h > 50 else None

    def end_shade(self):
        shade, self.tv_shade = self.tv_shade, None
        if self.tv:
            self.layout_tv()
        if shade:
            shade.destroy()

    def noise(self, w, h):
        img = Image.frombytes("L", (64, 48), os.urandom(64 * 48)).resize((w, h), Image.NEAREST)
        self.noise_img = ImageTk.PhotoImage(img)
        self.tv_shade.delete("all")
        self.tv_shade.create_image(0, 0, image=self.noise_img, anchor="nw")

    def bar(self, w, h, bw, bh, fill="white"):
        sh = self.tv_shade
        sh.delete("all")
        if bw >= 1 and bh >= 1:
            sh.create_rectangle(w / 2 - bw / 2, h / 2 - bh / 2, w / 2 + bw / 2, h / 2 + bh / 2, fill=fill, outline="")

    def play_frames(self, frames, done):
        def step(i):
            self.anim_job = None
            if not (self.tv and self.tv_shade):
                return
            if i == len(frames):
                done()
                return
            delay, fn = frames[i]
            fn()
            self.anim_job = self.root.after(delay, lambda: step(i + 1))
        step(0)

    def chargen(self):
        """The C64's own character shapes (VICE ships them): 256 characters of 8 bytes each, or None."""
        if not hasattr(self, "_chargen"):
            self._chargen = None
            vice = Path(self.data.get("vice", ""))
            for folder in (vice.parent, vice.parent.parent):
                rom = folder / "C64" / "chargen-901225-01.bin"
                if rom.is_file():
                    self._chargen = rom.read_bytes()[:2048]
                    break
        return self._chargen

    def c64_screen(self, lines, w, h, cursor=True):
        """A picture of the C64's blue READY. screen (40x25 characters, light blue border) sized w x h."""
        rom = self.chargen()
        back, front = (44, 47, 188), (110, 112, 229)  # the C64's blue and light blue, as VICE's picture shows them
        img = Image.new("RGB", (384, 272), front)
        img.paste(back, (32, 36, 352, 236))
        pix = img.load()
        rows = [ln.upper()[:40] for ln in lines][:25]
        if cursor:
            rows[-1:] = [(rows[-1] if rows else "") + "\x7f"]
        for r, text in enumerate(rows):
            for c, ch in enumerate(text):
                if ch == " ":
                    continue
                if ch == "\x7f":  # the cursor is a solid block
                    glyph = b"\xff" * 8
                else:
                    o = ord(ch)
                    glyph = rom[(o - 64 if 64 <= o <= 90 else o if 32 <= o <= 63 else 32) * 8:][:8] if rom else None
                if glyph is None:
                    continue
                for y in range(8):
                    for x in range(8):
                        if glyph[y] & (0x80 >> x):
                            pix[32 + c * 8 + x, 36 + r * 8 + y] = front
        img = img.resize((max(w, 2), max(h, 2)), Image.NEAREST).convert("RGBA")
        lines_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(lines_layer)
        for y in range(0, img.size[1], 3):  # scanlines, like the real picture
            draw.line((0, y, img.size[0], y), fill=(0, 0, 0, 60))
        return Image.alpha_composite(img, lines_layer).convert("RGB")

    def boot_frames(self, w, h, game):
        """What a C64 shows as it starts: the banner, and for a game the LOAD and RUN of the old days."""
        if not self.chargen():
            return []
        banner = ["", "    **** COMMODORE 64 BASIC V2 ****", "", " 64K RAM SYSTEM  38911 BASIC BYTES FREE", "", "READY."]

        def show(lines, cursor=True):
            def draw():
                self.boot_img = ImageTk.PhotoImage(self.c64_screen(lines, w, h, cursor))
                self.tv_shade.delete("all")
                self.tv_shade.create_image(0, 0, image=self.boot_img, anchor="nw")
            return draw
        frames = [(350, show([]))]
        frames += [(650 if not game else 450, show(banner))]
        if game:
            typed = 'LOAD"*",8,1'
            frames += [(55, show(banner + [typed[:k]])) for k in range(1, len(typed) + 1)]
            frames += [(450, show(banner + [typed, "", "SEARCHING FOR *"], False)),
                       (900, show(banner + [typed, "", "SEARCHING FOR *", "LOADING"], False)),
                       (450, show(banner + [typed, "", "SEARCHING FOR *", "LOADING", "READY."])),
                       (60, show(banner + [typed, "", "SEARCHING FOR *", "LOADING", "READY.", "RUN"], False))]
        return frames

    def power_on(self):
        size = self.make_shade()
        if not size:
            self.end_shade()
            return
        w, h = size
        self.play_sound("on")
        f = [(40, lambda: self.tv_shade.delete("all"))]
        f += [(28, lambda k=k: self.bar(w, h, w * k / 5, 3)) for k in range(1, 6)]
        f += [(28, lambda k=k: self.bar(w, h, w, max(3, h * k / 6), "#e8e8ff")) for k in range(1, 7)]
        f += [(55, lambda: self.noise(w, h)) for _ in range(3)]
        if Image and ImageDraw and ImageTk:
            f += self.boot_frames(w, h, not self.basic)  # then the C64 starts up in front of you
        self.play_frames(f, self.end_shade)

    def power_off(self):
        """The red POWER button: static, the picture collapses to a line, the line to a dot, then the TV closes."""
        if self.tv_off:
            return
        self.tv_off = True
        size = self.make_shade()
        if not size:
            self.leave_play()
            return
        w, h = size
        self.play_sound("off")
        f = [(50, lambda: self.noise(w, h)) for _ in range(2)]
        f += [(26, lambda k=k: self.bar(w, h, w, max(3, h * k / 6), "#e8e8ff")) for k in range(5, -1, -1)]
        f += [(26, lambda k=k: self.bar(w, h, w * k / 5, 3)) for k in range(4, 0, -1)]
        f += [(60, lambda: self.bar(w, h, 6, 6)), (70, lambda: self.bar(w, h, 3, 3, "#808080"))]
        self.play_frames(f, self.leave_play)

    def on_knob(self, event):
        """Is the mouse on the COLOR knob?"""
        if not self.tv_map:
            return False
        ax, ay, sx, sy = self.tv_map
        kx, ky, kr = TV_KNOB
        return math.hypot(event.x - (ax + kx * sx), event.y - (ay + ky * sy)) <= kr * sx

    def next_light_color(self):
        self.play_sound("tick")
        self.light_set = (self.light_set + 1) % len(LIGHT_SETS)
        self.data["light_color"] = LIGHT_SETS[self.light_set][0]
        if not self.tv_lights.get():
            self.tv_lights.set(True)
            self.data["lights"] = True
            self.lights_mode.set("on")
        self.save()
        self.draw_lights()
        if not self.lights_job:
            self.twinkle()

    def toggle_lights(self):
        self.data["lights"] = bool(self.tv_lights.get())
        self.lights_mode.set("on" if self.data["lights"] else "off")
        self.save()
        if self.tv:
            self.draw_lights()
            if self.tv_lights.get() and not self.lights_job:
                self.twinkle()

    @staticmethod
    def extend_backdrop(art, w, h, ox, oy):
        """Put the TV picture in a w x h image, growing its dark backdrop outward (no black bars)."""
        tw, th = art.size
        wide = Image.new("RGB", (w, th))
        wide.paste(art, (ox, 0))
        if ox > 0:  # stretch the picture's left and right edge columns sideways
            wide.paste(art.crop((3, 0, 4, th)).resize((ox, th)), (0, 0))
        if w - ox - tw > 0:
            wide.paste(art.crop((tw - 4, 0, tw - 3, th)).resize((w - ox - tw, th)), (ox + tw, 0))
        full = Image.new("RGB", (w, h))
        full.paste(wide, (0, oy))
        if oy > 0:  # and the top and bottom edge rows upward and downward
            full.paste(wide.crop((0, 3, w, 4)).resize((w, oy)), (0, 0))
        if h - oy - th > 0:
            full.paste(wide.crop((0, th - 4, w, th - 3)).resize((w, h - oy - th)), (0, oy + th))
        return full

    # -- moving, resizing and the right-click menu (the TV has no title bar, so it does these itself)
    def in_grip(self, event):
        w, h = self.tv_canvas.winfo_width(), self.tv_canvas.winfo_height()
        return not self.tv_full and event.x > w - 50 and event.y > h - 50

    def on_power(self, event):
        """Is the mouse on the red POWER button?"""
        if not self.tv_map:
            return False
        ax, ay, sx, sy = self.tv_map
        x0, y0, x1, y1 = TV_POWER
        return ax + x0 * sx <= event.x <= ax + x1 * sx and ay + y0 * sy <= event.y <= ay + y1 * sy

    def tv_press(self, event):
        if self.on_knob(event):  # the COLOR knob changes the colour of the lights
            self.next_light_color()
            return
        if self.on_power(event):  # power off: the TV winks out, then closes; the game goes back into the Den
            self.power_off()
            return
        self.tv_drag = ("size" if self.in_grip(event) else "move",
                        event.x_root, event.y_root, self.tv.winfo_x(), self.tv.winfo_y(), self.tv.winfo_width())

    def tv_motion(self, event):
        if not self.tv_drag or self.tv_full:
            return
        mode, x0, y0, wx, wy, w0 = self.tv_drag
        if mode == "move":
            self.tv.geometry(f"+{wx + event.x_root - x0}+{wy + event.y_root - y0}")
        else:
            self.tv_set_width(w0 + (event.x_root - x0))

    def tv_hover(self, event):
        self.tv_canvas.config(cursor="hand2" if self.on_power(event) or self.on_knob(event)
                              else "size_nw_se" if self.in_grip(event) else "fleur")

    def tv_geo(self, w, h, pos=""):
        """Set the TV window's size (and position) exactly, allowing for Tk's leftover frame."""
        self.tv.geometry(f"{w - self.tv_dw}x{h - self.tv_dh}{pos}")

    def tv_set_width(self, width):
        left, top, right, bottom = monitor_rect(self.tv) if WIN else (0, 0, 3000, 2000)
        width = int(max(320, min(width, right - left)))
        self.tv_geo(width, round(width * TV_CH / TV_CW))

    def tv_scale(self, factor):
        if self.tv and not self.tv_full:
            self.tv_set_width(self.tv.winfo_width() * factor)

    def tv_menu(self, event):
        menu = tk.Menu(self.tv, tearoff=0, font=FONT, bg=LIGHT, fg=BLUE, activebackground=BLUE,
                       activeforeground=LIGHT)
        menu.add_command(label="TURN OFF (STOPS THE GAME)", command=self.power_off)
        menu.add_command(label="EXIT FULL SCREEN" if self.tv_full else "FULL SCREEN", command=self.tv_fullscreen)
        if not self.tv_full:
            menu.add_command(label="BIGGER", command=lambda: self.tv_scale(1.25))
            menu.add_command(label="SMALLER", command=lambda: self.tv_scale(0.8))
        menu.add_checkbutton(label="KEEP ON TOP", variable=self.tv_keep_top, command=self.tv_top)
        menu.add_command(label="NEXT LIGHT COLOR", command=self.next_light_color)
        menu.add_cascade(label="LIGHT STYLE", menu=self.light_style_menu(menu))
        menu.add_checkbutton(label="TWINKLE LIGHTS", variable=self.tv_lights, command=self.toggle_lights)
        menu.tk_popup(event.x_root, event.y_root)

    def tv_top(self):
        self.tv.attributes("-topmost", bool(self.tv_keep_top.get()) or self.tv_full)
        if self.rack:
            self.rack.sync()

    def tv_fullscreen(self):
        """Fill the screen the TV is on (works on a second display or a real TV)."""
        if not self.tv:
            return
        if self.tv_full:
            self.tv_full = False
            w, h, x, y = self.tv_restore
            self.tv_geo(w, h, f"+{x}+{y}")
        else:
            self.tv_restore = (self.tv.winfo_width(), self.tv.winfo_height(), self.tv.winfo_x(), self.tv.winfo_y())
            left, top, right, bottom = monitor_rect(self.tv) if WIN else (0, 0, self.tv.winfo_screenwidth(),
                                                                         self.tv.winfo_screenheight())
            self.tv_full = True
            wide, high, pos = right - left, bottom - top, f"+{left}+{top}"
            # Note: a window exactly as tall as the screen comes out 22 px taller (Windows does this).
            # The extra hangs off the bottom edge of the screen, so nothing visible is lost.
            self.tv_geo(wide, high, pos)
        self.tv.update()  # let Tk apply the new size and position before anything else touches the window
        self.tv_top()

    def close_tv(self):
        """Throw the TV window away. Caller must already have moved VICE out of it."""
        if self.anim_job:
            self.root.after_cancel(self.anim_job)
            self.anim_job = None
        self.tv_shade = None
        self.tv_off = False
        if getattr(self, "lights_job", None):
            self.root.after_cancel(self.lights_job)
            self.lights_job = None
        if self.rack:
            self.rack.destroy()
            self.rack = None
        if self.tv:
            self.tv.destroy()
        self.tv = self.tv_canvas = self.tv_stage = None
        self.target = self.stage

    def focus_vice(self):
        if self.hwnd:
            U.SetFocus(self.hwnd)

    def keep_focus(self):
        """Give VICE the keyboard whenever its window is the active one but it doesn't have it.
        Windows doesn't do this by itself for a window that lives inside another program's frame."""
        if not (WIN and self.hwnd and self.target):
            return
        top = U.GetAncestor(self.target.winfo_id(), 2)  # the Den or TV window that holds VICE
        if U.GetForegroundWindow() != top or U.GetFocus() == self.hwnd:
            return
        if self.tv:
            self.focus_vice()  # the TV window has nothing to type into, so always hand it over
        else:
            # In the Den window the notes box needs the keyboard too: only when the mouse is on the screen
            px, py = self.stage.winfo_pointerxy()
            sx, sy = self.stage.winfo_rootx(), self.stage.winfo_rooty()
            if sx <= px < sx + self.stage.winfo_width() and sy <= py < sy + self.stage.winfo_height():
                self.focus_vice()

    def open_finder(self):
        if self.finder and self.finder.win.winfo_exists():
            self.finder.win.lift()
        else:
            self.finder = Finder(self)

    def open_library(self):
        if self.library and self.library.win.winfo_exists():
            self.library.win.lift()
        else:
            self.library = CodingHelp(self)

    def open_folder(self):
        if hasattr(os, "startfile"):
            os.startfile(GAMES)
        else:
            messagebox.showinfo("C64 Den", str(GAMES))

    def close(self):
        self.save()
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    Den(window)
    window.mainloop()
