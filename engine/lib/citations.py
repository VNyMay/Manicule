import html
import json
import re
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
    def __init__(self, family="", given="", org=""):
        self.family, self.given, self.org = family, given, org

    def initials(self, dots=True):
        parts = [p for p in re.split(r"[\s]+", self.given) if p]
        out = []
        for part in parts:
            pieces = part.split("-")
            out.append("-".join(f"{p[0].upper()}." if dots else p[0].upper() for p in pieces if p))
        return " ".join(out) if dots else "".join(out)

    def key(self):
        return (self.org or self.family).lower()


ORG_WORDS = re.compile(
    r"\b(embassy|commission|ministry|office|department|council|committee|agency|organi[sz]ation|university|institute|"
    r"bank|government|association|society|union|nations|foundation|bureau|board|parliament|court|museum|library|"
    r"archives?|company|ltd|inc|corporation|party|league|assembly|congress|senate|service|authority|centre|center|"
    r"trust|fund|network|programme|program|press|news|times|school|college|academy|reich|republic|kingdom|state|"
    r"administration|secretariat|delegation|conference|tribunal|group)\b",
    re.I,
)


def looks_like_org(chunk):
    words = chunk.split()
    return bool(ORG_WORDS.search(chunk)) or (len(words) == 1 and chunk.isupper() and len(chunk) > 1)


def parse_names(text):
    if not text.strip():
        return []
    chunks = [c.strip() for c in (text.split(";") if ";" in text else re.split(r"\s+and\s+", text)) if c.strip()]
    names = []
    for chunk in chunks:
        if chunk.startswith("{") and chunk.endswith("}"):
            names.append(Name(org=chunk[1:-1].strip()))
        elif chunk.lower().startswith("org:"):
            names.append(Name(org=chunk[4:].strip()))
        elif "," in chunk:
            family, given = [p.strip() for p in chunk.split(",", 1)]
            names.append(Name(family, given))
        else:
            parts = chunk.split()
            names.append(Name(parts[-1], " ".join(parts[:-1])) if len(parts) > 1 and not looks_like_org(chunk) else Name(org=chunk))
    return names


def clean(text):
    return html.escape(str(text).strip(), quote=False)


def rich(text):
    return re.sub(r"\*(.+?)\*", r"<em>\1</em>", clean(text))


def end(text):
    text = text.strip()
    last = re.sub(r"<[^>]+>", "", text)[-1:]
    return text if last in {".", "?", "!"} else text + "."


def spans(pages):
    return re.sub(r"\s*[-–—]+\s*", "–", pages.strip())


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
        return clean(raw) if raw else ("Thesis" if family in {"apa", "harvard", "ieee"} else "Thesis")
    return DEGREES[kind].get(family, DEGREES[kind]["apa"])


def interviewer_text(e, style):
    people = parse_names(e.get("interviewer"))
    if not people:
        return ""
    if style in {"apa", "harvard", "ieee"}:
        out = [clean(n.org) if n.org else clean(f"{n.initials()} {n.family}".strip()) for n in people]
    else:
        out = [clean(n.org) if n.org else clean(f"{n.given} {n.family}".strip()) for n in people]
    return out[0] if len(out) == 1 else ", ".join(out[:-1]) + " and " + out[-1]


class Entry:
    def __init__(self, key, fields):
        self.key = key
        self.f = {k: str(v).strip() for k, v in fields.items() if str(v).strip()}
        kind = self.f.get("type", "book").lower()
        self.type = TYPE_NAMES.get(kind, "other")
        self.authors = parse_names(self.f.get("author", ""))
        self.editors = parse_names(self.f.get("editor", ""))
        date = self.f.get("date", "")
        match = re.match(r"(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?", date)
        self.year = self.f.get("year") or (match.group(1) if match else "")
        month = self.f.get("month", "")
        names = [m[:3].lower() for m in MONTHS]
        if month.isdigit():
            self.month = int(month)
        elif month[:3].lower() in names:
            self.month = names.index(month[:3].lower()) + 1
        else:
            self.month = int(match.group(2)) if match and match.group(2) else 0
        day = self.f.get("day", "")
        self.day = int(day) if day.isdigit() else (int(match.group(3)) if match and match.group(3) else 0)
        self.suffix = ""
        self.number = 0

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

    def sort_key(self):
        who = self.authors[0].key() if self.authors else self.get("title").lower()
        return (who, self.year, self.get("title").lower())


def date_apa(entry, full):
    if not entry.year:
        return "n.d."
    if full and entry.month:
        return f"{entry.year}, {MONTHS[entry.month - 1]}" + (f" {entry.day}" if entry.day else "")
    return entry.year + entry.suffix


def date_mla(entry):
    parts = []
    if entry.day:
        parts.append(str(entry.day))
    if entry.month:
        parts.append(MONTHS[entry.month - 1][:3] + ("." if len(MONTHS[entry.month - 1]) > 4 and MONTHS[entry.month - 1] not in {"June", "July", "September"} else ""))
    if entry.year:
        parts.append(entry.year)
    return " ".join(parts)


def date_long(entry):
    parts = []
    if entry.day:
        parts.append(str(entry.day))
    if entry.month:
        parts.append(MONTHS[entry.month - 1])
    if entry.year:
        parts.append(entry.year)
    return " ".join(parts)


def accessed_text(entry, style):
    raw = entry.get("accessed")
    match = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", raw)
    if not match:
        return raw
    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
    if style == "mla":
        return f"{day} {MONTHS[month - 1][:3]}. {year}"
    if style == "ieee":
        return f"{MONTHS[month - 1][:3]}. {day}, {year}"
    if style == "apa":
        return f"{MONTHS[month - 1]} {day}, {year}"
    return f"{day} {MONTHS[month - 1]} {year}"


def apa_names(names):
    out = []
    for n in names[:20] if len(names) <= 20 else names[:19]:
        out.append(clean(n.org) if n.org else f"{clean(n.family)}, {clean(n.initials())}".strip(", "))
    if len(names) > 20:
        return ", ".join(out) + ", . . . " + (clean(names[-1].family) + ", " + clean(names[-1].initials()))
    if len(out) <= 1:
        return "".join(out)
    return ", ".join(out[:-1]) + ", & " + out[-1]


def apa_reference(e):
    who = apa_names(e.authors)
    date = f"({date_apa(e, e.type in {'website', 'newspaper', 'social', 'video', 'interview'})})"
    title = e.get("title")
    link = e.link()
    tail = f" {clean(link)}" if link else ""
    rest = ""
    if e.type in {"article", "newspaper"}:
        volume = f", <em>{clean(e.get('volume'))}</em>" if e.get("volume") else ""
        issue = f"({clean(e.get('issue'))})" if e.get("issue") else ""
        pages = f", {spans(clean(e.get('pages')))}" if e.get("pages") else ""
        head = end(rich(title))
        rest = f"<em>{clean(e.container())}</em>{volume}{issue}{pages}."
    elif e.type == "chapter":
        eds = ", ".join(f"{n.initials()} {n.family}" for n in e.editors)
        label = f"{eds} (Ed{'s' if len(e.editors) > 1 else ''}.), " if eds else ""
        pages = f" (pp. {spans(clean(e.get('pages')))})" if e.get("pages") else ""
        head = end(rich(title))
        rest = f"In {clean(label.rstrip())} <em>{clean(e.get('book', 'container'))}</em>{pages}." + (f" {end(clean(e.get('publisher')))}" if e.get("publisher") else "")
    elif e.type == "website":
        site = e.container()
        same = site and e.authors and site.lower() == (e.authors[0].org or "").lower()
        head = end(f"<em>{rich(title)}</em>")
        rest = end(clean(site)) if site and not same else ""
        if not e.year and e.get("accessed") and link:
            tail = f" Retrieved {clean(accessed_text(e, 'apa'))}, from {clean(link)}"
    elif e.type == "thesis":
        school = f", {clean(e.get('school'))}" if e.get("school") else ""
        head = f"<em>{rich(title)}</em> [{degree_text(e, 'apa')}{school}]."
        rest = end(clean(e.get("publisher"))) if e.get("publisher") else ""
    elif e.type in {"video", "ai", "dataset", "image", "lecture", "interview", "social"}:
        label = {"video": "Video", "ai": "Large language model", "dataset": "Data set", "image": "Image", "lecture": "Lecture", "interview": "Interview", "social": "Post"}[e.type]
        if e.type == "interview" and e.get("interviewer"):
            label = f"Interview by {interviewer_text(e, 'apa')}"
        version = f" ({clean(e.get('version'))})" if e.get("version") else ""
        head = f"<em>{rich(title)}</em>{version} [{label}]."
        site = e.container() or e.get("publisher")
        rest = end(clean(site)) if site else ""
    else:
        edition = f" ({clean(e.get('edition'))} ed.)" if e.get("edition") else ""
        number = f" ({clean(e.get('number'))})" if e.get("number") else ""
        head = f"<em>{rich(title)}</em>{edition}{number}."
        rest = end(clean(e.get("publisher"))) if e.get("publisher") else ""
    middle = f"{head} {rest}".strip()
    if who:
        return f"{end(who)} {date}. {middle}{tail}".replace("..", ".")
    return f"{head} {date}. {rest}{tail}".replace("..", ".").replace(" .", ".")


def mla_names(names):
    if not names:
        return ""
    first = names[0]
    lead = clean(first.org) if first.org else f"{clean(first.family)}, {clean(first.given)}".strip(", ")
    if len(names) == 1:
        return lead
    if len(names) == 2:
        second = names[1]
        return f"{lead}, and {clean(second.org) if second.org else clean((second.given + ' ' + second.family).strip())}"
    return f"{lead}, et al"


def mla_reference(e):
    who = mla_names(e.authors)
    title = e.get("title")
    link = e.link()
    parts = []
    if e.type in {"article", "newspaper"}:
        parts.append(f"“{rich(title)}.”")
        bits = [f"<em>{clean(e.container())}</em>"]
        if e.get("volume"):
            bits.append(f"vol. {clean(e.get('volume'))}")
        if e.get("issue"):
            bits.append(f"no. {clean(e.get('issue'))}")
        when = date_mla(e)
        if when:
            bits.append(when)
        if e.get("pages"):
            bits.append(f"pp. {spans(clean(e.get('pages')))}")
        if link:
            bits.append(clean(link))
        parts.append(", ".join(bits) + ".")
    elif e.type in {"website", "video", "social", "ai", "image", "lecture", "interview", "dataset"}:
        parts.append(f"“{rich(title)}.”")
        if e.type == "interview":
            by = interviewer_text(e, "mla")
            parts.append(f"Interview by {by}." if by else "Interview.")
        bits = []
        if e.container():
            bits.append(f"<em>{clean(e.container())}</em>")
        if e.get("publisher") and e.get("publisher") != e.container():
            bits.append(clean(e.get("publisher")))
        when = date_mla(e)
        if when:
            bits.append(when)
        if link:
            bits.append(clean(link))
        parts.append((", ".join(bits) + ".") if bits else "")
        if e.get("accessed"):
            parts.append(f"Accessed {clean(accessed_text(e, 'mla'))}.")
    elif e.type == "chapter":
        parts.append(f"“{rich(title)}.”")
        bits = [f"<em>{clean(e.get('book', 'container'))}</em>"]
        if e.editors:
            bits.append("edited by " + " and ".join(f"{n.given} {n.family}".strip() for n in e.editors))
        if e.get("publisher"):
            bits.append(clean(e.get("publisher")))
        if e.year:
            bits.append(e.year)
        if e.get("pages"):
            bits.append(f"pp. {spans(clean(e.get('pages')))}")
        parts.append(", ".join(bits) + ".")
    elif e.type == "thesis":
        parts.append(f"<em>{rich(title)}</em>.")
        if e.year:
            parts.append(f"{e.year}.")
        bits = [clean(e.get("school")) if e.get("school") else "", degree_text(e, "mla")]
        parts.append(", ".join(bit for bit in bits if bit) + ".")
        if link:
            parts.append(f"{clean(link)}.")
    else:
        parts.append(f"<em>{rich(title)}</em>.")
        bits = []
        if e.get("edition"):
            bits.append(f"{clean(e.get('edition'))} ed.")
        if e.get("publisher"):
            bits.append(clean(e.get("publisher")))
        if e.year:
            bits.append(e.year)
        if link:
            bits.append(clean(link))
        parts.append((", ".join(bits) + ".") if bits else "")
    lead = f"{end(who)} " if who else ""
    if not who and e.type in {"article", "newspaper", "website"}:
        lead = ""
    return (lead + " ".join(p for p in parts if p)).replace("..", ".").strip()


def harvard_names(names):
    out = [clean(n.org) if n.org else f"{clean(n.family)}, {clean(n.initials())}".strip(", ") for n in names]
    if len(out) > 3:
        return out[0] + " et al."
    if len(out) <= 1:
        return "".join(out)
    return ", ".join(out[:-1]) + " and " + out[-1]


def harvard_reference(e):
    who = harvard_names(e.authors) or clean(e.get("title"))
    year = f"({e.year or 'no date'}{e.suffix})"
    title = e.get("title")
    link = e.link()
    available = ""
    if link:
        available = f" Available at: {clean(link)}" + (f" (Accessed: {clean(accessed_text(e, 'harvard'))})" if e.get("accessed") else "") + "."
    if e.type == "article":
        volume = f", {clean(e.get('volume'))}" if e.get("volume") else ""
        issue = f"({clean(e.get('issue'))})" if e.get("issue") else ""
        pages = f", pp. {spans(clean(e.get('pages')))}" if e.get("pages") else ""
        body = f"‘{rich(title)}’, <em>{clean(e.container())}</em>{volume}{issue}{pages}."
    elif e.type == "chapter":
        eds = " and ".join(f"{n.initials()} {n.family}" for n in e.editors)
        pages = f", pp. {spans(clean(e.get('pages')))}" if e.get("pages") else ""
        place = f" {clean(e.get('city'))}:" if e.get("city") else ""
        body = f"‘{rich(title)}’, in {clean(eds)} (ed{'s' if len(e.editors) > 1 else ''}.) <em>{clean(e.get('book', 'container'))}</em>.{place} {clean(e.get('publisher'))}{pages}."
    elif e.type == "interview":
        by = interviewer_text(e, "harvard")
        body = f"‘{rich(title)}’. Interview{f' by {by}' if by else ''}." + (f" <em>{clean(e.container())}</em>." if e.container() else "")
    elif e.type in {"website", "video", "ai", "dataset", "image", "social", "lecture", "newspaper"}:
        body = f"<em>{rich(title)}</em>." + (f" {end(clean(e.container()))}" if e.container() else "")
    elif e.type == "thesis":
        body = f"<em>{rich(title)}</em>. {degree_text(e, 'harvard')}." + (f" {end(clean(e.get('school')))}" if e.get("school") else "")
    else:
        edition = f" {clean(e.get('edition'))} edn." if e.get("edition") else ""
        place = f"{clean(e.get('city'))}: " if e.get("city") else ""
        body = f"<em>{rich(title)}</em>.{edition} {place}{clean(e.get('publisher'))}."
    lead = f"{who} " if e.authors else f"<em>{rich(title)}</em> "
    if not e.authors:
        body = body.replace(f"<em>{rich(title)}</em>.", "", 1).replace(f"‘{rich(title)}’.", "", 1).strip()
    return f"{lead}{year} {body}{available}".replace("..", ".").replace(" .", ".").strip()


def chicago_names(names):
    if not names:
        return ""
    if len(names) > 10:
        names = names[:7]
    out = []
    for i, n in enumerate(names):
        if n.org:
            out.append(clean(n.org))
        elif i == 0:
            out.append(f"{clean(n.family)}, {clean(n.given)}".strip(", "))
        else:
            out.append(clean(f"{n.given} {n.family}".strip()))
    if len(out) == 1:
        return out[0]
    return ", ".join(out[:-1]) + ", and " + out[-1]


def chicago_reference(e):
    who = chicago_names(e.authors)
    year = (e.year or "n.d.") + e.suffix
    title = e.get("title")
    link = e.link()
    tail = f" {clean(link)}." if link else ""
    if e.type == "article":
        volume = f" {clean(e.get('volume'))}" if e.get("volume") else ""
        issue = f" ({clean(e.get('issue'))})" if e.get("issue") else ""
        pages = f": {spans(clean(e.get('pages')))}" if e.get("pages") else ""
        body = f"“{rich(title)}.” <em>{clean(e.container())}</em>{volume}{issue}{pages}."
    elif e.type == "chapter":
        eds = " and ".join(f"{n.given} {n.family}" for n in e.editors)
        pages = f", {spans(clean(e.get('pages')))}" if e.get("pages") else ""
        place = f" {clean(e.get('city'))}:" if e.get("city") else ""
        body = f"“{rich(title)}.” In <em>{clean(e.get('book', 'container'))}</em>, edited by {clean(eds)}{pages}.{place} {clean(e.get('publisher'))}."
    elif e.type in {"website", "video", "ai", "dataset", "image", "social", "lecture", "interview", "newspaper"}:
        when = date_long(e)
        by = interviewer_text(e, "chicago") if e.type == "interview" else ""
        asked = f"Interview by {by}. " if by else "Interview. " if e.type == "interview" else ""
        body = f"“{rich(title)}.” {asked}" + (f"{clean(e.container())}. " if e.container() else "") + (f"{when}." if when else "")
    elif e.type == "thesis":
        school = f", {clean(e.get('school'))}" if e.get("school") else ""
        body = f"“{rich(title)}.” {degree_text(e, 'chicago')}{school}."
    else:
        place = f"{clean(e.get('city'))}: " if e.get("city") else ""
        body = f"<em>{rich(title)}</em>. {place}{clean(e.get('publisher'))}."
    lead = f"{end(who)} " if who else ""
    return f"{lead}{year}. {body}{tail}".replace("..", ".").replace(" .", ".").strip()


def ieee_names(names):
    out = [clean(n.org) if n.org else f"{clean(n.initials())} {clean(n.family)}".strip() for n in names]
    if len(out) > 6:
        return out[0] + " et al."
    if len(out) <= 1:
        return "".join(out)
    if len(out) == 2:
        return " and ".join(out)
    return ", ".join(out[:-1]) + ", and " + out[-1]


def ieee_reference(e):
    who = ieee_names(e.authors)
    title = e.get("title")
    link = e.link()
    lead = f"{who}, " if who else ""
    if e.type == "article":
        bits = [f"<em>{clean(e.container())}</em>"]
        if e.get("volume"):
            bits.append(f"vol. {clean(e.get('volume'))}")
        if e.get("issue"):
            bits.append(f"no. {clean(e.get('issue'))}")
        if e.get("pages"):
            bits.append(f"pp. {spans(clean(e.get('pages')))}")
        if e.year:
            bits.append(e.year)
        tail = f", doi: {clean(e.get('doi'))}" if e.get("doi") else (f". [Online]. Available: {clean(link)}" if link else "")
        return f"{lead}“{rich(title)},” {', '.join(bits)}{tail}.".replace("..", ".")
    if e.type in {"website", "video", "ai", "dataset", "image", "social", "lecture", "interview", "newspaper"}:
        site = f" {clean(e.container())}." if e.container() else ""
        online = f" [Online]. Available: {clean(link)}" if link else ""
        seen = f" (accessed {clean(accessed_text(e, 'ieee'))})." if e.get("accessed") else ""
        if e.type == "interview":
            by = interviewer_text(e, "ieee")
            return f"{lead}“{rich(title)},” interview{f' by {by}' if by else ''}.{site}{online}{seen}".replace("..", ".")
        return f"{lead}“{rich(title)}.”{site}{online}{seen}".replace("..", ".")
    if e.type == "thesis":
        school = f", {clean(e.get('school'))}" if e.get("school") else ""
        year = f", {e.year}" if e.year else ""
        online = f" [Online]. Available: {clean(link)}" if link else ""
        return f"{lead}“{rich(title)},” {degree_text(e, 'ieee')}{school}{year}.{online}".replace("..", ".")
    if e.type == "chapter":
        eds = ", ".join(f"{n.initials()} {n.family}" for n in e.editors)
        place = f"{clean(e.get('city'))}: " if e.get("city") else ""
        pages = f", pp. {spans(clean(e.get('pages')))}" if e.get("pages") else ""
        return f"{lead}“{rich(title)},” in <em>{clean(e.get('book', 'container'))}</em>, {clean(eds)}, Ed{'s' if len(e.editors) > 1 else ''}. {place}{clean(e.get('publisher'))}, {e.year}{pages}.".replace("..", ".")
    place = f"{clean(e.get('city'))}: " if e.get("city") else ""
    edition = f" {clean(e.get('edition'))} ed." if e.get("edition") else ""
    return f"{lead}<em>{rich(title)}</em>.{edition} {place}{clean(e.get('publisher'))}, {e.year}.".replace("..", ".")


def note_names(names, short=False):
    if not names:
        return ""
    if short:
        out = [clean(n.org) if n.org else clean(n.family) for n in names]
        if len(out) >= 4:
            return f"{out[0]} et al."
        return out[0] if len(out) == 1 else ", ".join(out[:-1]) + (" and " if len(out) == 2 else ", and ") + out[-1]
    out = [clean(n.org) if n.org else clean(f"{n.given} {n.family}".strip()) for n in names]
    if len(out) >= 4:
        return f"{out[0]} et al."
    return out[0] if len(out) == 1 else ", ".join(out[:-1]) + (" and " if len(out) == 2 else ", and ") + out[-1]


def short_title(title):
    words = re.sub(r"[:.].*$", "", str(title or "")).split()
    if words and words[0].lower() in {"the", "a", "an"} and len(words) > 4:
        words = words[1:]
    return " ".join(words[:4])


def chicago_note(e, locator, first):
    page = locator_text(locator, "chicago") if locator else ""
    page = f", {page}" if page else ""
    title = e.get("title")
    quoted = e.type in {"article", "chapter", "website", "video", "newspaper", "social", "interview", "lecture", "image", "thesis"}
    if not first:
        who = note_names(e.authors, True)
        short = short_title(title)
        lead = f"{who}, " if who else ""
        if quoted and not page:
            closing = "" if short.endswith(("?", "!")) else "."
            return f"{lead}“{rich(short)}{closing}”"
        named = f"“{rich(short)}”" if quoted else f"<em>{rich(short)}</em>"
        stop = "" if not page and short.endswith(("?", "!")) else "."
        return f"{lead}{named}{page}{stop}"
    who = note_names(e.authors)
    lead = f"{who}, " if who else ""
    year = e.year or "n.d."
    link = e.link()
    tail = f", {clean(link)}" if link and e.type in {"website", "video", "dataset", "social", "newspaper", "ai", "interview", "thesis"} else ""
    if e.type == "article":
        volume = f" {clean(e.get('volume'))}" if e.get("volume") else ""
        issue = f", no. {clean(e.get('issue'))}" if e.get("issue") else ""
        where = f": {page[2:]}" if page else ""
        return f"{lead}“{rich(title)},” <em>{clean(e.container())}</em>{volume}{issue} ({year}){where}{tail}."
    if e.type == "chapter":
        place = f"{clean(e.get('city'))}: " if e.get("city") else ""
        return f"{lead}“{rich(title)},” in <em>{clean(e.get('book', 'container'))}</em> ({place}{clean(e.get('publisher'))}, {year}){page}."
    if e.type == "thesis":
        school = f", {clean(e.get('school'))}" if e.get("school") else ""
        return f"{lead}“{rich(title)}” ({degree_text(e, 'chicago')}{school}, {year}){page}{tail}."
    if e.type in {"website", "video", "ai", "dataset", "image", "social", "lecture", "interview", "newspaper"}:
        when = date_long(e)
        site = f", {clean(e.container())}" if e.container() else ""
        by = interviewer_text(e, "chicago") if e.type == "interview" else ""
        asked = f", interview by {by}" if by else ", interview" if e.type == "interview" else ""
        rest = f"{asked}{site}{f', {when}' if when else ''}{page}{tail}"
        if rest.startswith(","):
            mark = "" if str(title or "").rstrip().endswith(("?", "!")) else ","
            return f"{lead}“{rich(title)}{mark}”{rest[1:]}."
        return f"{lead}“{rich(title)}”{rest}."
    place = f"{clean(e.get('city'))}: " if e.get("city") else ""
    publisher = clean(e.get("publisher"))
    inside = ", ".join(part for part in (f"{place}{publisher}".strip(), year) if part)
    return f"{lead}<em>{rich(title)}</em> ({inside}){page}."


def chicago_notes_reference(e):
    who = chicago_names(e.authors)
    year = e.year or "n.d."
    title = e.get("title")
    link = e.link()
    tail = f" {clean(link)}." if link else ""
    if e.type == "article":
        volume = f" {clean(e.get('volume'))}" if e.get("volume") else ""
        issue = f", no. {clean(e.get('issue'))}" if e.get("issue") else ""
        pages = f": {spans(clean(e.get('pages')))}" if e.get("pages") else ""
        body = f"“{rich(title)}.” <em>{clean(e.container())}</em>{volume}{issue} ({year}){pages}."
    elif e.type == "chapter":
        eds = " and ".join(f"{n.given} {n.family}" for n in e.editors)
        pages = f", {spans(clean(e.get('pages')))}" if e.get("pages") else ""
        place = f" {clean(e.get('city'))}:" if e.get("city") else ""
        body = f"“{rich(title)}.” In <em>{clean(e.get('book', 'container'))}</em>, edited by {clean(eds)}{pages}.{place} {clean(e.get('publisher'))}, {year}."
    elif e.type in {"website", "video", "ai", "dataset", "image", "social", "lecture", "interview", "newspaper"}:
        when = date_long(e)
        by = interviewer_text(e, "chicago") if e.type == "interview" else ""
        asked = f"Interview by {by}. " if by else "Interview. " if e.type == "interview" else ""
        body = f"“{rich(title)}.” {asked}" + (f"{clean(e.container())}. " if e.container() else "") + (f"{when}." if when else "")
    elif e.type == "thesis":
        school = f", {clean(e.get('school'))}" if e.get("school") else ""
        body = f"“{rich(title)}.” {degree_text(e, 'chicago')}{school}, {year}."
    else:
        place = f"{clean(e.get('city'))}: " if e.get("city") else ""
        stop = "" if str(title or "").rstrip().endswith(("?", "!")) else "."
        body = f"<em>{rich(title)}</em>{stop} {place}{clean(e.get('publisher'))}, {year}."
    lead = f"{end(who)} " if who else ""
    return f"{lead}{body}{tail}".replace("..", ".").replace(" .", ".").replace(": ,", ",").replace("?.", "?").replace("!.", "!").strip()


ONLINE = {"website", "video"}
UNDATED_IEEE = {"website", "video", "ai", "dataset", "image", "social", "lecture", "interview", "newspaper"}
ACCESSED_STYLES = {"mla", "harvard", "ieee"}


def gaps(e, style):
    style = ALIASES.get(style, style)
    out = []
    if not e.authors:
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
    if e.authors:
        return f"{e.authors[0].org or e.authors[0].family} {e.year}".strip()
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


def family_list(e, short=False):
    names = e.authors
    if not names:
        title = e.get("title")
        words = title.split()
        text = " ".join(words[:4]) + ("…" if len(words) > 4 else "")
        return f"<em>{rich(text)}</em>" if e.type in {"book", "report", "thesis", "video", "ai", "dataset", "other"} else f"“{rich(text)}”"
    labels = [clean(n.org) if n.org else clean(n.family) for n in names]
    return labels


def author_text(e, style, narrative=False):
    names = family_list(e)
    if isinstance(names, str):
        return names
    count = len(names)
    joiner = " & " if style == "apa" and not narrative else " and "
    limit = 2 if style in {"apa", "mla", "harvard"} else 3
    if style == "chicago":
        limit = 3
    if count == 1:
        return names[0]
    if count == 2:
        return f"{names[0]}{joiner}{names[1]}"
    if style == "chicago" and count == 3:
        return f"{names[0]}, {names[1]}, and {names[2]}"
    return f"{names[0]} et al."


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
    parts = []
    for key, suppress, locator in items:
        e = entries[key]
        loc = locator_text(locator, style)
        if style == "ieee":
            parts.append((order[key], f"{order[key]}" + (f", {loc}" if loc else "")))
            continue
        who = author_text(e, style)
        year = (e.year or "n.d.") + e.suffix
        multiple = style == "mla" and e.authors and sum(1 for o in entries.values() if o.authors and o.authors[0].key() == e.authors[0].key() and o.number) > 1
        if style == "mla":
            title = f", <em>{rich(' '.join(e.get('title').split()[:4]))}</em>" if multiple else ""
            inner = f"{who}{title}" + (f" {loc}" if loc else "")
            parts.append((who.lower(), inner.strip()))
        elif style == "harvard":
            inner = "" if suppress else who + ", "
            inner += year + (f", {loc}" if loc else "")
            parts.append((who.lower(), inner))
        elif style == "chicago":
            inner = "" if suppress else who + " "
            inner += year + (f", {loc}" if loc else "")
            parts.append((who.lower(), inner))
        else:
            inner = "" if suppress else who + ", "
            inner += year + (f", {loc}" if loc else "")
            parts.append((who.lower(), inner))
    if style == "ieee":
        numbers = sorted(parts)
        pieces = ", ".join(f"[{text}]" for _, text in numbers)
        if len(numbers) >= 3 and all(isinstance(n, int) for n, _ in numbers) and all(b[0] - a[0] == 1 for a, b in zip(numbers, numbers[1:])) and all("," not in t for _, t in numbers):
            return f"[{numbers[0][1]}]–[{numbers[-1][1]}]"
        return pieces
    if style != "mla":
        parts.sort(key=lambda p: p[0])
    if narrative and len(items) == 1:
        e = entries[items[0][0]]
        who = author_text(e, style, True)
        year = (e.year or "n.d.") + e.suffix
        loc = locator_text(items[0][2], style)
        if style == "mla":
            return who + (f" ({loc})" if loc else "")
        if style == "chicago":
            return f"{who} ({year}" + (f", {loc}" if loc else "") + ")"
        return f"{who} ({year}" + (f", {loc}" if loc else "") + ")"
    return "(" + "; ".join(text for _, text in parts) + ")"


CREDITS = ("by", "adapted", "data", "courtesy", "photo")
FORM_KINDS = ("full", "title", *CREDITS, "sentence")
FORM_TOKEN = re.compile(r'prefix="([^"{}\n\x00]*)"|([a-z]+)')
LEADS = {"by": "By", "adapted": "Adapted from", "data": "Data from", "courtesy": "Courtesy of", "photo": "Photo:"}
QUOTED = {"article", "chapter", "newspaper", "website", "video", "social", "ai", "image", "lecture", "interview", "dataset"}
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
    def one(n):
        if n.org:
            return clean(n.org)
        if style in {"mla", "chicago", "chicago-notes"}:
            return clean(f"{n.given} {n.family}".strip())
        return clean(f"{n.initials()} {n.family}".strip())

    out = [one(n) for n in e.authors]
    if len(out) >= 3:
        return f"{out[0]} et al."
    return " and ".join(out)


def credit_who(e, style):
    return credit_names(e, style) or image_site(e) or clean(e.container()) or clean(e.get("publisher")) or title_html(e, style)


def linked(text):
    def swap(match):
        url, trail = match.group(0), ""
        while url and url[-1] in ".,;:)]":
            url, trail = url[:-1], url[-1] + trail
        return f'<a class="url" href="{url.replace(chr(34), "%22")}">{url}</a>{trail}'

    return re.sub(r"https?://[^\s<]+", swap, text)


MINOR_WORDS = {"a", "an", "and", "as", "at", "but", "by", "for", "if", "in", "nor", "of", "off", "on", "or", "per", "so", "the", "to", "up", "via", "yet"}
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


def title_html(e, style, link=False):
    raw = e.get("title") or e.key
    if style == "apa":
        title = rich(apa_title(raw))
        shown = f"“{title}”" if e.type in {"article", "chapter", "newspaper"} else f"<em>{title}</em>"
    elif style == "harvard":
        title = rich(raw)
        shown = f"‘{title}’" if e.type in {"article", "chapter"} else f"<em>{title}</em>"
    else:
        title = rich(raw)
        shown = f"“{title}”" if e.type in QUOTED else f"<em>{title}</em>"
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
    out["listed"] = bool(getattr(e, "number", 0))
    return out


def assign_suffixes(cited):
    groups = {}
    for e in cited:
        who = e.authors[0].key() if e.authors else e.get("title").lower()
        groups.setdefault((who, e.year), []).append(e)
    for group in groups.values():
        if len(group) > 1:
            for letter, e in zip("abcdefghijklmnopqrstuvwxyz", sorted(group, key=lambda x: x.get("title").lower())):
                e.suffix = letter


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
    for chunk in re.split(r"\n\s*\n", text.strip()):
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


def load_bibtex(text):
    entries = {}
    for match in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)\n\}", text, re.S):
        kind, key, body = match.groups()
        fields = {"type": kind.lower()}
        for pair in re.finditer(r"(\w+)\s*=\s*(\{(?:[^{}]|\{[^{}]*\})*\}|\"[^\"]*\"|[\w.-]+)\s*,?", body):
            value = pair.group(2).strip("{}\" ")
            name = pair.group(1).lower()
            name = {"journaltitle": "journal", "booktitle": "book", "organization": "publisher", "address": "city", "location": "city"}.get(name, name)
            fields[name] = re.sub(r"[{}]", "", value)
        if "journal" in fields and fields["type"] == "article":
            fields["container"] = fields["journal"]
        entries[key] = Entry(key, fields)
    return entries


def load_json(text, report, where):
    data = json.loads(text)
    entries = {}
    for item in data if isinstance(data, list) else data.get("items", []):
        key = item.get("id") or item.get("citation-key") or f"item{len(entries) + 1}"
        authors = []
        for person in item.get("author", []):
            authors.append(person.get("literal") and "{" + person["literal"] + "}" or f"{person.get('family', '')}, {person.get('given', '')}")
        issued = (item.get("issued", {}).get("date-parts") or [[""]])[0]
        fields = {
            "type": {"article-journal": "article", "webpage": "website", "post-weblog": "website", "article-newspaper": "newspaper"}.get(item.get("type", "book"), item.get("type", "book")),
            "author": "; ".join(authors), "year": str(issued[0]) if issued else "", "title": item.get("title", ""),
            "container": item.get("container-title", ""), "publisher": item.get("publisher", ""), "volume": item.get("volume", ""),
            "issue": item.get("issue", ""), "pages": item.get("page", ""), "doi": item.get("DOI", ""), "url": item.get("URL", ""),
            "city": item.get("publisher-place", ""), "edition": item.get("edition", ""),
        }
        entries[key] = Entry(key, fields)
    return entries
