"""Read a book file into chapters of paragraphs.

EPUB, MOBI, AZW3, PDF, TXT, Markdown, HTML and DOCX are read directly. KFX, FB2,
RTF and ODT are converted to EPUB first if Calibre is installed.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

SUPPORTED = {".epub", ".mobi", ".azw", ".azw3", ".prc", ".pdf", ".txt", ".md", ".markdown", ".html", ".htm", ".xhtml", ".docx"}
VIA_CALIBRE = {".kfx", ".fb2", ".rtf", ".odt", ".lit", ".pdb", ".lrf"}


@dataclass
class Block:
    text: str
    level: int = 0          # 0 = paragraph, 1..6 = heading level

    @property
    def is_heading(self) -> bool:
        return self.level > 0


@dataclass
class Chapter:
    title: str
    blocks: list[Block] = field(default_factory=list)
    include: bool = True
    reason: str = ""        # why it is off by default
    types: set = field(default_factory=set)   # epub:type values of its source page

    @property
    def words(self) -> int:
        return sum(len(b.text.split()) for b in self.blocks)

    @property
    def text(self) -> str:
        return "\n".join(b.text for b in self.blocks)


@dataclass
class Book:
    path: str
    title: str
    author: str = ""
    cover: bytes | None = None
    cover_ext: str = ""
    chapters: list[Chapter] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def words(self) -> int:
        return sum(c.words for c in self.chapters if c.include)


class BookError(Exception):
    pass


# ------------------------------------------------------------ utilities ---
_WS = re.compile(r"[ \t\r\f\v\u00a0]+")

SKIP_TITLE = re.compile(
    r"^\s*(cover|front ?cover|back ?cover|title ?page|half ?title|copyright|copyright page|imprint|"
    r"(table of )?contents|toc|index|general index|landmarks|also by\b.*|books by\b.*|other (books|titles) by\b.*|"
    r"praise for\b.*|advance praise\b.*|newsletter|sign ?up\b.*|join our\b.*|about the publisher|"
    r"(end ?)?notes|footnotes|bibliography|references|works cited|select(ed)? bibliography|sources|"
    r"list of (illustrations|figures|tables|maps)|illustrations|credits|permissions|colophon)\s*\.?\s*$",
    re.I)
SKIP_EPUB_TYPES = {"toc", "copyright-page", "index", "landmarks", "loi", "lot", "titlepage", "halftitlepage",
                   "cover", "endnotes", "rearnotes", "footnotes", "bibliography", "colophon", "imprint", "errata"}


def _clean(s: str) -> str:
    s = _WS.sub(" ", s)
    s = re.sub(r" *\n *", "\n", s)
    return s.strip()


def _same(a: str, b: str) -> bool:
    na = re.sub(r"\W+", "", a.lower())
    nb = re.sub(r"\W+", "", b.lower())
    if not na or not nb:
        return False
    if min(len(na), len(nb)) < 4 and na != nb:           # a chapter called "I" or "1": compare the first word
        short, long = sorted((a.strip(), b.strip()), key=len)
        return bool(re.match(re.escape(short.rstrip(".:")) + r"\s*(?:[.:\n\u2013\u2014-]|$)", long, re.I))
    return na.startswith(nb) or nb.startswith(na)


def classify(ch: Chapter, epub_types: set[str] | None = None) -> None:
    """Turn off chapters that are not meant to be read aloud."""
    text = ch.text
    words = ch.words
    if words == 0:
        ch.include, ch.reason = False, "empty"
    elif epub_types and epub_types & SKIP_EPUB_TYPES:
        ch.include, ch.reason = False, ", ".join(sorted(epub_types & SKIP_EPUB_TYPES))
    elif SKIP_TITLE.match(ch.title or ""):
        ch.include, ch.reason = False, "front/back matter"
    elif words < 600 and (re.search(r"all rights reserved|\bISBN\b[\s:-]*(?:1[03][\s:-]*)?\d|library of congress catalog", text, re.I) or
                            (re.search(r"\u00a9|\(c\) ?\d{4}|copyright ?(\u00a9 ?)?\d{4}", text, re.I) and
                             re.search(r"printed in|published by|first published|publisher", text, re.I))):
        ch.include, ch.reason = False, "copyright page"
    elif len(ch.blocks) >= 8 and words / max(1, len(ch.blocks)) < 5 and \
            sum(1 for b in ch.blocks if re.match(r"^(chapter|part|\d+|[ivxlc]+)\b", b.text, re.I)) > len(ch.blocks) * 0.4:
        ch.include, ch.reason = False, "table of contents"


def ensure_title_spoken(ch: Chapter) -> None:
    """If the chapter text does not start with its title, read the title first."""
    if not ch.title:
        return
    head = " ".join(b.text for b in ch.blocks[:3])
    if not any(_same(b.text, ch.title) for b in ch.blocks[:3]) and not _same(head[:len(ch.title) + 5], ch.title):
        ch.blocks.insert(0, Block(ch.title, 1))


def split_by_headings(chapters: list[Chapter], min_words: int = 12000) -> list[Chapter]:
    """Split very long chapters (single-file books) at their top heading level."""
    out = []
    for ch in chapters:
        levels = Counter(b.level for b in ch.blocks if b.level)
        top = min((lv for lv, n in levels.items() if n >= 2), default=None)
        if ch.words < min_words or top is None:
            out.append(ch)
            continue
        cur = Chapter(ch.title)
        for b in ch.blocks:
            if b.level == top and cur.blocks:
                out.append(cur)
                cur = Chapter(b.text)
            elif b.level == top:
                cur.title = b.text
            cur.blocks.append(b)
        out.append(cur)
    return out


# ------------------------------------------------------------ HTML walk ---
BLOCK_TAGS = {"p", "div", "section", "article", "li", "blockquote", "pre", "dt", "dd", "figcaption", "caption",
              "tr", "address", "center", "header", "footer", "main", "body", "ul", "ol", "dl", "table", "tbody",
              "thead", "tfoot", "figure", "aside", "hr", "h1", "h2", "h3", "h4", "h5", "h6", "hgroup", "td", "th"}
DROP_TAGS = {"script", "style", "head", "nav", "svg", "math", "img", "audio", "video", "object", "iframe",
             "noscript", "rt", "rp", "template", "title", "button", "input", "select", "textarea", "map"}
NOTE_CLASS = re.compile(r"\b(footnotes?|endnotes?|fn|noteref|note-?ref|annotation)\b", re.I)


def _attr_types(el) -> set[str]:
    t = (el.get("epub:type") or "") + " " + (el.get("role") or "").replace("doc-", "")
    return set(t.split())


def _is_note(el) -> bool:
    types = _attr_types(el)
    if types & {"noteref", "footnote", "endnote", "rearnote", "note", "endnotes", "footnotes", "pagebreak"}:
        return True
    name = el.name
    if name in ("sup", "a"):
        text = (el.get_text() or "").strip()
        href = el.get("href") or ""
        linked = name == "a" or el.find("a") is not None or el.find_parent("a") is not None
        if re.fullmatch(r"[\[(]*[0-9*\u2020\u2021\u00a7]{1,3}[\])]*", text):
            return name == "sup" or "#" in href or el.find("sup") is not None
        # letters are footnotes only when marked as such; "19<sup>th</sup>" and a link on "the" are text
        if re.fullmatch(r"[\[(][a-z]{1,2}[\])]", text) or re.fullmatch(r"[a-z]", text):
            return linked and (name == "sup" or el.find("sup") is not None or "[" in text or
                               bool(re.search(r"fn|note", href, re.I)))
    if name in ("aside", "div", "section", "p", "ol") and NOTE_CLASS.search(" ".join(el.get("class") or [])):
        return name != "p" or bool(el.find("a"))
    return False


class _Walker:
    """Walk an XHTML document in order, producing blocks and honouring split anchors."""

    def __init__(self, on_anchor=None):
        self.blocks: list[Block] = []
        self.buf: list[str] = []
        self.level = 0
        self.on_anchor = on_anchor or (lambda _id, _node=None: None)

    def flush(self):
        text = _clean("".join(self.buf))
        self.buf = []
        if text:
            self.blocks.append(Block(text, self.level))

    def walk(self, el):
        from bs4 import NavigableString, Comment, CData, ProcessingInstruction, Doctype, Declaration
        for node in el.children:
            if isinstance(node, (Comment, CData, ProcessingInstruction, Doctype, Declaration)):
                continue
            if isinstance(node, NavigableString):
                self.buf.append(str(node).replace("\n", " "))
                continue
            name = (node.name or "").lower().split(":")[-1]
            if name == "sup" and node.find("a") is None and node.find_parent("a") is None:
                power = node.get_text().strip()          # m<sup>2</sup>, 10<sup>6</sup>: not a footnote
                before = "".join(self.buf)[-24:]
                if (power in ("2", "3") and re.search(r"\d\s?(mm|cm|km|m|ft|in|yd|mi)$", before)) or \
                        (power.isdigit() and re.search(r"(?<!\d)10$", before)):
                    self.buf.append(power.translate(str.maketrans("0123456789", "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079")))
                    continue
            if name in DROP_TAGS or _is_note(node):
                # not read, but a chapter link may point at it (page markers, pictures)
                if name in DROP_TAGS or "pagebreak" in _attr_types(node) or name in ("a", "sup"):
                    for el in [node, *node.find_all(id=True)]:
                        if el.get("id"):
                            self.on_anchor(el["id"], node)
                continue
            if node.get("id"):
                if self.on_anchor(node["id"], node):
                    self.flush()
            if name == "br":
                self.buf.append("\n")
                continue
            if name in BLOCK_TAGS:
                self.flush()
                prev = self.level
                if name in ("h1", "h2", "h3", "h4", "h5", "h6"):
                    self.level = int(name[1])
                elif re.search(r"\b(chapter-?title|chapter-?head|title|heading)\b", " ".join(node.get("class") or []), re.I) \
                        and len(node.get_text().split()) <= 15 and not node.find(BLOCK_TAGS - {"span"}):
                    self.level = self.level or 2
                self.walk(node)
                self.flush()
                self.level = prev
                if name in ("td", "th"):
                    self.buf.append(" ")
            else:
                self.walk(node)


def _soup(data: bytes | str):
    from bs4 import BeautifulSoup
    import warnings
    from bs4 import XMLParsedAsHTMLWarning
    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
    return BeautifulSoup(data, "lxml")


def html_blocks(data: bytes | str) -> list[Block]:
    soup = _soup(data)
    w = _Walker()
    w.walk(soup.body or soup)
    w.flush()
    return w.blocks


# ----------------------------------------------------------------- EPUB ---
def read_epub(path: str) -> Book:
    import ebooklib
    from ebooklib import epub
    import warnings
    warnings.filterwarnings("ignore", module="ebooklib")
    missing: list[str] = []

    class Reader(epub.EpubReader):
        def read_file(self, name):
            try:
                return super().read_file(name)
            except KeyError:
                if name.lower().endswith((".opf", "container.xml")):
                    raise
                missing.append(name)
                return b""

    try:
        reader = Reader(path, {"ignore_ncx": False})
        eb = reader.load()
        reader.process()
    except Exception as e:  # noqa: BLE001
        if _is_drm(path):
            raise BookError("This EPUB is DRM-protected, so its text can't be read.") from e
        raise BookError(f"Could not open EPUB: {e}") from e
    if _is_drm(path):
        raise BookError("This EPUB is DRM-protected, so its text can't be read.")

    def meta(name):
        v = eb.get_metadata("DC", name)
        return v[0][0].strip() if v and v[0] and v[0][0] else ""

    authors = [a[0] for a in eb.get_metadata("DC", "creator") if a and a[0]]
    book = Book(path, meta("title") or Path(path).stem, ", ".join(authors[:3]))
    book.cover, book.cover_ext = _epub_cover(eb)

    lost = [m for m in missing if m.lower().endswith((".xhtml", ".html", ".htm", ".xml"))]
    if lost:
        book.notes.append(f"{len(lost)} text file{'s' if len(lost) > 1 else ''} listed in this book "
                          f"{'are' if len(lost) > 1 else 'is'} missing, so some text may be left out.")

    # Table of contents -> {doc path: [(fragment or None, title)]}
    items_by_name = {it.get_name(): it for it in eb.get_items()}
    basename_index = defaultdict(list)
    for name in items_by_name:
        basename_index[os.path.basename(name)].append(name)

    def resolve(href: str) -> tuple[str | None, str | None]:
        href = unquote(href or "")
        p, _, frag = href.partition("#")
        p = os.path.normpath(p).replace("\\", "/")
        if p in items_by_name:
            return p, frag or None
        cands = basename_index.get(os.path.basename(p), [])
        return (cands[0], frag or None) if cands else (None, None)

    toc_entries = []

    def flatten(entries):
        for e in entries:
            if isinstance(e, tuple):
                sec, kids = e
                if getattr(sec, "href", None):
                    toc_entries.append((sec.title, sec.href))
                flatten(kids)
            elif hasattr(e, "href"):
                toc_entries.append((e.title, e.href))
    flatten(eb.toc)

    anchors = defaultdict(list)
    for title, href in toc_entries:
        p, frag = resolve(href)
        if p and title and title.strip():
            if (frag, title) not in anchors[p]:
                anchors[p].append((frag, _clean(title)))

    chapters: list[Chapter] = [Chapter("Opening")]
    nav_names = {it.get_name() for it in eb.get_items_of_type(ebooklib.ITEM_NAVIGATION)}

    for idref, linear in eb.spine:
        item = eb.get_item_with_id(idref)
        if item is None or (item.get_type() != ebooklib.ITEM_DOCUMENT and "html" not in (item.media_type or "")):
            continue
        name = item.get_name()
        if name in nav_names or (isinstance(linear, str) and linear.lower() == "no"):
            continue
        content = item.get_content()
        if not content:
            continue
        soup = _soup(content)
        body = soup.body or soup
        doc_types = _attr_types(body)
        top_secs = body.find_all(["section", "div"], recursive=False)
        if len(top_secs) == 1:
            doc_types |= _attr_types(top_secs[0])
        doc_anchors = anchors.get(name, [])
        frag_titles = {f: t for f, t in doc_anchors if f}
        start_titles = [t for f, t in doc_anchors if not f]

        if start_titles or not toc_entries:
            chapters.append(Chapter(start_titles[0] if start_titles else "", types=set(doc_types)))
        else:
            chapters[-1].types |= doc_types if not chapters[-1].blocks else set()

        walker = _Walker()

        def on_anchor(el_id, node=None, _frag=frag_titles, _w=walker):
            if el_id in _frag:
                _w.flush()
                chapters[-1].blocks.extend(_w.blocks)
                _w.blocks = []
                types = set()
                if node is not None:
                    types = _attr_types(node)
                    sec = node if node.name in ("section", "aside") else node.find_parent(["section", "aside"])
                    if sec is not None:
                        types |= _attr_types(sec)
                chapters.append(Chapter(_frag.pop(el_id), types=types))
            return False
        walker.on_anchor = on_anchor
        walker.walk(body)
        walker.flush()
        chapters[-1].blocks.extend(walker.blocks)

    for ch in chapters:
        if not ch.title and ch.blocks:
            ch.title = next((b.text[:120] for b in ch.blocks if b.is_heading), "")
    merged: list[Chapter] = []
    for ch in chapters:
        if not ch.blocks and ch.title == "Opening":
            continue
        if not ch.title and merged and toc_entries:
            merged[-1].blocks.extend(ch.blocks)     # continuation file of a split chapter
            continue
        merged.append(ch)
    n = 0
    for ch in merged:
        if not ch.title:
            n += 1
            ch.title = f"Section {n}"
    merged = split_by_headings(merged)
    for ch in merged:
        classify(ch, ch.types)
        if ch.title == "Opening" and ch.words < 400 and ch.include:
            ch.include, ch.reason = False, "title page"
        ensure_title_spoken(ch)
    book.chapters = [c for c in merged if c.words > 0]
    return book


def _is_drm(path: str) -> bool:
    """True if the book text itself is encrypted (Adobe ADEPT, LCP, Kindle...). Font obfuscation is fine."""
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            if "META-INF/rights.xml" in names or "META-INF/license.lcpl" in names:
                return True
            if "META-INF/encryption.xml" in names:
                enc = z.read("META-INF/encryption.xml").decode("utf-8", "ignore")
                uris = re.findall(r'CipherReference[^>]*URI="([^"]+)"', enc)
                return any(re.search(r"\.(x?html?|xml|ncx|opf)$", u, re.I) for u in uris)
    except zipfile.BadZipFile:
        raise BookError("This file is not a valid EPUB (bad zip).")
    return False


def _epub_cover(eb) -> tuple[bytes | None, str]:
    import ebooklib
    cands = list(eb.get_items_of_type(ebooklib.ITEM_COVER))
    try:
        meta = eb.get_metadata("OPF", "cover")
        cid = next((m[1].get("content") for m in meta if m[1].get("content")), None)
        if cid and eb.get_item_with_id(cid):
            cands.insert(0, eb.get_item_with_id(cid))
    except Exception:  # noqa: BLE001
        pass
    if not cands:
        cands = [it for it in eb.get_items_of_type(ebooklib.ITEM_IMAGE) if "cover" in it.get_name().lower()]
    for it in cands:
        ext = os.path.splitext(it.get_name())[1].lower().lstrip(".")
        if ext in ("jpg", "jpeg", "png", "gif", "webp") and it.get_content():
            return it.get_content(), ext
    return None, ""


# ------------------------------------------------------------------ PDF ---
_WORDS: set[str] | None = None


def _known(word: str) -> bool:
    """Is this an English word? Uses the pronunciation dictionary that is installed anyway."""
    global _WORDS
    if _WORDS is None:
        _WORDS = set()
        try:
            import json
            from importlib import resources
            for name in ("us_gold.json", "us_silver.json", "gb_gold.json"):
                _WORDS.update(w.lower() for w in json.loads((resources.files("misaki") / "data" / name).read_text("utf-8")))
        except Exception:  # noqa: BLE001
            pass
    w = word.lower()
    return w in _WORDS or (len(w) > 4 and any(w.endswith(e) and w[:-len(e)] in _WORDS for e in ("s", "es", "ed", "ing", "ly")))


def _join_hyphen(left: str, right: str) -> str:
    """Join a word broken at the end of a line; keep the hyphen of words such as well-known."""
    a = re.search(r"([^\W\d_]+)-$", left)
    b = re.match(r"[^\W\d_]+", right)
    if a and b and not _known(a.group(1) + b.group(0)) and len(b.group(0)) > 2 and _known(a.group(1)) and _known(b.group(0)):
        return left + right
    return left[:-1] + right


def read_pdf(path: str) -> Book:
    import pymupdf as fitz
    try:
        doc = fitz.open(path)
    except Exception as e:  # noqa: BLE001
        raise BookError(f"Could not open PDF: {e}") from e
    if doc.needs_pass:
        raise BookError("This PDF is password-protected.")
    md = doc.metadata or {}
    book = Book(path, (md.get("title") or "").strip() or Path(path).stem, (md.get("author") or "").strip())

    # Gather lines with geometry
    pages = []
    sizes = Counter()
    for pno, page in enumerate(doc):
        h = page.rect.height or 1
        d = page.get_text("dict", flags=fitz.TEXT_DEHYPHENATE * 0)
        blocks = []
        for b in d.get("blocks", []):
            if b.get("type") != 0:
                continue
            lines = []
            for ln in b.get("lines", []):
                spans = [s for s in ln.get("spans", []) if s.get("text", "").strip()]
                if not spans:
                    continue
                # drop superscript footnote markers
                txt = "".join(s["text"] for s in ln["spans"]
                              if not (s.get("flags", 0) & 1 and re.fullmatch(r"\s*[0-9*\u2020\u2021]{1,3}\s*", s["text"])))
                size = max(s["size"] for s in spans)
                for s in spans:
                    sizes[round(s["size"], 1)] += len(s["text"])
                lines.append((txt, size, ln["bbox"]))
            if lines:
                y0 = min(l[2][1] for l in lines) / h
                y1 = max(l[2][3] for l in lines) / h
                blocks.append({"lines": lines, "y0": y0, "y1": y1, "size": max(l[1] for l in lines)})
        pages.append(blocks)
    if not sizes:
        raise BookError("This PDF has no text layer (it's probably scanned images). Run OCR on it first.")
    body = sizes.most_common(1)[0][0]

    # Repeating headers/footers and page numbers
    def key(t):
        return re.sub(r"\d+", "#", t.strip().lower())
    edge = Counter()
    for blocks in pages:
        seen = set()
        for b in blocks:
            if b["y0"] < 0.09 or b["y1"] > 0.91:
                seen.add(key(" ".join(l[0] for l in b["lines"])))
        edge.update(seen)
    repeated = {k for k, n in edge.items() if n >= max(3, len(pages) * 0.25)}

    # Rebuild paragraphs
    toc = [(lv, t, p) for lv, t, p in doc.get_toc(simple=True) if t.strip()]
    paras: list[tuple[int, Block]] = []   # (page index, block)
    for pno, blocks in enumerate(pages):
        for b in blocks:
            text_all = " ".join(l[0] for l in b["lines"])
            k = key(text_all)
            if (b["y0"] < 0.09 or b["y1"] > 0.91) and (k in repeated or re.fullmatch(r"[\W#ivxlc]*", k)):
                continue
            if b["size"] < body * 0.8 and b["y0"] > 0.7:   # footnotes
                continue
            text = ""
            for txt, _, _ in b["lines"]:
                txt = txt.strip()
                if text.endswith("-") and txt[:1].islower():
                    text = _join_hyphen(text, txt)
                else:
                    text = f"{text} {txt}" if text else txt
            text = _clean(text)
            if not text:
                continue
            level = 0
            if b["size"] >= body * 1.25 and len(text.split()) <= 14:
                level = 1 if b["size"] >= body * 1.6 else 2
            # continue a paragraph broken by a page turn
            if paras and not level and paras[-1][1].level == 0 and paras[-1][0] == pno - 1 and \
                    text[:1].islower() and paras[-1][1].text[-1:] not in ".!?\u201d\"'":
                prev = paras[-1][1]
                prev.text = _join_hyphen(prev.text, text) if prev.text.endswith("-") else f"{prev.text} {text}"
                paras[-1] = (pno, prev)
                continue
            paras.append((pno, Block(text, level)))

    chapters: list[Chapter] = []
    if toc:
        top = min(lv for lv, _, _ in toc)
        entries = [(t, p - 1) for lv, t, p in toc if lv == top]
        if len(entries) < 3:
            entries = [(t, p - 1) for lv, t, p in toc if lv <= top + 1]
        entries = sorted(entries, key=lambda e: e[1])
        starts = []
        for title, page in entries:
            # find the paragraph index where this title appears on its page
            idx = next((i for i, (pg, b) in enumerate(paras) if pg == page and _same(b.text[:len(title) + 10], title)), None)
            if idx is None:
                idx = next((i for i, (pg, _) in enumerate(paras) if pg >= page), len(paras))
            starts.append((idx, _clean(title)))
        if starts and starts[0][0] > 0:
            chapters.append(Chapter("Opening", [b for _, b in paras[:starts[0][0]]]))
        for j, (idx, title) in enumerate(starts):
            end = starts[j + 1][0] if j + 1 < len(starts) else len(paras)
            chapters.append(Chapter(title, [b for _, b in paras[idx:end]]))
    else:
        cur = Chapter("Opening")
        chapters.append(cur)
        for _, b in paras:
            if b.level == 1 or (b.level and re.match(r"^(chapter|part|prologue|epilogue|book)\b", b.text, re.I)):
                cur = Chapter(b.text[:120])
                chapters.append(cur)
            cur.blocks.append(b)
        if len(chapters) <= 2 and sum(c.words for c in chapters) > 15000:
            chapters = _split_evenly(chapters)
    chapters = [c for c in chapters if c.blocks]
    for ch in chapters:
        classify(ch)
        ensure_title_spoken(ch)
    book.chapters = chapters
    return book


def _split_evenly(chapters: list[Chapter], target: int = 5000) -> list[Chapter]:
    blocks = [b for c in chapters for b in c.blocks]
    out, cur, n = [], Chapter("Part 1"), 0
    for b in blocks:
        cur.blocks.append(b)
        n += len(b.text.split())
        if n >= target and b.text[-1:] in ".!?\u201d\"":
            out.append(cur)
            cur, n = Chapter(f"Part {len(out) + 1}"), 0
    if cur.blocks:
        out.append(cur)
    return out


# ------------------------------------------------------------- TXT / MD ---
_NUM_WORDS = (r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|"
              r"eighteen|nineteen|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ](?:one|two|three|four|five|six|"
              r"seven|eight|nine))?|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last")
# "Chapter 5", "PART TWO: The Sea", "Book IV. Home" - what follows the number must look like a title, not a sentence
_TXT_NUMBERED = re.compile(
    rf"^(?:chapter|book|part|act|letter|stave|volume|section|canto|episode)\s+(?:the\s+)?(?:\d+|[ivxlcdm]+|{_NUM_WORDS})\b"
    r"(?P<rest>.{0,80})$", re.I)
_TXT_NAMED = re.compile(r"^(?:prologue|epilogue|interlude|introduction|preface|foreword|afterword|conclusion|postscript)"
                        r"(?:\s+to\s+the\s+[\w ]{0,30}edition)?\s*(?:[.:\u2013\u2014-]\s*.{0,60})?$", re.I)


def _txt_heading(text: str) -> bool:
    if len(text.split()) > 12:
        return False
    if _TXT_NAMED.match(text) or re.fullmatch(r"[IVXLC]+\.?", text):
        return True
    m = _TXT_NUMBERED.match(text)
    if not m:
        return False
    rest = m.group("rest")
    return not rest.strip() or bool(re.match(r"\s*[.:\u2013\u2014-]|\s+[\"\u201c'\u2018(]?[A-Z0-9]", rest))


def _txt_paragraphs(raw: str) -> list[str]:
    """Split plain text into paragraphs, also when the file has no blank lines between them."""
    out = []
    for chunk in re.split(r"\n\s*\n", raw):
        lines = [l for l in chunk.split("\n") if l.strip()]
        if not lines:
            continue
        parts, cur = [], []
        for l in lines:                                  # a chapter heading on a line of its own
            if len(lines) > 2 and _txt_heading(l.strip()):
                if cur:
                    parts.append(cur)
                parts.append([l])
                cur = []
            else:
                cur.append(l)
        if cur:
            parts.append(cur)
        for part in parts:
            widths = sorted(len(l) for l in part)
            indented = [bool(re.match(r"\t| {2,}", l)) for l in part]
            if len(part) > 1 and widths[len(widths) // 2] > 100:       # not wrapped: every line is a paragraph
                out.extend(part)
            elif len(part) > 2 and 0 < sum(indented[1:]) <= 0.6 * len(part):       # indented first lines
                cur = [part[0]]
                for l, ind in zip(part[1:], indented[1:]):
                    if ind:
                        out.append("\n".join(cur))
                        cur = []
                    cur.append(l)
                out.append("\n".join(cur))
            elif sum(len(l.split()) for l in part) > 400:              # wrapped: a short last line ends a paragraph
                cur = []
                for l in part:
                    cur.append(l)
                    if len(l.rstrip()) < 0.8 * widths[-1] and re.search(r"[.!?\u2026][\"\u201d'\u2019)]*\s*$", l):
                        out.append("\n".join(cur))
                        cur = []
                if cur:
                    out.append("\n".join(cur))
            else:
                out.append("\n".join(part))
    return out


def _is_verse(lines: list[str]) -> bool:
    """Short lines that each start with a capital are verse; short lines of wrapped prose mostly don't."""
    starts = [re.sub(r"^[^\w]+", "", l)[:1] for l in lines]
    return len(lines) > 1 and max(len(l) for l in lines) < 60 and sum(1 for c in starts if c.isupper()) >= 0.8 * len(lines)


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-16"):
        try:
            s = data.decode(enc)
            if enc == "utf-16" and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
                continue
            return s
        except UnicodeDecodeError:
            continue
    return data.decode("cp1252", errors="replace")


def read_text(path: str, markdown: bool = False) -> Book:
    raw = _decode(Path(path).read_bytes()).replace("\r\n", "\n").replace("\r", "\n")
    title, author = Path(path).stem, ""
    m = re.search(r"\*\*\* ?START OF (THE|THIS) PROJECT GUTENBERG EBOOK[^*]*\*\*\*", raw, re.I)
    if m:
        hdr = raw[:m.start()]
        t = re.search(r"^Title:\s*(.+)$", hdr, re.M)
        a = re.search(r"^Author:\s*(.+)$", hdr, re.M)
        title = t.group(1).strip() if t else title
        author = a.group(1).strip() if a else author
        raw = raw[m.end():]
        e = re.search(r"\*\*\* ?END OF (THE|THIS) PROJECT GUTENBERG EBOOK", raw, re.I)
        if e:
            raw = raw[:e.start()]
    book = Book(path, title, author)

    if markdown:
        raw = re.sub(r"```.*?```", "", raw, flags=re.S)
        raw = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", raw)
        raw = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", raw)
        raw = re.sub(r"(\*\*|__|\*|_|`)(?=\S)(.+?)(?<=\S)\1", r"\2", raw)
        raw = re.sub(r"^\s*>\s?", "", raw, flags=re.M)
        raw = re.sub(r"^\s*[-*+]\s+", "", raw, flags=re.M)
        raw = re.sub(r"^\s*([-*_]\s*){3,}$", "", raw, flags=re.M)

    paras = [p for p in re.split(r"\n\s*\n", raw) if p.strip()] if markdown else _txt_paragraphs(raw)
    blocks = []
    for p in paras:
        lines = [l.strip() for l in p.strip().split("\n")]
        hm = re.match(r"^(#{1,6})\s+(.*)$", lines[0]) if markdown else None
        if hm:
            blocks.append(Block(hm.group(2).strip().rstrip("#").strip(), len(hm.group(1))))
            rest = " ".join(lines[1:]).strip()
            if rest:
                blocks.append(Block(rest))
            continue
        text = _clean(" ".join(lines))
        # a short line that looks like a heading
        if len(lines) <= 2 and len(text.split()) <= 12 and (_txt_heading(text) or
                                                              (text.isupper() and len(text) > 3 and not text.endswith((".", ",")))):
            blocks.append(Block(text, 1 if _txt_heading(text) else 2))
        else:
            # keep verse line breaks if the lines are short
            if _is_verse(lines):
                text = "\n".join(lines)
            blocks.append(Block(text))
    book.chapters = _chapters_from_blocks(blocks)
    return book


def _chapters_from_blocks(blocks: list[Block]) -> list[Chapter]:
    levels = Counter(b.level for b in blocks if b.level)
    top = min((lv for lv, n in levels.items() if n >= 2), default=None)
    chapters = [Chapter("Opening")]
    for b in blocks:
        if top is not None and b.level == top:
            chapters.append(Chapter(b.text[:120]))
        chapters[-1].blocks.append(b)
    chapters = [c for c in chapters if c.blocks]
    if len(chapters) == 1:
        chapters[0].title = "Full text"
        if chapters[0].words > 15000:
            chapters = _split_evenly(chapters)
    for ch in chapters:
        classify(ch)
        if ch.title == "Opening" and ch.words < 150:
            ch.include, ch.reason = False, "title page"
        ensure_title_spoken(ch)
    return chapters


def read_html(path: str) -> Book:
    data = Path(path).read_bytes()
    soup = _soup(data)
    title = (soup.title.get_text().strip() if soup.title else "") or Path(path).stem
    book = Book(path, title)
    book.chapters = _chapters_from_blocks(html_blocks(data))
    return book


# ----------------------------------------------------------------- DOCX ---
def read_docx(path: str) -> Book:
    import docx
    import docx.table
    d = docx.Document(path)
    cp = d.core_properties
    book = Book(path, (cp.title or "").strip() or Path(path).stem, (cp.author or "").strip())
    blocks = []
    for p in d.iter_inner_content():
        if isinstance(p, docx.table.Table):
            for row in p.rows:
                cells = []
                for cell in row.cells:                   # merged cells are listed once per column
                    t = _clean(cell.text.replace("\n", " "))
                    if t and (not cells or cells[-1] != t):
                        cells.append(t)
                if cells:
                    blocks.append(Block(", ".join(cells) + ("" if cells[-1][-1] in ".!?" else ".")))
            continue
        text = _clean(p.text)
        if not text:
            continue
        style = (p.style.name or "").lower() if p.style is not None else ""
        m = re.match(r"heading (\d)", style)
        if style == "title":
            if not cp.title:
                book.title = text
            blocks.append(Block(text, 1))
        elif m:
            blocks.append(Block(text, int(m.group(1)) + 1))
        else:
            blocks.append(Block(text))
    book.chapters = _chapters_from_blocks(blocks)
    return book



# ----------------------------------------------------------------- MOBI ---
def _mobi_encryption(path: str) -> int:
    """PalmDOC encryption field of record 0: 0 = none, 1/2 = DRM."""
    import struct
    with open(path, "rb") as f:
        head = f.read(86)
        if len(head) < 86 or head[60:68] not in (b"BOOKMOBI", b"TEXtREAd"):
            raise BookError("This doesn't look like a MOBI/AZW file.")
        rec0 = struct.unpack(">I", head[78:82])[0]
        f.seek(rec0 + 12)
        return struct.unpack(">H", f.read(2))[0]


def read_mobi(path: str) -> Book:
    """MOBI / AZW / AZW3 without Calibre: unpack (KindleUnpack via `mobi`) and read as EPUB."""
    import contextlib
    import io
    if _mobi_encryption(path) != 0:
        raise BookError("This Kindle book is DRM-protected, so its text can't be read.")
    try:
        import mobi
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            tmp, out = mobi.extract(path)
    except BookError:
        raise
    except Exception as e:  # noqa: BLE001
        raise BookError(f"Could not unpack this MOBI/AZW file: {e}") from e
    try:
        if out.lower().endswith(".epub"):
            book = read_epub(out)
        else:
            book = read_epub(_mobi7_to_epub(os.path.dirname(out)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    book.path = path
    return book


def _mobi7_to_epub(folder: str) -> str:
    """Old-style MOBI unpacks to book.html + content.opf + toc.ncx; zip them as an EPUB."""
    out = os.path.join(folder, "book.epub")
    opf = Path(folder, "content.opf").read_text("utf-8", "ignore").replace('media-type="text/html"', 'media-type="application/xhtml+xml"')
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml",
                   '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                   '<rootfiles><rootfile full-path="content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        for root, _, files in os.walk(folder):
            for fn in files:
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, folder).replace("\\", "/")
                if rel in ("book.epub", "mimetype") or rel.startswith("META-INF"):
                    continue
                if rel == "content.opf":
                    z.writestr(rel, opf)
                elif rel.endswith((".html", ".htm")):
                    html = Path(full).read_text("utf-8", "ignore")
                    # chapter breaks in old MOBI are <mbp:pagebreak/>
                    html = re.sub(r"<mbp:pagebreak\s*/?>", "<hr/>", html, flags=re.I)
                    # self-closing anchors (<a id="filepos123" />) would swallow the rest of the book
                    html = re.sub(r"<(a|span|div|p)(\s[^<>]*?)?\s*/>", r"<\1\2></\1>", html, flags=re.I)
                    z.writestr(rel, html)
                else:
                    z.write(full, rel)
    return out


# ---------------------------------------------------------- dispatching ---
def find_calibre() -> str | None:
    exe = shutil.which("ebook-convert")
    if exe:
        return exe
    mac = "/Applications/calibre.app/Contents/MacOS/ebook-convert"
    if os.path.exists(mac):
        return mac
    if os.name != "nt":
        return None
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
        for sub in ("Calibre2", "Calibre"):
            p = os.path.join(base, sub, "ebook-convert.exe")
            if base and os.path.exists(p):
                return p
    return None


def load_book(path: str) -> Book:
    path = str(path)
    ext = Path(path).suffix.lower()
    if not os.path.exists(path):
        raise BookError(f"File not found: {path}")
    if ext in VIA_CALIBRE:
        exe = find_calibre()
        if not exe:
            raise BookError(f"{ext} books need Calibre (free, calibre-ebook.com) to convert them. "
                            "Install it, or convert the book to EPUB first.")
        tmp = tempfile.mkdtemp(prefix="pagetone_")
        out = os.path.join(tmp, Path(path).stem + ".epub")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            r = subprocess.run([exe, path, out], capture_output=True, encoding="utf-8", errors="replace", creationflags=flags)
            if r.returncode != 0 or not os.path.exists(out):
                msg = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or ["unknown error"]
                raise BookError(f"Calibre could not convert this book (DRM-protected?): {msg[0]}")
            book = read_epub(out)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        book.path = path
        return book
    if ext == ".epub":
        return read_epub(path)
    if ext in (".mobi", ".azw", ".azw3", ".prc"):
        return read_mobi(path)
    if ext == ".pdf":
        return read_pdf(path)
    if ext in (".txt",):
        return read_text(path)
    if ext in (".md", ".markdown"):
        return read_text(path, markdown=True)
    if ext in (".html", ".htm", ".xhtml"):
        return read_html(path)
    if ext == ".docx":
        return read_docx(path)
    raise BookError(f"Unsupported file type: {ext or 'no extension'}. "
                    f"Use EPUB, MOBI, AZW3, PDF, TXT, MD, HTML or DOCX.")
