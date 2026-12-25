import hashlib
import json
import re
from datetime import date
from pathlib import Path

from .. import codes
from ..identity import identity
from ..inline import attr, escape
from ..util import Options, parse_range, resolve

PAGES = Path(__file__).resolve().parents[2] / "cache" / "pdfpages"
DPI = 200
DIVIDERS = {"line", "short", "stars"}
QR_SIZES = {"small": 22, "medium": 32, "large": 46}
FORM_KIND = re.compile(r"^(.*?)\s*:\s*(line|half|tick|\d+\s+lines?)\s*$", re.I)
MEMO_ROWS = (("to", "To"), ("from", "From"), ("cc", "Cc"), ("date", "Date"), ("subject", "Subject"))
MEMO_TITLES = {"memo": "Memo", "memorandum": "Memorandum", "none": ""}


def today_text(value):
    if value.strip().lower() != "today":
        return value
    now = date.today()
    return f"{now.day} {now.strftime('%B %Y')}"


def short_link(link):
    return re.sub(r"^(https?://)?(www\.)?", "", link.strip()).rstrip("/")


class Kit:
    DIRS = {"divider", "signature", "pullquote", "epigraph", "verse", "qr", "pdf", "form", "memo", "letter", "watermark", "nocount", "appendix"}
    PIP = [("segno", "segno", False)]

    def doc_skip(self, html):
        self.emit("<!--WC-SKIP-->")
        self.emit(html)
        self.emit("<!--/WC-SKIP-->")

    def doc_options(self, body, line, keys):
        head, rest = self.split_options(body, known=set(keys) | {"id"})
        opts = Options.parse(head, self.report, line.where)
        opts.get("id")
        return opts, rest

    def doc_choice(self, opts, key, allowed, default, line):
        value = (opts.get(key) or default).strip().lower()
        if value not in allowed:
            self.report.error(line.where, f"{key} must be one of: {', '.join(sorted(allowed))}")
            return default
        return value

    def doc_text(self, rest):
        lines = [ln.text for ln in rest if not re.match(r"^\s*(%%|//(\s|$))", ln.text)]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        return lines

    def dir_divider(self, args, body, line):
        self.ensure_section(line)
        opts, _ = self.doc_options(body, line, {"look"})
        style = self.doc_choice(opts, "look", DIVIDERS, args.strip() or "line", line)
        opts.finish({"look"})
        inner = '<span class="hr-mark">*</span><span class="hr-mark">*</span><span class="hr-mark">*</span>' if style == "stars" else ""
        self.doc_skip(f'<div class="hr hr-{style}">{inner}</div>')

    def dir_signature(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.doc_options(body, line, {"date"})
        dated = opts.flag("date")
        opts.finish({"date"})
        people = []
        for text in self.doc_text(rest):
            if not text.strip():
                continue
            name, _, role = text.partition("|")
            people.append((name.strip(), role.strip()))
        if not people:
            people = [("", "")]
        cells = []
        for name, role in people:
            who = f'<div class="sg-name">{self.inline(name, line)}</div>' if name else '<div class="sg-name sg-label">Signature</div>'
            job = f'<div class="sg-role">{self.inline(role, line)}</div>' if role else ""
            when = '<div class="sg-when"><div class="sg-line"></div><div class="sg-label">Date</div></div>' if dated else ""
            cells.append(f'<div class="sg"><div class="sg-who"><div class="sg-line"></div>{who}{job}</div>{when}</div>')
        self.doc_skip(f'<div class="sig{" dated" if dated else ""}">{"".join(cells)}</div>')

    def doc_quote(self, kind, body, line, keys):
        self.ensure_section(line)
        opts, rest = self.doc_options(body, line, keys)
        by = (opts.get("by") or "").strip()
        align = self.doc_choice(opts, "align", {"left", "center"}, "left", line) if "align" in keys else "left"
        opts.finish(keys)
        if not "".join(ln.text for ln in rest).strip():
            return
        inner = self.sub_html(rest, line)
        credit = f'<div class="qt-by">{self.inline(by, line)}</div>' if by else ""
        self.doc_skip(f'<div class="{kind}{" pq-center" if align == "center" else ""}"><div class="qt-text">{inner}</div>{credit}</div>')

    def dir_pullquote(self, args, body, line):
        self.doc_quote("pq", body, line, {"by", "align"})

    def dir_epigraph(self, args, body, line):
        self.doc_quote("epi", body, line, {"by"})

    def dir_verse(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.doc_options(body, line, {"title", "by", "numbers"})
        title, by = (opts.get("title") or "").strip(), (opts.get("by") or "").strip()
        every = (opts.get("numbers") or "").strip().lower()
        opts.finish({"title", "by", "numbers"})
        step = int(every) if every.isdigit() and int(every) > 0 else 0
        if every and every not in {"no", "none", "off"} and not step:
            self.report.error(line.where, "numbers must be a number, like 5 (a number every five lines)")
        lines = self.doc_text(rest)
        if not lines:
            return
        stanzas, current, count = [], [], 0
        for text in lines:
            if not text.strip():
                if current:
                    stanzas.append(current)
                    current = []
                continue
            count += 1
            spaces = len(text.replace("\t", "    ")) - len(text.replace("\t", "    ").lstrip())
            indent = f' style="--in:{spaces / 2:g}em"' if spaces else ""
            number = f'<span class="vn">{count}</span>' if step and count % step == 0 else ""
            current.append(f'<div class="vl"{indent}>{self.inline(text.strip(), line)}{number}</div>')
        if current:
            stanzas.append(current)
        head = f'<div class="vt">{self.inline(title, line)}</div>' if title else ""
        tail = f'<div class="vby">{self.inline(by, line)}</div>' if by else ""
        rows = "".join(f'<div class="vs">{"".join(group)}</div>' for group in stanzas)
        self.emit(f'<div class="verse{" numbered" if step else ""}">{head}{rows}{tail}</div>')

    def dir_qr(self, args, body, line):
        self.ensure_section(line)
        keys = {"link", "label", "text", "size", "align"}
        opts, _ = self.doc_options(body, line, keys)
        link = (opts.get("link") or "").strip()
        label = (opts.get("label") or "").strip()
        shown = opts.flag("text", True)
        size = self.doc_choice(opts, "size", set(QR_SIZES), "medium", line)
        align = self.doc_choice(opts, "align", {"left", "center", "right"}, "center", line)
        opts.finish(keys)
        if not link:
            return
        try:
            target = link if re.match(r"^[a-z][a-z0-9+.-]*:", link, re.I) or " " in link or "." not in link else f"https://{link}"
            svg = codes.qr_svg(target)
        except ImportError:
            self.report.error(line.where, "QR codes need the segno package (python -m pip install segno)")
            return
        except Exception as error:
            self.report.error(line.where, f"this link cannot be made into a QR code: {error}")
            return
        words = f'<div class="qr-label">{self.inline(label, line)}</div>' if label else ""
        address = f'<div class="qr-link">{escape(short_link(link))}</div>' if shown else ""
        self.doc_skip(
            f'<div class="qr qr-{align}" style="--qr:{codes.physical_mm(QR_SIZES[size], self.zoom())}"><div class="qr-box" title="{attr(link)}">{svg}</div>{words}{address}</div>'
        )

    def dir_pdf(self, args, body, line):
        self.ensure_section(line)
        keys = {"src", "pages", "frame"}
        opts, _ = self.doc_options(body, line, keys)
        src = (opts.get("src") or "").strip()
        wanted = (opts.get("pages") or "").strip()
        frame = opts.flag("frame", True)
        opts.finish(keys)
        if not src:
            return
        path = resolve(src, self.bases)
        if path is None:
            self.report.error(line.where, f"PDF not found: {src}")
            return
        import pymupdf

        try:
            doc = pymupdf.open(str(path))
        except Exception as error:
            self.report.error(line.where, f"{path.name} could not be opened as a PDF: {error}")
            return
        with doc:
            if doc.needs_pass:
                self.report.error(line.where, f"{path.name} is locked with a password")
                return
            total = len(doc)
            try:
                picked = sorted(parse_range(wanted, total)) if wanted and wanted.lower() != "all" else list(range(1, total + 1))
            except ValueError as error:
                self.report.error(line.where, f"pages must look like 1-3, 5 (not '{error}')")
                return
            if not picked:
                self.report.error(line.where, f"{path.name} has {total} page{'s' if total != 1 else ''}; none of '{wanted}' exist")
                return
            stamp = (identity(path) or [""])[-1]
            PAGES.mkdir(parents=True, exist_ok=True)
            sheets = []
            for number in picked:
                key = hashlib.sha1(f"{stamp}|{number}|{DPI}".encode()).hexdigest()[:24]
                image = PAGES / f"{key}.png"
                page = doc[number - 1]
                if not image.is_file():
                    page.get_pixmap(dpi=DPI, alpha=False).save(str(image))
                ratio = page.rect.width / page.rect.height
                sheets.append(
                    f'<div class="pdfp{" framed" if frame else ""}"><img src="{image.as_uri()}" alt="Page {number} of {attr(path.name)}" style="--r:{ratio:.4f}"></div>'
                )
        self.emit(f'<div class="pdfs">{"".join(sheets)}</div>')

    def dir_form(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.doc_options(body, line, set())
        opts.finish(set())
        rows, halves = [], []

        def flush():
            if halves:
                cells = "".join(f'<div class="fh"><span class="fl">{label}</span><span class="fw"></span></div>' for label in halves)
                rows.append(f'<div class="fr pair">{cells}</div>')
                halves.clear()

        for text in self.doc_text(rest):
            if not text.strip() or text.strip() == "---":
                continue
            match = FORM_KIND.match(text.strip())
            label, kind = (match.group(1), match.group(2).lower()) if match else (text.strip(), "line")
            shown = self.inline(label.strip().rstrip(":").strip(), line)
            if kind == "half":
                halves.append(shown)
                if len(halves) == 2:
                    flush()
                continue
            flush()
            if kind == "line":
                rows.append(f'<div class="fr"><span class="fl">{shown}</span><span class="fw"></span></div>')
            elif kind == "tick":
                rows.append(f'<div class="ft"><span class="bx"></span><span class="fl">{shown}</span></div>')
            else:
                count = max(1, min(30, int(kind.split()[0])))
                ruled = '<div class="fx"></div>' * count
                rows.append(f'<div class="fa"><div class="fl">{shown}</div>{ruled}</div>')
        flush()
        if rows:
            self.doc_skip(f'<div class="form">{"".join(rows)}</div>')

    def dir_memo(self, args, body, line):
        self.ensure_section(line)
        keys = {key for key, _ in MEMO_ROWS} | {"title"}
        opts, _ = self.doc_options(body, line, keys)
        title = MEMO_TITLES[self.doc_choice(opts, "title", set(MEMO_TITLES), "memo", line)]
        values = {key: today_text((opts.get(key) or "").strip()) if key == "date" else (opts.get(key) or "").strip() for key, _ in MEMO_ROWS}
        opts.finish(keys)
        rows = "".join(
            f'<div class="mm-row{" mm-subject" if key == "subject" else ""}"><span class="mm-key">{word}</span><span class="mm-value">{self.inline(values[key], line)}</span></div>'
            for key, word in MEMO_ROWS
            if values[key]
        )
        if not rows:
            return
        head = f'<div class="mm-title">{escape(title)}</div>' if title else ""
        self.doc_skip(f'<div class="memo">{head}<div class="mm-rows">{rows}</div></div>')

    def dir_letter(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.doc_options(body, line, {"date", "layout"})
        when = today_text((opts.get("date") or "").strip())
        layout = self.doc_choice(opts, "layout", {"classic", "block"}, "classic", line)
        opts.finish({"date", "layout"})
        parts, current = {"from": [], "to": []}, None
        for text in self.doc_text(rest):
            word = text.strip().rstrip(":").strip().lower()
            if text.strip().endswith(":") and word in parts:
                current = word
            elif text.strip() and current:
                parts[current].append(text.strip())
            elif text.strip():
                self.report.error(line.where, "letter lines go under 'From:' or 'To:'")

        def block(kind):
            lines = "".join(f"<div>{self.inline(text, line)}</div>" for text in parts[kind])
            return f'<div class="lt-{kind}">{lines}</div>' if lines else ""

        dated = f'<div class="lt-date">{self.inline(when, line)}</div>' if when else ""
        inner = block("from") + dated + block("to")
        if inner:
            self.doc_skip(f'<div class="letter lt-{layout}">{inner}</div>')

    def dir_watermark(self, args, body, line):
        opts, _ = self.doc_options(body, line, {"text"})
        text = " ".join((opts.get("text") or "").split())
        opts.finish({"text"})
        if len(text) > 40:
            self.report.error(line.where, "a watermark should be a word or two, like Draft or Confidential")
            text = text[:40]
        ident = f"ov-wm{line.no}"
        marks = json.loads(self.cfg.get("@watermarks") or "{}")
        marks[ident] = text
        self.cfg["@watermarks"] = json.dumps(marks)
        self.pending_numbers.append(ident)

    def dir_nocount(self, args, body, line):
        self.ensure_section(line)
        if not "".join(ln.text for ln in body).strip():
            return
        inner = self.sub_html(body, line).replace("<!--WC-SKIP-->", "").replace("<!--/WC-SKIP-->", "")
        self.doc_skip(f'<div class="nocount">{inner}</div>')

    def dir_appendix(self, args, body, line):
        from ..parse import Block

        title = args.strip()
        seen = max(getattr(self, "doc_letter", ""), self.appendix or "")
        letter = chr(ord(seen) + 1) if seen and seen < "Z" else "A"
        self.doc_letter = letter
        text = f"Appendix {letter}: {title}" if title else f"Appendix {letter}"
        self.do_heading(Block("heading", line, {"level": 1, "text": text, "attrs": {"flags": set()}}))
