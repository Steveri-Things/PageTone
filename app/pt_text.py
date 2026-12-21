"""Text clean-up that runs before the phonemizer (misaki).

misaki already reads numbers, money, times, percentages, ordinals and the
common titles (Mr., Dr., Prof.) correctly. This pass fixes what it does not:
footnote markers, dashes, ellipses, ranks, roman numerals, fractions, slash
dates, ranges, web addresses, and user pronunciation overrides.
"""

from __future__ import annotations

import re
import unicodedata

NORM_VERSION = 4  # bump when output changes, so cached audio is regenerated

# ---------------------------------------------------------------- unicode ---
_INVISIBLE = dict.fromkeys(map(ord, "\u00ad\u200b\u200c\u200d\u2060\ufeff"), None)
_SPACES = dict.fromkeys(map(ord, "\u00a0\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000"), " ")
_LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl", "\ufb05": "st", "\ufb06": "st"}
_SUP_DIGITS = str.maketrans("\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079", "0123456789")
_SUPERSCRIPTS = "\u00b9\u00b2\u00b3\u2070\u2074\u2075\u2076\u2077\u2078\u2079"
_VULGAR = {"\u00bd": " one half", "\u00bc": " one quarter", "\u00be": " three quarters",
           "\u2153": " one third", "\u2154": " two thirds", "\u215b": " one eighth"}
_UNITS = {"mm": "millimetres", "cm": "centimetres", "m": "metres", "km": "kilometres", "ft": "feet", "in": "inches",
          "yd": "yards", "mi": "miles"}
_UNIT_POWER = re.compile("(\\d\\s?)(mm|cm|km|m|ft|in|yd|mi)([\u00b2\u00b3])")
_FRACTIONS = {"1/2": "one half", "1/3": "one third", "2/3": "two thirds", "1/4": "one quarter",
              "3/4": "three quarters", "1/8": "one eighth", "3/8": "three eighths", "5/8": "five eighths", "7/8": "seven eighths"}

# ---------------------------------------------------------- abbreviations ---
# Case-sensitive. misaki handles Mr. Mrs. Ms. Dr. Prof. Gen. Rev. No. itself.
_ABBREV = [
    (r"\bCapt\.(?=\s+[A-Z])", "Captain"), (r"\bLt\.(?=\s+[A-Z])", "Lieutenant"), (r"\bSgt\.(?=\s+[A-Z])", "Sergeant"),
    (r"\bCol\.(?=\s+[A-Z])", "Colonel"), (r"\bCmdr\.(?=\s+[A-Z])", "Commander"), (r"\bAdm\.(?=\s+[A-Z])", "Admiral"),
    (r"\bCpl\.(?=\s+[A-Z])", "Corporal"), (r"\bPvt\.(?=\s+[A-Z])", "Private"), (r"\bMaj\.(?=\s+[A-Z])", "Major"),
    (r"\bGov\.(?=\s+[A-Z])", "Governor"), (r"\bSen\.(?=\s+[A-Z])", "Senator"), (r"\bRep\.(?=\s+[A-Z])", "Representative"),
    (r"\bPres\.(?=\s+[A-Z])", "President"), (r"\bSupt\.(?=\s+[A-Z])", "Superintendent"), (r"\bInsp\.(?=\s+[A-Z])", "Inspector"),
    (r"\bMt\.(?=\s+[A-Z])", "Mount"), (r"\bFt\.(?=\s+[A-Z])", "Fort"),
    (r"\bMme\.?(?=\s+[A-Z])", "Madame"), (r"\bMlle\.?(?=\s+[A-Z])", "Mademoiselle"),
    (r"\bvs\.", "versus"), (r"\bvs\b", "versus"), (r"\bviz\.", "namely"),
    (r"\be\.g\.,?", "for example,"), (r"\bi\.e\.,?", "that is,"), (r"\bcf\.", "compare"),
    (r"\bapprox\.", "approximately"), (r"\bfig\.(?=\s*\d)", "figure"), (r"\bFig\.(?=\s*\d)", "Figure"),
    (r"\bfigs\.(?=\s*\d)", "figures"), (r"\bFigs\.(?=\s*\d)", "Figures"),
    (r"\bch\.(?=\s*\d)", "chapter"), (r"\bCh\.(?=\s*\d)", "Chapter"),
    (r"\bvol\.(?=\s*\d)", "volume"), (r"\bVol\.(?=\s*\d)", "Volume"),
    (r"\bpp\.(?=\s*\d)", "pages"), (r"\bp\.(?=\s*\d)", "page"),
    (r"\bc\.(?=\s*\d{3,4}\b)", "circa"), (r"\bca\.(?=\s*\d{3,4}\b)", "circa"),
    (r"\bb\.(?=\s*\d{3,4}\b)", "born"), (r"\bd\.(?=\s*\d{3,4}\b)", "died"),
    (r"(?<=\d[a-z]{2} )ed\.", "edition"), (r"\beds\.(?=\s+[A-Z])", "editors"), (r"\btrans\.(?=\s+[A-Z])", "translated by"),
]
_ABBREV = [(re.compile(p), r) for p, r in _ABBREV]

_TITLE_WORDS = (r"Chapter|Part|Book|Volume|Act|Scene|Section|Canto|Appendix|Phase|Stage|Episode|"
                r"Psalm|Article|Lesson|Unit|Movement|Stave|War")
_TITLE_SET = set(_TITLE_WORDS.split("|"))
_ROMAN = r"M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})"
_ROMAN_FULL = re.compile(rf"^{_ROMAN}$")
_TITLED_ROMAN = re.compile(rf"\b({_TITLE_WORDS})\s+(?=[IVXLCDM])({_ROMAN})\b(?!['\u2019]\w)")
_REGNAL = re.compile(rf"\b([A-Z][a-z]+)\s+(?=[IVXLCDM])({_ROMAN})\b(?!['\u2019]\w)")
# Capitalised words that start sentences rather than name a person
_NOT_NAMES = set("""The A An And But Or So Then When Where While If As At In On Of To For From By With
Without After Before Since Until Though Although Because Yet Nor This That These Those There Here It He She
They We You Who What Which Why How Now Once Only Even Still Just Also Not No Yes Oh Ah Well My His Her Their
Our Your Its Our Do Did Does Was Were Is Are Am Be Had Has Have Let Said Says Say Tell Told Ask Asked See
Saw Look Go Went Come Came Give Gave Take Took Make Made Get Got Put Run Ran Thank Thanks Dear Mister Missus
Miss Sir Madam Lord Lady King Queen Prince Princess Duke Pope Saint Doctor Professor Captain""".split())

_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})\b")
_MONTHS = ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"]
_URL = re.compile(r"\b(?:https?://)?(?:www\.)?((?:[A-Za-z0-9-]+\.)+(?:com|org|net|edu|gov|io|co|uk|fi|de|info|ai|app|dev|me|tv))(/[^\s)\]]*)?",
                  re.I)
_EMAIL = re.compile(r"\b([\w.+-]+)@((?:[\w-]+\.)+[A-Za-z]{2,})\b")


def roman_value(s: str) -> int:
    vals = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    total = 0
    for a, b in zip(s, s[1:] + " "):
        v = vals[a]
        total += -v if b != " " and vals.get(b, 0) > v else v
    return total


def _ordinal(n: int) -> str:
    from num2words import num2words
    return num2words(n, to="ordinal").title()


def _cardinal(n: int) -> str:
    from num2words import num2words
    return num2words(n).replace("-", " ")


# Names of rulers and popes, whose numeral is read "the Eighth". Anything else ("Apollo XI") is a plain number.
_REGNAL_NAMES = set("""Henry Henri Louis George Edward Edmund Richard William Willem Wilhelm Charles Carlos Carl Karl James
Elizabeth Mary Philip Phillip Philippe Felipe Pius Paul John Juan Jean Benedict Gregory Leo Innocent Clement Urban
Alexander Nicholas Peter Pedro Catherine Frederick Frederik Friedrich Napoleon Francis Francois Franz Ferdinand Fernando
Joseph Jose Leopold Maximilian Otto Rudolf Christian Gustav Gustaf Gustavus Eric Erik Haakon Harald Olav Magnus Ramesses
Rameses Ramses Thutmose Amenhotep Seti Ptolemy Cleopatra Darius Xerxes Artaxerxes Cyrus Constantine Theodosius Justinian
Valentinian Ivan Malcolm Robert David Alfonso Alphonso Sancho Isabella Margaret Margrethe Stephen Baldwin Murad Mehmed
Selim Suleiman Umberto Vittorio Emmanuel Emanuel Albert Baudouin Casimir Sigismund Ladislaus Boniface Celestine Honorius
Eugene Julius Sixtus Martin Adrian Hadrian Callixtus Antiochus Seleucus Mithridates Rainier Abdullah Mohammed Menelik
Michael Matthias Wenceslaus Vladimir Basil Leopoldo Afonso Manuel Akbar Shapur Khosrow Tiberius Victor Wilhelmina""".split())
_DETERMINERS = set("the this that a an every any each first last best only same whole".split())


def _fix_roman(text: str) -> str:
    def titled(m):
        word, rom = m.group(1), m.group(2)
        if not rom or not _ROMAN_FULL.match(rom) or rom in ("C", "D", "L", "M"):     # Appendix C is a letter
            return m.group(0)
        if rom == "I":                                   # "the part I liked": the pronoun, not a number
            before = re.search(r"([A-Za-z]+)\s+$", text_now[:m.start()])
            if before and before.group(1).lower() in _DETERMINERS and re.match(r"\s+[a-z]", text_now[m.end():]):
                return m.group(0)
        n = roman_value(rom)
        if word == "War" or n > 200:
            return f"{word} {_cardinal(n).title()}" if n <= 200 else m.group(0)
        return f"{word} {n}"

    def regnal(m):
        name, rom = m.group(1), m.group(2)
        if not rom or len(rom) < 2 or name in _NOT_NAMES:
            return m.group(0)
        n = roman_value(rom)
        if not 1 <= n <= 39:
            return m.group(0)
        # "Henry VIII", and "John Smith III" where the first name gives it away
        before = re.search(r"([A-Z][a-z]+)\s+$", text_now[:m.start()])
        if name in _REGNAL_NAMES or (n <= 6 and before and before.group(1) in _REGNAL_NAMES):
            return f"{name} the {_ordinal(n)}"
        return f"{name} {n}"

    text_now = text
    text = _TITLED_ROMAN.sub(titled, text)
    text_now = text
    return _REGNAL.sub(regnal, text)


_PLACE_SAINT = set("""Mount Mt Lake Port Fort Old Sault New Bobby Jill Eva Cape Point Bay Isle River Mr Mrs Ms Miss Dr""".split())
_SAINT_NAMES = set("""John Mary Peter Paul Louis Helen Helens Helena Clair Clare George James Patrick Andrew Andrews Nicholas
Nick Petersburg Francis Thomas Augustine Alban Albans Ives Kilda Lucia Lucie Lucy Lawrence Germain Moritz Joan Michael Martin
Mark Luke Matthew Ann Anne Catherine Katharine Pancras Bernard Benedict Bart Barts Bartholomew Kitts Vincent Croix Tropez Elmo
Valentine Stephen Anthony Jude Joseph David Christopher Cloud Crispin Bride Swithin Agnes Margaret Edmund Edmunds Neots
Austell Etienne Denis Johns Johnsbury Gallen Olaf Hilda Hubert Cuthbert Aidan Columba Basil Cyril Ignatius Dominic Teresa
Therese Cecilia Monica Ursula Rita Bernadette Simon Philip Barbara Brigid Pierre Jean Laurent Ambrose Jerome Giles Leonard
Asaph Leger Tiggywinkles Trinian Trinians Mungo Ninian Kevin Finbar Marys Pauls""".split())


def _stop(text: str, end: int) -> str:
    """The full stop an abbreviation shares with the end of its sentence, if it is one."""
    rest = text[end:]
    if re.match(r"[\u201d\"'\u2019)]*\s*$", rest):
        return "."
    m = re.match(r"[\u201d\"'\u2019)]*\s+[\u201c\"'\u2018(]*([A-Z][a-z]*)", rest)
    return "." if m and (m.group(1) in _NOT_NAMES or m.group(1) == "I") else ""


def _fix_saint_street(text: str) -> str:
    def repl(m):
        prev = m.group(1)
        nxt = re.match(r"\s+([A-Z][a-z]+)", text[m.end():])
        nxt = nxt.group(1) if nxt else ""
        street = prev and prev[0].isupper() and prev not in _NOT_NAMES and prev not in _PLACE_SAINT \
            and nxt not in _SAINT_NAMES
        if street:
            return f"{prev} Street{_stop(text, m.end())}"
        return f"{prev or ''}{' ' if prev else ''}Saint"
    return re.sub(r"(?:\b([A-Za-z]+)\s+)?\bSt\.", repl, text)


_SHARED_STOP = {"Jr": "Junior", "Sr": "Senior", "Ave": "Avenue", "Blvd": "Boulevard", "Rd": "Road"}


def _fix_shared_stop(text: str) -> str:
    return re.sub(r"\b(Jr|Sr|Ave|Blvd|Rd)\.", lambda m: _SHARED_STOP[m.group(1)] + _stop(text, m.end()), text)


# ------------------------------------------------------------- capitals ---
# misaki spells out capitals it doesn't know, and reads IT and US as initials.
_COMMON_CAPS = set("""a an and are as at be been but by can could did do for from had has have he her him his how i if in into is
it its me my no not now of off on or our out she so that the their them then there they this to up us was we were what when
where who why will with would you your chapter part book one two three four five six seven eight nine ten""".split())
_INITIALS = set("""FBI CIA NASA NATO UN EU UK USA USSR BBC CNN NBC CBS ABC IBM DNA RNA HIV AIDS PM AM TV CD DVD PC ID OK MP VIP CEO CIO
CFO GPS LED AC DC RAF SAS SS MI KGB NKVD NYPD LAPD MIT UCLA NYC LA DJ MC IRA IRS NHS NSA DEA ATF UFO WWI WWII""".split())
_CAPS_RUN = re.compile(r"\b[A-Z][A-Z'\u2019]*(?:[^\w.!?]+[A-Z][A-Z'\u2019]*)+\b")


def _fix_capitals(text: str) -> str:
    def run(m):
        words = re.findall(r"[A-Z'\u2019]+", m.group(0))
        if not any(len(w) > 1 and w.lower() in _COMMON_CAPS for w in words):
            return m.group(0)                            # "FBI, CIA": nothing says this is shouting
        seen = []

        def one(w):
            t = w.group(0)
            prev = seen[-1] if seen else ""
            seen.append(t)
            if t == "I" or t in _INITIALS or (len(t) > 1 and _ROMAN_FULL.match(t) and prev.title() in _TITLE_SET):
                return t
            if t == "US" and prev == "THE":
                return t
            return t.lower() if t.lower() in _COMMON_CAPS and t.title() not in _TITLE_SET else t.capitalize()
        return re.sub(r"[A-Z][A-Z'\u2019]*", one, m.group(0))
    return _CAPS_RUN.sub(run, text)


def _fix_dates(text: str, british: bool) -> str:
    def repl(m):
        a, b, y = int(m.group(1)), int(m.group(2)), m.group(3)
        day, month = (a, b) if british else (b, a)
        if month > 12 and day <= 12:
            day, month = month, day
        if not (1 <= month <= 12 and 1 <= day <= 31):
            return m.group(0)
        if len(y) == 2:
            y = ("19" if int(y) > 30 else "20") + y
        return f"{day} {_MONTHS[month - 1]} {y}" if british else f"{_MONTHS[month - 1]} {day}, {y}"
    return _DATE.sub(repl, text)


def _speak_domain(dom: str) -> str:
    return " dot ".join(dom.split("."))


def _fix_web(text: str) -> str:
    text = _EMAIL.sub(lambda m: f"{m.group(1).replace('.', ' dot ')} at {_speak_domain(m.group(2))}", text)

    def url(m):
        full = m.group(0)
        pre = "w w w dot " if "www." in full.lower() else ""
        path = m.group(2) or ""
        path = " slash ".join(p for p in path.split("/") if p)
        return pre + _speak_domain(m.group(1)) + (f" slash {path}" if path else "")
    return _URL.sub(url, text)


# ---------------------------------------------------------------- public ---
def clean_unicode(text: str) -> str:
    text = text.translate(_INVISIBLE).translate(_SPACES)
    for k, v in _LIGATURES.items():
        text = text.replace(k, v)
    for k, v in _VULGAR.items():
        text = re.sub(rf"(?<=\d)\s?{k}", " and" + v, text).replace(k, v)
    text = _UNIT_POWER.sub(lambda m: f"{m.group(1)}{'square' if m.group(3) == '\u00b2' else 'cubic'} {_UNITS[m.group(2)]}", text)
    text = re.sub(rf"\b10([{_SUPERSCRIPTS}]+)", lambda m: f"10 to the power of {m.group(1).translate(_SUP_DIGITS)}", text)
    text = re.sub(f"[{_SUPERSCRIPTS}]+", "", text)            # footnote markers
    text = re.sub(r"\[(?:\d{1,3}|\*)\]", "", text)           # [12] [*]
    text = re.sub(r"\[([A-Za-z])\](?=[a-z])", r"\1", text)     # [t]he: an editor's change, part of the word
    text = re.sub(r"(?<=[a-z])\[([sd]|[a-z]{2,4})\]", r"\1", text)   # judge[s], look[ed]
    text = re.sub(r"\[[a-z]\]", "", text)                     # word[a]: a footnote
    text = re.sub(r"(?<=[A-Za-z.,;:!?\u201d\"'])[*\u2020\u2021]+", "", text)  # word* word†
    text = unicodedata.normalize("NFC", text)
    return text


def _range(m) -> str:
    a, b = (int(g.replace(",", "")) for g in m.groups())
    return f"{m.group(1)} to {m.group(2)}" if a < b and (a, b) != (9, 11) else m.group(0)     # scores stay as they are


def normalize(text: str, british: bool = False) -> str:
    """Make a paragraph safe and unambiguous for the phonemizer."""
    text = clean_unicode(text)
    text = _fix_capitals(text)
    for pat, rep in _ABBREV:
        text = pat.sub(rep, text)
    text = _fix_dates(text, british)
    # dashes and ellipses
    text = re.sub(r"\s*-{2,3}\s*", " \u2014 ", text)
    text = re.sub(r"(?<=\d)\s*[\u2013\u2014]\s*(?=\d)", " to ", text)          # 1914–1918
    text = re.sub(r"\b(pages?|verses?|lines?)\s+(\d+)\s*-\s*(\d+)\b", r"\1 \2 to \3", text)
    text = re.sub(r"\b(1\d{3}|20\d{2})-(1\d{3}|20\d{2}|\d{2})\b(?!-)", r"\1 to \2", text)
    text = re.sub(r"\s[\u2013-]\s", " \u2014 ", text)
    text = text.replace("\u2013", "\u2014").replace("\u2015", "\u2014")
    text = re.sub(r"\.\s?\.\s?\.(?!\.)", "\u2026", text)
    text = re.sub(r"(?<![\w.,\u2014-])(\d{1,3}(?:,\d{3})*)-(\d{1,3}(?:,\d{3})*)(?![\w-]|[.,]\d)", _range, text)
    text = re.sub(r"(?<![^\s(\u201c\"\u2018'])(?<!\d\s)[-\u2212\u2014](?=[$\u00a3\u20ac]?\d)", "minus ", text)     # -5
    # measures and fractions
    text = re.sub(r"\b(\d+) (?=[1-7]/[2-8]\b(?!/))", r"\1 and ", text)       # 1 1/2
    text = re.sub(r"\b(\d+)['\u2032]\s?(\d+)(?:\"|\u2033|'')", r"\1 feet \2", text)
    text = re.sub(r"\b(\d)/(\d)\b(?!/)", lambda m: _FRACTIONS.get(m.group(0), m.group(0)), text)
    text = _fix_web(text)
    text = _fix_saint_street(text)
    text = _fix_shared_stop(text)
    text = _fix_roman(text)
    text = re.sub(r"\b([A-G])#(?!\d)", r"\1 sharp", text)
    text = text.replace("&", " and ").replace("§", " section ").replace("#", " number ")
    text = re.sub(r"[\u2022\u25cf\u25aa\u2023\u2043]", ",", text)              # bullets
    text = re.sub(r"[ \t]*\n[ \t]*", "\n", text)
    text = re.sub(r"(?<=[.!?,;:\u2026\u2014\u201d\"])\n", " ", text)            # verse lines
    text = re.sub(r"\n+", ", ", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def normalize_heading(text: str, british: bool = False) -> str:
    """Headings: a bare roman numeral or number is read as a number; end with a stop."""
    t = clean_unicode(text).strip()
    bare = t.rstrip(".:")
    if bare and _ROMAN_FULL.match(bare) and bare not in ("C", "D", "L", "M") and roman_value(bare) <= 200:
        t = _cardinal(roman_value(bare)).title()
    t = normalize(t, british)
    if t and t[-1] not in ".!?\u2026":
        t += "."
    return t


# -------------------------------------------------------- pronunciations ---
def load_pronunciations(path) -> list[tuple[re.Pattern, str]]:
    """Lines of `Word = sounds like` or `Word = /phonemes/`. # starts a comment."""
    rules = []
    try:
        lines = open(path, encoding="utf-8-sig").read().splitlines()
    except OSError:
        return rules
    for line in lines:
        line = line.split("#", 1)[0].strip()
        if "=" not in line:
            continue
        word, say = (s.strip() for s in line.split("=", 1))
        if not word or not say:
            continue
        rules.append((re.compile(rf"(?<!\w){re.escape(word)}(?!\w)"), say))
    return rules


def apply_pronunciations(text: str, rules) -> str:
    for pat, say in rules:
        if say.startswith("/") and say.endswith("/") and len(say) > 2:
            text = pat.sub(lambda m: f"[{m.group(0)}]({say})", text)       # misaki inline phonemes
        else:
            text = pat.sub(lambda m: say, text)
    return text
