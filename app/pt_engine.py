"""Speech engine (Kokoro via onnxruntime, misaki phonemizer) and the book -> M4B job."""

from __future__ import annotations

import glob
import platform
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from pt_text import NORM_VERSION, apply_pronunciations, load_pronunciations, normalize, normalize_heading

from pt_platform import APP_DIR, data_dir, runtime_dir, setup_hint  # noqa: F401  (data_dir is re-exported)

SR = 24000
RUNTIME_DIR = runtime_dir()
MODEL_DIR = RUNTIME_DIR / "models"
MODEL = MODEL_DIR / "kokoro-v1.0.onnx"
VOICES = MODEL_DIR / "voices-v1.0.bin"
PRON_FILE = RUNTIME_DIR / "pronunciations.txt"
_PRON_TEMPLATE = APP_DIR / "pronunciations.template.txt"
if not PRON_FILE.exists() and _PRON_TEMPLATE.exists():
    try:                                     # first run on macOS and Linux: updates only replace the template
        PRON_FILE.parent.mkdir(parents=True, exist_ok=True)
        PRON_FILE.write_text(_PRON_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    except OSError:
        pass
try:
    APP_VERSION = (APP_DIR / "version.txt").read_text(encoding="utf-8").strip() or "dev"
except OSError:
    APP_VERSION = "dev"


# English voices, best first. (id, label)
VOICE_LIST = [
    ("af_heart", "Heart \u2013 US female \u2605"), ("af_bella", "Bella \u2013 US female \u2605"),
    ("am_michael", "Michael \u2013 US male \u2605"), ("am_fenrir", "Fenrir \u2013 US male"),
    ("am_puck", "Puck \u2013 US male"), ("bf_emma", "Emma \u2013 UK female \u2605"),
    ("bm_george", "George \u2013 UK male \u2605"), ("bm_fable", "Fable \u2013 UK male"),
    ("af_nicole", "Nicole \u2013 US female, soft"), ("af_aoede", "Aoede \u2013 US female"),
    ("af_kore", "Kore \u2013 US female"), ("af_sarah", "Sarah \u2013 US female"),
    ("af_nova", "Nova \u2013 US female"), ("af_sky", "Sky \u2013 US female"),
    ("af_alloy", "Alloy \u2013 US female"), ("af_jessica", "Jessica \u2013 US female"),
    ("af_river", "River \u2013 US female"), ("am_echo", "Echo \u2013 US male"),
    ("am_eric", "Eric \u2013 US male"), ("am_liam", "Liam \u2013 US male"),
    ("am_onyx", "Onyx \u2013 US male"), ("am_adam", "Adam \u2013 US male"),
    ("bf_isabella", "Isabella \u2013 UK female"), ("bf_alice", "Alice \u2013 UK female"),
    ("bf_lily", "Lily \u2013 UK female"), ("bm_lewis", "Lewis \u2013 UK male"),
    ("bm_daniel", "Daniel \u2013 UK male"),
]


def load_settings() -> dict:
    """The saved settings, with anything damaged or out of range left out."""
    try:
        raw = json.loads((data_dir() / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    good = {k: raw[k] for k in ("out_dir", "last_dir") if isinstance(raw.get(k), str)}
    if raw.get("voice") in dict(VOICE_LIST):
        good["voice"] = raw["voice"]
    sp = raw.get("speed")
    if isinstance(sp, (int, float)) and not isinstance(sp, bool) and 0.5 <= sp <= 2.0:
        good["speed"] = float(sp)
    return good


# pauses in seconds (at speed 1.0)
PAUSE_PARAGRAPH = 0.45
PAUSE_HEADING = 0.9
CHAPTER_LEAD = 0.4
CHAPTER_TAIL = 1.8
TARGET_RMS_DB = -18.0   # gated speech RMS; lands near -19 LUFS (audiobook range)
LIMIT = 0.75            # -2.5 dBFS limiter; leaves room for AAC overshoot


def _add_nvidia_dll_dirs():
    """onnxruntime-gpu's CUDA libraries come as pip packages under site-packages/nvidia."""
    if os.name != "nt":
        return
    for sp in sys.path:
        for d in glob.glob(os.path.join(sp, "nvidia", "**", "bin"), recursive=True):
            try:
                os.add_dll_directory(d)
                os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
            except OSError:
                pass


class Engine:
    def __init__(self, prefer_gpu: bool = True, log=print):
        _add_nvidia_dll_dirs()
        import onnxruntime as ort
        from kokoro_onnx import Kokoro
        self.log = log
        if not MODEL.exists() or not VOICES.exists():
            raise RuntimeError("The voice model files are missing. " + setup_hint())
        if prefer_gpu and hasattr(ort, "preload_dlls"):
            try:
                ort.preload_dlls(directory="")
            except Exception:  # noqa: BLE001
                pass
        avail = ort.get_available_providers()
        providers = []
        if prefer_gpu and "CUDAExecutionProvider" in avail:
            providers.append(("CUDAExecutionProvider", {"cudnn_conv_algo_search": "DEFAULT"}))
        if prefer_gpu and "DmlExecutionProvider" in avail:
            providers.append("DmlExecutionProvider")
        providers.append("CPUExecutionProvider")
        so = ort.SessionOptions()
        so.log_severity_level = 3
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess = ort.InferenceSession(str(MODEL), so, providers=providers)
        self.device = {"CUDAExecutionProvider": "NVIDIA GPU (CUDA)", "DmlExecutionProvider": "GPU (DirectML)"}.get(
            sess.get_providers()[0], "CPU")
        if self.device == "CPU" and sys.platform == "darwin" and platform.machine() == "arm64":
            self.device = "Apple Silicon (CPU)"
        self.kokoro = Kokoro.from_session(sess, str(VOICES))
        self._g2p = {}
        self._g2p_lock = threading.Lock()
        self.pron_rules = load_pronunciations(PRON_FILE)

    def reload_pronunciations(self):
        self.pron_rules = load_pronunciations(PRON_FILE)

    # ---- text -> phonemes
    def phonemes(self, text: str, british: bool, heading: bool = False) -> str:
        t = normalize_heading(text, british) if heading else normalize(text, british)
        t = apply_pronunciations(t, self.pron_rules)
        if not t:
            return ""
        with self._g2p_lock:
            g = self._g2p.get(british)
            if g is None:
                from misaki import en, espeak
                g = en.G2P(trf=False, british=british, fallback=espeak.EspeakFallback(british=british))
                self._g2p[british] = g
            ps, _ = g(t)
        return (ps or "").replace("\u2753", "").strip()

    # ---- phonemes -> audio
    def speak_phonemes(self, ps: str, voice: str, speed: float) -> np.ndarray:
        if not ps:
            return np.zeros(0, np.float32)
        audio, _ = self.kokoro.create(ps, voice=voice, speed=speed, is_phonemes=True)
        return np.asarray(audio, np.float32)

    def speak(self, text: str, voice: str, speed: float = 1.0) -> np.ndarray:
        return self.speak_phonemes(self.phonemes(text, voice.startswith("b")), voice, speed)


# ---------------------------------------------------------------- loudness ---
class Level:
    """Gated RMS (400 ms blocks above -45 dBFS) and peak, accumulated per chapter."""

    def __init__(self):
        self.sumsq = 0.0
        self.n = 0
        self.peak = 0.0

    def add(self, x: np.ndarray):
        if not len(x):
            return
        self.peak = max(self.peak, float(np.max(np.abs(x))))
        blk = int(SR * 0.4)
        m = len(x) // blk
        if m:
            b = x[:m * blk].reshape(m, blk).astype(np.float64)
            ms = (b * b).mean(axis=1)
            keep = ms > 10 ** (-45 / 10)
            self.sumsq += float(ms[keep].sum() * blk)
            self.n += int(keep.sum() * blk)

    def to_dict(self):
        return {"sumsq": self.sumsq, "n": self.n, "peak": self.peak}


def gain_for(levels: list[dict]) -> float:
    sumsq = sum(l["sumsq"] for l in levels)
    n = sum(l["n"] for l in levels)
    peak = max((l["peak"] for l in levels), default=0)
    if not n or not peak:
        return 1.0
    rms = (sumsq / n) ** 0.5
    g = 10 ** (TARGET_RMS_DB / 20) / rms
    return float(min(g, 8.0))


# --------------------------------------------------------------------- job ---
@dataclass
class Options:
    voice: str = "af_heart"
    speed: float = 1.0
    out_dir: str = ""
    bitrate: str = "64k"


def ffmpeg_exe() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def safe_name(s: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", s).strip().strip(".")
    s = re.sub(r"\s+", " ", s)
    return s[:150] or "Audiobook"


def _book_key(book, opts: Options, pron_rules) -> str:
    h = hashlib.sha1()
    try:
        with open(book.path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    except OSError:
        h.update(book.path.encode())
    h.update(f"{opts.voice}|{opts.speed:.3f}|{NORM_VERSION}|{SR}".encode())
    h.update(repr([(p.pattern, say) for p, say in pron_rules]).encode())
    return h.hexdigest()[:16]


def _ffmeta_escape(s: str) -> str:
    return re.sub(r"([=;#\\\n])", r"\\\1", s or "")


class Cancelled(Exception):
    pass


CACHE_DAYS = 30


def clean_old_work(keep: Path | None = None) -> None:
    """Delete the kept chapters of conversions that were cancelled and not touched for a month."""
    root = data_dir() / "work"
    limit = time.time() - CACHE_DAYS * 86400
    try:
        folders = [d for d in root.iterdir() if d.is_dir() and d != keep]
    except OSError:
        return
    for d in folders:
        try:
            if max([d.stat().st_mtime, *(f.stat().st_mtime for f in d.iterdir())]) < limit:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def output_folder(book, opts: Options) -> Path:
    """The folder to save in, created and checked, so a bad one is noticed before hours of work."""
    book_dir = Path(book.path).resolve().parent
    out = Path(opts.out_dir).expanduser() if opts.out_dir else book_dir
    if not out.is_absolute():
        out = book_dir / out
    try:
        out.mkdir(parents=True, exist_ok=True)
        probe = out / f".pagetone-{os.getpid()}.tmp"
        probe.write_bytes(b"")
        probe.unlink()
    except OSError as e:
        raise RuntimeError(f"Can't save in {out} ({e.strerror or e}). Choose another folder under Save to.") from e
    return out


def convert(book, engine: Engine, opts: Options, progress=None, log=print, cancel: threading.Event | None = None,
            notes: list[str] | None = None) -> str:
    """Synthesize the included chapters of `book` and write an .m4b. Returns its path.

    progress(fraction 0..1, status text). Chapters are cached, so a cancelled or crashed job resumes.
    Anything the user should know about the result (skipped paragraphs, no cover) is added to `notes`.
    """
    import soundfile as sf
    progress = progress or (lambda f, s: None)
    cancel = cancel or threading.Event()
    notes = notes if notes is not None else []
    british = opts.voice.startswith("b")
    chapters = [c for c in book.chapters if c.include and c.blocks]
    if not chapters:
        raise RuntimeError("No chapters are selected.")
    out_dir = output_folder(book, opts)

    work = data_dir() / "work" / _book_key(book, opts, engine.pron_rules)
    clean_old_work(keep=work)
    work.mkdir(parents=True, exist_ok=True)
    total_chars = sum(len(b.text) for c in chapters for b in c.blocks) or 1
    t0 = time.time()

    # Chapters are kept by their text, so ticking or unticking others does not lose them
    files, seen = [], {}
    for ch in chapters:
        tag = hashlib.sha1(repr([(b.level, b.text) for b in ch.blocks]).encode("utf-8")).hexdigest()[:16]
        seen[tag] = seen.get(tag, 0) + 1
        name = f"{tag}_{seen[tag]}"
        files.append((ch, work / f"{name}.flac", work / f"{name}.json"))
    todo = {ci for ci, (_, flac, meta) in enumerate(files) if not (flac.exists() and _read_meta(meta))}

    # Phonemize ahead of synthesis in a second thread
    q: queue.Queue = queue.Queue(maxsize=48)
    err: list = []
    stop = threading.Event()

    def put(item):
        while not (stop.is_set() or cancel.is_set()):
            try:
                q.put(item, timeout=0.2)
                return True
            except queue.Full:
                continue
        return False

    def producer():
        failed = 0
        try:
            for ci in sorted(todo):
                for b in files[ci][0].blocks:
                    try:
                        ps = engine.phonemes(b.text, british, heading=b.is_heading)
                        failed = 0
                    except Exception as e:  # noqa: BLE001
                        failed += 1
                        if failed >= 5:                  # not one odd paragraph: something is broken
                            raise
                        log(f"  could not work out how to say a paragraph ({e}): {b.text[:80]}")
                        ps = None
                    if not put((ci, b, ps)):
                        return
                if not put((ci, None, None)):
                    return
        except Exception as e:  # noqa: BLE001
            err.append(e)
    th = threading.Thread(target=producer, daemon=True)
    th.start()

    def next_item():
        while True:
            if cancel.is_set():
                raise Cancelled()
            alive = th.is_alive()                        # read before the queue, so nothing is missed
            try:
                return q.get(timeout=0.2)
            except queue.Empty:
                if not alive:
                    raise err[0] if err else RuntimeError("The text preparation stopped unexpectedly.") from None

    try:
        _synthesize(files, todo, next_item, engine, opts, progress, log, total_chars, t0, sf)
    finally:
        stop.set()
    th.join(timeout=1)
    return _assemble(book, files, opts, work, out_dir, progress, log, cancel, notes, sf)


def _read_meta(path: Path) -> dict | None:
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
        return m if isinstance(m, dict) and "samples" in m else None
    except (OSError, ValueError):
        return None


def _synthesize(files, todo, next_item, engine, opts, progress, log, total_chars, t0, sf):
    done_chars = 0
    synth_chars = 0

    def sil(sec):
        return np.zeros(int(SR * sec / opts.speed), np.float32)

    for ci, (ch, flac, meta) in enumerate(files):
        if ci not in todo:
            done_chars += sum(len(b.text) for b in ch.blocks)
            continue
        log(f"Chapter {ci + 1}/{len(files)}: {ch.title}")
        tmp = flac.with_suffix(".part.flac")
        lvl = Level()
        skipped = 0
        with sf.SoundFile(str(tmp), "w", SR, 1, "PCM_16", format="FLAC") as out:
            lead = sil(CHAPTER_LEAD)
            out.write(lead)
            samples = len(lead)
            while True:
                _, b, ps = next_item()
                if b is None:
                    break
                audio = np.zeros(0, np.float32)
                if ps is None:
                    skipped += 1
                else:
                    try:
                        audio = engine.speak_phonemes(ps, opts.voice, opts.speed)
                    except ValueError as e:
                        if re.search(r"\w", b.text):      # a line such as "* * *" is meant to be silent
                            skipped += 1
                            log(f"  skipped a paragraph ({e}): {b.text[:80]}")
                if len(audio):
                    audio = np.clip(audio, -1, 1)
                    lvl.add(audio)
                    out.write(audio)
                    gap = sil(PAUSE_HEADING if b.is_heading else PAUSE_PARAGRAPH)
                    out.write(gap)
                    samples += len(audio) + len(gap)
                done_chars += len(b.text)
                synth_chars += len(b.text)
                el = time.time() - t0
                rate = synth_chars / el if el > 1 else 0
                eta = (total_chars - done_chars) / rate if rate else 0
                progress(0.96 * done_chars / total_chars,
                         f"Chapter {ci + 1}/{len(files)}  \u2022  {_fmt(samples / SR)} audio  \u2022  ETA {_fmt(eta)}")
            tail = sil(CHAPTER_TAIL)
            out.write(tail)
            samples += len(tail)
        os.replace(tmp, flac)
        meta.write_text(json.dumps({"samples": samples, "skipped": skipped, **lvl.to_dict()}), encoding="utf-8")


def _encode(files, metas, gain, ffmeta, cover, cover_ext, bitrate, tmp_out, progress, cancel, sf) -> None:
    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
           "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0", "-i", str(ffmeta)]
    if cover:
        cmd += ["-i", str(cover)]
    cmd += ["-map", "0:a", "-map_metadata", "1", "-map_chapters", "1"]
    if cover:
        vcodec = "copy" if cover_ext in ("jpg", "jpeg", "png") else "mjpeg"
        cmd += ["-map", "2:v", "-c:v", vcodec, "-disposition:v:0", "attached_pic"]
    cmd += ["-af", f"alimiter=limit={LIMIT}:attack=3:release=60:level=false",
            "-c:a", "aac", "-b:a", bitrate, "-ar", "44100", "-movflags", "+faststart", "-f", "mp4", str(tmp_out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    total = sum(m["samples"] for m in metas) or 1
    written = 0
    try:
        try:
            for _, flac, _ in files:
                with sf.SoundFile(str(flac)) as f:
                    for block in f.blocks(blocksize=SR * 30, dtype="float32"):
                        if cancel.is_set():
                            raise Cancelled()
                        pcm = np.clip(block * gain, -0.999, 0.999)
                        p.stdin.write((pcm * 32767).astype("<i2").tobytes())
                        written += len(block)
                        progress(0.96 + 0.04 * written / total, "Building the audiobook file\u2026")
            p.stdin.close()
        except OSError:
            pass                                         # ffmpeg stopped early; its own message says why
        rc = p.wait()
    except BaseException:
        p.kill()
        p.wait()
        tmp_out.unlink(missing_ok=True)
        raise
    if rc != 0:
        tmp_out.unlink(missing_ok=True)
        raise RuntimeError("ffmpeg failed: " + p.stderr.read().decode("utf-8", "ignore")[-500:])


def _assemble(book, files, opts, work, out_dir, progress, log, cancel, notes, sf):
    progress(0.96, "Building the audiobook file\u2026")
    metas = [_read_meta(m) for _, _, m in files]
    gain = gain_for(metas)
    base = safe_name(f"{book.author} - {book.title}" if book.author else book.title)
    target = out_dir / f"{base}.m4b"
    n = 2
    while target.exists():
        target = out_dir / f"{base} ({n}).m4b"
        n += 1

    ffmeta = work / "chapters.txt"
    lines = [";FFMETADATA1", f"title={_ffmeta_escape(book.title)}", f"album={_ffmeta_escape(book.title)}",
             f"artist={_ffmeta_escape(book.author)}", f"album_artist={_ffmeta_escape(book.author)}",
             "genre=Audiobook", f"comment={_ffmeta_escape('Made with PageTone, Kokoro voice ' + opts.voice)}"]
    pos = 0
    for (ch, _, _), m in zip(files, metas):
        dur = int(m["samples"] * 1000 / SR)
        lines += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={pos}", f"END={pos + dur}", f"title={_ffmeta_escape(ch.title)}"]
        pos += dur
    ffmeta.write_text("\n".join(lines) + "\n", encoding="utf-8")

    cover = None
    if book.cover:
        cover = work / f"cover.{book.cover_ext or 'jpg'}"
        cover.write_bytes(book.cover)
    tmp_out = target.with_suffix(".part.m4b")
    try:
        _encode(files, metas, gain, ffmeta, cover, book.cover_ext, opts.bitrate, tmp_out, progress, cancel, sf)
    except RuntimeError as e:
        if not cover:
            raise
        log(f"  trying again without the cover ({e})")
        _encode(files, metas, gain, ffmeta, None, "", opts.bitrate, tmp_out, progress, cancel, sf)
        notes.append("The cover picture is damaged, so it was left out.")
    os.replace(tmp_out, target)

    skipped = sum(m.get("skipped", 0) for m in metas)
    if skipped:
        notes.append(f"{skipped} paragraph{'s' if skipped > 1 else ''} could not be read and "
                     f"{'were' if skipped > 1 else 'was'} left out; the log lists {'them' if skipped > 1 else 'it'}.")
    shutil.rmtree(work, ignore_errors=True)              # finished: the kept chapters are not needed any more
    progress(1.0, f"Done \u2013 {_fmt(sum(m['samples'] for m in metas) / SR)} of audio")
    log(f"Saved {target}")
    return str(target)


def _fmt(sec: float) -> str:
    sec = int(max(0, sec))
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m {s:02d}s"


def estimate_seconds(words: int, speed: float = 1.0) -> float:
    return words / 165 * 60 / speed
