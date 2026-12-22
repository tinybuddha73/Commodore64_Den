"""C64 Den - a little game library that launches your games in VICE.
Author: Brian Yonek
"""
import json
import os
import subprocess
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

if getattr(sys, "frozen", False):
    # Built exe: use the folder the exe sits in, not PyInstaller's temp folder
    HERE = Path(sys.executable).resolve().parent
else:
    HERE = Path(__file__).resolve().parent
GAMES = HERE / "games"
DATA = HERE / "den_data.json"
TYPES = {".d64", ".d71", ".d81", ".g64", ".t64", ".tap", ".prg", ".crt"}
BLUE, LIGHT, FONT = "#40318D", "#A5A5FF", ("Courier New", 12, "bold")


try:
    from PIL import Image, ImageTk
except ImportError:  # the TV frame is optional; without Pillow the TV window is plain black
    Image = ImageTk = None

# Where the TV picture's glass is, as fractions of the image (left, top, right, bottom)
TV_GLASS = (195 / 1152, 205 / 864, 796 / 1152, 665 / 864)
TV_RATIO = 1152 / 864


def asset(name):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "assets" / name


WIN = sys.platform == "win32"
if WIN:
    import ctypes
    from ctypes import wintypes
    U = ctypes.windll.user32
    U.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
    U.SetFocus.argtypes = [wintypes.HWND]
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


class Den:
    def __init__(self, root):
        self.root, self.data = root, load_data()
        self.files, self.shown, self.current = [], [], None
        self.proc, self.hwnd, self.tries, self.old_size = None, None, 0, None
        self.tv = self.tv_canvas = self.tv_stage = self.tv_photo = self.tv_art = None
        self.target = None  # the frame VICE currently lives in
        GAMES.mkdir(exist_ok=True)
        root.title("C64 Den")
        root.geometry("860x560")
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
        for text, cmd in (("RUN", self.run), ("BACK", self.leave_play),
                          ("POP OUT", self.toggle_tv), ("GAMES FOLDER", self.open_folder),
                          ("REFRESH", self.scan), ("FIND VICE", self.pick_vice)):
            self.buttons[text] = tk.Button(buttons, text=text, command=cmd, font=FONT, bg=LIGHT,
                                           fg=BLUE, relief="flat", padx=10)
            self.buttons[text].pack(side="left", padx=(0, 8))
        self.status = self.label(screen, "READY.")
        self.status.pack(side="bottom", anchor="w")

        body = tk.Frame(screen, bg=BLUE)
        body.pack(fill="both", expand=True)
        self.list = tk.Listbox(body, width=34, font=FONT, bg=BLUE, fg=LIGHT, relief="solid",
                               selectbackground=LIGHT, selectforeground=BLUE, exportselection=False)
        self.list.pack(side="left", fill="y")
        self.side = side = tk.Frame(body, bg=BLUE)
        side.pack(side="left", fill="both", expand=True, padx=(10, 0))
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
                             wrap="word", relief="solid", width=30, height=8, undo=True)
        self.notes.pack(fill="both", expand=True)

        self.list.bind("<<ListboxSelect>>", lambda _: self.select())
        self.list.bind("<Double-Button-1>", lambda _: self.run())
        self.list.bind("<Return>", lambda _: self.run())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.scan()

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
        self.files = sorted((p.relative_to(GAMES).as_posix() for p in GAMES.rglob("*")
                             if p.suffix.lower() in TYPES), key=str.lower)
        self.show()
        self.status["text"] = (f"{len(self.files)} GAMES LOADED. READY." if self.files
                               else "NO GAMES YET. DROP SOME IN THE GAMES FOLDER.")

    def show(self):
        self.save()
        words = self.query.get().lower()
        self.shown = [f for f in self.files if words in f.lower()]
        self.list.delete(0, "end")
        for f in self.shown:
            self.list.insert("end", Path(f).stem.upper())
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

    def run(self):
        if not self.current or self.proc:
            return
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
            proc = subprocess.Popen([vice, "-autostart", str(GAMES / self.current)],
                                    cwd=str(Path(vice).parent))
        except OSError as err:
            messagebox.showerror("C64 Den", f"VICE would not start:\n{err}")
            return
        info = self.game(self.current)
        info["last"] = datetime.now().strftime("%b %d %Y").upper()
        self.played["text"] = "LAST PLAYED: " + info["last"]
        self.status["text"] = "LOADING..."
        self.save()
        self.proc, self.hwnd, self.tries = proc, None, 0
        if WIN:
            self.enter_play()
            self.root.after(250, self.tick)
        else:
            self.proc = None  # no embedding off Windows: VICE keeps its own window

    def enter_play(self):
        """Swap the game list for the play area and make the window bigger."""
        self.old_size = self.root.geometry().split("+")[0]
        self.root.geometry("1240x780")
        self.search.config(state="disabled")
        self.list.pack_forget()
        self.side.pack_configure(fill="y", expand=False)  # notes stay narrow, screen gets the rest
        self.stage.pack(side="left", fill="both", expand=True, before=self.side)

    def leave_play(self):
        """Close VICE if it is still running and bring the game list back."""
        if not self.proc:
            return
        if self.proc.poll() is None:
            self.proc.terminate()
        self.close_tv()
        self.proc = self.hwnd = None
        self.stage.pack_forget()
        self.side.pack_configure(fill="both", expand=True)
        self.list.pack(side="left", fill="y", before=self.side)
        self.search.config(state="normal")
        if self.old_size:
            self.root.geometry(self.old_size)
        self.status["text"] = "READY."

    def tick(self):
        """Wait for VICE's window, move it into the play area, then watch for it closing."""
        if not self.proc:
            return
        if self.proc.poll() is not None:
            self.leave_play()
            return
        if not self.hwnd:
            self.hwnd = vice_window(self.proc.pid)
            if self.hwnd:
                embed_window(self.hwnd, self.stage.winfo_id())
                self.fit()
                self.focus_vice()
                self.status["text"] = "PLAYING: " + Path(self.current).stem.upper()
            else:
                self.tries += 1
                if self.tries > 80:  # ~20 seconds: give up and let VICE use its own window
                    self.proc = None
                    self.stage.pack_forget()
                    self.side.pack_configure(fill="both", expand=True)
                    self.list.pack(side="left", fill="y", before=self.side)
                    self.search.config(state="normal")
                    if self.old_size:
                        self.root.geometry(self.old_size)
                    self.status["text"] = "VICE OPENED IN ITS OWN WINDOW."
                    return
        self.root.after(250 if not self.hwnd else 500, self.tick)

    def fit(self):
        if self.hwnd:
            size_window(self.hwnd, self.target.winfo_width(), self.target.winfo_height())

    # ---- TV window: the game pops out of the Den into a retro TV you can drag to a real screen
    def toggle_tv(self):
        if self.tv:
            self.pop_in()
        elif self.proc and self.hwnd:
            self.pop_out()

    def pop_out(self):
        tv = self.tv = tk.Toplevel(self.root)
        tv.title("C64 Den TV  (double-click the frame for full screen)")
        tv.geometry("800x600")
        tv.configure(bg="black")
        self.tv_canvas = tk.Canvas(tv, bg="black", highlightthickness=0)
        self.tv_canvas.pack(fill="both", expand=True)
        self.tv_stage = tk.Frame(self.tv_canvas, bg="black")
        self.tv_stage.bind("<Configure>", lambda _: self.fit())
        self.tv_stage.bind("<Enter>", lambda _: self.focus_vice())
        self.tv_art = None
        if Image and asset("tv.jpg").is_file():
            self.tv_art = Image.open(asset("tv.jpg"))
        self.tv_canvas.bind("<Configure>", lambda _: self.layout_tv())
        self.tv_canvas.bind("<Double-Button-1>", lambda _: self.tv_fullscreen())
        tv.bind("<Escape>", lambda _: tv.attributes("-fullscreen", False))
        tv.protocol("WM_DELETE_WINDOW", self.pop_in)
        self.stage_note.place(relx=0.5, rely=0.5, anchor="center")
        self.buttons["POP OUT"]["text"] = "POP IN"
        self.target = self.tv_stage
        embed_window(self.hwnd, self.tv_stage.winfo_id())
        self.layout_tv()
        self.focus_vice()

    def layout_tv(self):
        """Draw the TV as large as fits, keep its shape, and put VICE's screen in the glass."""
        if not self.tv:
            return
        w, h = self.tv_canvas.winfo_width(), self.tv_canvas.winfo_height()
        if w < 50 or h < 50:
            return
        tw, th = (w, int(w / TV_RATIO)) if w / h < TV_RATIO else (int(h * TV_RATIO), h)
        ox, oy = (w - tw) // 2, (h - th) // 2
        self.tv_canvas.delete("art")
        if self.tv_art:
            self.tv_photo = ImageTk.PhotoImage(self.tv_art.resize((tw, th), Image.BILINEAR))
            self.tv_canvas.create_image(ox, oy, image=self.tv_photo, anchor="nw", tags="art")
        left, top, right, bottom = TV_GLASS
        self.tv_canvas.delete("glass")
        self.tv_canvas.create_window(ox + int(left * tw), oy + int(top * th), anchor="nw",
                                     width=int((right - left) * tw), height=int((bottom - top) * th),
                                     window=self.tv_stage, tags="glass")

    def tv_fullscreen(self):
        if self.tv:
            self.tv.attributes("-fullscreen", not self.tv.attributes("-fullscreen"))

    def pop_in(self):
        if not self.tv:
            return
        self.target = self.stage
        if self.hwnd:
            embed_window(self.hwnd, self.stage.winfo_id())
        self.close_tv()
        self.fit()
        self.focus_vice()

    def close_tv(self):
        """Throw the TV window away. Caller must already have moved VICE out of it."""
        if self.tv:
            self.tv.destroy()
        self.tv = self.tv_canvas = self.tv_stage = None
        self.target = self.stage
        self.stage_note.place_forget()
        self.buttons["POP OUT"]["text"] = "POP OUT"

    def focus_vice(self):
        if self.hwnd:
            U.SetFocus(self.hwnd)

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
