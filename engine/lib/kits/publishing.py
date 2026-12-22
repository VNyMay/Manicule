import re

from ..inline import attr, escape, plain
from ..util import Options

ORNAMENTS = {"asterism", "dinkus", "hedera", "dots"}
CHAPTER_STYLES = {"classic", "numeral", "part"}
NUMBER_FORMS = {"digits", "words", "roman"}
UNITS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
ROMAN = ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))
OPEN_QUOTES = "\"'“‘«„‚"
MINOR = {"of", "the", "and", "for", "in", "on", "to", "a", "an", "at", "by", "with", "de", "la", "le", "du", "des", "et", "und", "der", "die", "das", "y", "e", "&"}
ABBR = re.compile(r"\(([A-Z][A-Za-z0-9&]*[A-Z0-9]s?)\)")
GLOSS_LABEL = re.compile(r"[0-9]*[A-Z][A-Z0-9]*")
SCENE = re.compile(r"^(?:INT|EXT|EST|INT\./EXT|INT/EXT|I/E)[.\s]", re.I)
SPEAKER = re.compile(r"^(?:\[(?P<time>[0-9:.]+)\]\s*)?(?P<who>[^:\[\]]{1,40}?):\s*(?P<text>.*)$")
SKIP_TAGS = {"svg", "script", "style", "template", "nav", "pre", "code", "sup"}
TAG = re.compile(r"(<[^>]+>)")
MATH = re.compile(r"(\$\$[\s\S]*?\$\$|\$[^$\n]+\$|&#?\w+;)")
HEDERA = (
    '<svg class="pub-hedera" viewBox="0 0 124 76" aria-hidden="true"><g transform="rotate(-12 70 38)">'
    '<path d="M54 38C45 30 45 13 60 11C74 9 87 19 98 27C104 31 109 35 115 38C109 41 104 45 98 49C87 57 74 67 60 65C45 63 45 46 54 38Z"/>'
    '<path class="pub-vein" d="M59 38C74 37.4 88 37.4 101 38"/>'
    '<path class="pub-stem" d="M54 38C42 38 33 41 25 47C17 53 9 48 11 41C13 34 22 33 24 39C25 43 21 45 19 43"/>'
    "</g></svg>"
)


def number_words(n):
    if n < 20:
        return UNITS[n]
    if n < 100:
        tens, unit = divmod(n, 10)
        return TENS[tens - 2] + (f"-{UNITS[unit]}" if unit else "")
    return str(n)


def roman(n):
    out = ""
    for value, letters in ROMAN:
        while n >= value:
            out += letters
            n -= value
    return out


def shown_number(n, form):
    if form == "words":
        return number_words(n).capitalize()
    if form == "roman":
        return roman(n)
    return str(n)


def dashes(text):
    text = re.sub(r"(?<=\d)\s*-\s*(?=\d)", "–", text)
    return re.sub(r"\s+-\s+", " – ", text)


def initials(words):
    letters = ""
    for word in words:
        for part in re.split(r"[-/]", word):
            part = part.strip(".,;:'\"")
            if part and part.lower() not in MINOR:
                letters += part[0].lower()
    return letters


def expansion(before, abbr):
    target = "".join(ch for ch in abbr.rstrip("s").lower() if ch.isalpha())
    words = re.findall(r"[\w&'][\w&'.-]*", before)[-(len(target) + 6):]
    for start in range(len(words) - 1, -1, -1):
        chunk = words[start:]
        if chunk[0].lower() in MINOR:
            continue
        if initials(chunk) == target:
            return " ".join(chunk).rstrip(".,;:")
    return ""


def gloss_word(word):
    parts = re.split(r"([-.=:~<>])", word)
    out = []
    for part in parts:
        if GLOSS_LABEL.fullmatch(part) and (len(re.sub(r"\d", "", part)) >= 2 or re.search(r"\d", part)):
            out.append(f'<span class="pub-gl">{escape(part.lower())}</span>')
        else:
            out.append(escape(part))
    return "".join(out)


def quoted(text):
    if text[:1] in OPEN_QUOTES:
        return text
    return f"‘{text}’"


def term_pattern(term):
    words = [re.escape(word) for word in term.split()]
    core = r"\s+".join(words)
    tail = r"(?:e?s)?" if term[-1:].isalpha() else ""
    flags = 0 if any(ch.isupper() for ch in term) else re.I
    return re.compile(rf"(?<![\w-]){core}{tail}(?![\w-])", flags)


class Kit:
    DIRS = {
        "dropcap", "ornament", "chapter", "dedication", "copyright", "titleblock", "keypoints", "bio",
        "letterhead", "closing", "experience", "education", "skills", "paragraphs", "passage", "sidebar",
        "interlinear", "abbreviations", "index", "facts", "notice", "headline", "masthead",
        "screenplay", "play", "transcript", "parallel",
    }

    def pub_opts(self, body, line, keys):
        head, rest = self.split_options(body, known=keys)
        return Options.parse(head, self.report, line.where), rest

    def pub_choice(self, opts, key, allowed, default, line):
        value = (opts.get(key) or default).strip().lower()
        if value not in allowed:
            self.report.error(line.where, f"{key} must be one of: {', '.join(sorted(allowed))}")
            return default
        return value

    def pub_lines(self, rest):
        lines = [ln.text.rstrip() for ln in rest if not re.match(r"^\s*(%%|//(\s|$))", ln.text)]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        return lines

    def pub_paras(self, lines):
        paras, current = [], []
        for text in lines:
            if text.strip():
                current.append(text.strip())
            elif current:
                paras.append(" ".join(current))
                current = []
        if current:
            paras.append(" ".join(current))
        return paras

    def pub_skip(self, html):
        self.emit("<!--WC-SKIP-->")
        self.emit(html)
        self.emit("<!--/WC-SKIP-->")

    def pub_ptags(self, paras, line):
        return "".join(f"<p>{self.inline(text, line)}</p>" for text in paras)

    def pub_hide_folio(self, line):
        self.pending_numbers.append(f"pn-{line.no}-hide")

    def dir_dropcap(self, args, body, line):
        self.ensure_section(line)
        keys = {"lines", "smallcaps", "color"}
        opts, rest = self.pub_opts(body, line, keys)
        size = opts.number("lines", 3)
        if size not in (2, 3, 4):
            self.report.error(line.where, "lines must be 2, 3 or 4")
            size = 3
        caps = (opts.get("smallcaps") or "line").strip().lower()
        tone = self.pub_choice(opts, "color", {"ink", "accent"}, "ink", line)
        opts.finish(keys)
        if caps not in {"line", "none", "no"} and not caps.isdigit():
            self.report.error(line.where, "smallcaps must be line, none or a number of words, like 4")
            caps = "line"
        paras = self.pub_paras(self.pub_lines(rest))
        if not paras:
            return
        first = paras[0]
        if not re.match(rf"^[{OPEN_QUOTES}]?[^\W_]", first):
            self.report.warn(line.where, "the drop cap needs the first paragraph to start with a letter or number")
        opening = self.inline(first, line)
        if caps.isdigit():
            pieces = first.split(" ")
            count = max(int(caps), 1)
            lead, words = " ".join(pieces[:count]), " ".join(pieces[count:])
            opening = f'<span class="pub-lead">{self.inline(lead, line)}</span>' + (f" {self.inline(words, line)}" if words else "")
        mode = " pub-dc-line" if caps == "line" else ""
        rest_html = self.pub_ptags(paras[1:], line)
        self.emit(f'<div class="pub-dropcap pub-dc{int(size)} pub-dc-{tone}{mode}"><p>{opening}</p>{rest_html}</div>')

    def dir_ornament(self, args, body, line):
        self.ensure_section(line)
        opts, _ = self.pub_opts(body, line, {"mark"})
        style = self.pub_choice(opts, "mark", ORNAMENTS, args.strip() or "asterism", line)
        opts.finish({"mark"})
        if style == "asterism":
            inner = '<span class="pub-ast"><span>*</span><span>*</span><span>*</span></span>'
        elif style == "dinkus":
            inner = "<span>*</span><span>*</span><span>*</span>"
        elif style == "dots":
            inner = "<span>·</span><span>·</span><span>·</span>"
        else:
            inner = HEDERA
        self.pub_skip(f'<div class="pub-orn pub-orn-{style}" role="separator">{inner}</div>')

    def dir_chapter(self, args, body, line):
        from ..parse import Block

        keys = {"title", "number", "label", "look", "numbers"}
        opts, _ = self.pub_opts(body, line, keys)
        title = (opts.get("title") or args).strip()
        style = self.pub_choice(opts, "look", CHAPTER_STYLES, "classic", line)
        form = self.pub_choice(opts, "numbers", NUMBER_FORMS, "roman" if style == "part" else "digits", line)
        given = (opts.get("number") or "").strip()
        label = (opts.get("label") or ("Part" if style == "part" else "Chapter")).strip()
        opts.finish(keys)
        counters = getattr(self, "pub_chapters", {})
        self.pub_chapters = counters
        bucket = "part" if style == "part" else "chapter"
        if given and given.lower() != "none":
            if not given.isdigit():
                self.report.error(line.where, "number must be a whole number, like 3, or none")
                given = ""
            else:
                counters[bucket] = int(given) - 1
        hidden = given.lower() == "none"
        if not hidden:
            counters[bucket] = counters.get(bucket, 0) + 1
        number = "" if hidden else shown_number(counters[bucket], form)
        words = "" if label.lower() == "none" or hidden else label
        tag = " ".join(part for part in (words, number) if part)
        if not title and not tag:
            self.report.error(line.where, "a chapter needs a title or a number")
            return
        heading = {"level": 1, "text": title or tag, "attrs": {"flags": {"nonumber", "newpage"}}}
        if title and number:
            heading["attrs"]["toc"] = title
        start = len(self.out)
        self.do_heading(Block("heading", line, heading))
        spot = next((k for k in range(start, len(self.out)) if self.out[k].startswith("<h1")), None)
        if spot is None:
            return
        for k in range(spot - 1, start - 1, -1):
            if self.out[k].startswith('<section class="sec'):
                self.out[k] = self.out[k].replace('class="sec', f'class="sec pub-chap pub-chap-{style}', 1)
                break
        if title and number:
            cut = self.out[spot].index(">") + 1
            self.out[spot] = self.out[spot][:cut] + f'<span class="num">{escape(number)}</span>' + self.out[spot][cut:]
        if title and tag:
            big = f'<span class="pub-chn">{escape(number)}</span>' if style == "numeral" and number else ""
            shown = words if big else tag
            words_html = f'<span class="pub-chw">{escape(shown)}</span>' if shown else ""
            self.out.insert(spot, f'<div class="pub-chl">{words_html}{big}</div>')
        if style == "part":
            self.emit('<div class="pub-part-end"></div>')

    def dir_dedication(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.pub_opts(body, line, {"folio"})
        folio = opts.flag("folio", False)
        opts.finish({"folio"})
        lines = self.pub_lines(rest)
        if not lines:
            return
        if not folio:
            self.pub_hide_folio(line)
        rows = "".join(f'<p>{self.inline(text.strip(), line)}</p>' if text.strip() else '<p class="pub-gap"></p>' for text in lines)
        self.pub_skip(f'<div class="pub-ded">{rows}</div>')

    def dir_copyright(self, args, body, line):
        self.ensure_section(line)
        keys = {"place", "folio"}
        opts, rest = self.pub_opts(body, line, keys)
        place = self.pub_choice(opts, "place", {"bottom", "top", "here"}, "bottom", line)
        folio = opts.flag("folio", False)
        opts.finish(keys)
        lines = self.pub_lines(rest)
        if not lines:
            return
        if not folio and place != "here":
            self.pub_hide_folio(line)
        rows = "".join(f"<p>{self.inline(text.strip(), line)}</p>" if text.strip() else '<p class="pub-gap"></p>' for text in lines)
        self.pub_skip(f'<div class="pub-copy pub-copy-{place}"><div class="pub-copy-in">{rows}</div></div>')

    def dir_titleblock(self, args, body, line):
        self.ensure_section(line)
        keys = {"title", "subtitle", "date", "align"}
        opts, rest = self.pub_opts(body, line, keys)
        title = (opts.get("title") or args).strip()
        subtitle = (opts.get("subtitle") or "").strip()
        when = (opts.get("date") or "").strip()
        align = self.pub_choice(opts, "align", {"center", "left"}, "center", line)
        opts.finish(keys)
        people, places, mails = [], [], []
        for text in self.pub_lines(rest):
            if not text.strip():
                continue
            parts = [part.strip() for part in text.split("|")]
            name = parts[0]
            if not name:
                self.report.error(line.where, "each author line starts with a name, like Ada Lovelace | University of London")
                continue
            homes = [place.strip() for place in (parts[1] if len(parts) > 1 else "").split(";") if place.strip()]
            mail = parts[2] if len(parts) > 2 else ""
            marks = []
            for home in homes:
                if home not in places:
                    places.append(home)
                marks.append(places.index(home) + 1)
            people.append((name, marks, mail))
        if not (title or people):
            return
        numbered = len(places) > 1
        names = []
        for name, marks, mail in people:
            sup = [str(n) for n in marks] if numbered else []
            if mail:
                mails.append(mail)
                sup.append("*")
            tail = f'<sup>{",".join(sup)}</sup>' if sup else ""
            names.append(f'<span class="pub-tb-who">{self.inline(name, line)}{tail}</span>')
        parts = []
        if title:
            parts.append(f'<div class="pub-tb-title">{self.inline(title, line)}</div>')
        if subtitle:
            parts.append(f'<div class="pub-tb-sub">{self.inline(subtitle, line)}</div>')
        if names:
            parts.append(f'<div class="pub-tb-authors">{", ".join(names)}</div>')
        if places:
            rows = "".join(
                f'<div>{f"<sup>{k}</sup>" if numbered else ""}{self.inline(place, line)}</div>' for k, place in enumerate(places, 1)
            )
            parts.append(f'<div class="pub-tb-affs">{rows}</div>')
        if mails:
            shown = ", ".join(escape(mail) for mail in mails)
            parts.append(f'<div class="pub-tb-mail"><sup>*</sup>{shown}</div>')
        if when:
            parts.append(f'<div class="pub-tb-date">{self.inline(when, line)}</div>')
        self.pub_skip(f'<div class="pub-tb pub-tb-{align}">{"".join(parts)}</div>')

    def dir_keypoints(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.pub_opts(body, line, set())
        opts.finish(set())
        points = []
        for text in self.pub_lines(rest):
            if not text.strip():
                continue
            if text[0].isspace() and points:
                points[-1] += " " + text.strip()
            else:
                points.append(re.sub(r"^(?:[-*+•]|\d+[.)])\s+", "", text.strip()))
        if not points:
            return
        title = self.inline(args.strip(), line) if args.strip() else "Key points"
        rows = "".join(f"<li>{self.inline(text, line)}</li>" for text in points)
        self.emit(f'<div class="pub-kp"><div class="pub-kp-t">{title}</div><ul>{rows}</ul></div>')

    def dir_bio(self, args, body, line):
        self.ensure_section(line)
        keys = {"name", "photo", "title"}
        opts, rest = self.pub_opts(body, line, keys)
        name = (opts.get("name") or "").strip()
        photo = (opts.get("photo") or "").strip()
        heading = (opts.get("title") or args).strip()
        opts.finish(keys)
        paras = self.pub_paras(self.pub_lines(rest))
        if not paras and not name:
            return
        if not paras:
            paras = [""]
        picture = ""
        if photo:
            found = self.image_file(photo, line)
            if found:
                picture = f'<img class="pub-bio-ph" src="{found.as_uri()}" alt="{attr(plain(name))}">'
        lead = f'<span class="pub-bio-nm">{self.inline(name, line)}</span> ' if name else ""
        first = f"<p>{lead}{self.inline(paras[0], line)}</p>"
        text = first + self.pub_ptags(paras[1:], line)
        head = f'<div class="pub-bio-t">{self.inline(heading, line)}</div>' if heading else ""
        self.emit(f'<div class="pub-bio{" pub-bio-pic" if picture else ""}">{head}{picture}<div class="pub-bio-tx">{text}</div></div>')

    def dir_letterhead(self, args, body, line):
        self.ensure_section(line)
        keys = {"name", "layout", "logo", "rule"}
        opts, rest = self.pub_opts(body, line, keys)
        name = (opts.get("name") or args).strip()
        style = self.pub_choice(opts, "layout", {"centered", "left", "split"}, "centered", line)
        logo = (opts.get("logo") or "").strip()
        ruled = opts.flag("rule", True)
        opts.finish(keys)
        lines = [text.strip() for text in self.pub_lines(rest) if text.strip()]
        if not name and not lines:
            return
        picture = ""
        if logo:
            found = self.image_file(logo, line)
            if found:
                picture = f'<img class="pub-lh-logo" src="{found.as_uri()}" alt="">'
        sep = '<span class="pub-sep">·</span>'
        rows = "".join(
            f'<div class="pub-lh-row">{sep.join(self.inline(part.strip(), line) for part in text.split("|") if part.strip())}</div>' for text in lines
        )
        who = f'<div class="pub-lh-name">{self.inline(name, line)}</div>' if name else ""
        head = f'<div class="pub-lh-id">{picture}{who}</div>'
        self.pub_skip(f'<div class="pub-lh pub-lh-{style}{" ruled" if ruled else ""}">{head}<div class="pub-lh-info">{rows}</div></div>')

    def dir_closing(self, args, body, line):
        self.ensure_section(line)
        keys = {"close", "name", "role", "signature", "space", "enclosures", "copies", "align"}
        opts, _ = self.pub_opts(body, line, keys)
        words = (opts.get("close") or args).strip()
        name = (opts.get("name") or "").strip()
        role = (opts.get("role") or "").strip()
        mark = (opts.get("signature") or "").strip()
        room = opts.flag("space", True)
        enclosed = (opts.get("enclosures") or "").strip()
        copies = (opts.get("copies") or "").strip()
        align = self.pub_choice(opts, "align", {"left", "right"}, "left", line)
        opts.finish(keys)
        if not (words or name or enclosed or copies):
            return
        parts = []
        if words:
            parts.append(f'<div class="pub-cl-w">{self.inline(words, line)}</div>')
        if mark:
            found = self.image_file(mark, line)
            if found:
                parts.append(f'<div class="pub-cl-sig"><img src="{found.as_uri()}" alt=""></div>')
        elif room:
            parts.append('<div class="pub-cl-room"></div>')
        if name:
            parts.append(f'<div class="pub-cl-nm">{self.inline(name, line)}</div>')
        if role:
            parts.append(f'<div class="pub-cl-rl">{self.inline(role, line)}</div>')
        tail = ""
        if enclosed:
            tail += f'<div><span class="pub-cl-k">Enc.</span>{self.inline(enclosed, line)}</div>'
        if copies:
            tail += f'<div><span class="pub-cl-k">cc</span>{self.inline(copies, line)}</div>'
        if tail:
            parts.append(f'<div class="pub-cl-tail">{tail}</div>')
        self.pub_skip(f'<div class="pub-cl pub-cl-{align}">{"".join(parts)}</div>')

    def pub_entries(self, kind, body, line):
        self.ensure_section(line)
        opts, rest = self.pub_opts(body, line, set())
        opts.finish(set())
        entries = []
        for text in self.pub_lines(rest):
            if not text.strip():
                continue
            stripped = text.strip()
            point = re.match(r"^[-*+•]\s+(.*)$", stripped)
            if point:
                if not entries:
                    self.report.error(line.where, "a point needs an entry above it, like Editor | Northern Press | 2019 - 2023")
                    continue
                entries[-1]["points"].append(point.group(1))
            elif text[0].isspace() and entries:
                if entries[-1]["points"]:
                    entries[-1]["points"][-1] += " " + stripped
                else:
                    entries[-1]["notes"].append(stripped)
            else:
                parts = [part.strip() for part in stripped.split("|")]
                entries.append({"what": parts[0], "where": parts[1] if len(parts) > 1 else "", "when": dashes(parts[2]) if len(parts) > 2 else "", "points": [], "notes": []})
        if not entries:
            return
        rows = []
        for entry in entries:
            when = f'<span class="pub-cv-when">{self.inline(entry["when"], line)}</span>' if entry["when"] else ""
            where = f'<div class="pub-cv-where">{self.inline(entry["where"], line)}</div>' if entry["where"] else ""
            notes = "".join(f'<div class="pub-cv-note">{self.inline(note, line)}</div>' for note in entry["notes"])
            points = "".join(f"<li>{self.inline(point, line)}</li>" for point in entry["points"])
            points = f"<ul>{points}</ul>" if points else ""
            rows.append(f'<div class="pub-cv-e"><div class="pub-cv-h"><span class="pub-cv-what">{self.inline(entry["what"], line)}</span>{when}</div>{where}{notes}{points}</div>')
        self.emit(f'<div class="pub-cv pub-cv-{kind}">{"".join(rows)}</div>')

    def dir_experience(self, args, body, line):
        self.pub_entries("experience", body, line)

    def dir_education(self, args, body, line):
        self.pub_entries("education", body, line)

    def dir_skills(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.pub_opts(body, line, set())
        opts.finish(set())
        rows = []
        for text in self.pub_lines(rest):
            if not text.strip():
                continue
            if text[0].isspace() and rows:
                rows[-1][1] += " " + text.strip()
                continue
            label, colon, items = text.strip().partition(":")
            rows.append([label.strip(), items.strip()] if colon else ["", label.strip()])
        if not rows:
            return
        cells = "".join(
            f'<div class="pub-sk-k">{self.inline(label, line)}</div><div class="pub-sk-v">{self.inline(items, line)}</div>' if label
            else f'<div class="pub-sk-v pub-sk-wide">{self.inline(items, line)}</div>'
            for label, items in rows
        )
        self.emit(f'<div class="pub-sk">{cells}</div>')

    def dir_paragraphs(self, args, body, line):
        self.ensure_section(line)
        keys = {"style", "start"}
        opts, rest = self.pub_opts(body, line, keys)
        style = self.pub_choice(opts, "style", {"decimal", "legal"}, "decimal", line)
        start = (opts.get("start") or "").strip()
        opts.finish(keys)
        state = getattr(self, "pub_np", [0, 0, 0])
        if start:
            if start.isdigit():
                state = [int(start) - 1, 0, 0]
            else:
                self.report.error(line.where, "start must be a whole number, like 1")
        groups, current = [], None
        for text in self.pub_lines(rest):
            if not text.strip():
                current = None
                continue
            if current is None:
                spaces = len(text.expandtabs(4)) - len(text.expandtabs(4).lstrip())
                current = [min(spaces // 2, 2), []]
                groups.append(current)
            current[1].append(text.strip())
        if not groups:
            return
        rows = []
        for depth, words in groups:
            state[depth] += 1
            for deeper in range(depth + 1, 3):
                state[deeper] = 0
            if style == "decimal":
                label = ".".join(str(max(n, 1)) for n in state[: depth + 1]) if depth else f"{state[0]}."
            else:
                label = [f"{state[0]}.", f"({chr(96 + min(state[1], 26))})", f"({roman(state[2]).lower()})"][depth]
            rows.append(f'<div class="pub-np-p pub-np-l{depth + 1}"><span class="pub-np-n">{label}</span><p>{self.inline(" ".join(words), line)}</p></div>')
        self.pub_np = state
        self.emit(f'<div class="pub-np pub-np-{style}">{"".join(rows)}</div>')

    def dir_passage(self, args, body, line):
        self.ensure_section(line)
        keys = {"every", "start", "title"}
        opts, rest = self.pub_opts(body, line, keys)
        every = opts.number("every", 5)
        first = opts.number("start", 1)
        title = (opts.get("title") or args).strip()
        opts.finish(keys)
        if every not in range(1, 21):
            self.report.error(line.where, "every must be a whole number from 1 to 20, like 5")
            every = 5
        if first != int(first) or first < 1:
            self.report.error(line.where, "start must be a whole number, like 1")
            first = 1
        paras = self.pub_paras(self.pub_lines(rest))
        if not paras:
            return
        total = sum(len(text) for text in paras) // 40 + len(paras) * 2 + 12
        every, first = int(every), int(first)
        marks = "".join(f"<span>{n if n % every == 0 else ''}</span>" for n in range(first, first + total))
        head = f'<div class="pub-pass-t">{self.inline(title, line)}</div>' if title else ""
        self.emit(f'<div class="pub-pass">{head}<div class="pub-pass-body"><div class="pub-pass-n" aria-hidden="true">{marks}</div>{self.pub_ptags(paras, line)}</div></div>')

    def dir_sidebar(self, args, body, line):
        self.ensure_section(line)
        keys = {"side", "width"}
        opts, rest = self.pub_opts(body, line, keys)
        side = self.pub_choice(opts, "side", {"right", "left"}, "right", line)
        width = (opts.get("width") or "38%").strip()
        opts.finish(keys)
        found = re.fullmatch(r"(\d{2})\s*%", width)
        if not found or not 25 <= int(found.group(1)) <= 60:
            self.report.error(line.where, "width must be a percentage from 25% to 60%, like 38%")
            width = "38%"
        if not "".join(ln.text for ln in rest).strip():
            return
        inner = self.sub_html(rest, line)
        title = f'<div class="pub-side-t">{self.inline(args.strip(), line)}</div>' if args.strip() else ""
        self.emit(f'<div class="pub-side pub-side-{side}" style="width:{width}">{title}{inner}</div>')

    def dir_interlinear(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.pub_opts(body, line, set())
        opts.finish(set())
        groups, current = [], []
        for text in self.pub_lines(rest):
            if text.strip():
                current.append(text.strip())
            elif current:
                groups.append(current)
                current = []
        if current:
            groups.append(current)
        if not groups:
            return
        items = []
        for group in groups:
            label = ""
            if re.fullmatch(r"\[[^\]]+\]", group[0]):
                label = f'<div class="pub-ig-lang">{self.inline(group[0][1:-1], line)}</div>'
                group = group[1:]
            if not group:
                continue
            source, others = group[0], group[1:]
            mark = re.match(r"^([*?#%]+)\s*", source)
            judge = f'<span class="pub-ig-j">{escape(mark.group(1))}</span>' if mark else ""
            source = source[mark.end():] if mark else source
            gloss = None
            if others:
                fits = len(others[0].split()) == len(source.split())
                looks = bool(re.search(r"[A-Z]{2}|\d(?:SG|PL)|\w[-=.]\w", others[0]))
                if len(others) >= 2 and fits or len(others) == 1 and fits and looks:
                    gloss = others[0]
                elif len(others) >= 2:
                    self.report.warn(line.where, f"the gloss line has {len(others[0].split())} words but the example has {len(source.split())}; each word needs one gloss")
            free = others[1:] if gloss is not None or len(others) >= 2 else others
            if gloss is not None:
                words = "".join(
                    f'<span class="pub-ig-w"><span class="pub-ig-s">{self.inline(word, line)}</span><span class="pub-ig-g">{gloss_word(glossed)}</span></span>'
                    for word, glossed in zip(source.split(), gloss.split())
                )
                main = f'<div class="pub-ig-words">{judge}{words}</div>'
            else:
                main = f'<div class="pub-ig-line">{judge}<span class="pub-ig-s">{self.inline(source, line)}</span></div>'
            rows = "".join(f'<div class="pub-ig-free">{self.inline(quoted(text), line)}</div>' for text in free)
            items.append(f"{label}{main}{rows}")
        self.pub_ex = getattr(self, "pub_ex", 0) + 1
        number = f'<span class="pub-ig-n">({self.pub_ex})</span>'
        if len(items) == 1:
            inner = f'<div class="pub-ig-one">{items[0]}</div>'
        else:
            inner = "".join(f'<div class="pub-ig-sub"><span class="pub-ig-a">{chr(97 + k)}.</span><div>{item}</div></div>' for k, item in enumerate(items[:26]))
        self.emit(f'<div class="pub-ig">{number}<div class="pub-ig-body">{inner}</div></div>')

    def dir_abbreviations(self, args, body, line):
        self.ensure_section(line)
        keys = {"auto"}
        opts, rest = self.pub_opts(body, line, keys)
        auto = opts.flag("auto", True)
        opts.finish(keys)
        found = {}
        for text in self.pub_lines(rest):
            if not text.strip():
                continue
            short, colon, full = text.strip().partition(":")
            if not colon or not short.strip():
                self.report.error(line.where, "an abbreviation line is 'ABBR: what it stands for'")
                continue
            found.setdefault(short.strip(), full.strip())
        if auto:
            inside = range(line.no, line.no + len(body) + 2)
            front = range(self.front[0], self.front[1] + 1) if self.front else range(0)
            lines = [text for no, text in enumerate(self.main_lines, 1) if no not in inside and no not in front and not re.match(r"^\s*(%%|//(\s|$))", text)]
            text = re.sub(r"\$[^$]*\$|`[^`]*`|\[[^\]]*\]\([^)]*\)", " ", " ".join(lines))
            for match in ABBR.finditer(text):
                short = match.group(1)
                if sum(ch.isupper() for ch in short) < 2 or short in found:
                    continue
                full = expansion(text[max(0, match.start() - 300) : match.start()], short)
                if full:
                    found[short] = full
        if not found:
            return
        rows = "".join(
            f'<dt>{self.inline(short, line)}</dt><dd>{self.inline(full, line)}</dd>'
            for short, full in sorted(found.items(), key=lambda item: item[0].casefold())
        )
        self.pub_skip(f'<dl class="pub-abbr">{rows}</dl>')

    def pub_mark_terms(self, entries, stop):
        patterns = [(entry, term_pattern(term)) for entry in entries for term in entry["terms"]]
        serial = getattr(self, "pub_ix", 0)
        for index in range(stop):
            chunk = self.out[index]
            if not chunk or chunk.startswith(("<!--", '<section class="cover', "<template", '<div class="pub-ix', '<dl class="pub-abbr', "<nav")):
                continue
            pieces = TAG.split(chunk)
            depth, hit, changed = 0, set(), False
            for k, piece in enumerate(pieces):
                if k % 2:
                    name = re.match(r"</?\s*([a-zA-Z0-9]+)", piece)
                    tag = name.group(1).lower() if name else ""
                    if tag in SKIP_TAGS and not piece.endswith("/>"):
                        depth += -1 if piece.startswith("</") else 1
                        depth = max(depth, 0)
                    continue
                if depth or not piece.strip():
                    continue
                parts = MATH.split(piece)
                for m, part in enumerate(parts):
                    if m % 2:
                        continue
                    for entry, pattern in patterns:
                        if id(entry) in hit:
                            continue
                        found = pattern.search(part)
                        if not found:
                            continue
                        serial += 1
                        ident = f"pn-x{serial}"
                        entry["marks"].append(ident)
                        hit.add(id(entry))
                        part = part[: found.start()] + f'<span class="pn" id="{ident}"></span>' + part[found.start():]
                        changed = True
                    parts[m] = part
                pieces[k] = "".join(parts)
            if changed:
                self.out[index] = "".join(pieces)
        self.pub_ix = serial

    def dir_index(self, args, body, line):
        keys = {"columns", "letters"}
        opts, rest = self.pub_opts(body, line, keys)
        columns = opts.number("columns", 2)
        letters = opts.flag("letters", True)
        opts.finish(keys)
        if columns not in (1, 2, 3):
            self.report.error(line.where, "columns must be 1, 2 or 3")
            columns = 2
        entries = []
        for text in self.pub_lines(rest):
            if not text.strip():
                continue
            sub = text[0].isspace() and bool(entries)
            head, colon, more = text.strip().partition(":")
            head = head.strip()
            if not head:
                continue
            more = more.strip()
            see = more[4:].strip() if colon and re.match(r"(?i)^see\s", more) else ""
            aliases = [] if see or not colon else [word.strip() for word in more.replace("\u060c", ",").split(",") if word.strip()]
            entry = {"head": head, "terms": [] if see else [head, *aliases], "see": see, "marks": [], "subs": [], "line": line}
            if sub:
                entries[-1]["subs"].append(entry)
            else:
                entries.append(entry)
        if not entries:
            return
        self.ensure_section(line)
        everything = [entry for top in entries for entry in [top, *top["subs"]]]
        self.pub_mark_terms([entry for entry in everything if entry["terms"]], len(self.out))
        missing = [entry["head"] for entry in everything if entry["terms"] and not entry["marks"]]
        if missing:
            shown = ", ".join(f"'{name}'" for name in missing[:6]) + (" and more" if len(missing) > 6 else "")
            self.report.warn(line.where, f"not found in the text before the index: {shown}")

        def pages(entry):
            return ", ".join(f"@PG:{ident}@" for ident in entry["marks"])

        def row(entry, cls):
            name = self.inline(entry["head"], line)
            if entry["see"]:
                return f'<div class="{cls}">{name}. <i>See</i> {self.inline(entry["see"], line)}</div>'
            found = pages(entry)
            return f'<div class="{cls}">{name}, <span class="ixp">{found}</span></div>' if found else ""

        ordered = sorted(entries, key=lambda entry: re.sub(r"[^\w ]", "", entry["head"]).casefold())
        rows, letter = [], ""
        for entry in ordered:
            first = (re.sub(r"[^\w]", "", entry["head"])[:1] or "#").upper()
            first = first if first.isalpha() else "#"
            subs = [row(sub, "pub-ix-e pub-ix-sub") for sub in sorted(entry["subs"], key=lambda sub: sub["head"].casefold())]
            subs = [text for text in subs if text]
            own = row(entry, "pub-ix-e")
            if not own and not subs:
                continue
            if not own:
                own = f'<div class="pub-ix-e">{self.inline(entry["head"], line)}</div>'
            if letters and first != letter:
                letter = first
                rows.append(f'<div class="pub-ix-l">{escape(letter)}</div>')
            rows.append(f'<div class="pub-ix-g">{own}{"".join(subs)}</div>')
        if rows:
            self.pub_skip(f'<div class="pub-ix" style="column-count:{int(columns)}">{"".join(rows)}</div>')

    def dir_facts(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.pub_opts(body, line, set())
        opts.finish(set())
        rows = []
        for text in self.pub_lines(rest):
            if not text.strip():
                continue
            if text[0].isspace() and rows:
                rows[-1][1] += " " + text.strip()
                continue
            key, colon, value = text.strip().partition(":")
            if not colon:
                self.report.error(line.where, "a fact line is 'Label: value'")
                continue
            rows.append([key.strip(), value.strip()])
        if not rows:
            return
        title = f'<div class="pub-facts-t">{self.inline(args.strip(), line)}</div>' if args.strip() else ""
        cells = "".join(f"<dt>{self.inline(key, line)}</dt><dd>{self.inline(value, line)}</dd>" for key, value in rows)
        self.pub_skip(f'<div class="pub-facts">{title}<dl>{cells}</dl></div>')

    def dir_notice(self, args, body, line):
        self.ensure_section(line)
        if not "".join(ln.text for ln in body).strip():
            return
        inner = self.sub_html(body, line)
        if args.strip():
            lead = f'<span class="pub-nt-t">{self.inline(args.strip().rstrip("."), line)}.</span> '
            inner = "<p>" + lead + inner[3:] if inner.startswith("<p>") else f"<p>{lead}</p>{inner}"
        self.pub_skip(f'<div class="pub-nt">{inner}</div>')

    def dir_headline(self, args, body, line):
        self.ensure_section(line)
        keys = {"title", "kicker", "byline", "dateline"}
        opts, rest = self.pub_opts(body, line, keys)
        title = (opts.get("title") or args).strip()
        kicker = (opts.get("kicker") or "").strip()
        byline = (opts.get("byline") or "").strip()
        dateline = (opts.get("dateline") or "").strip()
        opts.finish(keys)
        paras = self.pub_paras(self.pub_lines(rest))
        if not (title or paras):
            return
        parts = []
        if kicker:
            parts.append(f'<div class="pub-hl-k">{self.inline(kicker, line)}</div>')
        if title:
            parts.append(f'<div class="pub-hl-h">{self.inline(title, line)}</div>')
        if paras:
            parts.append(f'<div class="pub-hl-s">{self.pub_ptags(paras, line)}</div>')
        meta = [f'<span class="pub-hl-by">{self.inline(byline, line)}</span>' if byline else "", f'<span class="pub-hl-dl">{self.inline(dateline, line)}</span>' if dateline else ""]
        meta = [item for item in meta if item]
        if meta:
            parts.append(f'<div class="pub-hl-m">{"".join(meta)}</div>')
        self.pub_skip(f'<div class="pub-hl">{"".join(parts)}</div>')

    def dir_masthead(self, args, body, line):
        self.ensure_section(line)
        keys = {"name", "tagline", "issue", "date", "price"}
        opts, _ = self.pub_opts(body, line, keys)
        name = (opts.get("name") or args).strip()
        tagline = (opts.get("tagline") or "").strip()
        bits = [(opts.get(key) or "").strip() for key in ("issue", "date", "price")]
        opts.finish(keys)
        if not name:
            return
        length = len(plain(name))
        size = 50 if length <= 12 else 40 if length <= 18 else 32 if length <= 26 else 24
        tag = f'<div class="pub-mh-tag">{self.inline(tagline, line)}</div>' if tagline else ""
        cells = "".join(f'<span>{self.inline(bit, line)}</span>' for bit in bits)
        folio = f'<div class="pub-mh-line">{cells}</div>' if any(bits) else ""
        self.pub_skip(f'<div class="pub-mh"><div class="pub-mh-name" style="font-size:{size}pt">{self.inline(name, line)}</div>{tag}{folio}</div>')

    def pub_fountain(self, lines):
        text = "\n".join(lines)
        text = re.sub(r"/\*[\s\S]*?\*/", "", text)
        text = re.sub(r"\[\[[\s\S]*?\]\]", "", text)
        rows = text.split("\n")
        out, k, dialogue = [], 0, False
        while k < len(rows):
            raw = rows[k].rstrip()
            stripped = raw.strip()
            before = k == 0 or not rows[k - 1].strip()
            after = k + 1 < len(rows) and rows[k + 1].strip()
            k += 1
            if not stripped:
                dialogue = False
                continue
            if stripped.startswith(("#", "=")) and not stripped.startswith("==="):
                continue
            if stripped == "===":
                out.append(("page", ""))
                continue
            if dialogue:
                if re.fullmatch(r"\(.*\)", stripped):
                    out.append(("par", stripped))
                elif out and out[-1][0] == "dia":
                    out[-1] = ("dia", out[-1][1] + "\n" + stripped)
                else:
                    out.append(("dia", stripped))
                continue
            if stripped.startswith(">") and stripped.endswith("<"):
                out.append(("center", stripped[1:-1].strip()))
                continue
            if stripped.startswith(">"):
                out.append(("tr", stripped[1:].strip()))
                continue
            if stripped.startswith(".") and not stripped.startswith(".."):
                out.append(("scene", stripped[1:].strip()))
                continue
            if stripped.startswith("!"):
                out.append(("act", stripped[1:]))
                continue
            if before and SCENE.match(stripped):
                out.append(("scene", stripped))
                continue
            if before and not after and stripped.isupper() and stripped.endswith("TO:"):
                out.append(("tr", stripped))
                continue
            forced = stripped.startswith("@")
            name = stripped[1:] if forced else stripped
            core = re.sub(r"\(.*?\)", "", name).strip().rstrip("^").strip()
            if before and after and (forced or (core and core.upper() == core and re.search(r"[A-Z]", core))):
                out.append(("char", name.rstrip("^").strip()))
                dialogue = True
                continue
            if out and out[-1][0] == "act" and not before:
                out[-1] = ("act", out[-1][1] + "\n" + raw)
            else:
                out.append(("act", raw))
        return out

    def dir_screenplay(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.pub_opts(body, line, {"font"})
        font = self.pub_choice(opts, "font", {"courier", "document"}, "courier", line)
        opts.finish({"font"})
        items = self.pub_fountain(self.pub_lines(rest))
        if not items:
            return
        html = []
        for kind, text in items:
            if kind == "page":
                html.append('<div class="pb"></div>')
                continue
            if kind in {"scene", "char", "tr"}:
                text = text.upper()
            shown = "<br>".join(self.inline(part, line) for part in text.split("\n"))
            html.append(f'<p class="sp-{kind}">{shown}</p>')
        self.emit(f'<div class="pub-sp{" pub-sp-courier" if font == "courier" else ""}">{"".join(html)}</div>')

    def dir_play(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.pub_opts(body, line, {"names"})
        names = self.pub_choice(opts, "names", {"beside", "above"}, "beside", line)
        opts.finish({"names"})
        out, last_blank = [], True
        for text in self.pub_lines(rest):
            stripped = text.strip()
            if not stripped:
                last_blank = True
                continue
            heading = re.match(r"^(#{1,2})\s+(.*)$", stripped)
            speech = re.match(r"^([^:()\[\]]{1,40}?):\s+(.*)$", stripped)
            if heading:
                out.append(["head", len(heading.group(1)), heading.group(2)])
            elif re.fullmatch(r"[(\[].*[)\]]", stripped):
                out.append(["dir", 0, stripped[1:-1].strip()])
            elif speech and len(speech.group(1).split()) <= 4:
                out.append(["say", speech.group(1).strip(), speech.group(2)])
            elif not last_blank and out and out[-1][0] in {"say", "dir"}:
                out[-1][2] += " " + stripped
            else:
                out.append(["dir", 0, stripped])
            last_blank = False
        if not out:
            return

        def spoken(text):
            return self.inline(re.sub(r"\(([^()]+)\)", r"*(\1)*", text), line)

        rows = []
        for kind, extra, text in out:
            if kind == "head":
                rows.append(f'<div class="pub-pl-h{extra}">{self.inline(text, line)}</div>')
            elif kind == "dir":
                rows.append(f'<p class="pub-pl-dir">{self.inline(text, line)}</p>')
            else:
                rows.append(f'<p class="pub-pl-say"><span class="pub-pl-who">{self.inline(extra, line)}</span> {spoken(text)}</p>')
        self.emit(f'<div class="pub-pl pub-pl-{names}">{"".join(rows)}</div>')

    def dir_transcript(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.pub_opts(body, line, {"style"})
        style = self.pub_choice(opts, "style", {"transcript", "interview"}, "transcript", line)
        opts.finish({"style"})
        turns, gap = [], False
        for text in self.pub_lines(rest):
            stripped = text.strip()
            if not stripped:
                gap = True
                continue
            found = SPEAKER.match(stripped)
            if found and len(found.group("who").split()) <= 4 and not text[0].isspace():
                turns.append({"time": found.group("time") or "", "who": found.group("who").strip(), "paras": [found.group("text")]})
            elif turns:
                if gap:
                    turns[-1]["paras"].append(stripped)
                else:
                    turns[-1]["paras"][-1] += " " + stripped
            else:
                self.report.error(line.where, "each turn starts with a speaker, like Anna: What happened next?")
            gap = False
        if not turns:
            return
        first = turns[0]["who"]
        timed = any(turn["time"] for turn in turns)
        rows = []
        for turn in turns:
            text = "".join(f"<p>{self.inline(para, line)}</p>" for para in turn["paras"] if para.strip())
            who = self.inline(turn["who"], line)
            if style == "interview":
                asked = " pub-tr-q" if turn["who"] == first else ""
                tag = f'<span class="pub-tr-who">{who}</span>'
                body_html = f"<p>{tag} {text[3:]}" if text else f"<p>{tag}</p>"
                rows.append(f'<div class="pub-tr-turn{asked}">{body_html}</div>')
            else:
                when = f'<span class="pub-tr-time">{escape(turn["time"])}</span>' if timed else ""
                rows.append(f'<div class="pub-tr-row{" timed" if timed else ""}">{when}<span class="pub-tr-who">{who}</span><div class="pub-tr-text">{text}</div></div>')
        self.emit(f'<div class="pub-tr pub-tr-{style}">{"".join(rows)}</div>')

    def dir_parallel(self, args, body, line):
        self.ensure_section(line)
        keys = {"left", "right"}
        opts, rest = self.pub_opts(body, line, keys)
        names = [(opts.get(key) or "").strip() for key in ("left", "right")]
        opts.finish(keys)
        lines = self.pub_lines(rest)
        if not lines:
            return
        cut = next((k for k, text in enumerate(lines) if text.strip() == "==="), None)
        if cut is None:
            self.report.error(line.where, "put a line with === between the original and the translation")
            return
        left, right = self.pub_paras(lines[:cut]), self.pub_paras(lines[cut + 1:])
        if left and right and len(left) != len(right):
            self.report.warn(line.where, f"the two sides have {len(left)} and {len(right)} paragraphs; they are paired in order")
        rows = []
        if any(names):
            rows.append(f'<div class="pub-par-row pub-par-head"><div>{self.inline(names[0], line)}</div><div>{self.inline(names[1], line)}</div></div>')
        for k in range(max(len(left), len(right))):
            a = f"<p>{self.inline(left[k], line)}</p>" if k < len(left) else ""
            b = f"<p>{self.inline(right[k], line)}</p>" if k < len(right) else ""
            rows.append(f'<div class="pub-par-row"><div>{a}</div><div>{b}</div></div>')
        self.emit(f'<div class="pub-par">{"".join(rows)}</div>')
