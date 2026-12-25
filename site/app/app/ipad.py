import itertools
import json
import re
import shutil
import tempfile
import time
from pathlib import Path

PAGE_KEYS = [
    "header",
    "footer",
    "header-on-first",
    "footer-on-first",
    "page-numbers",
    "page-numbering",
    "page-number-format",
    "page-number-position",
    "page-number-start",
    "cover",
    "author",
    "watermark",
    "@watermarks",
]
SETTING_KEYS = (
    "font", "font-size", "paper", "margins", "accent", "cover", "contents",
    "line-spacing", "paragraph-indent", "paragraph-spacing", "justify",
    "heading-style", "heading-size", "heading-color", "heading-align",
    "heading-case", "heading-font", "h2-size", "h3-size", "heading-numbers", "section-breaks", "citations", "contents-words", "heading-words", "language", "table-size",
)
TURNS = itertools.count(1)
BUNDLED = ["Caladea", "Carlito", "Arimo", "Tinos", "Cousine", "Gelasio", "Noto Naskh Arabic"]


def page_config(build, cfg, title, latex, font):
    from lib.inline import plain

    settings = {key: cfg.get(key, "") for key in PAGE_KEYS}
    settings.update(
        title=title,
        author=plain(cfg.get("author", "")).strip(),
        date=build.date_text(cfg),
        latex=latex,
        font=font,
        paper=list(build.paper_size(cfg)),
        margin=float(cfg.get("margins", 25) or 25),
    )
    return settings


def pre_print(build, src, cfg, title, latex, font):
    src = re.sub(r'<span class="pg">@PG:([\w-]+)@</span>', r'<span class="pg" data-ref="\1">@PG:\1@</span>', src)
    src = re.sub(
        r'<span class="ixp">([^<]*)</span>',
        lambda m: f'<span class="ixp" data-refs="{",".join(re.findall(r"@PG:([\w-]+)@", m.group(1)))}">{m.group(1)}</span>',
        src,
    )
    settings = json.dumps(page_config(build, cfg, title, latex, font)).replace("</", "<\\/")
    return src.replace("</head>", f'<script type="application/json" id="manicule-pages">{settings}</script>\n</head>', 1)


SETTLING = {}


def lifted_before(build, src, memo):
    known = build.FIGURES.get(memo)
    if not known or build.figures_key(src, known["reach"]) != known["key"]:
        return src
    return build.lift_text(src, [], counts=known["counts"])[0]


def settling(build, plain, src, memo):
    holes, total, pages = yield src
    if src != plain:
        if build.hole_shape(holes) == build.FIGURES[memo]["left"]:
            return
        holes, total, pages = yield plain
    build.FIGURES.pop(memo, None)
    if not holes:
        return
    near = build.figures_near(plain, holes)
    if build.STUCK.get(memo) == near:
        return
    tries = {plain}
    for greedy in (True, False):
        tried, moves = build.lift_text(plain, holes, greedy)
        if tried in tries:
            continue
        tries.add(tried)
        left, rest, count = yield tried
        if count <= pages and rest < total - 20:
            reach = {ident: moves.get(ident, 0) for ident, _, _ in holes}
            build.FIGURES[memo] = {"counts": moves, "reach": reach, "key": build.figures_key(plain, reach), "left": build.hole_shape(left)}
            build.STUCK.pop(memo, None)
            return
    build.STUCK[memo] = near
    if len(tries) > 1:
        yield plain


def settle_page(token, holes, pages):
    steps, finished = SETTLING.get(token) or (None, None)
    try:
        src = steps.send(([hole[:3] for hole in holes if hole[3]], sum(hole[1] for hole in holes), pages)) if steps else None
    except StopIteration:
        src = None
    if src is None:
        SETTLING.pop(token, None)
        return ""
    target = Path("/settle/page.html")
    target.parent.mkdir(exist_ok=True)
    target.write_text(finished(src), encoding="utf-8")
    return target.as_posix()


def print_html(essay, source=None, studio=False, mode="final"):
    import build
    from lib import fonts
    from lib.halos import settle
    from lib.parse import compile_text, page_lang

    marks = {}
    began = time.perf_counter()
    essay = Path(essay).resolve()
    compiler, head, body, title, report = compile_text(essay, source, bool(studio))
    marks["compile_text"] = time.perf_counter() - began
    cfg = compiler.cfg
    wanted = [cfg.get("font", ""), cfg.get("heading-font", ""), cfg.get("code-font", "")]
    wanted = [fonts.parse_family(f)[0] for f in wanted] + sorted(compiler.text_fonts)
    font_css = fonts.prepare(wanted, lambda message: report.warn(essay.name, message))
    page = f'<!doctype html>\n<html lang="{page_lang(cfg)}">\n{head}\n<body>\n{body}\n</body>\n</html>\n'
    page = compiler.run_jobs(page, fonts.parse_family(cfg["font"])[0], font_css)
    marks["run_jobs"] = time.perf_counter() - began - sum(marks.values())
    if build.RTL_TEXT.search(body):
        font_css += "\n" + build.rtl_faces()
    result = {
        "title": title,
        "tried": [path.as_posix() for path in compiler.bases.tried],
        "errors": list(report.errors),
        "warnings": list(report.warnings),
        "ranges": compiler.ranges,
        "front": compiler.front,
        "labels": {f"{kind}:{ident}": value[0] for (kind, ident), value in compiler.registry.items()},
        "refTitles": dict(getattr(compiler, "ref_titles", {})),
        "unnamed": list(getattr(compiler, "unnamed", [])),
        "sectionWords": [[item["level"], item["title"], item["words"], item["counted"]] for item in build.section_words(page)],
        "cites": dict(getattr(compiler, "cite_map", {})),
        "sources": build.source_labels(compiler),
        "citeForms": build.cite_forms(compiler),
        "citeHtml": dict(getattr(compiler, "cite_html", {})),
        "sourceGaps": build.source_gaps(compiler),
        "settings": {key: cfg.get(key, "") for key in SETTING_KEYS},
        "fontCss": font_css,
    }
    src, words, latex, font = build.prepare(page, cfg, essay.parent, font_css)
    src = build.group_wraps(settle(src, font))
    figures = "<figure" in src and not build.band_list(src)
    plain, src = src, lifted_before(build, src, str(essay)) if figures else build.fill_bands(src, (), (), 1)

    def finished(src):
        work = Path(tempfile.mkdtemp())
        try:
            expanded, printable, pages_file = work / "essay.html", work / "print.html", work / "pages.json"
            expanded.write_text(pre_print(build, src, cfg, title, latex, font), encoding="utf-8")
            pages_file.write_text("{}", encoding="utf-8")
            build.render(expanded, printable, mode, pages_file)
            return printable.read_text(encoding="utf-8")
        finally:
            shutil.rmtree(work, ignore_errors=True)

    marks["prepare"] = time.perf_counter() - began - sum(marks.values())
    html = finished(src)
    if figures:
        token = str(next(TURNS))
        steps = settling(build, plain, src, str(essay))
        next(steps)
        SETTLING[token] = steps, finished
        while len(SETTLING) > 4:
            SETTLING.pop(next(iter(SETTLING)))
        result.update(settle=token, lifted=src != plain)
    if 'class="math-error' in html:
        build.check_maths(page, compiler, report, essay)
        result["errors"] = list(report.errors)
    marks["render_js"] = time.perf_counter() - began - sum(marks.values())
    marks["total"] = time.perf_counter() - began
    result.update(html=html, words=words, timing=marks)
    return result


def check(checks_file, essay, source, pages, extra, ib):
    from lib import checks

    return json.dumps(checks.essay_report(Path(checks_file), Path(essay), source, pages, extra, ib))


def links(essay, source):
    import os
    from lib.parse import compile_text

    seen = compile_text(Path(essay), source, True)[0].bases.seen
    return json.dumps([[key, os.path.normpath(str(found)) if found else None] for key, found in seen])


def words(essay, source):
    import build
    from lib.parse import compile_text

    body = compile_text(Path(essay), source, True)[2]
    return json.dumps(build.word_count(body))


def ai_check(text, essays):
    import sys
    import types

    try:
        import record
    except Exception:
        sys.modules.setdefault("record", types.ModuleType("record"))
    import aihub

    app = types.SimpleNamespace(ESSAYS=essays)
    return json.dumps(aihub.check(app, text))


def embedded_zip(data):
    import io
    import zipfile
    import zlib

    for found in reversed(list(re.finditer(rb"/Type\s*/EmbeddedFile(?![A-Za-z])", data))):
        head = data.rfind(b"obj", 0, found.start())
        start = data.find(b"stream", found.end())
        if head < 0 or start < 0 or data.find(b"endobj", head, start) >= 0:
            continue
        info = data[head:start]
        start += 6
        start += 2 if data[start : start + 2] == b"\r\n" else 1
        try:
            if b"/FlateDecode" in info:
                raw = zlib.decompressobj().decompress(data[start:])
            else:
                size = re.search(rb"/Length\s+(\d+)(?!\s+\d+\s+R)", info)
                raw = data[start : start + int(size.group(1))] if size else b""
            with zipfile.ZipFile(io.BytesIO(raw)):
                return raw
        except (zlib.error, zipfile.BadZipFile, ValueError):
            continue
    return None


def shared_pictures(data, folder):
    import hashlib

    listed = folder / "manicule-shared.json"
    if not listed.is_file():
        return
    try:
        wanted = json.loads(listed.read_text(encoding="utf-8"))
    except ValueError:
        wanted = {}
    listed.unlink()
    pictures = {}
    for found in re.finditer(rb"/DCTDecode", data):
        head, start = data.rfind(b"obj", 0, found.start()), data.find(b"stream", found.end())
        if head < 0 or start < 0 or data.find(b"endobj", head, start) >= 0:
            continue
        size = re.search(rb"/Length\s+(\d+)(?!\s+\d+\s+R)", data[head:start])
        start += 8 if data[start + 6 : start + 8] == b"\r\n" else 7
        end = start + int(size.group(1)) if size else data.find(b"endstream", start)
        raw = data[start:end]
        for picture in [raw] if size else [raw, raw.removesuffix(b"\n"), raw.removesuffix(b"\r\n")]:
            pictures[hashlib.sha1(picture).hexdigest()] = picture
    for name, digest in wanted.items():
        target = (folder / name).resolve()
        if folder.resolve() in target.parents and digest in pictures:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(pictures[digest])


def import_file(kind, source, work, taken):
    import io
    import zipfile

    import bridge

    source = Path(source)
    taken = {str(name).lower() for name in taken}
    stem = re.sub(r"[^\w -]+", "", source.stem).strip() or "Document"
    name, number = stem, 2
    while name.lower() in taken:
        name = f"{stem} {number}"
        number += 1
    folder = Path(work) / name
    shutil.rmtree(folder, ignore_errors=True)
    notice = None
    if kind == "docx":
        from lib.docx_import import import_docx

        try:
            target, warnings = import_docx(source, folder)
        except bridge.NeedPackages as need:
            return json.dumps({"packages": list(need.args[0])})
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            locked = "EncryptedPackage".encode("utf-16-le") in source.read_bytes()
            return json.dumps({"error": "This Word file has a password, so it could not be opened" if locked else "This Word file could not be read"})
        told = "; ".join(warnings)
        notice = f"Imported from Word. {told[:1].upper()}{told[1:]}" if told else "Imported from Word"
    elif kind == "pdf":
        whole = source.read_bytes()
        data = embedded_zip(whole)
        if data is None:
            why = "Only PDFs made by Manicule can be opened"
            if b"%PDF-" not in whole[:1024]:
                why = "This PDF is damaged and could not be opened"
            elif b"/Encrypt" in whole:
                why = "This PDF has a password, so it could not be opened"
            return json.dumps({"error": why})
        folder.mkdir(parents=True)
        with zipfile.ZipFile(io.BytesIO(data)) as bundle:
            for member in bundle.namelist():
                if folder.resolve() not in (folder / member).resolve().parents:
                    shutil.rmtree(folder, ignore_errors=True)
                    return json.dumps({"error": "The project inside this PDF is not safe to open"})
            bundle.extractall(folder)
        shared_pictures(whole, folder)
        texts = sorted(folder.glob("*.txt"))
        if not texts:
            shutil.rmtree(folder, ignore_errors=True)
            return json.dumps({"error": "No document was found inside this PDF"})
        target = texts[0]
    else:
        return json.dumps({"error": "Choose a .txt, .manicule, .docx or Manicule PDF"})
    files = sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file())
    return json.dumps({"folder": name, "text": target.relative_to(folder).as_posix(), "files": files, "notice": notice})


def process_source(essay, old, parts, reflect=False):
    import process

    essay = Path(essay)
    try:
        if reflect and process.is_process(essay):
            raise ValueError("This is already a process document")
        source = process.build(essay, old, parts={**(parts or {}), "reflect": True} if reflect else parts)
    except ValueError as error:
        return json.dumps({"error": str(error)})
    target = process.target_for(essay)
    return json.dumps({"source": source, "path": target.as_posix(), "name": target.name})


def annotate_call(run):
    import bridge

    try:
        return json.dumps(run())
    except bridge.NeedPackages as need:
        return json.dumps({"packages": list(need.args[0])})
    except ImportError as error:
        if getattr(error, "name", "") == "PIL" or "PIL" in str(error):
            return json.dumps({"packages": ["pillow"]})
        return json.dumps({"error": "That picture can't be marked up"})
    except (OSError, ValueError) as error:
        return json.dumps({"error": str(error) or "That picture can't be marked up"})


def annotate_load(essay, src):
    import annotate

    return annotate_call(lambda: annotate.load(essay, src))


def annotate_save(essay, src, marks, name):
    import annotate

    return annotate_call(lambda: annotate.save(essay, src, marks, name))


def as_png(folder):
    def made():
        from lib import util

        (Path(folder) / "out.png").write_bytes(util.as_png((Path(folder) / "in").read_bytes()))
        return {"ok": True}

    try:
        return annotate_call(made)
    except SyntaxError:
        return json.dumps({"error": "This picture could not be read"})


def font_lists():
    return json.dumps({"system": sorted(BUNDLED), "google": []})


def picture_width(path):
    data = Path(path).read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return int.from_bytes(data[16:20], "big")
    if data[:3] == b"GIF":
        return int.from_bytes(data[6:8], "little")
    if data[:2] == b"BM":
        return abs(int.from_bytes(data[18:22], "little", signed=True))
    at = 2 if data[:2] == b"\xff\xd8" else len(data)
    while at + 9 < len(data):
        code = data[at + 1]
        if data[at] != 0xFF or code == 0xFF:
            at += 1
        elif 0xC0 <= code <= 0xCF and code not in {0xC4, 0xC8, 0xCC}:
            return int.from_bytes(data[at + 7 : at + 9], "big")
        else:
            at += 2 if code == 1 or 0xD0 <= code <= 0xD8 else 2 + int.from_bytes(data[at + 2 : at + 4], "big")
    raise ValueError(path)


def install():
    import driver
    from lib import parse

    driver.print_html = print_html
    parse.picture_width = picture_width
    return "ok"
