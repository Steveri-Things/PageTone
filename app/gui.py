"""PageTone window: drop a book, pick a voice, press Convert."""
from __future__ import annotations

import json
import os
import queue
import sys
import tempfile
import threading
import time
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pt_engine import (APP_VERSION, PRON_FILE, VOICE_LIST, Cancelled, Options, _fmt, clean_old_work,  # noqa: E402
                        data_dir, estimate_seconds, load_settings)
from pt_extract import SUPPORTED, VIA_CALIBRE, BookError, load_book  # noqa: E402
import pt_platform as plat  # noqa: E402
import pt_style as st  # noqa: E402

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except Exception:  # noqa: BLE001
    TkinterDnD = None

SETTINGS = data_dir() / "settings.json"
LOGFILE = data_dir() / "pagetone.log"
DROP_TEXT = "Drop a book here, or click to open"
DROP_FORMATS = "EPUB  \u00b7  MOBI  \u00b7  AZW3  \u00b7  PDF  \u00b7  TXT  \u00b7  DOCX  \u00b7  HTML  \u00b7  MD"
FILETYPES = [("Books", " ".join(f"*{e}" for e in sorted(SUPPORTED | VIA_CALIBRE))), ("All files", "*.*")]


def log_to_file(msg: str):
    try:
        with open(LOGFILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


class App:
    def __init__(self, root, initial=None):
        self.root = root
        self.book = None
        self.engine = None
        self.engine_err = None
        self.busy = False               # converting
        self.loading = 0                # number of the book being read, 0 when none is
        self._load_no = 0
        self.result = None
        self.cancel = threading.Event()
        self.player = plat.Player()
        self.ui_q: queue.Queue = queue.Queue()
        self.settings = load_settings()

        root.title(f"PageTone {APP_VERSION}")
        root.report_callback_exception = lambda *exc: log_to_file(
            "window error\n" + "".join(traceback.format_exception(*exc)))
        st.apply(root)
        st.set_icon(root)
        st.dark_title_bar(root)
        self.img_on, self.img_off = st.check_images(st.BG_CARD)
        X = {"padx": 16}

        # header
        hdr = ttk.Frame(root)
        hdr.pack(fill="x", padx=16, pady=(12, 8))
        try:
            self.symbol_img = tk.PhotoImage(file=str(st.ASSETS_DIR / "symbol_30.png"))
            ttk.Label(hdr, image=self.symbol_img, padding=0).pack(side="left", padx=(0, 10))
        except tk.TclError:
            pass
        self.wordmark(hdr).pack(side="left")
        self.hdr = hdr
        self.engine_lbl = ttk.Label(hdr, text="Loading\u2026", style="Muted.TLabel")
        self.engine_lbl.pack(side="right")
        ttk.Label(hdr, text="Engine", style="Section.TLabel").pack(side="right", padx=(0, 8))

        # drop well
        self.drop = tk.Frame(root, bg=st.BG_WELL, highlightthickness=1, highlightbackground=st.BORDER,
                             highlightcolor=st.BORDER, cursor="hand2", height=74)
        self.drop.pack(fill="x", **X)
        self.drop.pack_propagate(False)
        inner = tk.Frame(self.drop, bg=st.BG_WELL)
        inner.place(relx=0.5, rely=0.5, anchor="center")
        self.drop_main = ttk.Label(inner, text=DROP_TEXT, style="Show.TLabel")
        self.drop_main.pack()
        self.drop_sub = ttk.Label(inner, text=DROP_FORMATS,
                                  style="Well.TLabel")
        self.drop_sub.pack(pady=(2, 0))
        for w in (self.drop, inner, self.drop_main, self.drop_sub):
            w.bind("<Button-1>", lambda e: self.open_dialog())
            w.bind("<Enter>", lambda e: self.drop.config(highlightbackground=st.BORDER_HOVER))
            w.bind("<Leave>", lambda e: self.drop.config(highlightbackground=st.BORDER))
        if TkinterDnD is not None:
            for w in (self.drop, root):
                w.drop_target_register(DND_FILES)
                w.dnd_bind("<<Drop>>", self.on_drop)

        # book
        ttk.Label(root, text="Book", style="Section.TLabel").pack(anchor="w", padx=16, pady=(14, 4))
        meta = ttk.Frame(root)
        meta.pack(fill="x", **X)
        ttk.Label(meta, text="Title", style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        self.title_var = tk.StringVar()
        self.title_entry = ttk.Entry(meta, textvariable=self.title_var)
        self.title_entry.grid(row=0, column=1, sticky="ew", padx=(8, 16))
        ttk.Label(meta, text="Author", style="Muted.TLabel").grid(row=0, column=2, sticky="w")
        self.author_var = tk.StringVar()
        self.author_entry = ttk.Entry(meta, textvariable=self.author_var)
        self.author_entry.grid(row=0, column=3, sticky="ew", padx=(8, 0))
        meta.columnconfigure(1, weight=3)
        meta.columnconfigure(3, weight=2)

        # chapters
        bar = ttk.Frame(root)
        bar.pack(fill="x", padx=16, pady=(14, 4))
        ttk.Label(bar, text="Chapters", style="Section.TLabel").pack(side="left")
        self.ch_label = ttk.Label(bar, text="", style="Muted.TLabel")
        self.ch_label.pack(side="left", padx=10)
        self.none_btn = ttk.Button(bar, text="None", command=lambda: self.set_all(False))
        self.none_btn.pack(side="right")
        self.all_btn = ttk.Button(bar, text="All", command=lambda: self.set_all(True))
        self.all_btn.pack(side="right", padx=6)
        # narration
        low = ttk.Frame(root)
        ttk.Label(low, text="Narration", style="Section.TLabel").pack(anchor="w", padx=16, pady=(14, 4))
        vf = ttk.Frame(low)
        vf.pack(fill="x", **X)
        ttk.Label(vf, text="Voice", style="Muted.TLabel").pack(side="left")
        self.voice_labels = [lbl for _, lbl in VOICE_LIST]
        self.voice_var = tk.StringVar(value=dict(VOICE_LIST).get(self.settings.get("voice"), VOICE_LIST[0][1]))
        self.voice_box = ttk.Combobox(vf, textvariable=self.voice_var, values=self.voice_labels, state="readonly", width=26)
        self.voice_box.pack(side="left", padx=8)
        self.preview_btn = ttk.Button(vf, text="Preview", command=self.preview)
        self.preview_btn.pack(side="left")
        ttk.Label(vf, text="Speed", style="Muted.TLabel").pack(side="left", padx=(20, 8))
        self.speed_var = tk.DoubleVar(value=min(1.5, max(0.7, self.settings.get("speed", 1.0))))
        self.slider = st.Slider(vf, 0.7, 1.5, self.speed_var, command=self.on_speed, length=140)
        self.slider.pack(side="left")
        self.speed_lbl = ttk.Label(vf, text=f"{self.speed_var.get():.2f}\u00d7", width=6, font=(st.TNUM, 10))
        self.speed_lbl.pack(side="left", padx=(8, 0))
        ttk.Button(vf, text="Pronunciations\u2026", command=self.edit_pron).pack(side="right")

        # output
        ttk.Label(low, text="Output", style="Section.TLabel").pack(anchor="w", padx=16, pady=(14, 4))
        of = ttk.Frame(low)
        of.pack(fill="x", **X)
        ttk.Label(of, text="Save to", style="Muted.TLabel").pack(side="left")
        self.out_var = tk.StringVar(value=self.settings.get("out_dir", ""))
        self.out_entry = ttk.Entry(of, textvariable=self.out_var)
        self.change_btn = ttk.Button(of, text="Change\u2026", command=self.pick_out)
        self.change_btn.pack(side="right")
        self.out_entry.pack(side="left", fill="x", expand=True, padx=8)
        self.out_hint = ttk.Label(low, text="Leave empty to save next to the book.", style="Muted.TLabel")
        self.out_hint.pack(anchor="w", padx=70)

        # readout + controls
        ro = tk.Frame(low, bg=st.BG_WELL, highlightthickness=1, highlightbackground=st.BORDER)
        ro.pack(fill="x", padx=16, pady=(14, 0))
        top = tk.Frame(ro, bg=st.BG_WELL)
        top.pack(fill="x", padx=12, pady=(8, 4))
        self.pct_lbl = ttk.Label(top, text="0%", style="Readout.TLabel", width=5)
        self.pct_lbl.pack(side="left")
        self.where_lbl = ttk.Label(top, text="Ready", style="Well.TLabel")
        self.where_lbl.pack(side="left", padx=(6, 0))
        self.eta_lbl = ttk.Label(top, text="", style="Readout.TLabel")
        self.eta_lbl.pack(side="right")
        ttk.Label(top, text="Time left", style="Well.TLabel").pack(side="right", padx=(0, 10))
        self.pbar = st.Bar(ro)
        self.pbar.pack(fill="x", padx=12, pady=(2, 14))

        pf = ttk.Frame(low)
        pf.pack(fill="x", padx=16, pady=12)
        self.go_btn = ttk.Button(pf, text="Convert to audiobook", style="Primary.TButton", command=self.start)
        self.go_btn.pack(side="left")
        self.cancel_btn = ttk.Button(pf, text="Cancel", command=self.do_cancel, state="disabled")
        self.cancel_btn.pack(side="left", padx=8)
        self.open_btn = ttk.Button(pf, text="Show file", command=self.show_result, state="disabled")
        self.open_btn.pack(side="left")

        self.status = ttk.Label(root, text="", style="Status.TLabel", anchor="w")
        self.status.pack(fill="x", side="bottom")
        low.pack(fill="x", side="bottom")

        card = self.card = tk.Frame(root, bg=st.BG_CARD, highlightthickness=1, highlightbackground=st.BORDER)
        card.pack(fill="both", expand=True, **X)
        cols = ("title", "words", "time", "note")
        self.tree = ttk.Treeview(card, columns=cols, show="tree headings", height=9, selectmode="browse")
        self.tree.column("#0", width=40, minwidth=40, stretch=False, anchor="center")
        for c, w, t, a in (("title", 400, "Chapter", "w"), ("words", 80, "Words", "e"),
                           ("time", 80, "Length", "e"), ("note", 160, "Off because", "w")):
            self.tree.heading(c, text=t, anchor=a)
            self.tree.column(c, width=w, anchor=a, stretch=(c == "title"))
        sb = ttk.Scrollbar(card, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Button-1>", self.on_tree_click)
        self.tree.bind("<space>", lambda e: self.toggle(self.tree.focus()))
        self.tree.tag_configure("off", foreground=st.TEXT_DIM)
        self.fit_window()

        root.protocol("WM_DELETE_WINDOW", self.on_close)
        if plat.IS_MAC:
            root.createcommand("::tk::mac::OpenDocument", lambda *paths: paths and self.load(paths[0]))
            root.createcommand("::tk::mac::Quit", self.on_close)
        root.after(100, self.poll)
        threading.Thread(target=self._load_engine, daemon=True).start()
        if initial:
            root.after(200, lambda: self.load(initial))

    def fit_window(self):
        """Open at 900 x 860, or smaller when the screen is; the chapter list gives way, never the buttons."""
        root = self.root
        root.update_idletasks()
        sw, sh = root.winfo_screenwidth() - 20, root.winfo_screenheight() - 90      # title bar and taskbar
        if sh < 760:                                     # small laptop: a lower drop box, no hint line
            self.drop.config(height=66)
            self.out_hint.pack_forget()
            root.update_idletasks()
        need_h = sum(w.winfo_reqheight() for w in root.winfo_children()
                     if w.winfo_manager() == "pack" and w is not self.card) + 14 + 12 + 8 + 14 + 4 + 14 + 4
        min_w = min(sw, 780)
        min_h = min(sh, need_h + 90)                     # the list keeps about three rows
        root.minsize(min_w, min_h)
        root.geometry(f"{max(min_w, min(900, sw))}x{max(min_h, min(860, sh))}")

    def set_controls(self):
        """Grey out what cannot be used while a book is being read or converted."""
        free = not self.busy and not self.loading
        for w in (self.title_entry, self.author_entry, self.all_btn, self.none_btn, self.out_entry, self.change_btn, self.go_btn):
            w.config(state="normal" if free else "disabled")
        self.voice_box.config(state="readonly" if free else "disabled")
        self.slider.enable(free)
        self.cancel_btn.config(state="normal" if self.busy else "disabled")
        self.open_btn.config(state="normal" if free and self.result else "disabled")
        cursor = "hand2" if not self.busy else ""
        for w in (self.drop, self.drop_main, self.drop_sub):
            w.config(cursor=cursor)

    def wordmark(self, master):
        """'Page' in text colour, 'Tone' in violet, set tight like the logo."""
        import tkinter.font as tkfont
        f = tkfont.Font(family=st.FONT_TITLE[0], size=st.FONT_TITLE[1])
        w1, w2 = f.measure("Page"), f.measure("Tone")
        h = f.metrics("linespace")
        c = tk.Canvas(master, width=w1 + w2, height=h, bg=st.BG_WINDOW, highlightthickness=0, bd=0)
        c.create_text(0, h // 2, text="Page", font=f, fill=st.TEXT, anchor="w")
        c.create_text(w1 - 1, h // 2, text="Tone", font=f, fill=st.VIOLET, anchor="w")
        c._font = f
        return c

    # ---------------------------------------------------------------- misc
    def _save_settings(self):
        self.settings.update(voice=self.voice_id(), speed=round(self.speed_var.get(), 2), out_dir=self.out_var.get())
        try:
            SETTINGS.write_text(json.dumps(self.settings), encoding="utf-8")
        except OSError:
            pass

    def voice_id(self):
        lbl = self.voice_var.get()
        return next((v for v, l in VOICE_LIST if l == lbl), VOICE_LIST[0][0])

    def ui(self, fn, *a):
        self.ui_q.put((fn, a))

    def poll(self):
        while True:
            try:
                fn, a = self.ui_q.get_nowait()
            except queue.Empty:
                break
            try:
                fn(*a)
            except Exception:  # noqa: BLE001
                log_to_file("window error\n" + traceback.format_exc())
        self.root.after(100, self.poll)

    def show_error(self, msg):
        """An error box that does not hold up the progress updates behind it."""
        self.root.after_idle(messagebox.showerror, "PageTone", msg)

    def _load_engine(self):
        clean_old_work()
        try:
            from pt_engine import Engine
            eng = Engine(log=log_to_file)
            eng.speak("Ready.", "af_heart")         # warm up (loads the phonemizer too)
            self.engine = eng
            self.ui(self.engine_lbl.config, {"text": eng.device,
                                             "style": "Ok.TLabel" if eng.device != "CPU" else "Warn.TLabel"})
        except Exception as e:  # noqa: BLE001
            self.engine_err = e
            log_to_file("engine load failed\n" + traceback.format_exc())
            self.ui(self.engine_lbl.config, {"text": "Failed to load", "style": "Err.TLabel"})
            self.ui(self.show_error, f"The voice engine failed to load:\n\n{e}\n\n{plat.setup_hint()}")

    # ------------------------------------------------------------- loading
    def on_drop(self, event):
        paths = self.root.tk.splitlist(event.data)
        if paths:
            self.load(paths[0])

    def open_dialog(self):
        if self.busy:
            self.status.config(text="Converting. Wait for it to finish, or cancel it, before opening another book.")
            return
        p = filedialog.askopenfilename(title="Open a book", filetypes=FILETYPES,
                                       initialdir=self.settings.get("last_dir") or os.path.expanduser("~"))
        if p:
            self.load(p)

    def load(self, path):
        if self.busy:
            self.status.config(text="Converting. Wait for it to finish, or cancel it, before opening another book.")
            return
        self._load_no += 1
        no = self.loading = self._load_no               # a newer book replaces one still being read
        self.settings["last_dir"] = os.path.dirname(path)
        self.status.config(text=f"Reading {os.path.basename(path)}\u2026")
        self.drop_main.config(text="Reading\u2026")
        self.drop_sub.config(text=os.path.basename(path))
        self.set_controls()

        def work():
            try:
                b = load_book(path)
                self.ui(self.show_book, b, no)
            except BookError as e:
                self.ui(self.load_failed, str(e), no)
            except Exception as e:  # noqa: BLE001
                log_to_file("load failed\n" + traceback.format_exc())
                self.ui(self.load_failed, f"Couldn't read this book: {e}", no)
        threading.Thread(target=work, daemon=True).start()

    def show_drop_text(self):
        if self.book:
            self.drop_main.config(text=self.book.title)
            self.drop_sub.config(text=f"{os.path.basename(self.book.path)}   \u00b7   drop another book to replace it")
        else:
            self.drop_main.config(text=DROP_TEXT)
            self.drop_sub.config(text=DROP_FORMATS)

    def load_failed(self, msg, no):
        if no != self.loading:
            return
        self.loading = 0
        self.show_drop_text()
        self.status.config(text=f"That book could not be opened. {self.book.title} is still open." if self.book else "")
        self.set_controls()
        self.show_error(msg)

    def show_book(self, b, no):
        if no != self.loading:
            return
        self.loading = 0
        self.book = b
        self.result = None
        self.title_var.set(b.title)
        self.author_var.set(b.author)
        self.show_drop_text()
        self.refresh_tree()
        self.set_progress(0, "Ready")
        self.status.config(text=" ".join(b.notes) or "Untick anything you don't want read, pick a voice, then Convert.")
        self.set_controls()

    def refresh_tree(self):
        same = getattr(self, "_tree_book", None) is self.book      # keep the place when only the numbers change
        self._tree_book = self.book
        selected, focus, top = self.tree.selection(), self.tree.focus(), self.tree.yview()[0]
        self.tree.delete(*self.tree.get_children())
        sp = max(0.5, self.speed_var.get())
        for i, c in enumerate(self.book.chapters):
            self.tree.insert("", "end", iid=str(i), image=self.img_on if c.include else self.img_off,
                             tags=() if c.include else ("off",),
                             values=(c.title, f"{c.words:,}", _fmt(estimate_seconds(c.words, sp)),
                                     "" if c.include else c.reason))
        if same:
            self.tree.selection_set(selected)
            self.tree.focus(focus)
            self.tree.yview_moveto(top)
        self.update_total()

    def update_total(self):
        if not self.book:
            return
        n = sum(1 for c in self.book.chapters if c.include)
        self.ch_label.config(text=f"{n} of {len(self.book.chapters)} selected  \u00b7  "
                                  f"about {_fmt(estimate_seconds(self.book.words, self.speed_var.get()))} of audio")

    def on_speed(self, v):
        self.speed_lbl.config(text=f"{float(v):.2f}\u00d7")
        if self.book and not self.busy:
            if getattr(self, "_speed_job", None):
                self.root.after_cancel(self._speed_job)
            self._speed_job = self.root.after(250, self.refresh_tree)

    def on_tree_click(self, e):
        if self.tree.identify_column(e.x) == "#0" and self.tree.identify_row(e.y):
            self.toggle(self.tree.identify_row(e.y))
            return "break"

    def toggle(self, iid):
        if not iid or not self.book or self.busy:
            return
        c = self.book.chapters[int(iid)]
        c.include = not c.include
        self.tree.item(iid, image=self.img_on if c.include else self.img_off,
                       values=(c.title, f"{c.words:,}", _fmt(estimate_seconds(c.words, self.speed_var.get())),
                               "" if c.include else c.reason),
                       tags=() if c.include else ("off",))
        self.update_total()

    def set_all(self, on):
        if self.book and not self.busy:
            for c in self.book.chapters:
                c.include = on
            self.refresh_tree()

    # ------------------------------------------------------------- actions
    def pick_out(self):
        d = filedialog.askdirectory(title="Where should audiobooks be saved?", initialdir=self.out_var.get() or None)
        if d:
            self.out_var.set(d)
            self._save_settings()

    def edit_pron(self):
        if not PRON_FILE.exists():
            PRON_FILE.write_text("# Word = how to say it\n", encoding="utf-8")
        try:
            plat.open_path(PRON_FILE)
        except OSError:
            messagebox.showinfo("PageTone", f"Edit {PRON_FILE}")

    def preview(self):
        if not self.engine:
            messagebox.showinfo("PageTone", "The voice engine is still loading.")
            return
        voice, speed = self.voice_id(), self.speed_var.get()
        if not self.busy:
            self.engine.reload_pronunciations()          # so a fix can be tried before converting
        text = "Hello. This is how your audiobook will sound with this voice."
        if self.book:
            body = next((b.text for c in self.book.chapters if c.include for b in c.blocks
                         if not b.is_heading and len(b.text) > 120), None)
            if body:
                cut = body[:420]
                end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
                text = cut[:end + 1] if end > 80 else cut
        self.preview_btn.config(state="disabled")

        def work():
            try:
                import numpy as np
                import soundfile as sf
                audio = self.engine.speak(text, voice, speed)
                if not len(audio):
                    raise RuntimeError("there was nothing to read")
                peak = float(np.max(np.abs(audio))) or 1
                wav = os.path.join(tempfile.gettempdir(), "pagetone_preview.wav")
                sf.write(wav, audio * (0.8 / peak), 24000, subtype="PCM_16")
                self.player.play(wav)
            except Exception as e:  # noqa: BLE001
                log_to_file("preview failed\n" + traceback.format_exc())
                self.ui(self.show_error, f"Preview failed: {e}")
            finally:
                self.ui(self.preview_btn.config, {"state": "normal"})
        threading.Thread(target=work, daemon=True).start()

    def start(self):
        if self.busy or self.loading:
            return
        if not self.book:
            self.open_dialog()
            return
        if not self.engine:
            messagebox.showinfo("PageTone", "The voice engine is still loading." if not self.engine_err
                                else f"The voice engine failed to load: {self.engine_err}")
            return
        if not any(c.include for c in self.book.chapters):
            messagebox.showinfo("PageTone", "Tick at least one chapter.")
            return
        self.book.title = self.title_var.get().strip() or self.book.title
        self.book.author = self.author_var.get().strip()
        self.engine.reload_pronunciations()
        self._save_settings()
        opts = Options(voice=self.voice_id(), speed=round(self.speed_var.get(), 2), out_dir=self.out_var.get().strip())
        self.busy = True
        self.cancel.clear()
        self.result = None
        self.set_controls()
        self.status.config(text="Converting\u2026")
        book, notes = self.book, []
        log_to_file(f"convert {self.book.path} voice={opts.voice} speed={opts.speed}")

        def work():
            from pt_engine import convert
            try:
                out = convert(book, self.engine, opts, notes=notes,
                              progress=lambda f, s: self.ui(self.set_progress, f, s),
                              log=log_to_file, cancel=self.cancel)
                self.ui(self.finished, out, notes)
            except Cancelled:
                self.ui(self.stopped, "Cancelled. Convert again to carry on where it stopped.")
            except Exception as e:  # noqa: BLE001
                log_to_file("convert failed\n" + traceback.format_exc())
                self.ui(self.stopped, f"Failed: {e}")
                self.ui(self.show_error, f"Conversion failed:\n\n{e}\n\nDetails: {LOGFILE}")
        threading.Thread(target=work, daemon=True).start()

    def set_progress(self, f, s):
        self.pbar.set(f)
        self.pct_lbl.config(text=f"{f * 100:.0f}%")
        parts = [p.strip() for p in s.split("\u2022")]
        eta = next((p[4:] for p in parts if p.startswith("ETA ")), "")
        self.eta_lbl.config(text=eta)
        self.where_lbl.config(text="   \u00b7   ".join(p for p in parts if not p.startswith("ETA ")))

    def finished(self, out, notes):
        self.busy = False
        self.result = out
        self.set_controls()
        self.eta_lbl.config(text="")
        self.refresh_tree()
        self.status.config(text=" ".join([f"Saved: {out}", *notes]))
        if notes:
            self.root.after_idle(messagebox.showwarning, "PageTone", "The audiobook is saved, but:\n\n" + "\n".join(notes))

    def stopped(self, msg):
        self.busy = False
        self.set_controls()
        self.eta_lbl.config(text="")
        self.where_lbl.config(text="Stopped")
        self.status.config(text=msg)

    def do_cancel(self):
        self.cancel.set()
        self.cancel_btn.config(state="disabled")
        self.status.config(text="Stopping\u2026")

    def show_result(self):
        if self.result:
            plat.reveal(self.result)

    def on_close(self):
        if self.busy and not messagebox.askyesno("PageTone", "A conversion is running. Stop it and quit?\n"
                                                               "(Progress is kept; converting again resumes.)"):
            return
        self.cancel.set()
        try:
            self.player.stop()
        except Exception:  # noqa: BLE001
            pass
        self._save_settings()
        self.root.destroy()


def main():
    initial = sys.argv[1] if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]) else None
    st.app_identity()
    st.register_fonts()
    root = TkinterDnD.Tk() if TkinterDnD is not None else tk.Tk()
    try:
        App(root, initial)
        root.mainloop()
    except Exception:  # noqa: BLE001
        log_to_file("crash\n" + traceback.format_exc())
        messagebox.showerror("PageTone", f"Something went wrong. Details are in\n{LOGFILE}")


if __name__ == "__main__":
    main()
