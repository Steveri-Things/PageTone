"""House style for PageTone (values from the shared style sheet, taken from OSC Player).

Change colours and fonts here, not in gui.py.
"""
from __future__ import annotations

import math
import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

# ---- colour tokens -------------------------------------------------------------------
BG_WINDOW = "#121416"
BG_WELL = "#0e1013"
BG_CARD = "#16191d"
BG_RAISED = "#1c2027"
BORDER = "#2a2f38"
BORDER_HOVER = "#3a414c"
TEXT = "#e4e6ea"
TEXT_2 = "#b4bac2"
TEXT_MUTED = "#7d848e"
TEXT_DIM = "#5c636e"
GREEN = "#3fb27f"
GREEN_HOVER = "#4fbd8a"
BUTTON_INK = "#071a12"
VIOLET = "#8b5cf6"
AMBER = "#d9a441"
RED = "#d9534f"

# ---- fonts (Tk picks weights by family name; see fonts/) ---------------------------------
F400, F500, F600, F700 = "Finlandica", "Finlandica Medium", "Finlandica SemiBold", "Finlandica"
TNUM, TNUM600 = "Finlandica Tnum", "Finlandica Tnum SemiBold"
FONT = (F400, 10)
FONT_LABEL = (F600, 9)              # section label, muted
FONT_TITLE = (F600, 17)             # window title
FONT_SHOW = (F600, 16)              # book title ("show name")
FONT_ROW = (TNUM, 10)               # lists: tabular digits so columns line up
FONT_BUTTON = (F400, 10)
FONT_PRIMARY = (F600, 10)
FONT_READOUT = (TNUM, 18)           # running time readout
FONT_BIG = (F700, 17, "bold")       # primary "GO" size, kept for reference

RADIUS = 3                          # buttons, inputs, cards and rows

FONTS_DIR = Path(__file__).resolve().parent.parent / "fonts"
ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def register_fonts() -> None:
    """Make the bundled Finlandica files available to this process only (no install)."""
    files = sorted(FONTS_DIR.glob("*.ttf"))
    if not files:
        return
    if os.name == "nt":
        import ctypes
        FR_PRIVATE = 0x10
        for f in files:
            ctypes.windll.gdi32.AddFontResourceExW(str(f), FR_PRIVATE, 0)
    elif sys.platform == "darwin":
        try:
            import ctypes
            cf = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
            ct = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreText.framework/CoreText")
            cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
            cf.CFURLCreateFromFileSystemRepresentation.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_bool]
            cf.CFRelease.argtypes = [ctypes.c_void_p]
            ct.CTFontManagerRegisterFontsForURL.restype = ctypes.c_bool
            ct.CTFontManagerRegisterFontsForURL.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
            for f in files:
                raw = str(f).encode()
                url = cf.CFURLCreateFromFileSystemRepresentation(None, raw, len(raw), False)
                if url:
                    ct.CTFontManagerRegisterFontsForURL(url, 1, None)    # 1 = this process only
                    cf.CFRelease(url)
        except OSError:
            pass
    elif sys.platform.startswith("linux"):
        # Tk may carry its own copy of fontconfig (the Python that setup.sh installs does), so the
        # call below cannot reach it. A config file that adds fonts/ to the system's works for both;
        # it has to be in place before Tk starts.
        try:
            import tempfile
            from xml.sax.saxutils import escape
            base = os.environ.get("FONTCONFIG_FILE") or "/etc/fonts/fonts.conf"
            conf = Path(tempfile.gettempdir()) / f"pagetone-fonts-{os.getuid()}.conf"
            conf.write_text('<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n'
                            f'  <include ignore_missing="yes">{escape(base)}</include>\n'
                            f'  <dir>{escape(str(FONTS_DIR))}</dir>\n</fontconfig>\n', encoding="utf-8")
            os.environ["FONTCONFIG_FILE"] = str(conf)
        except OSError:
            pass
        try:
            import ctypes
            import ctypes.util
            fc = ctypes.CDLL(ctypes.util.find_library("fontconfig"))
            fc.FcConfigGetCurrent.restype = ctypes.c_void_p
            cfg = fc.FcConfigGetCurrent()
            for f in files:
                fc.FcConfigAppFontAddFile(ctypes.c_void_p(cfg), str(f).encode())
        except OSError:
            pass


def app_identity() -> None:
    """Own taskbar button and icon on Windows (instead of the Python one)."""
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Steveri.PageTone")
        except Exception:  # noqa: BLE001
            pass


def set_icon(root: tk.Tk) -> None:
    ico = ASSETS_DIR / "pagetone.ico"
    png = ASSETS_DIR / "icon_256.png"
    try:
        if os.name == "nt" and ico.exists():
            root.iconbitmap(default=str(ico))
        elif png.exists():
            root._icon = tk.PhotoImage(file=str(png))
            root.iconphoto(True, root._icon)
    except tk.TclError:
        pass


def dark_title_bar(root: tk.Tk) -> None:
    if os.name != "nt":
        return
    try:
        import ctypes
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        val = ctypes.c_int(1)
        for attr in (20, 19):   # DWMWA_USE_IMMERSIVE_DARK_MODE (new, old builds)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
        cap = ctypes.c_int(int(BG_WELL[5:7] + BG_WELL[3:5] + BG_WELL[1:3], 16))   # COLORREF is BGR
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(cap), ctypes.sizeof(cap))
    except Exception:  # noqa: BLE001
        pass


# ---- small antialiased images (Tk 8.6 has no antialiased canvas on Windows) ---------------
def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _mix(a, b, t):
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _paint(size, bg, layers):
    """layers: list of (colour, coverage(x, y) -> 0..1). Returns PhotoImage."""
    w, h = size
    img = tk.PhotoImage(width=w, height=h)
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            c = _rgb(bg)
            for col, cov in layers:
                a = 0.0
                for sx in (0.25, 0.75):       # 2x2 supersample
                    for sy in (0.25, 0.75):
                        a += cov(x + sx, y + sy)
                c = tuple(int(v) for v in _rgb(_mix(c, _rgb(col), a / 4)))
            row.append("#%02x%02x%02x" % c)
        rows.append("{" + " ".join(row) + "}")
    img.put(" ".join(rows))
    return img


def _rrect(x0, y0, x1, y1, r):
    def cov(x, y):
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return 0.0
        cx = min(max(x, x0 + r), x1 - r)
        cy = min(max(y, y0 + r), y1 - r)
        return 1.0 if math.hypot(x - cx, y - cy) <= r else 0.0
    return cov


def _segment(ax, ay, bx, by, width):
    def cov(x, y):
        dx, dy = bx - ax, by - ay
        t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        return 1.0 if math.hypot(x - (ax + t * dx), y - (ay + t * dy)) <= width / 2 else 0.0
    return cov


def check_images(bg=BG_CARD):
    """14 px checkbox: on = green with ink tick, off = outline."""
    on = _paint((14, 14), bg, [(GREEN, _rrect(0, 0, 14, 14, 3)),
                               (BUTTON_INK, lambda x, y: max(_segment(3.2, 7.3, 5.9, 10, 1.9)(x, y),
                                                             _segment(5.9, 10, 10.9, 4.2, 1.9)(x, y)))])
    off = _paint((14, 14), bg, [(BORDER_HOVER, _rrect(0, 0, 14, 14, 3)),
                                (bg, _rrect(1.2, 1.2, 12.8, 12.8, 2))])
    return on, off


def handle_image(bg=BG_WINDOW, colour=TEXT):
    return _paint((14, 14), bg, [(colour, lambda x, y: 1.0 if math.hypot(x - 7, y - 7) <= 6.8 else 0.0)])


def _box_image(fill, border, bg=BG_WINDOW, size=11):
    """A 3 px rounded box with a 1 px border; ttk stretches its middle."""
    return _paint((size, size), bg, [(border, _rrect(0, 0, size, size, RADIUS)),
                                     (fill, _rrect(1, 1, size - 1, size - 1, RADIUS - 1))])


def _box_element(s, name, states, padding=0):
    """A ttk element drawn from _box_image. states: [(state, fill, border)], the plain look last."""
    imgs = [(st_, _box_image(fill, border)) for st_, fill, border in states]
    s.master._pt_images = getattr(s.master, "_pt_images", []) + [i for _, i in imgs]      # keep them alive
    s.element_create(name, "image", imgs[-1][1], *[(st_, i) for st_, i in imgs[:-1]], border=4, padding=padding, sticky="nsew")


# ---- slider: 4 px groove, green fill, 14 px round handle -----------------------------
class Slider(tk.Canvas):
    def __init__(self, master, from_, to, variable: tk.DoubleVar, command=None, length=160, bg=BG_WINDOW):
        super().__init__(master, width=length, height=18, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self.lo, self.hi, self.var, self.command, self.len = from_, to, variable, command, length
        self.enabled = True
        self.img = handle_image(bg)
        self.img_off = handle_image(bg, TEXT_DIM)
        self.groove = self.create_rectangle(7, 7, length - 7, 11, fill=BORDER, outline="")
        self.fill = self.create_rectangle(7, 7, 7, 11, fill=GREEN, outline="")
        self.handle = self.create_image(7, 9, image=self.img)
        for ev in ("<Button-1>", "<B1-Motion>"):
            self.bind(ev, self._drag)
        self.bind("<MouseWheel>", lambda e: self.set(self.var.get() + (0.05 if e.delta > 0 else -0.05)))
        self.var.trace_add("write", lambda *_: self._draw())
        self._draw()

    def _x(self, v):
        return 7 + (self.len - 14) * (v - self.lo) / (self.hi - self.lo)

    def _draw(self):
        x = self._x(self.var.get())
        self.coords(self.fill, 7, 7, x, 11)
        self.coords(self.handle, x, 9)

    def set(self, v):
        if not self.enabled:
            return
        v = round(min(self.hi, max(self.lo, v)) / 0.05) * 0.05
        self.var.set(v)
        if self.command:
            self.command(v)

    def enable(self, on: bool):
        self.enabled = on
        self.configure(cursor="hand2" if on else "")
        self.itemconfigure(self.fill, fill=GREEN if on else BORDER_HOVER)
        self.itemconfigure(self.handle, image=self.img if on else self.img_off)

    def _drag(self, e):
        self.set(self.lo + (e.x - 7) / (self.len - 14) * (self.hi - self.lo))


class Bar(tk.Canvas):
    """Progress: 4 px groove, green fill (same look as the slider)."""

    def __init__(self, master, bg=BG_WELL):
        super().__init__(master, height=4, bg=bg, highlightthickness=0, bd=0)
        self.value = 0.0
        self.groove = self.create_rectangle(0, 0, 0, 4, fill=BORDER, outline="")
        self.fill = self.create_rectangle(0, 0, 0, 4, fill=GREEN, outline="")
        self.bind("<Configure>", lambda e: self._draw())

    def set(self, frac):
        self.value = max(0.0, min(1.0, frac))
        self._draw()

    def _draw(self):
        w = self.winfo_width()
        self.coords(self.groove, 0, 0, w, 4)
        self.coords(self.fill, 0, 0, w * self.value, 4)


# ---- ttk theme -----------------------------------------------------------------------
def apply(root: tk.Tk) -> None:
    root.configure(bg=BG_WINDOW)
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont", "TkSmallCaptionFont"):
        try:
            import tkinter.font as tkfont
            tkfont.nametofont(name).configure(family=F400, size=10)
        except tk.TclError:
            pass
    # combobox dropdown list
    root.option_add("*TCombobox*Listbox.background", BG_CARD)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", BG_RAISED)
    root.option_add("*TCombobox*Listbox.selectForeground", TEXT)
    root.option_add("*TCombobox*Listbox.font", FONT)
    root.option_add("*TCombobox*Listbox.borderWidth", 0)

    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=BG_WINDOW, foreground=TEXT, font=FONT, bordercolor=BORDER,
                lightcolor=BORDER, darkcolor=BORDER, troughcolor=BG_WELL, focuscolor=BORDER_HOVER,
                selectbackground=BG_RAISED, selectforeground=TEXT, insertcolor=TEXT, fieldbackground=BG_WELL)
    s.configure("TFrame", background=BG_WINDOW)
    s.configure("Card.TFrame", background=BG_CARD)
    s.configure("TLabel", background=BG_WINDOW, foreground=TEXT)
    s.configure("Card.TLabel", background=BG_CARD)
    s.configure("Muted.TLabel", foreground=TEXT_MUTED)
    s.configure("Section.TLabel", foreground=TEXT_MUTED, font=FONT_LABEL)
    s.configure("CardSection.TLabel", background=BG_CARD, foreground=TEXT_MUTED, font=FONT_LABEL)
    s.configure("Title.TLabel", font=FONT_TITLE)
    s.configure("Brand.TLabel", font=FONT_TITLE, foreground=TEXT, padding=0)
    s.configure("BrandAccent.TLabel", font=FONT_TITLE, foreground=VIOLET, padding=0)
    s.configure("Show.TLabel", font=FONT_SHOW, background=BG_WELL)
    s.configure("Well.TLabel", background=BG_WELL, foreground=TEXT_MUTED)
    s.configure("Readout.TLabel", background=BG_WELL, foreground=TEXT, font=FONT_READOUT)
    s.configure("Status.TLabel", background=BG_WELL, foreground=TEXT_MUTED, padding=(10, 4))
    for name, col in (("Ok", GREEN), ("Warn", AMBER), ("Err", RED)):
        s.configure(f"{name}.TLabel", foreground=col, font=FONT_PRIMARY)

    # buttons: 3 px corners and a 1 px border, which clam cannot draw itself
    _box_element(s, "PT.button", [("disabled", BG_RAISED, BORDER), ("pressed", BG_WELL, BORDER_HOVER),
                                  ("focus", BG_RAISED, TEXT_MUTED), ("active", BG_RAISED, BORDER_HOVER),
                                  ("", BG_RAISED, BORDER)])
    _box_element(s, "PT.primary", [("disabled", BG_RAISED, BORDER), ("pressed", GREEN, GREEN),
                                   ("focus", GREEN, TEXT), ("active", GREEN_HOVER, GREEN_HOVER), ("", GREEN, GREEN)])
    for style, elem in (("TButton", "PT.button"), ("Primary.TButton", "PT.primary")):
        s.layout(style, [(elem, {"sticky": "nswe", "children": [
            ("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]})])
    s.configure("TButton", background=BG_RAISED, foreground=TEXT_2, padding=(9, 3), font=FONT_BUTTON, width=-1)
    s.map("TButton", background=[("pressed", BG_WELL)], foreground=[("disabled", TEXT_DIM), ("active", TEXT)])
    s.configure("Primary.TButton", background=GREEN, foreground=BUTTON_INK, font=FONT_PRIMARY, padding=(14, 5))
    s.map("Primary.TButton", background=[("disabled", BG_RAISED), ("pressed", GREEN), ("active", GREEN_HOVER)],
          foreground=[("disabled", TEXT_DIM), ("active", BUTTON_INK)])

    # inputs
    _box_element(s, "PT.field", [("disabled", BG_WINDOW, BORDER), ("focus", BG_WELL, BORDER_HOVER),
                                 ("active", BG_WELL, BORDER_HOVER), ("", BG_WELL, BORDER)], padding=1)
    s.layout("TEntry", [("PT.field", {"sticky": "nswe", "children": [
        ("Entry.padding", {"sticky": "nswe", "children": [("Entry.textarea", {"sticky": "nswe"})]})]})])
    s.configure("TEntry", fieldbackground=BG_WELL, background=BG_WELL, foreground=TEXT, padding=(6, 3), insertcolor=TEXT)
    s.map("TEntry", foreground=[("disabled", TEXT_DIM)], fieldbackground=[("disabled", BG_WINDOW)],
          background=[("disabled", BG_WINDOW)])
    s.layout("TCombobox", [("PT.field", {"sticky": "nswe", "children": [
        ("Combobox.downarrow", {"side": "right", "sticky": ""}),
        ("Combobox.padding", {"sticky": "nswe", "children": [("Combobox.textarea", {"sticky": "nswe"})]})]})])
    s.configure("TCombobox", fieldbackground=BG_WELL, background=BG_WELL, foreground=TEXT, arrowcolor=TEXT_2,
                bordercolor=BG_WELL, lightcolor=BG_WELL, darkcolor=BG_WELL, padding=(6, 3), arrowsize=12)
    off, ro = [("disabled", BG_WINDOW)], [("readonly", BG_WELL)]
    s.map("TCombobox", fieldbackground=off + ro, background=off, bordercolor=off, lightcolor=off, darkcolor=off,
          foreground=[("disabled", TEXT_DIM), ("readonly", TEXT)], arrowcolor=[("disabled", TEXT_DIM)],
          selectbackground=off + ro, selectforeground=[("disabled", TEXT_DIM), ("readonly", TEXT)])

    # list
    s.configure("Treeview", background=BG_CARD, fieldbackground=BG_CARD, foreground=TEXT, font=FONT_ROW,
                rowheight=26, bordercolor=BORDER, lightcolor=BG_CARD, darkcolor=BG_CARD, borderwidth=0)
    s.map("Treeview", background=[("selected", BG_RAISED)], foreground=[("selected", TEXT)])
    s.configure("Treeview.Heading", background=BG_CARD, foreground=TEXT_MUTED, font=FONT_LABEL, relief="flat",
                bordercolor=BORDER, lightcolor=BG_CARD, darkcolor=BG_CARD, padding=(6, 4))
    s.map("Treeview.Heading", background=[("active", BG_CARD)], foreground=[("active", TEXT_2)])
    s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    s.configure("Vertical.TScrollbar", background=BG_RAISED, troughcolor=BG_CARD, bordercolor=BG_CARD,
                lightcolor=BG_RAISED, darkcolor=BG_RAISED, arrowcolor=TEXT_MUTED, gripcount=0, arrowsize=10)
    s.map("Vertical.TScrollbar", background=[("active", BORDER_HOVER)])

    s.configure("Horizontal.TProgressbar", background=GREEN, troughcolor=BG_WELL, bordercolor=BG_WELL,
                lightcolor=GREEN, darkcolor=GREEN, thickness=4)
