import html
import json
import re
import unicodedata
from pathlib import Path

from .util import read_text

STYLES = ("apa", "mla", "harvard", "chicago", "chicago-notes", "ieee")
NOTE_STYLES = {"chicago-notes"}
ALIASES = {"chicago-author-date": "chicago", "chicago-notes-bibliography": "chicago-notes", "chicago-nb": "chicago-notes", "notes": "chicago-notes", "footnotes": "chicago-notes", "numeric": "ieee", "cite-them-right": "harvard", "apa7": "apa", "mla9": "mla"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
FIELDS = {
    "type", "author", "editor", "year", "date", "month", "day", "title", "container", "journal", "site", "book",
    "newspaper", "publisher", "city", "volume", "issue", "pages", "edition", "url", "doi", "accessed", "school",
    "degree", "number", "version", "medium", "translator", "licence", "license", "interviewer",
}
TYPE_NAMES = {
    "book": "book", "article": "article", "journal": "article", "website": "website", "web": "website", "webpage": "website",
    "report": "report", "chapter": "chapter", "thesis": "thesis", "newspaper": "newspaper", "video": "video", "film": "video",
    "dataset": "dataset", "archive": "report", "document": "report", "interview": "interview", "image": "image", "ai": "ai", "lecture": "lecture", "social": "social",
}


class Name:
    def __init__(self, family="", given="", org="", suffix=""):
        self.family, self.given, self.org, self.suffix = family, given, org, suffix

    def initials(self, gap=" "):
        out = []
        for part in re.sub(r"\.(?=[^\s.,-])", ". ", self.given).split():
            if part.islower() and part in PARTICLES:
                out.append(part)
            elif re.fullmatch(r"[A-Z]{2}", part):
                out += [f"{letter}." for letter in part]
            else:
                letters = [next((char for char in piece if char.isalpha()), "") for piece in part.split("-")]
                if any(letters):
                    out.append("-".join(f"{letter.upper()}." for letter in letters if letter))
        return (gap if all(part[-1] == "." for part in out) else " ").join(out)

    def turned(self, given):
        return clean(self.org or ", ".join(part for part in (self.family, given, self.suffix) if part))

    def plain(self, given):
        return clean(self.org or " ".join(part for part in (given, self.family, self.suffix) if part))


ORG_WORDS = re.compile(
    r"\b(embassy|commission|ministry|office|department|council|committee|agency|organi[sz]ation|university|institutes?|" r"bank|government|association|society|union|nations|foundation|bureau|board|parliament|court|museum|library|" r"archives?|company|ltd|inc|corporation|party|league|assembly|congress|senate|services?|authority|centres?|centers?|" r"trust|fund|network|programme|program|press|news|times|school|college|academy|academies|reich|republic|kingdom|states?|" r"administration|secretariat|delegation|conference|tribunal|group|review|journal|magazine|guardian|herald|tribune|wikipedia|channel|tv|radio|media|studios?)\b",
    re.I,
)
PARTICLES = {"van", "von", "de", "da", "del", "della", "den", "der", "di", "dos", "du", "la", "le", "bin", "al", "el", "ibn", "ten", "ter", "zu"}
GENERATIONS = {"jr": "Jr.", "sr": "Sr.", "ii": "II", "iii": "III", "iv": "IV"}
INITIAL_PAIRS = re.compile(r"([^\s,&;][^,&;]*?),\s*((?:[A-Z]\.\s?-?)+)")
ORG_LEADS = re.compile(r"(?:U\.S\.|US|U\.K\.|UK|UN|EU|(?:National|International|European|American|African|Asian|Arab|World|Federal|Royal))\s")
LETTERS = str.maketrans({"ø": "o", "ł": "l", "đ": "d", "ð": "d", "þ": "th", "ß": "ss", "æ": "ae", "œ": "oe", "ı": "i"})


def fold(text):
    plain = "".join(char for char in unicodedata.normalize("NFKD", str(text).lower()) if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", plain.translate(LETTERS))).strip()


def looks_like_org(chunk):
    words = chunk.split()
    return bool(ORG_WORDS.search(chunk)) or words[:1] == ["The"] or (len(words) == 1 and chunk.isupper() and len(chunk) > 1)


def names_an_office(chunk):
    return bool(re.search(r"\b(?:of|for)\b", chunk)) and looks_like_org(chunk)


def name_chunks(text):
    held = []

    def hold(match):
        held.append(match.group(0))
        return f"\x00{len(held) - 1}\x00"

    hidden = re.sub(r"\{[^{}]*\}", hold, text).replace("؛", ";")
    people = [name.strip() for name in re.split(r"[,،]\s*(?:(?:and|&|و)\s+)?|\s+(?:and|&|و)\s+", hidden)]
    arabic = ("،" in hidden or " و " in hidden) and not (len(people) == 2 and re.match(r"(?:ابن|أبو|آل|عبد)\s+\S+$", people[0]))
    hidden = hidden.replace("،", ",")
    if ";" in hidden:
        chunks = hidden.split(";")
    elif len(pairs := INITIAL_PAIRS.findall(hidden)) > 1:
        chunks = [f"{family}, {given}" for family, given in pairs]
    elif (arabic or len(people) > 2) and not hidden[:1].islower() and all(" " in name and not re.search(r"\b[A-Z]\.$", name) for name in people) and not looks_like_org(hidden):
        chunks = people
    else:
        chunks = [chunk for chunk in re.split(r",?\s+(?:and|&)\s+", hidden) if chunk.strip()]
        if len(chunks) > 1 and looks_like_org(hidden) and (names_an_office(chunks[0]) and not looks_like_org(chunks[-1]) or "," not in hidden and any(" " not in chunk and "\x00" not in chunk and not chunk.isupper() for chunk in chunks)):
            chunks = [hidden]
        elif len(chunks) == 2 and "," not in hidden and ORG_LEADS.match(hidden) and looks_like_org(chunks[1]) and not looks_like_org(chunks[0]):
            chunks = [hidden]
    return [re.sub("\x00(\\d+)\x00", lambda match: held[int(match.group(1))], chunk).strip() for chunk in chunks if chunk.strip()]


def generation(word):
    return GENERATIONS.get(word.lower().rstrip("."), "")


def parse_name(chunk):
    if chunk.startswith("{") and chunk.endswith("}"):
        return Name(org=chunk[1:-1].strip())
    if chunk.lower().startswith("org:"):
        return Name(org=chunk[4:].strip())
    parts = [part.strip() for part in chunk.split(",")]
    if len(parts) == 2 and " " in parts[0] and generation(parts[1]) and not names_an_office(parts[0]):
        chunk = " ".join(parts)
    if "," in chunk:
        family, *rest = [part.strip() for part in chunk.split(",")]
        if names_an_office(family):
            return Name(org=chunk)
        suffix = next((generation(part) for part in rest if generation(part)), "")
        given = ", ".join(part for part in rest if part and not generation(part))
        words = family.split()
        if len(words) > 1 and generation(words[-1]):
            family, suffix = " ".join(words[:-1]), suffix or generation(words[-1])
        return Name(family, given, "" if family or given else chunk, suffix)
    words = chunk.split()
    if len(words) < 2 or looks_like_org(chunk) or len(words) == 2 and words[0].lower() in {"ibn", "ابن"}:
        return Name(org=chunk)
    suffix = generation(words[-1]) if len(words) > 2 else ""
    words = words[:-1] if suffix else words
    at = len(words) - 1
    while at > 1 and words[at - 1].lower() in PARTICLES:
        at -= 1
    return Name(" ".join(words[at:]), " ".join(words[:at]), "", suffix)


def parse_names(text):
    return [parse_name(chunk) for chunk in name_chunks(text)]


def clean(text):
    return html.escape(str(text).strip(), quote=False)


def rich(text):
    return re.sub(r"\*(.+?)\*", r"<em>\1</em>", clean(text))


def last_mark(text):
    return re.sub(r"<[^>]+>", "", text).rstrip("”’ ")[-1:]


def end(text):
    text = text.strip()
    return text if not text or last_mark(text) in {".", "?", "!", "…"} else text + "."


def quoted(text, mark="", marks="“”"):
    return f"{marks[0]}{text}{'' if last_mark(text) in {'?', '!', '…'} else mark}{marks[1]}" if text else ""


def italic(text):
    return f"<em>{text}</em>" if text else ""


def sentences(*parts):
    return " ".join(part for part in parts if part).strip()


def phrases(*parts):
    return ", ".join(part for part in parts if part)


def listed(names, last="and", serial=False):
    if len(names) < 3:
        return f" {last} ".join(names)
    return f"{', '.join(names[:-1])}{',' if serial else ''} {last} {names[-1]}"


def capital(text):
    return text[:1].upper() + text[1:]


def spans(pages):
    return re.sub(r"\s*[-–—]+\s*", "–", pages.strip())


def shorter(pages, style):
    def cut(match):
        first, last = match.groups()
        if len(first) != len(last) or len(first) < 3 or int(last) <= int(first):
            return match.group(0)
        if style == "chicago" and first.endswith("00"):
            return match.group(0)
        same = next(at for at, pair in enumerate(zip(first, last)) if pair[0] != pair[1])
        kept = last[min(same, len(last) - 2) :]
        return f"{first}–{int(kept) if style == 'chicago' and first[-2] == '0' and len(kept) == 2 else kept}"

    return re.sub(r"(?<![\w.])(\d+)–(\d+)(?![\w.])", cut, pages)


def month(word):
    return next((number for number, name in enumerate(MONTHS, 1) if len(word) > 2 and name[:3].lower() == word[:3].lower()), 0)


def date_parts(text):
    match = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", text)
    if match:
        return match.groups()
    match = re.search(r"(\d{4})[-/.](\d{1,2})\b", text)
    if match:
        return match.groups()
    match = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,})\.?,?\s+(\d{4})", text)
    if match and month(match.group(2)):
        return match.group(3), month(match.group(2)), match.group(1)
    match = re.search(r"\b([A-Za-z]{3,})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", text)
    if match and month(match.group(1)):
        return match.group(3), month(match.group(1)), match.group(2)
    match = re.search(r"\b([A-Za-z]{3,})\.?,?\s+(\d{4})", text)
    if match and month(match.group(1)):
        return match.group(2), month(match.group(1))
    match = re.search(r"\b(1[5-9]\d\d|20\d\d)\b", text)
    return (match.group(1),) if match else ()


def real_date(parts):
    year, month, day = [int(part) for part in (*parts, 0, 0, 0)[:3]]
    month = month if 1 <= month <= 12 else 0
    return year, month, day if month and 1 <= day <= 31 else 0


DEGREES = {
    "phd": {"apa": "Doctoral dissertation", "mla": "PhD dissertation", "harvard": "PhD thesis", "chicago": "PhD diss.", "ieee": "Ph.D. dissertation"},
    "master": {"apa": "Master’s thesis", "mla": "Master’s thesis", "harvard": "Master’s thesis", "chicago": "Master’s thesis", "ieee": "M.S. thesis"},
    "bachelor": {"apa": "Bachelor’s thesis", "mla": "Bachelor’s thesis", "harvard": "Bachelor’s thesis", "chicago": "Bachelor’s thesis", "ieee": "B.S. thesis"},
}


def degree_text(e, style):
    raw = e.get("degree")
    family = "chicago" if style.startswith("chicago") else style
    if re.search(r"\bph\.?\s?d\b|doctor|\bd\.?\s?phil\b|dissertation|\bed\.?d\b", raw, re.I):
        kind = "phd"
    elif re.search(r"master|\bm\.?\s?(?:a|sc|s|phil|res|ed|eng|ba)\b", raw, re.I):
        kind = "master"
    elif re.search(r"bachelor|\bb\.?\s?(?:a|sc|s|eng)\b|honou?rs|undergraduate", raw, re.I):
        kind = "bachelor"
    else:
        return clean(raw) if raw else "Thesis"
    return DEGREES[kind].get(family, DEGREES[kind]["apa"])


def natural(names, style):
    gap = "" if style == "harvard" else " "
    return [n.plain(n.initials(gap) if style in {"apa", "harvard", "ieee"} else n.given) for n in names]


def interviewer_text(e, style):
    return listed(natural(parse_names(e.get("interviewer")), style))


ORDINALS = {word: number for number, word in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth".split(), 1)}


def edition_text(raw):
    text = re.sub(r"[\s,]*\b(?:edition|edn|ed)\b\.?$", "", raw.strip(), flags=re.I).strip()
    number = ORDINALS.get(text.lower()) or (int(match.group(1)) if (match := re.fullmatch(r"(\d{1,3})(?:st|nd|rd|th)?\.?", text, re.I)) else 0)
    if number:
        return f"{number}{'th' if 10 < number % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th')}"
    return clean(text)


MARKERS = {"pages": r"^(?:pp?|pages?)\b\.?\s*", "volume": r"^vol(?:ume)?\b\.?\s*", "issue": r"^(?:no|nr|iss|issue|number)\b\.?\s*", "doi": r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)"}
UNDATED = {"n.d.", "n.d", "nd", "no date", "undated"}


class Entry:
    def __init__(self, key, fields):
        self.key = key
        self.f = {k: str(v).strip() for k, v in fields.items() if str(v).strip()}
        for name, marker in MARKERS.items():
            if name in self.f:
                self.f[name] = re.sub(marker, "", self.f[name], flags=re.I) or self.f[name]
        self.type = TYPE_NAMES.get(self.f.get("type", "book").lower(), "other")
        self.authors = parse_names(self.f.get("author", ""))
        self.editors = parse_names(self.f.get("editor", ""))
        self.translators = parse_names(self.f.get("translator", ""))
        self.leads = self.authors or ([] if self.type == "chapter" else self.editors)
        date, given = self.f.get("date", ""), self.f.get("year", "")
        if re.match(r"\d{4}[-/.]\d{1,2}\b", given):
            date, given = given, ""
        typed = re.fullmatch(r"(\d{4})([a-z])", given or date)
        self.typed = typed.group(2) if typed else ""
        if re.fullmatch(r"\d{4}\s*[-–/]\s*\d{4}", date):
            given = given or spans(date)
        found = real_date(date_parts(date) or re.findall(r"^\d{4}", date))
        self.year = typed.group(1) if typed else given or (f"{found[0]:04d}" if found[0] else date)
        if self.year.lower() in UNDATED:
            self.year = ""
        named, day = self.f.get("month", ""), self.f.get("day", "")
        _, self.month, self.day = real_date((0, int(named) if named.isdigit() else month(named), day if day.isdigit() else 0))
        self.month, self.day = self.month or found[1], self.day or found[2]
        self.suffix = self.typed
        self.number = self.place = 0
        self.named, self.first, self.whole, self.titled = 1, "", False, False

    def get(self, *names):
        for name in names:
            if self.f.get(name):
                return self.f[name]
        return ""

    def link(self):
        doi = self.get("doi")
        if doi:
            return doi if doi.startswith("http") else f"https://doi.org/{doi}"
        return self.get("url")

    def container(self):
        return self.get("container", "journal", "site", "newspaper", "book")

    def home(self):
        return clean(self.container() or self.get("publisher"))

    def title(self):
        text = self.get("title")
        return rich(text if text.endswith("..") or re.search(r"(?:\b|\.)[A-Z]\.$", text) else text.removesuffix("."))

    def edition(self, word="ed."):
        text = edition_text(self.get("edition"))
        return f"{text} {word}" if text else ""

    def pages(self, label=True, style=""):
        text = spans(clean(self.get("pages")))
        text = shorter(text, style) if style else text
        return f"{'pp.' if re.search('[–,&]', text) else 'p.'} {text}" if text and label else text

    def imprint(self, *more):
        return phrases(": ".join(part for part in (clean(self.get("city")), clean(self.get("publisher"))) if part), *more)

    def people(self, style=""):
        return tuple((fold(n.org or n.family), fold(n.given if style in FULL_NAMES else n.initials()), fold(n.suffix)) for n in self.leads)

    def sort_key(self, style="apa"):
        title = fold(re.sub(r"^\W*(?:the|an|a)\s+(?=\S)", "", self.get("title"), flags=re.I))
        who = self.people(style) or ((title, "", ""),)
        return (who, title, self.year) if style in {"mla", "chicago-notes"} else (who, self.year, self.suffix, title)


def year_text(e, style):
    if e.year:
        return clean(e.year) + e.suffix
    if style == "harvard":
        return sentences("no date", e.suffix)
    return "n.d." + (f"-{e.suffix}" if e.suffix else "")


def day_first(e, months=MONTHS):
    return " ".join(part for part in (str(e.day or ""), months[e.month - 1] if e.month else "", clean(e.year)) if part)


def month_first(e, months=MONTHS):
    if not e.month:
        return clean(e.year)
    return f"{months[e.month - 1]} {e.day}, {clean(e.year)}" if e.day else f"{months[e.month - 1]} {clean(e.year)}"


MLA_MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]
IEEE_MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "Jun.", "Jul.", "Aug.", "Sep.", "Oct.", "Nov.", "Dec."]


def accessed_text(entry, style):
    raw = entry.get("accessed")
    seen = Entry("", {"date": raw})
    if not (seen.month and seen.day):
        return clean(raw)
    if style == "mla":
        return day_first(seen, MLA_MONTHS)
    if style == "ieee":
        return month_first(seen, IEEE_MONTHS)
    return day_first(seen) if style == "harvard" else month_first(seen)


def apa_names(names):
    out = [n.turned(n.initials()) for n in names]
    if len(out) > 20:
        return ", ".join(out[:19]) + ", . . . " + out[-1]
    return out[0] if len(out) == 1 else ", ".join(out[:-1]) + ", & " + out[-1] if out else ""


def role_text(e, one, many):
    return "" if e.authors or not e.leads else many if len(e.leads) > 1 else one


def apa_reference(e):
    kind = e.type
    who = end(apa_names(e.leads) + role_text(e, " (Ed.)", " (Eds.)"))
    date = f"({year_text(e, 'apa')}" + (f", {MONTHS[e.month - 1]}" + (f" {e.day}" if e.day else "") if e.year and e.month and kind in FULL_DATES else "") + ")."
    title = e.title()
    link = clean(e.link())
    helpers = [f"{listed(natural(e.translators, 'apa'), '&', True)}, Trans."] if e.translators else []
    editors = f"{listed(natural(e.editors, 'apa'), '&', True)}" if e.editors else ""
    editors_role = "Eds." if len(e.editors) > 1 else "Ed."
    if editors and e.authors and kind != "chapter":
        helpers.insert(0, f"{editors}, {editors_role}")
    if kind != "chapter":
        helpers += [part for part in (e.edition(), "" if kind in {"article", "newspaper", "website"} else clean(e.get("number"))) if part]
    extra = f" ({'; '.join(helpers)})" if helpers else ""
    rest = ""
    if kind in {"article", "newspaper"}:
        head = end(title + extra)
        issue = f"({clean(e.get('issue'))})" if e.get("issue") else ""
        rest = end(phrases(italic(clean(e.container())), italic(clean(e.get("volume"))) + issue, e.pages(False)))
    elif kind == "chapter":
        head = end(title + extra)
        inside = phrases(e.edition(), e.pages())
        book = italic(clean(e.get("book", "container"))) + (f" ({inside})" if inside else "")
        rest = sentences(end(sentences("In", f"{editors} ({editors_role})," if editors else "", book)) if book else "", end(clean(e.get("publisher"))))
    elif kind == "website":
        head = end(italic(title) + extra)
        site = e.home()
        rest = end(site) if not (e.leads and site.lower() == clean(e.leads[0].org).lower()) else ""
        if not e.year and e.get("accessed") and link:
            link = f"Retrieved {accessed_text(e, 'apa')}, from {link}"
    elif kind == "thesis":
        head = f"{italic(title)}{extra} [{phrases(degree_text(e, 'apa'), clean(e.get('school')))}]."
        rest = end(clean(e.get("publisher")))
    elif kind in APA_LABELS:
        label = f"Interview by {interviewer_text(e, 'apa')}" if kind == "interview" and e.get("interviewer") else APA_LABELS[kind]
        version = f" ({clean(e.get('version'))})" if e.get("version") else ""
        head = f"{italic(title)}{extra}{version} [{label}]."
        rest = end(e.home())
    else:
        head = end(italic(title) + extra)
        rest = end(clean(e.get("publisher")))
    return sentences(who, date, head, rest, link) if who else sentences(head, date, rest, link)


def mla_names(names):
    if not names:
        return ""
    lead = names[0].turned(names[0].given)
    if len(names) == 2:
        return f"{lead}, and {names[1].plain(names[1].given)}"
    return lead if len(names) == 1 else f"{lead}, et al."


def mla_helper(verb, names):
    people = natural(names, "mla")
    return f"{verb} by {people[0] + ' et al.' if len(people) > 2 else listed(people)}" if people else ""


def mla_reference(e, again=False):
    kind = e.type
    who = end(("---" if again else mla_names(e.leads)) + role_text(e, ", editor", ", editors"))
    title = e.title()
    edited = mla_helper("edited", e.editors) if e.authors or kind == "chapter" else ""
    helpers = [mla_helper("translated", e.translators), edited, e.edition()]
    link = clean(e.link())
    seen = f"Accessed {accessed_text(e, 'mla')}." if e.get("accessed") and link else ""
    if kind == "thesis":
        return sentences(who, end(italic(title)), end(clean(e.year)), end(phrases(clean(e.get("school")), degree_text(e, "mla"))), end(link), seen)
    middle = ""
    if kind == "interview":
        by = interviewer_text(e, "mla")
        middle = f"Interview by {by}." if by else "Interview."
    publisher = clean(e.get("publisher"))
    number = [f"vol. {clean(e.get('volume'))}" if e.get("volume") else "", f"no. {clean(e.get('issue'))}" if e.get("issue") else ""]
    if kind in QUOTED:
        head = quoted(title, ".")
        home = clean(e.get("book", "container") if kind == "chapter" else e.container())
        date = clean(e.year) if kind == "chapter" else day_first(e, MLA_MONTHS)
        bits = [italic(home), *helpers, *number, "" if kind in {"article", "newspaper"} or publisher == home else publisher, date, e.pages(style="mla"), link]
    else:
        head = end(italic(title))
        bits = [*helpers, *number, publisher, clean(e.year), link]
    return sentences(who, head, middle, end(re.sub(r"^(?:translated|edited) by", lambda match: capital(match.group(0)), phrases(*bits))), seen)


def harvard_names(names):
    out = [n.turned(n.initials("")) for n in names]
    return f"{out[0]} <em>et al.</em>" if len(out) > 3 else listed(out)


def harvard_reference(e):
    kind = e.type
    who = harvard_names(e.leads) + role_text(e, " (ed.)", " (eds.)")
    year = f"({year_text(e, 'harvard')})"
    title = e.title()
    quote = kind in {"article", "newspaper", "chapter", "interview"}
    name = quoted(title, "", "‘’") if quote else italic(title)
    link = clean(e.link())
    seen = f" (Accessed: {accessed_text(e, 'harvard')})" if e.get("accessed") and link else ""
    available = f"Available at: {link}{seen}." if link else ""
    editors = listed(natural(e.editors, "harvard"))
    helpers = [f"Translated by {listed(natural(e.translators, 'harvard'))}." if e.translators else "", f"Edited by {editors}." if editors and e.authors and kind != "chapter" else ""]
    edition = e.edition("edn.")
    if kind in {"article", "newspaper"}:
        issue = f"({clean(e.get('issue'))})" if e.get("issue") else ""
        when = " ".join(part for part in (str(e.day or ""), MONTHS[e.month - 1]) if part) if kind == "newspaper" and e.month else ""
        parts = [end(phrases(italic(clean(e.container())), clean(e.get("volume")) + issue, when, e.pages()))]
        joined = f"{name}, " if parts[0] else end(name)
    elif kind == "chapter":
        book = italic(clean(e.get("book", "container")))
        inside = sentences("in", f"{editors} (ed{'s' if len(e.editors) > 1 else ''}.)" if editors else "", book) if book else ""
        parts = [end(inside), *helpers, edition, end(phrases(e.imprint(), e.pages()))] if e.imprint() or edition else [end(phrases(inside, e.pages())), *helpers]
        joined = f"{name}, " if book else f"{end(name)} "
    elif kind == "interview":
        by = interviewer_text(e, "harvard")
        parts = [f"Interview by {by}." if by else "Interview.", end(italic(clean(e.container())))]
        joined = f"{end(name)} "
    elif kind in ONLINE_KINDS:
        parts = [*helpers, end(e.home())]
        joined = f"{end(name)} "
    elif kind == "thesis":
        parts = [end(degree_text(e, "harvard")), end(clean(e.get("school")))]
        joined = f"{end(name)} "
    else:
        parts = [edition, *helpers, end(e.imprint())]
        joined = f"{end(name)} "
    rest = sentences(*parts)
    if not who:
        return sentences(name, year if rest or available else end(year), rest, available)
    return sentences(who, year, sentences(joined.strip(), rest), available)


def chicago_names(names):
    out = [names[0].turned(names[0].given), *natural(names[1:], "chicago")] if names else []
    if len(out) > 10:
        return ", ".join(out[:7]) + ", et al."
    return f"{', '.join(out[:-1])}, and {out[-1]}" if len(out) > 1 else "".join(out)


def chicago_body(e, notes):
    kind = e.type
    year = year_text(e, "chicago") if notes else ""
    link = end(clean(e.link()))
    editors = listed(natural(e.editors, "chicago"), "and", True)
    translated = f"translated by {listed(natural(e.translators, 'chicago'), 'and', True)}" if e.translators else ""
    edited = f"edited by {editors}" if editors and (e.authors or kind == "chapter") else ""
    helpers = [end(capital(translated)), end(capital(edited)) if kind != "chapter" else ""]
    if kind == "article":
        volume, issue = clean(e.get("volume")), clean(e.get("issue"))
        run = sentences(italic(clean(e.container())), volume)
        if issue:
            run += f" ({issue})" if volume and not notes else f", no. {issue}"
        run += f" ({year})" if notes else ""
        run += f": {e.pages(False, 'chicago')}" if e.get("pages") else ""
        return [*helpers, end(run), link]
    if kind == "chapter":
        book = italic(clean(e.get("book", "container")))
        inside = phrases(book, e.edition(), edited, translated, e.pages(False, "chicago"))
        return [end(f"In {inside}") if book else end(capital(inside)), end(e.imprint(year)), link]
    if kind == "thesis":
        return [end(phrases(degree_text(e, "chicago"), clean(e.get("school")), year)), link]
    if kind in UNDATED_IEEE:
        by = interviewer_text(e, "chicago") if kind == "interview" else ""
        asked = f"Interview by {by}." if by else "Interview." if kind == "interview" else ""
        when = month_first(e) if notes or e.month else ""
        seen = f"Accessed {accessed_text(e, 'chicago')}." if not e.year and e.get("accessed") and link else ""
        where = [end(phrases(italic(e.home()), when))] if kind == "newspaper" else [end(e.home()), end(when)]
        return [*helpers, asked, *where, seen, link]
    return [*helpers, end(e.edition()), end(e.imprint(year)), link]


def chicago_title(e):
    return quoted(e.title(), ".") if e.type in QUOTED | {"thesis"} else end(italic(e.title()))


def chicago_reference(e):
    who = end(chicago_names(e.leads) + role_text(e, ", ed.", ", eds."))
    year = end(year_text(e, "chicago"))
    title = chicago_title(e)
    return sentences(*((who, year, title) if who else (title, year)), *chicago_body(e, False))


def chicago_notes_reference(e):
    who = end(chicago_names(e.leads) + role_text(e, ", ed.", ", eds."))
    return sentences(who, chicago_title(e), *chicago_body(e, True))


def ieee_names(names):
    out = natural(names, "ieee")
    return f"{out[0]} <em>et al.</em>" if len(out) > 6 else listed(out, "and", True)


def ieee_reference(e):
    kind = e.type
    title = e.title()
    who = ieee_names(e.leads) + role_text(e, ", Ed.", ", Eds.")
    lead = f"{who}, " if who else ""
    link = clean(e.link())
    doi = clean(e.get("doi"))
    editors = f"{listed(natural(e.editors, 'ieee'), 'and', True)}, Ed{'s' if len(e.editors) > 1 else ''}." if e.editors and (e.authors or kind == "chapter") else ""
    translated = f"{listed(natural(e.translators, 'ieee'), 'and', True)}, Trans." if e.translators else ""
    seen = f"Accessed: {accessed_text(e, 'ieee')}." if e.get("accessed") and link and not doi else ""
    online = sentences(seen, f"[Online]. Available: {link}") if link and not doi else ""

    def closed(*bits):
        return sentences(end(phrases(*bits, f"doi: {doi}" if doi else "")), online)

    if kind == "article":
        volume = f"vol. {clean(e.get('volume'))}" if e.get("volume") else ""
        issue = f"no. {clean(e.get('issue'))}" if e.get("issue") else ""
        return f"{lead}{quoted(title, ',')} {closed(italic(clean(e.container())), volume, issue, e.pages(), clean(e.year))}".strip()
    if kind in UNDATED_IEEE:
        by = interviewer_text(e, "ieee") if kind == "interview" else ""
        asked = f"interview by {by}" if by else "interview" if kind == "interview" else ""
        rest = closed(asked, italic(e.home()) if kind == "newspaper" else e.home(), month_first(e, IEEE_MONTHS), e.pages() if kind == "newspaper" else "")
        return f"{lead}{quoted(title, ',' if asked or e.home() or e.year or doi else '.')} {rest}".strip()
    if kind == "thesis":
        return f"{lead}{quoted(title, ',')} {closed(degree_text(e, 'ieee'), clean(e.get('school')), clean(e.year))}".strip()
    if kind == "chapter":
        book = italic(clean(e.get("book", "container")))
        named = phrases(f"in {book}" if book else "", e.edition(), editors, translated)
        return f"{lead}{quoted(title, ',')} {sentences(end(named), closed(e.imprint(), clean(e.year), e.pages()))}".strip()
    named = phrases(italic(title), e.edition(), editors, translated)
    return f"{lead}{sentences(end(named), closed(e.imprint(), clean(e.year)))}".strip()


def note_names(names, short=False):
    out = [clean(n.org or n.family) for n in names] if short else natural(names, "chicago")
    return f"{out[0]} et al." if len(out) >= 4 else listed(out, "and", True)


def short_title(title, most=4):
    words = re.sub(r":\s.*$|(?<=\w\w\w\w)\.\s.*$", "", str(title or "")).split()
    if len(words) > most:
        words = words[1:] if words[0].lower() in {"the", "a", "an"} else words
        words = words[:4]
        while len(words) > 1 and words[-1].lower() in MINOR_WORDS:
            words.pop()
    text = " ".join(words).rstrip(",;:")
    return text.replace("*", "") if text.count("*") % 2 else text


def chicago_note(e, locator, first):
    page = locator_text(locator, "chicago") if locator else ""
    kind = e.type
    marked = kind in QUOTED | {"thesis"}
    if not first:
        short = rich(short_title(e.get("title")))
        named = quoted(short, "," if page else ".") if marked else italic(short)
        joined = f"{named}{' ' if marked else ', '}{page}" if page else named
        return end(phrases(note_names(e.leads, True), joined))
    who = phrases(note_names(e.leads), role_text(e, "ed.", "eds."))
    lead = f"{who}, " if who else ""
    title = e.title()
    year = year_text(e, "chicago")
    link = clean(e.link()) if kind in UNDATED_IEEE | {"thesis"} else ""
    editors = f"ed. {note_names(e.editors)}" if e.editors and (e.authors or kind == "chapter") else ""
    translated = f"trans. {note_names(e.translators)}" if e.translators else ""
    if kind == "article":
        run = sentences(italic(clean(e.container())), clean(e.get("volume")))
        run += f", no. {clean(e.get('issue'))}" if e.get("issue") else ""
        return end(f"{lead}{quoted(title, ',')} {run} ({year})" + (f": {page}" if page else ""))
    if kind in {"chapter", "thesis"}:
        made = phrases(degree_text(e, "chicago"), clean(e.get("school")), year) if kind == "thesis" else e.imprint(year)
        book = f"in {phrases(italic(clean(e.get('book', 'container'))), e.edition(), editors, translated)}" if kind == "chapter" and e.get("book", "container") else ""
        return end(phrases(f"{lead}{quoted(title, ',' if book else '')} {sentences(book, f'({made})')}", page, link))
    if kind in UNDATED_IEEE:
        by = interviewer_text(e, "chicago") if kind == "interview" else ""
        asked = f"interview by {by}" if by else "interview" if kind == "interview" else ""
        seen = f"accessed {accessed_text(e, 'chicago')}" if not e.year and e.get("accessed") and link else ""
        rest = phrases(asked, translated, italic(e.home()) if kind == "newspaper" else e.home(), month_first(e), page, seen, link)
        return end(f"{lead}{quoted(title, ',' if rest else '')} {rest}")
    return end(phrases(f"{lead}{phrases(italic(title), translated, editors, e.edition())} ({e.imprint(year)})", page))


ONLINE = {"website", "video"}
QUOTED = {"article", "chapter", "newspaper", "website", "video", "social", "ai", "image", "lecture", "interview", "dataset"}
UNDATED_IEEE = {"website", "video", "ai", "dataset", "image", "social", "lecture", "interview", "newspaper"}
ONLINE_KINDS = UNDATED_IEEE - {"interview", "newspaper"}
FULL_DATES = {"website", "newspaper", "social", "video", "interview"}
APA_LABELS = {"video": "Video", "ai": "Large language model", "dataset": "Data set", "image": "Image", "lecture": "Lecture", "interview": "Interview", "social": "Post"}
FULL_NAMES = {"mla", "chicago", "chicago-notes"}
ACCESSED_STYLES = {"mla", "harvard", "ieee"}
MINOR_WORDS = {"a", "an", "and", "as", "at", "but", "by", "for", "if", "in", "nor", "of", "off", "on", "or", "per", "so", "the", "to", "up", "via", "yet"}


def gaps(e, style):
    style = ALIASES.get(style, style)
    out = []
    if not e.leads:
        out.append(("channel" if e.type == "video" else "author", ["author"]))
    if not e.get("title"):
        out.append(("title", ["title"]))
    if not e.year and not (style == "ieee" and e.type in UNDATED_IEEE):
        out.append(("date" if e.type in ONLINE else "year", ["date"]))
    if e.type == "article":
        if not e.container():
            out.append(("journal", ["container"]))
        if not e.get("volume", "pages"):
            out.append(("volume or pages", ["volume", "pages"]))
    elif e.type == "newspaper" and not e.container():
        out.append(("newspaper", ["container"]))
    elif e.type == "chapter" and not e.get("book", "container"):
        out.append(("book title", ["container"]))
    elif e.type == "thesis" and not e.get("school"):
        out.append(("university", ["school"]))
    if e.type in {"book", "chapter"} and not e.get("publisher"):
        out.append(("publisher", ["publisher"]))
    if e.type in ONLINE:
        if not e.link():
            out.append(("link", ["url"]))
        if style in ACCESSED_STYLES and not e.get("accessed"):
            out.append(("watched date" if e.type == "video" else "access date", ["accessed"]))
    return out


def short_label(e):
    if e.leads:
        return f"{e.leads[0].org or e.leads[0].family} {e.year}".strip()
    if e.get("title"):
        return f"“{short_title(e.get('title'))}” {e.year}".strip()
    return e.key


def gap_text(e, missing):
    name = short_label(e)
    words = [label for label, _ in missing]
    if len(words) == 1 or " or " in words[-1]:
        listed = ", ".join(words)
    else:
        listed = ", ".join(words[:-1]) + " or " + words[-1]
    return f"{name} has no {listed}"


REFERENCE = {"apa": apa_reference, "mla": mla_reference, "harvard": harvard_reference, "chicago": chicago_reference, "chicago-notes": chicago_notes_reference, "ieee": ieee_reference}


def author_text(e, style, narrative=False):
    if not e.leads:
        words = e.get("title") if e.whole else short_title(e.get("title"), 6)
        return title_html(e, style, text=words)
    labels = [clean(n.org or n.family) for n in e.leads]
    labels[0] = f"{e.first} {labels[0]}".strip()
    joiner = "&" if style == "apa" and not narrative else "and"
    serial = style != "harvard"
    if len(labels) <= (3 if style in {"harvard", "chicago"} else 2) or len(labels) - e.named == 1 and e.named > 1:
        return listed(labels, joiner, serial)
    others = "<em>et al.</em>" if style == "harvard" else "et al."
    return f"{labels[0]} {others}" if e.named < 2 else f"{', '.join(labels[: e.named])}, {others}"


def comma_after(text):
    return f"{text[:-1]},”" if text.endswith("”") and last_mark(text) not in {"?", "!"} else f"{text},"


def mark_alike(entries, style):
    if style not in {"apa", "harvard", "chicago", "mla"}:
        return

    def alike(year=True):
        groups = {}
        for e in entries:
            groups.setdefault((fold(re.sub(r"<[^>]+>", "", author_text(e, style))), e.year if year else ""), []).append(e)
        return [group for group in groups.values() if len(group) > 1]

    def told_apart(group):
        return len({author_text(e, style) for e in group}) == len({e.people(style) or e.get("title") for e in group})

    if style != "harvard":
        firsts = {}
        for e in entries:
            if e.leads and e.leads[0].given:
                firsts.setdefault(fold(e.leads[0].family), set()).add(fold(e.leads[0].initials())[:1])
        for e in entries:
            if e.leads and e.leads[0].given and len(firsts[fold(e.leads[0].family)]) > 1:
                e.first = clean(e.leads[0].initials() if style == "apa" else e.leads[0].initials().split()[0])
    for group in alike(style != "mla"):
        if not group[0].leads:
            for e in group:
                e.whole = True
        elif style in {"apa", "chicago"}:
            for count in range(2, max(len(e.leads) for e in group) + 1):
                if told_apart(group):
                    break
                for e in group:
                    e.named = count
    for group in alike(style != "mla"):
        if style == "mla":
            for e in group:
                e.titled = bool(e.leads)
            continue
        taken = {e.typed for e in group}
        letters = (letter for letter in "abcdefghijklmnopqrstuvwxyz" if letter not in taken)
        for e in sorted((e for e in group if not e.typed), key=lambda e: e.sort_key(style)[-1]):
            e.suffix = next(letters, "")


CLOCK = r"\d{1,2}(?::\d{2}){1,2}"
LOCATOR_PARA = re.compile(r"^(?:para(?:graph)?s?|pars?|¶+)\.?\s*(.+)$", re.I)
LOCATOR_SEC = re.compile(r"^(?:sec(?:tion)?s?|§+)\.?\s*(.+)$", re.I)
LOCATOR_TIME = re.compile(rf"^(?:at\s+)?({CLOCK})(?:\s*[-–—]\s*({CLOCK}))?$", re.I)
LOCATOR_SPLIT = re.compile(rf",\s*(?=(?:para|par|¶|sec|§|pp?\.|page|at\s|{CLOCK}))", re.I)


def clock_text(value, style):
    parts = [int(part) for part in value.split(":")]
    if style == "mla":
        parts = [0] * (3 - len(parts)) + parts
        return ":".join(f"{part:02d}" for part in parts)
    return ":".join([str(parts[0])] + [f"{part:02d}" for part in parts[1:]])


def one_locator(text, style):
    text = text.strip()
    match = LOCATOR_TIME.match(text)
    if match:
        return "–".join(clock_text(value, style) for value in match.groups() if value)
    match = LOCATOR_PARA.match(text)
    if match:
        value = spans(match.group(1))
        many = bool(re.search(r"[–,]", value))
        word = ("pars." if many else "par.") if style == "mla" else ("paras." if many else "para.")
        return f"{word} {value}"
    match = LOCATOR_SEC.match(text)
    if match:
        value = spans(match.group(1))
        many = bool(re.search(r"[–,]", value))
        if style == "apa":
            return f"Section {value}" if re.fullmatch(r"[\dA-Z.–, ]+", value) else f"{value} section"
        if style == "harvard":
            return f"section{'s' if many else ''} {value}"
        if style == "ieee":
            return f"Sec{'s' if many else ''}. {value}"
        return f"sec{'s' if many else ''}. {value}"
    if style in {"mla", "chicago"}:
        text = re.sub(r"^(?:pp?\.|pages?)\s*", "", text, flags=re.I)
    else:
        text = re.sub(r"^pages?\s+", "", text, flags=re.I)
    if re.fullmatch(r"[\d\-–]+", text):
        plain = spans(text)
        if style in {"mla", "chicago"}:
            return plain
        return ("pp. " if "–" in plain else "p. ") + plain
    return text


def locator_text(text, style):
    text = text.strip()
    if not text:
        return ""
    return ", ".join(one_locator(part, style) for part in LOCATOR_SPLIT.split(text) if part.strip())


def cite_group(items, entries, style, order, narrative=False):
    if style == "ieee":
        numbers = sorted((order[key], f"{order[key]}" + (f", {loc}" if (loc := locator_text(locator, style)) else "")) for key, _, locator in items)
        pieces = ", ".join(f"[{text}]" for _, text in numbers)
        if len(numbers) >= 3 and all(isinstance(n, int) for n, _ in numbers) and all(b[0] - a[0] == 1 for a, b in zip(numbers, numbers[1:])) and all("," not in t for _, t in numbers):
            return f"[{numbers[0][1]}]–[{numbers[-1][1]}]"
        return pieces
    alone = narrative and len(items) == 1
    parts = []
    for key, suppress, locator in items:
        e = entries[key]
        loc = locator_text(locator, style)
        who = author_text(e, style, alone)
        year = year_text(e, style)
        if style == "mla":
            title = title_html(e, style, text=short_title(e.get("title"))) if e.titled else ""
            if alone:
                return who + (f" ({sentences(title, loc)})" if title or loc else "")
            if suppress and (title or loc):
                parts.append(sentences(title, loc))
            else:
                parts.append(sentences(comma_after(who) if title else who, title, loc))
            continue
        if alone:
            return f"{who} ({phrases(year, loc)})"
        lead = who if style == "chicago" else comma_after(who)
        parts.append((fold(re.sub(r"<[^>]+>", "", who)), e.year, e.suffix, "" if suppress else lead, phrases(year, loc), bool(loc)))
    if style == "mla":
        return "(" + "; ".join(parts) + ")"
    out, before = [], None
    for row in sorted(parts, key=lambda row: row[:3]):
        if before and row[3] and row[3] == before[3] and not row[5] and not before[5]:
            out[-1] += f", {row[4]}"
        else:
            out.append(sentences(row[3], row[4]))
        before = row
    return f"({'; '.join(out)})"


CREDITS = ("by", "adapted", "data", "courtesy", "photo")
FORM_KINDS = ("full", "title", *CREDITS, "sentence")
FORM_TOKEN = re.compile(r'prefix="([^"{}\n\x00]*)"|([a-z]+)')
LEADS = {"by": "By", "adapted": "Adapted from", "data": "Data from", "courtesy": "Courtesy of", "photo": "Photo:"}
IMAGE_SITES = (
    (re.compile(r"wikimedia|commons\.wiki", re.I), "Wikimedia Commons"),
    (re.compile(r"flickr", re.I), "Flickr"),
    (re.compile(r"unsplash", re.I), "Unsplash"),
    (re.compile(r"pexels", re.I), "Pexels"),
    (re.compile(r"pixabay", re.I), "Pixabay"),
    (re.compile(r"openverse", re.I), "Openverse"),
    (re.compile(r"getty\s?images", re.I), "Getty Images"),
    (re.compile(r"shutterstock", re.I), "Shutterstock"),
    (re.compile(r"alamy", re.I), "Alamy"),
    (re.compile(r"istock", re.I), "iStock"),
)


def read_form(text):
    words, prefix = set(), None
    for lead, word in FORM_TOKEN.findall(text or ""):
        if word:
            words.add(word)
        else:
            prefix = lead.strip()
    kind = next((name for name in FORM_KINDS if name in words), "")
    if not kind and "link" in words:
        kind = "link"
    if not kind and prefix is not None:
        kind = "prefix"
    return {"kind": kind, "unlisted": "unlisted" in words, "prefix": prefix, "link": "link" in words and kind != "link"}


def inline_form(form):
    return bool(form) and form["kind"] not in {"", "sentence"}


def image_site(e):
    for value in (e.container(), e.get("publisher"), e.get("url")):
        for pattern, name in IMAGE_SITES:
            if value and pattern.search(value):
                return name
    return ""


def credit_names(e, style):
    out = natural(e.leads, style)
    return f"{out[0]} et al." if len(out) >= 3 else " and ".join(out)


def credit_who(e, style):
    return credit_names(e, style) or image_site(e) or clean(e.container()) or clean(e.get("publisher")) or title_html(e, style)


def linked(text):
    def swap(match):
        url, trail = match.group(0), ""
        while url and url[-1] in ".,;:)]":
            url, trail = url[:-1], url[-1] + trail
        return f'<a class="url" href="{url.replace(chr(34), "%22")}">{url}</a>{trail}'

    return re.sub(r"https?://[^\s<]+", swap, text)


LOCATED = {"brackets", "sentence", "year", "adapted", "data"}


def apa_title(text):
    out, start = [], True
    for word in str(text or "").split(" "):
        bits = []
        for k, bit in enumerate(word.split("-")):
            core = re.sub(r"[^\w']", "", bit).lower()
            if (start and k == 0) or core not in MINOR_WORDS:
                bit = re.sub(r"^([^\w]*)([a-z])(?![\w']*[A-Z])", lambda m: m.group(1) + m.group(2).upper(), bit)
            bits.append(bit)
        out.append("-".join(bits))
        if word:
            start = bool(re.search(r"[:?!\u2014\u2013]$", word))
    return " ".join(out)


def title_html(e, style, link=False, text=""):
    raw = text or e.get("title") or e.key
    shown = rich(apa_title(raw) if style == "apa" else raw)
    if e.type in ({"article", "chapter", "newspaper"} if style in {"apa", "harvard"} else QUOTED):
        shown = quoted(shown, "", "‘’" if style == "harvard" else "“”")
    else:
        shown = italic(shown)
    url = e.link()
    if link and url:
        return f'<a class="url" href="{clean(url).replace(chr(34), "%22")}">{shown}</a>'
    return shown


def link_html(e, style):
    url = e.link()
    if not url:
        return title_html(e, style)
    return linked(clean(url))


def with_locator(text, locator):
    loc = locator_text(locator or "", "apa")
    return re.sub(r"\.?$", f", {loc}.", text, count=1) if loc else text


def apa_credit(e, locator=""):
    title = rich(apa_title(e.get("title") or e.key))
    loc = locator_text(locator or "", "apa")
    names = credit_names(e, "apa")
    rest = [f"by {names}"] if names else []
    rest.append(e.year or "n.d.")
    if e.type == "article":
        volume = f", <em>{clean(e.get('volume'))}</em>" if e.get("volume") else ""
        issue = f"({clean(e.get('issue'))})" if e.get("issue") else ""
        pages = f", {loc}" if loc else f", {spans(clean(e.get('pages')))}" if e.get("pages") else ""
        rest.append(f"<em>{clean(e.container())}</em>{volume}{issue}{pages}" if e.container() else loc)
    elif e.type == "chapter":
        book = f"<em>{clean(e.get('book', 'container'))}</em>" if e.get("book", "container") else ""
        rest.append(f"{book} ({loc})".strip() if loc else book)
    else:
        rest.append(clean(e.get("publisher") or e.container()))
    tail = ", ".join(part for part in rest if part)
    page = f" ({loc})" if loc and e.type not in {"article", "chapter"} else ""
    if e.type in {"article", "chapter", "newspaper"}:
        head = f"“{title}”{page}, " if page else f"“{title},” "
    else:
        head = f"<em>{title}</em>{page}, "
    link = e.link()
    return linked(f"{head}{tail}" + (f" ({clean(link)})" if link else "") + ".")


def credit_reference(e, style, number=0, locator="", entries=None):
    if style == "ieee":
        if number:
            loc = locator_text(locator or "", style)
            return f"[{number}" + (f", {loc}" if loc else "") + "]"
        return with_locator(linked(ieee_reference(e)), locator)
    if style == "apa":
        return apa_credit(e, locator)
    if style == "chicago-notes":
        return linked(chicago_note(e, locator or "", True))
    if number and style in {"harvard", "chicago", "mla"}:
        pool = dict(entries or {})
        pool[e.key] = e
        items, order = [(e.key, False, locator or "")], {e.key: number}
        if style == "harvard":
            return cite_group(items, pool, style, order, True)
        return cite_group(items, pool, style, order)[1:-1]
    return with_locator(linked(REFERENCE[style](e)), locator)


def form_lead(form):
    return LEADS.get(form["kind"], "") if form["prefix"] is None else form["prefix"]


def form_body(e, form, style, number=0, locator="", entries=None):
    kind = form["kind"]
    if kind == "full":
        return linked(REFERENCE[style](e))
    if kind == "title":
        return title_html(e, style, form["link"])
    if kind == "link":
        return link_html(e, style)
    if kind in {"adapted", "data"}:
        return credit_reference(e, style, number, locator, entries)
    if kind == "courtesy":
        return clean(e.get("publisher")) or clean(e.container()) or credit_names(e, style) or image_site(e) or title_html(e, style)
    names = credit_names(e, style)
    site = image_site(e)
    licence = clean(e.get("licence", "license"))
    return credit_who(e, style) + (f", {licence}" if licence else "") + (f", via {site}" if names and site else "")


def form_html(e, form, style, number=0, locator="", entries=None):
    lead = form_lead(form)
    body = form_body(e, form, style, number, locator, entries)
    return f"{lead} {body}" if lead else body


def form_samples(e, style, number, entries=None):
    pool = dict(entries or {})
    pool[e.key] = e
    order = {e.key: number}
    out = {
        "brackets": cite_group([(e.key, False, "")], pool, style, order),
        "sentence": cite_group([(e.key, False, "")], pool, style, order, True),
        "year": cite_group([(e.key, True, "")], pool, style, order),
    }
    for kind in ("full", "title", "link", *CREDITS):
        out[kind] = form_html(e, read_form(kind), style, number, "", pool)
    for kind in ("adapted", "data"):
        out[f"{kind}Alone"] = form_html(e, read_form(kind), style, 0, "", pool)
    out["titleLink"] = form_html(e, read_form("title link"), style, number, "", pool)
    out["who"] = form_html(e, read_form('prefix=""'), style, number, "", pool)
    out["site"] = image_site(e)
    out["url"] = e.link()
    out["listed"] = bool(e.number)
    out["place"] = e.place
    return out


def load_sources(path, report, where):
    text = read_text(path)
    suffix = Path(path).suffix.lower()
    if suffix == ".json":
        return load_json(text, report, where)
    if suffix in {".bib", ".bibtex"}:
        return load_bibtex(text)
    return parse_blocks(text, report, where)


def parse_blocks(text, report, where):
    entries = {}
    for chunk in re.split(r"\n\s*\n|\n(?=[ \t]*@[A-Za-z][\w:.-]*[ \t]*:?[ \t]*(?:\n|$))", text.strip()):
        lines = [ln.rstrip() for ln in chunk.splitlines() if ln.strip() and not ln.strip().startswith(("%%", "//"))]
        if not lines:
            continue
        head = lines[0].strip()
        match = re.match(r"^@?([A-Za-z][\w:.-]*)\s*:?\s*$", head)
        if not match:
            report.error(where, f"each source starts with its key on its own line, e.g. @smith2020 (found '{head[:40]}')")
            continue
        fields = {}
        for ln in lines[1:]:
            pair = re.match(r"^\s*([A-Za-z]+)\s*:\s*(.*)$", ln)
            if not pair:
                if fields:
                    last = list(fields)[-1]
                    fields[last] += " " + ln.strip()
                continue
            name = pair.group(1).lower()
            if name not in FIELDS:
                near = [f for f in FIELDS if f.startswith(name[:3])]
                report.warn(where, f"unknown source field '{name}' in {match.group(1)}" + (f" (did you mean '{near[0]}'?)" if near else ""))
            fields[name] = pair.group(2).strip()
        entries[match.group(1)] = Entry(match.group(1), fields)
    return entries


BIB_TYPES = {
    "booklet": "book", "manual": "report", "techreport": "report", "inbook": "chapter", "incollection": "chapter", "inproceedings": "chapter", "conference": "chapter", "phdthesis": "thesis",
    "mastersthesis": "thesis", "online": "website", "electronic": "website", "www": "website", "misc": "website", "movie": "video", "artwork": "image",
}
BIB_FIELDS = {
    "journaltitle": "container", "journal": "container", "booktitle": "container", "website": "container", "address": "city", "location": "city", "institution": "school", "number": "issue",
    "urldate": "accessed", "organization": "publisher",
}
ACCENTS = {"`": "\u0300", "'": "\u0301", "^": "\u0302", "~": "\u0303", '"': "\u0308", "=": "\u0304", ".": "\u0307", "u": "\u0306", "v": "\u030c", "H": "\u030b", "c": "\u0327", "k": "\u0328", "r": "\u030a"}
TEX_LETTERS = {"ss": "ß", "o": "ø", "O": "Ø", "l": "ł", "L": "Ł", "ae": "æ", "AE": "Æ", "oe": "œ", "OE": "Œ", "aa": "å", "AA": "Å", "i": "i", "j": "j"}


def tex_plain(text):
    text = re.sub(r"\\([`'^~\"=.])\s*\{?\\?([A-Za-z])\}?", lambda m: m.group(2) + ACCENTS[m.group(1)], text)
    text = re.sub(r"\\([uvHckr])(?:\s+|\s*\{)([A-Za-z])\}?", lambda m: m.group(2) + ACCENTS[m.group(1)], text)
    text = re.sub(r"\\(ss|ae|AE|oe|OE|aa|AA|o|O|l|L|i|j)\b\s*(?:\{\})?", lambda m: TEX_LETTERS[m.group(1)], text)
    text = re.sub(r"\\(?:emph|textit|textbf|textsc|url|href)\s*", "", text)
    text = re.sub(r"\\([&%$#_{}])", r"\1", text)
    text = re.sub(r"[{}]", "", re.sub(r"---?", "–", text).replace("~", " "))
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def braced(text, at, quote=False):
    depth, start = 0, at
    while at < len(text):
        if text[at] == "\\":
            at += 1
        elif text[at] == "{":
            depth += 1
        elif text[at] == "}" and (depth or not quote):
            if not depth:
                break
            depth -= 1
        elif quote and text[at] == '"' and not depth:
            break
        at += 1
    return text[start:at], at + 1


def bib_fields(body):
    fields, at = {}, 0
    while match := re.compile(r"([A-Za-z][\w-]*)\s*=\s*").search(body, at):
        at = match.end()
        if body[at : at + 1] in {"{", '"'}:
            value, at = braced(body, at + 1, body[at] == '"')
        else:
            value = re.match(r"[^,\n]*", body[at:]).group(0)
            at += len(value)
        fields[match.group(1).lower()] = value.strip()
    return fields


def bib_people(value):
    people, depth, piece = [], 0, ""
    for part in re.split(r"(\s+and\s+|[{}])", value, flags=re.I):
        depth += {"{": 1, "}": -1}.get(part, 0)
        if not depth and part.strip().lower() == "and":
            people.append(piece)
            piece = ""
        else:
            piece += part
    people = [person.strip() for person in [*people, piece] if person.strip() and person.strip().lower() != "others"]
    return "; ".join("{" + tex_plain(person) + "}" if re.fullmatch(r"\{.*\}", person) else tex_plain(person) for person in people)


def load_bibtex(text):
    entries, at = {}, 0
    while match := re.compile(r"@([A-Za-z]+)\s*[{(]\s*([^,\s{}()]*)\s*,").search(text, at):
        body, at = braced(text, match.end())
        kind, key = match.group(1).lower(), match.group(2)
        if kind in {"comment", "string", "preamble"} or not key:
            continue
        raw = bib_fields(body)
        fields = {"type": BIB_TYPES.get(kind, kind)}
        for name, value in raw.items():
            name = BIB_FIELDS.get(name, name)
            shown = bib_people(value) if name in {"author", "editor", "translator"} else value if name in {"url", "doi"} else tex_plain(value)
            if shown and not fields.get(name):
                fields[name] = shown
        if raw.get("subtitle"):
            fields["title"] = f"{fields.get('title', '')}: {tex_plain(raw['subtitle'])}"
        if fields["type"] == "report":
            fields.setdefault("publisher", fields.get("school", ""))
            fields.setdefault("number", fields.pop("issue", ""))
        if fields["type"] == "thesis":
            fields.setdefault("degree", "Master" if "master" in kind else "PhD")
        entries[key] = Entry(key, fields)
    return entries


JSON_TYPES = {
    "article-journal": "article", "article-magazine": "article", "article-newspaper": "newspaper", "webpage": "website", "post-weblog": "website", "post": "social",
    "paper-conference": "chapter", "entry": "chapter", "entry-encyclopedia": "chapter", "entry-dictionary": "chapter", "motion_picture": "video", "broadcast": "video", "graphic": "image",
    "figure": "image", "speech": "lecture",
}
JSON_FIELDS = {
    "title": "title", "container-title": "container", "publisher": "publisher", "volume": "volume", "issue": "issue", "page": "pages", "DOI": "doi", "URL": "url", "publisher-place": "city",
    "edition": "edition", "genre": "degree", "version": "version",
}


def json_people(people):
    out = []
    for person in people or []:
        family = " ".join(part for part in (person.get("dropping-particle"), person.get("non-dropping-particle"), person.get("family")) if part)
        out.append("{" + person["literal"] + "}" if person.get("literal") else ", ".join(part for part in (family, person.get("given"), person.get("suffix")) if part))
    return "; ".join(part for part in out if part)


def json_date(value):
    parts = ((value or {}).get("date-parts") or [[]])[0]
    if parts and parts[0]:
        return "-".join([str(parts[0])] + [f"{int(part):02d}" for part in parts[1:3] if str(part).isdigit()])
    return str((value or {}).get("raw") or (value or {}).get("literal") or "")


def load_json(text, report, where):
    data = json.loads(text)
    entries = {}
    for item in data if isinstance(data, list) else data.get("items", []):
        key = str(item.get("citation-key") or item.get("id") or f"item{len(entries) + 1}")
        kind = item.get("type", "book")
        fields = {name: item.get(source) or "" for source, name in JSON_FIELDS.items()}
        fields.update(type=JSON_TYPES.get(kind, kind), date=json_date(item.get("issued")), accessed=json_date(item.get("accessed")))
        fields.update({name: json_people(item.get(name)) for name in ("author", "editor", "translator", "interviewer")})
        if fields["type"] == "thesis":
            fields["school"] = fields["publisher"]
        entries[key] = Entry(key, fields)
    return entries
