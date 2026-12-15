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
    "cover",
    "author",
    "watermark",
    "@watermarks",
]
SETTING_KEYS = (
    "font", "font-size", "paper", "margins", "accent", "cover", "contents",
    "line-spacing", "paragraph-indent", "paragraph-spacing", "justify",
    "heading-style", "heading-size", "heading-color", "heading-align",
    "heading-case", "heading-font", "h2-size", "h3-size", "heading-numbers", "section-breaks", "citations", "contents-words", "heading-words", "language",
)
BUNDLED = ["Caladea", "Carlito", "Arimo", "Tinos", "Cousine", "Gelasio", "Noto Naskh Arabic"]


def page_config(build, cfg, title, latex, font):
    settings = {key: cfg.get(key, "") for key in PAGE_KEYS}
    settings.update(
        title=title,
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


def print_html(essay, source=None, studio=False, mode="final"):
    import build
    from lib import fonts, util
    from lib.halos import settle
    from lib.parse import compile_text, page_lang

    marks = {}
    began = time.perf_counter()
    essay = Path(essay).resolve()
    util.USED.clear()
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
        "sourceGaps": build.source_gaps(compiler),
        "settings": {key: cfg.get(key, "") for key in SETTING_KEYS},
        "fontCss": font_css,
    }
    src, words, latex, font = build.prepare(page, cfg, essay.parent, font_css)
    src = settle(src)
    src = build.fill_bands(src, {}, set(), 1)
    src = pre_print(build, src, cfg, title, latex, font)
    marks["prepare"] = time.perf_counter() - began - sum(marks.values())
    work = Path(tempfile.mkdtemp())
    try:
        expanded, printable, pages_file = work / "essay.html", work / "print.html", work / "pages.json"
        expanded.write_text(src, encoding="utf-8")
        pages_file.write_text("{}", encoding="utf-8")
        build.render(expanded, printable, mode, pages_file)
        html = printable.read_text(encoding="utf-8")
    finally:
        shutil.rmtree(work, ignore_errors=True)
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

    sys.modules.setdefault("record", types.ModuleType("record"))
    import aihub

    app = types.SimpleNamespace(ESSAYS=essays)
    return json.dumps(aihub.check(app, text))


def font_lists():
    return json.dumps({"system": sorted(BUNDLED), "google": []})


def install():
    import driver

    driver.print_html = print_html
    return "ok"
