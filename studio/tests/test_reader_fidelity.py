import json
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent
sys.path.insert(0, str(STUDIO))
sys.path.insert(0, str(STUDIO.parent / "engine"))
sys.path.insert(0, str(HERE))

import capture  # noqa: E402

PAGE = """<!doctype html><html><head><title>Bell tests | Physics Notes</title>
<script src="https://cdn.example.test/mathjax/tex-chtml.js"></script></head><body>
<nav role="navigation"><a href="/">Home</a></nav>
<main><article>
<h2>Overview<span class="mw-editsection">[edit]</span></h2>
<p>A <b>Bell test</b> checks <i>local</i> theories, first done by <a href="/wiki/Clauser">John Clauser</a>.<sup class="reference"><a href="#cite-1">[1]</a></sup></p>
<p>The bound is <span class="mwe-math-element"><span class="mwe-math-mathml-inline" style="display:none"><math display="inline" onclick="alert(1)"><semantics><mrow><mi>S</mi><mo>&#x2264;</mo><mn>2</mn></mrow><annotation encoding="application/x-tex">S \\le 2</annotation></semantics></math></span><img src="https://example.test/math/render/abc" aria-hidden="true" alt="S\\le 2"></span> for local theories.</p>
<table role="presentation" class="numblk"><tr><td></td><td><math display="block"><mi>E</mi><mo>=</mo><mn>1</mn></math></td><td>(1)</td></tr></table>
<p>Inline TeX \\(x^2\\) is drawn by the page script.</p>
<ol><li>First step</li><li>Second step<ul><li>Inner point</li></ul></li></ol>
<table class="wikitable"><caption>Results</caption><tr><th>Year</th><th colspan="2">Team</th></tr><tr><td>1972</td><td><a href="https://example.test/fc">Freedman</a></td><td>Clauser</td></tr><tr><td>1982</td><td>Aspect</td><td>Orsay</td></tr></table>
<figure><img src="data:image/gif;base64,R0lGOD" data-src="/img/lazy-real.jpg" width="320" height="200" alt="Lab"><figcaption>The lab.</figcaption></figure>
<img src="/img/small.jpg" srcset="/img/a-320.jpg 320w, /img/a-1280.jpg 1280w, /img/a-4000.jpg 4000w" width="640" height="400" alt="Wide">
<img src="data:image/gif;base64,R0lGOD" class="lazyload"><noscript><img src="/img/from-noscript.jpg" width="500" height="300" alt="Kept"></noscript>
<pre>line one
    line two</pre>
<div class="navbox"><table><tr><th>Quantum mechanics</th><td>Topics</td></tr><tr><th>More</th><td>Links</td></tr></table></div>
</article></main></body></html>"""


def blocks():
    return capture.page_reader("https://example.test/wiki/Bell_test", PAGE)


def test_text_keeps_its_inline_marks_and_links():
    found = blocks()["blocks"]
    first = next(block for block in found if block["t"] == "p" and block["text"].startswith("A Bell test"))
    failures = []
    if first["text"] != "A Bell test checks local theories, first done by John Clauser.[1]":
        failures.append(f"plain text must stay the joined, single-spaced text: {first['text']!r}")
    if "".join(run["x"] for run in first.get("r", [])) != first["text"]:
        failures.append("runs must add up to exactly the block text so quotes still mark")
    runs = {run["x"]: run for run in first.get("r", [])}
    if runs.get("Bell test", {}).get("b") != 1 or runs.get("local", {}).get("i") != 1:
        failures.append(f"bold and italic must survive: {first.get('r')}")
    if runs.get("John Clauser", {}).get("a") != "https://example.test/wiki/Clauser":
        failures.append("links must keep their absolute address")
    if runs.get("[1]", {}).get("s") != "sup" or "a" in runs.get("[1]", {}):
        failures.append("footnote markers stay superscript and drop same-page links")
    return failures


def test_maths_is_kept_as_mathml_not_flattened():
    found = blocks()["blocks"]
    failures = []
    line = next(block for block in found if block["text"].startswith("The bound is"))
    maths = [run for run in line.get("r", []) if "m" in run]
    if len(maths) != 1:
        return [f"inline MathML should become one maths run: {line}"]
    tree = json.dumps(maths[0]["m"])
    if "annotation" in tree or "onclick" in tree or "\\\\le" in tree:
        failures.append(f"annotations and unsafe attributes must not reach the reader: {tree}")
    if '"mi", {}, "S"' not in tree:
        failures.append(f"the MathML tree must keep its elements: {tree}")
    if any(block["t"] == "img" and "math/render" in block.get("src", "") for block in found):
        failures.append("hidden fallback pictures of maths must not show twice")
    numbered = next((block for block in found if block["text"].endswith("(1)")), None)
    if numbered is None or not any("m" in run for run in numbered.get("r", [])):
        failures.append("a numbered display equation stays one line with its number")
    if not blocks()["tex"]:
        failures.append("pages that draw TeX with a script must be flagged for the reader")
    return failures


def test_lists_tables_and_code_keep_their_shape():
    found = blocks()["blocks"]
    failures = []
    items = [(block["text"], block.get("o"), block.get("lv")) for block in found if block["t"] == "li"]
    if items != [("First step", 1, None), ("Second step", 1, None), ("Inner point", None, 1)]:
        failures.append(f"ordered and nested lists must keep their numbering and depth: {items}")
    tables = [block for block in found if block["t"] == "table"]
    if len(tables) != 1:
        return failures + [f"one data table expected, navigation boxes dropped: {tables}"]
    table = tables[0]
    if table.get("caption") != "Results" or [cell.get("x") for cell in table["rows"][0]] != ["Year", "Team"]:
        failures.append(f"table caption and header must survive: {table}")
    if table["rows"][0][1].get("cs") != 2 or table["rows"][0][0].get("h") != 1:
        failures.append("header cells and column spans must survive")
    if table["rows"][1][1].get("r", [{}])[0].get("a") != "https://example.test/fc":
        failures.append("links inside cells must survive")
    pre = next((block for block in found if block["t"] == "pre"), None)
    if pre is None or pre["text"] != "line one\n    line two":
        failures.append(f"code blocks must keep their line breaks and indents: {pre}")
    if any(block["text"] == "[edit]" for block in found if "text" in block):
        failures.append("edit links are page furniture")
    return failures


def test_pictures_are_the_real_sharp_ones():
    found = [block for block in blocks()["blocks"] if block["t"] == "img"]
    sources = [block["src"] for block in found]
    failures = []
    if sources[:1] != ["https://example.test/img/lazy-real.jpg"]:
        failures.append(f"lazy pictures must use their real address: {sources}")
    if "https://example.test/img/a-1280.jpg" not in sources:
        failures.append(f"srcset must give the largest sensible picture, not the first: {sources}")
    if "https://example.test/img/from-noscript.jpg" not in sources:
        failures.append(f"pictures only in noscript must still show: {sources}")
    wide = next((block for block in found if block["src"].endswith("a-1280.jpg")), {})
    if wide.get("w") != 640:
        failures.append("the page's own width is kept so small pictures are never blown up")
    return failures


def test_old_snapshots_are_read_again_once_and_kept_when_offline():
    failures = []
    with tempfile.TemporaryDirectory() as temp:
        essay = Path(temp) / "Reader.txt"
        essay.write_text("title: Reader\n", encoding="utf-8")
        fields = {"type": "website", "url": "https://example.test/wiki/Bell_test"}
        file = capture.view_file(essay, "page", fields["url"])
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({"kind": "page", "title": "Old", "blocks": [{"t": "p", "text": "old"}]}), encoding="utf-8")
        original = capture.fetch_page
        calls = []
        try:
            capture.fetch_page = lambda url: (calls.append(url), (_ for _ in ()).throw(ValueError("offline")))[1]
            kept = capture.source_view(essay, fields)
            capture.fetch_page = lambda url: calls.append(url) or PAGE
            fresh = capture.source_view(essay, fields)
            again = capture.source_view(essay, fields)
        finally:
            capture.fetch_page = original
        if kept.get("title") != "Old" or not kept.get("cached"):
            failures.append("an old snapshot must still open when the page cannot be read")
        if fresh.get("v") != capture.VIEW_VERSION or fresh.get("cached"):
            failures.append("an old snapshot must be read again with the new reader")
        if not again.get("cached") or len(calls) != 2:
            failures.append(f"after that the snapshot is reused: {len(calls)} reads")
    return failures


def test_reader_draws_rich_blocks_safely():
    from e2e import App

    app = App()
    try:
        app.fresh()
        app.wait("typeof srcViewBlocks === 'function'")
        view = blocks()
        view["blocks"].append({"t": "p", "text": "x", "r": [{"x": "bad", "a": "javascript:alert(1)"}, {"m": ["math", {"onclick": "alert(1)"}, ["script", {}, "x"], ["mi", {"onmouseover": "x"}, "y"]], "x": "y"}]})
        found = app.js(
            f"""(() => {{
              const box = h('div', {{ class: 'sview-read' }}, ...srcViewBlocks({json.dumps(view['blocks'])}, typeof katex !== 'undefined'));
              document.body.append(box);
              const math = box.querySelector('math');
              const out = {{
                links: [...box.querySelectorAll('a')].map((a) => a.getAttribute('href')),
                strong: box.querySelectorAll('strong').length,
                sup: box.querySelectorAll('sup').length,
                mathNs: math && math.namespaceURI,
                handlers: [...box.querySelectorAll('*')].filter((el) => [...el.attributes].some((a) => a.name.startsWith('on'))).length,
                scripts: box.querySelectorAll('script').length,
                ol: box.querySelectorAll('ol > li').length,
                nested: box.querySelectorAll('ol li ul > li').length,
                th: box.querySelectorAll('.sview-table th').length,
                span: (box.querySelector('.sview-table th[colspan]') || {{}}).colSpan,
                tex: box.querySelectorAll('.sview-tex .katex').length,
                pre: (box.querySelector('pre') || {{}}).textContent,
                mark: srcViewMark(box, 'checks local theories, first done by John', false),
              }};
              box.remove();
              return out;
            }})()"""
        )
    finally:
        app.close()
    failures = []
    if found["links"] != ["https://example.test/wiki/Clauser", "https://example.test/fc"]:
        failures.append(f"only web links are drawn: {found['links']}")
    if found["strong"] < 1 or found["sup"] < 1:
        failures.append("bold and superscripts must be drawn")
    if found["mathNs"] != "http://www.w3.org/1998/Math/MathML":
        failures.append("maths must be real MathML")
    if found["handlers"] or found["scripts"]:
        failures.append("no handler or script from a page may reach the reader")
    if (found["ol"], found["nested"]) != (2, 1):
        failures.append(f"lists must nest: {found['ol']} {found['nested']}")
    if found["th"] != 2 or found["span"] != 2:
        failures.append("tables must draw headers and spans")
    if found["tex"] < 1:
        failures.append("TeX on script-drawn pages must be drawn as maths")
    if found["pre"] != "line one\n    line two":
        failures.append("code keeps its lines")
    if not found["mark"]:
        failures.append("a saved quote must still be marked when it crosses a link")
    return failures


TESTS = [
    test_text_keeps_its_inline_marks_and_links,
    test_maths_is_kept_as_mathml_not_flattened,
    test_lists_tables_and_code_keep_their_shape,
    test_pictures_are_the_real_sharp_ones,
    test_old_snapshots_are_read_again_once_and_kept_when_offline,
    test_reader_draws_rich_blocks_safely,
]


def main():
    words = sys.argv[1:]
    failed = ran = 0
    for test in TESTS:
        if words and not any(word in test.__name__ for word in words):
            continue
        ran += 1
        started = time.time()
        try:
            found = test()
        except Exception as error:
            found = [f"{type(error).__name__}: {error}"]
        if found:
            failed += 1
            print(f"  FAIL  {test.__name__}", flush=True)
            for line in found:
                print(f"        {line}", flush=True)
        else:
            print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
    print(f"{ran - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
