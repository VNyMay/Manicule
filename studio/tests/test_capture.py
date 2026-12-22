import json
import os
import struct
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent
PNG = b"\x89PNG\r\n\x1a\n"

sys.path.insert(0, str(STUDIO))
sys.path.insert(0, str(STUDIO.parent / "engine"))

import capture  # noqa: E402

PASSAGE = (
    "Within a decade of the Liverpool and Manchester opening, the pattern of urban growth had begun to change. "
    "It is tempting to imagine that the lines were simply laid to serve places that already mattered. The evidence suggests the opposite. "
    "The railway did not follow the city. The city followed the rail-\nway. Wherever a junction was placed, warehouses, lodging houses "
    "and markets gathered around it within a few years."
)
ARTICLE = """<!doctype html><html><head>
<meta charset="utf-8">
<title>Feeding the Victorian City | The Rail Review</title>
<meta property="og:title" content="Feeding the Victorian City">
<meta property="og:site_name" content="The Rail Review">
<meta property="article:published_time" content="2021-03-12T09:30:00Z">
<meta name="author" content="By Maya Lindqvist">
<script type="application/ld+json">{"@context":"https://schema.org","@graph":[
{"@type":"NewsArticle","headline":"Feeding the Victorian City","author":{"@id":"#maya"},"datePublished":"2021-03-12"},
{"@type":"Person","@id":"#maya","name":"Maya Lindqvist"}]}</script>
</head><body><nav>Home</nav><article><h1>Feeding the Victorian City</h1>
<p>Before the railways, a city's size was set by its hinterland.</p>
<p>The trains broke that ring. By 1860, nine in ten pints of milk sold in Manchester had travelled to the city by train, most of it overnight.
Grain, meat and vegetables followed the same lines.</p><script>var hidden = "do not show";</script></article></body></html>"""
JOURNAL = """<html><head><title>Ignored</title>
<meta name="citation_title" content="Steam and the City">
<meta name="citation_author" content="Hale, Arthur">
<meta name="citation_author" content="Moss, Ruth">
<meta name="citation_publication_date" content="2007/05/02">
<meta name="DC.publisher" content="Northern Press">
</head><body></body></html>"""
BARE = "<html><head><title>Census of 1851, tables</title><meta name='dc.date' content='1852'></head><body>Tables</body></html>"


def cf(fragment, url="https://therailreview.org/articles/feeding-the-victorian-city", shift=0):
    before = "<html><body>\r\n<!--StartFragment-->"
    after = "<!--EndFragment-->\r\n</body></html>"
    template = "Version:0.9\r\nStartHTML:{:010d}\r\nEndHTML:{:010d}\r\nStartFragment:{:010d}\r\nEndFragment:{:010d}\r\n"
    if url:
        template += f"SourceURL:{url}\r\n"
    head = len(template.format(0, 0, 0, 0).encode("utf-8"))
    start = head + len(before.encode("utf-8"))
    end = start + len(fragment.encode("utf-8"))
    total = end + len(after.encode("utf-8"))
    return (template.format(head, total, start + shift, end + shift) + before + fragment + after).encode("utf-8")


def make_pdf(target):
    import pymupdf

    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), "Contents", fontsize=11)
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(72, 72, 400, 400), PASSAGE, fontsize=11)
        doc.set_metadata({"title": "Iron Roads", "author": "Arthur Hale"})
        doc.save(target)
    return target


def png_size(data):
    return struct.unpack(">II", data[16:24]) if data and data.startswith(PNG) else (0, 0)


def test_cf_html(folder):
    failures = []
    fragment = "<span>By 1860, nine in ten&nbsp;pints</span><br>of milk &amp; <b>cheese</b><script>x()</script> \u2019sold\u2019 \u2014 caf\u00e9"
    parsed = capture.cf_html(cf(fragment))
    if parsed["url"] != "https://therailreview.org/articles/feeding-the-victorian-city":
        failures.append(f"SourceURL not read: {parsed['url']!r}")
    if parsed["html"] != fragment:
        failures.append(f"fragment offsets not honoured: {parsed['html']!r}")
    if parsed["text"] != "By 1860, nine in ten pints\nof milk & cheese \u2019sold\u2019 \u2014 caf\u00e9":
        failures.append(f"fragment text is wrong: {parsed['text']!r}")
    broken = capture.cf_html(cf("<p>Only this</p>", shift=9999))
    if broken["text"] != "Only this":
        failures.append(f"bad offsets did not fall back to the markers: {broken['text']!r}")
    plain = capture.cf_html(cf("<p>No link</p>", url=None) + b"\0\0")
    if plain["url"] != "" or plain["text"] != "No link":
        failures.append(f"a fragment without SourceURL broke: {plain}")
    if capture.cf_html(cf("<p>x</p>", url="javascript:alert(1)"))["url"]:
        failures.append("a javascript: SourceURL was kept")
    page = capture.html_text(ARTICLE)
    if "do not show" in page or "Rail Review" in page or "By 1860, nine in ten pints" not in page:
        failures.append(f"page text is wrong: {page!r}")
    return failures


def test_dib(folder):
    failures = []
    width, height = 3, 2
    rows = b"".join(bytes([255, 0, 0]) * width + b"\0" * 3 for _ in range(height))
    dib = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 24, 0, len(rows), 0, 0, 0, 0) + rows
    data = capture.dib_png(dib)
    if png_size(data) != (width, height):
        failures.append(f"24-bit DIB did not become a {width}x{height} PNG")
    pixels = bytes([0, 0, 255, 0]) * width * height
    dib = struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 3, len(pixels), 0, 0, 0, 0) + struct.pack("<III", 0xFF0000, 0xFF00, 0xFF) + pixels
    if png_size(capture.dib_png(dib)) != (width, height):
        failures.append("32-bit top-down DIB with bitfields was not converted")
    if capture.dib_png(b"junk") is not None:
        failures.append("junk became a picture")
    return failures


def test_meta(folder):
    failures = []
    url = "https://therailreview.org/articles/feeding-the-victorian-city"
    found = capture.page_meta(url, ARTICLE)
    wanted = {"title": "Feeding the Victorian City", "author": "Maya Lindqvist", "site": "The Rail Review", "published": "2021-03-12", "url": url}
    if found != wanted:
        failures.append(f"article meta: {found}")
    journal = capture.page_meta("https://example.org/paper", JOURNAL)
    if journal["title"] != "Steam and the City" or journal["author"] != "Hale, Arthur; Moss, Ruth" or journal["published"] != "2007-05-02":
        failures.append(f"citation meta: {journal}")
    if journal["site"] != "Northern Press":
        failures.append(f"dc.publisher not used as site: {journal}")
    bare = capture.page_meta("https://www.census.example.gov.uk/1851", BARE)
    if bare["title"] != "Census of 1851, tables" or bare["site"] != "census.example.gov.uk" or bare["published"] != "1852" or bare["author"]:
        failures.append(f"bare page meta: {bare}")
    fields = capture.reference_fields(found)
    if fields["author"] != "Lindqvist, Maya" or fields["container"] != "The Rail Review" or fields["type"] != "website" or not fields["accessed"]:
        failures.append(f"reference fields: {fields}")
    for bad in ("file:///C:/Windows/win.ini", "ftp://example.org", "", "notaurl"):
        try:
            capture.page_meta(bad, "")
            failures.append(f"{bad!r} was accepted")
        except ValueError:
            pass
    return failures


def test_match(folder):
    failures = []
    source = "It is tempting. The railway did not follow the city. The city followed the railway. Wherever a well-known junction was placed\u2026"
    cases = [
        ("the railway did not follow the city. The city followed the railway", "exact"),
        ("\u201cThe railway did not follow the city.\u201d", "exact"),
        ('"the  railway did\nnot follow the city"', "exact"),
        ("the railway did not ... followed the railway", "exact"),
        ("the railway did not \u2026 followed the railway", "exact"),
        ("the railway did not . . . followed the railway", "exact"),
        ("[T]he railway did not follow the city", "exact"),
        ("[the] railway [line] did not follow the city", "exact"),
        ("a well\u2014known junction was placed", "exact"),
        ("a well\u2013known junction", "exact"),
        ("it is tempting", "exact"),
        ("The Railway did not follow", "changed"),
        ("the railway did not follow the town", "changed"),
        ("the railway did not follow. The city followed the railway", "changed"),
        ("the railway did really not follow the city", "changed"),
        ("bananas are a yellow fruit", "none"),
        ("", "none"),
    ]
    for quote, status in cases:
        found = capture.match(quote, source)
        if found["status"] != status:
            failures.append(f"{quote!r}: expected {status}, got {found}")
        if status == "exact" and (found["score"] != 1.0 or found["missing"] or found["extra"]):
            failures.append(f"{quote!r}: exact result is not clean: {found}")
        if status == "changed" and not 0.5 <= found["score"] < 1.0:
            failures.append(f"{quote!r}: changed score out of range: {found}")
    town = capture.match("the railway did not follow the town", source)
    if town["missing"] != ["city"] or town["extra"] != ["town"]:
        failures.append(f"changed word not reported: {town}")
    added = capture.match("the railway did really not follow the city", source)
    if added["extra"] != ["really"] or added["missing"]:
        failures.append(f"added word not reported: {added}")
    cut = capture.match("the railway did not follow. The city followed the railway", source)
    if "city" not in " ".join(cut["missing"]).lower():
        failures.append(f"dropped words not reported: {cut}")
    if capture.match("anything", "")["status"] != "none":
        failures.append("an empty source matched")
    if capture.normalize("  \u201cA\u2014b\u2019s\u00a0\u2026\ufb01ne\u201d ") != '"A-b\'s ...fine"':
        failures.append(f"normalize: {capture.normalize('  \u201cA\u2014b\u2019s\u00a0\u2026\ufb01ne\u201d ')!r}")
    return failures


def test_pdf(folder):
    failures = []
    pdf = make_pdf(folder / "Iron Roads.pdf")
    found = capture.pdf_passage(pdf, 2, "\u201cthe railway did not follow the city. The city followed the railway\u201d")
    if found["match"]["status"] != "exact" or found["page"] != 2:
        failures.append(f"quote across a hyphenated line break not found: {found['match']} page {found['page']}")
    if found["text"] != "The railway did not follow the city. The city followed the railway.":
        failures.append(f"passage text: {found['text']!r}")
    if not found["context"].startswith("The evidence suggests the opposite.") or "Wherever a junction" not in found["context"]:
        failures.append(f"context: {found['context']!r}")
    width, height = png_size(found["png"])
    if not (100 < width < 1700 and 20 < height < width):
        failures.append(f"snapshot is not a cropped PNG: {width}x{height}")
    if found.get("size") != [width, height]:
        failures.append(f"snapshot size should travel with the marks: {found.get('size')} vs {width}x{height}")
    kinds = sorted({mark["kind"] for mark in found.get("marks") or []})
    if "highlight" not in kinds or "box" not in kinds:
        failures.append(f"a PDF snapshot should carry editable highlight and box marks: {kinds}")
    import pymupdf

    with pymupdf.open(stream=found["png"], filetype="png") as shot:
        pixels = shot[0].get_pixmap()
        samples = pixels.samples
        step = pixels.n
        yellow = sum(1 for index in range(0, len(samples) - step + 1, step) if samples[index] > 220 and samples[index + 1] > 190 and samples[index + 2] < 120)
    if yellow:
        failures.append(f"a PDF snapshot should be a clean picture with no baked highlight: {yellow} yellow pixels")
    elsewhere = capture.pdf_passage(pdf, 1, "the city followed the railway")
    if elsewhere["page"] != 2 or elsewhere["match"]["status"] != "exact":
        failures.append(f"quote on another page not found: {elsewhere['page']} {elsewhere['match']}")
    changed = capture.pdf_passage(pdf, 2, "the railway did not follow the town")
    if changed["match"]["status"] != "changed" or not changed["png"]:
        failures.append(f"changed quote: {changed['match']}")
    missing = capture.pdf_passage(pdf, 2, "bananas are a yellow fruit")
    if missing["text"] or missing["png"]:
        failures.append("an absent quote produced a passage")
    essay = folder / "Steam.txt"
    essay.write_text("title: Steam\n---\n", encoding="utf-8")
    made = capture.from_pdf(essay, pdf, 2, "The city followed the railway")
    entry = made["evidence"]
    if (
        entry["kind"] != "pdf"
        or entry["origin"] != "Iron Roads.pdf"
        or entry["page"] != 2
        or entry["title"] != "Iron Roads"
        or entry["author"] != "Arthur Hale"
    ):
        failures.append(f"pdf evidence: {entry}")
    if not (folder / "Steam.evidence" / f"{entry['id']}.png").read_bytes().startswith(PNG):
        failures.append("pdf snapshot not saved")
    if made["fields"]["author"] != "Hale, Arthur" or made["fields"]["title"] != "Iron Roads":
        failures.append(f"pdf fields: {made['fields']}")
    for bad in ((pdf, 2, "bananas are a yellow fruit"), (folder / "none.pdf", 1, "x"), (pdf, 2, "  ")):
        try:
            capture.from_pdf(essay, *bad)
            failures.append(f"{bad} did not fail")
        except ValueError:
            pass
    return failures


def test_save(folder):
    failures = []
    essay = folder / "Steam Power.txt"
    essay.write_text("title: Steam\n---\n", encoding="utf-8")
    if capture.listing(essay) != []:
        failures.append("a new essay has evidence")
    one = capture.save(
        essay, {"text": "The railway did not follow the city.", "page": "88", "origin": "Iron Roads.pdf", "kind": "pdf", "png": PNG + b"rest", "bogus": 1}
    )
    two = capture.save(
        essay,
        {
            "text": "By 1860, nine in ten pints",
            "origin": "https://example.org",
            "kind": "web",
            "url": "https://example.org",
            "captured": "2030-01-01T00:00:00Z",
        },
    )
    folder_path = folder / "Steam Power.evidence"
    if one["id"] == two["id"] or not capture.IDENT.match(one["id"]) or len(one["id"]) > 10:
        failures.append(f"ids are not short and unique: {one['id']} {two['id']}")
    stored = json.loads((folder_path / f"{one['id']}.json").read_text(encoding="utf-8"))
    if stored != one or set(stored) != {"id", "ref", "text", "page", "origin", "captured", "kind"} or stored["page"] != 88:
        failures.append(f"stored record: {stored}")
    if not stored["captured"].endswith("Z") or "T" not in stored["captured"]:
        failures.append(f"captured is not ISO UTC: {stored['captured']}")
    if (folder_path / f"{one['id']}.png").read_bytes() != PNG + b"rest" or (folder_path / f"{two['id']}.png").exists():
        failures.append("png sidecar wrong")
    if list(folder_path.glob(".*")):
        failures.append("temporary files were left behind")
    listed = capture.listing(essay)
    if [item["id"] for item in listed] != [one["id"], two["id"]] or listed[0]["png"] != f"Steam Power.evidence/{one['id']}.png" or listed[1]["png"]:
        failures.append(f"listing: {listed}")
    (folder_path / "broken.json").write_text("{", encoding="utf-8")
    (folder_path / "liar.json").write_text(json.dumps({"id": "other"}), encoding="utf-8")
    if len(capture.listing(essay)) != 2:
        failures.append("broken records were listed")
    again = capture.save(essay, {**one, "ref": "hale2007"})
    if again["id"] != one["id"] or again["captured"] != one["captured"] or again["ref"] != "hale2007":
        failures.append(f"updating a record lost data: {again}")
    if capture.check(essay, one["id"], "the railway did not follow the city")["status"] != "exact":
        failures.append("check did not match the stored text")
    for bad in ("../x", "missing", ""):
        try:
            capture.check(essay, bad, "x")
            failures.append(f"check accepted id {bad!r}")
        except ValueError:
            pass
    web = capture.from_clipboard(
        essay,
        {"text": "By 1860, nine in ten pints of milk", "url": "https://therailreview.org/a", "html": "", "image": None},
        capture.page_meta("https://therailreview.org/a", ARTICLE),
    )
    entry = web["evidence"]
    if entry["kind"] != "web" or entry["url"] != "https://therailreview.org/a" or entry["author"] != "Maya Lindqvist" or entry["published"] != "2021-03-12":
        failures.append(f"web capture: {entry}")
    if web["fields"].get("title") != "Feeding the Victorian City":
        failures.append(f"web fields: {web['fields']}")
    text = capture.from_clipboard(essay, {"text": "Some words", "url": "", "html": "", "image": None})
    if text["evidence"]["kind"] != "text" or text["evidence"]["origin"] != "clipboard" or text["fields"]:
        failures.append(f"text capture: {text}")
    try:
        capture.from_clipboard(essay, {"text": "  ", "url": "", "html": "", "image": None})
        failures.append("an empty clipboard was saved")
    except ValueError:
        pass
    return failures


def ocr_image(target):
    import pymupdf

    with pymupdf.open() as doc:
        page = doc.new_page(width=520, height=120)
        page.insert_text((20, 50), "The railway did not follow the city.", fontsize=20)
        page.insert_text((20, 90), "The city followed the railway.", fontsize=20)
        page.get_pixmap(dpi=144).save(target)
    return target


def test_ocr(folder):
    picture = ocr_image(folder / "page.png")
    found = capture.ocr(picture)
    if not found:
        print("     skip ocr: Windows OCR is not available here")
        return []
    failures = []
    if capture.match("The railway did not follow the city. The city followed the railway", found)["status"] == "none":
        failures.append(f"ocr text: {found!r}")
    if capture.ocr(folder / "missing.png") != "":
        failures.append("ocr of a missing file returned text")
    essay = folder / "Photo.txt"
    essay.write_text("title: Photo\n---\n", encoding="utf-8")
    made = capture.from_clipboard(essay, {"text": "", "url": "", "html": "", "image": picture.read_bytes()})["evidence"]
    if made["kind"] != "image" or "railway" not in made["text"] or not (folder / "Photo.evidence" / f"{made['id']}.png").is_file():
        failures.append(f"image capture: {made}")
    return failures


def serve_module(folder):
    os.environ["ESSAY_BUILDER_DATA"] = str(folder / "data")
    os.environ["ESSAY_BUILDER_ESSAYS"] = str(folder / "essays")
    (folder / "data").mkdir()
    (folder / "essays").mkdir()
    import serve

    return serve


def with_sidecars(essay):
    essay.write_text("title: Steam\n---\n", encoding="utf-8")
    essay.with_name(f"{essay.stem}.board.json").write_text('{"version": 1, "nodes": [], "inbox": []}', encoding="utf-8")
    essay.with_name(f"{essay.stem}.record.jsonl").write_text("{}\n", encoding="utf-8")
    return capture.save(essay, {"text": "The railway did not follow the city.", "png": PNG})


def sidecar_names(essay):
    stem = Path(essay).stem
    found = {f"{stem}.board.json", f"{stem}.record.jsonl"} & {item.name for item in Path(essay).parent.iterdir()}
    return {name.replace(stem, "*") for name in found} | ({"*.evidence"} if capture.listing(essay) else set())


def test_sidecars(folder):
    failures = []
    serve = SERVE
    essays = serve.ESSAYS
    essay = essays / "Steam.txt"
    entry = with_sidecars(essay)
    everything = {"*.board.json", "*.record.jsonl", "*.evidence"}
    renamed = Path(serve.STATE.rename_file(str(essay), "Steam Power"))
    if sidecar_names(renamed) != everything or sidecar_names(essay):
        failures.append(f"rename left sidecars behind: {sidecar_names(renamed)} / {sidecar_names(essay)}")
    if capture.listing(renamed)[0]["id"] != entry["id"]:
        failures.append("evidence changed in the rename")
    copied = Path(serve.STATE.copy_file(str(renamed)))
    if sidecar_names(copied) != everything or sidecar_names(renamed) != everything:
        failures.append(f"copy did not carry sidecars: {sidecar_names(copied)}")
    token = serve.STATE.trash(str(copied))
    if copied.exists() or sidecar_names(copied):
        failures.append(f"trash left sidecars: {sidecar_names(copied)}")
    restored = Path(serve.STATE.untrash(token))
    if restored != copied or sidecar_names(restored) != everything:
        failures.append(f"untrash did not bring sidecars back: {sidecar_names(restored)}")
    plain = essays / "Plain.txt"
    plain.write_text("title: Plain\n---\n", encoding="utf-8")
    moved = Path(serve.STATE.rename_file(str(plain), "Plain Two"))
    if not moved.is_file() or sidecar_names(moved):
        failures.append("an essay without sidecars did not rename cleanly")
    return failures


def post(base, route, body):
    request = urllib.request.Request(base + route.lstrip("/"), json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def test_routes(folder):
    failures = []
    serve = SERVE
    essay = serve.ESSAYS / "Routes.txt"
    essay.write_text("title: Routes\n---\n", encoding="utf-8")
    other = serve.ESSAYS / "Other.txt"
    other.write_text("title: Other\n---\n", encoding="utf-8")
    pdf = make_pdf(folder / "Iron Roads.pdf")
    server, base = serve.create(str(essay), watching=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        made = post(base, "/api/capture_pdf", {"path": str(essay), "pdf": str(pdf), "page": 2, "quote": "the city followed the railway"})
        ident = made.get("evidence", {}).get("id")
        if not ident or made["match"]["status"] != "exact":
            failures.append(f"capture_pdf: {made}")
        listed = post(base, "/api/evidence", {"path": str(essay)})
        if [item["id"] for item in listed.get("items", [])] != [ident]:
            failures.append(f"evidence: {listed}")
        checked = post(base, "/api/evidence_match", {"path": str(essay), "id": ident, "quote": "The city followed the town"})
        if checked.get("status") != "changed":
            failures.append(f"evidence_match: {checked}")
        stale = post(base, "/api/capture_pdf", {"path": str(other), "pdf": str(pdf), "page": 2, "quote": "the city"})
        if not stale.get("stale") or capture.listing(other):
            failures.append(f"stale path was not refused: {stale}")
        bad = post(base, "/api/capture_url", {"url": "file:///C:/Windows/win.ini"})
        if bad.get("error") != "Paste a web link":
            failures.append(f"capture_url accepted a file link: {bad}")
        missing = post(base, "/api/evidence_match", {"path": str(essay), "id": "nope", "quote": "x"})
        if missing.get("error") != "That evidence was not found":
            failures.append(f"evidence_match on a missing id: {missing}")
    finally:
        server.shutdown()
        server.server_close()
        serve.STATE.path = None
    return failures


def test_paste(folder):
    failures = []
    url = "https://therailreview.org/articles/feeding-the-victorian-city"
    real = capture.page_meta
    capture.page_meta = lambda link, html=None: real(link, ARTICLE)
    try:
        quote = "The trains broke that ring."
        found = capture.source_from_paste(quote, {"text": quote, "url": url}).get("source") or {}
        if (found.get("author"), found.get("container"), found.get("url"), found.get("title")) != (
            "Lindqvist, Maya",
            "The Rail Review",
            url,
            "Feeding the Victorian City",
        ):
            failures.append(f"a copied passage should give its page as the source: {found}")
        other = capture.source_from_paste("A different passage entirely", {"text": quote, "url": url}).get("source") or {}
        if other.get("container") or other.get("url"):
            failures.append(f"a passage from elsewhere must not use the copied page: {other}")
    finally:
        capture.page_meta = real
    cases = {
        "Hale, A. (2019). Iron roads: Railways and the making of modern Britain. Halden Press.": {
            "type": "book",
            "author": "Hale, A.",
            "date": "2019",
            "title": "Iron roads: Railways and the making of modern Britain",
            "publisher": "Halden Press",
        },
        "Lindqvist, M., & Hale, A. (2021). Feeding the Victorian city. The Rail Review, 12(3), 45-67.": {
            "type": "article",
            "author": "Lindqvist, M.; Hale, A.",
            "date": "2021",
            "title": "Feeding the Victorian city",
            "container": "The Rail Review",
            "volume": "12",
            "issue": "3",
            "pages": "45-67",
        },
        "Hale, Arthur, and Maya Lindqvist. Iron Roads. Halden Press, 2019.": {
            "type": "book",
            "author": "Hale, Arthur; Lindqvist, Maya",
            "date": "2019",
            "title": "Iron Roads",
            "publisher": "Halden Press",
        },
        "Iron Roads": {"type": "book", "title": "Iron Roads"},
    }
    for text, wanted in cases.items():
        got = capture.source_from_paste(text, {"text": "", "url": ""}).get("source")
        if got != wanted:
            failures.append(f"{text[:40]!r} gave {got}")
    for bad in ("", "word " * 80):
        if "error" not in capture.source_from_paste(bad, {"text": "", "url": ""}):
            failures.append(f"{bad[:20]!r} should be refused")
    essay = folder / "Essay.txt"
    essay.write_text("title: Test\n---\n# Intro\n", encoding="utf-8")
    page = capture.page_copy(essay, url, "@lindqvist2021", ARTICLE)
    if (
        page.get("kind") != "page"
        or page.get("ref") != "@lindqvist2021"
        or "nine in ten pints" not in page.get("text", "")
        or "do not show" in page.get("text", "")
    ):
        failures.append(f"a page copy should keep the readable text and its source: {page}")
    if page.get("title") != "Feeding the Victorian City" or not any(item["id"] == page["id"] for item in capture.listing(essay)):
        failures.append(f"the page copy should be listed with its title: {page.get('title')}")
    return failures


READER_PAGE = """<!doctype html><html><head><title>Iron Roads | The Rail Review</title>
<meta property="og:title" content="Iron Roads"><meta property="og:site_name" content="The Rail Review">
<meta property="og:image" content="/pics/lead.jpg"><meta name="author" content="Arthur Hale">
<meta property="article:published_time" content="2020-05-04"></head>
<body><header class="site-header"><nav><a href="/">Home</a><a href="/news">News</a></nav></header>
<div class="ad-slot">Advertisement</div>
<main><article><h1>Iron Roads</h1><p class="byline">By Arthur Hale</p>
<p>The first lines were short, cheap and local.</p>
<h2>Faster goods</h2>
<p>Within a decade, perishable goods crossed the country in a night.</p>
<blockquote><p>The timetable became the clock of the nation.</p></blockquote>
<figure><img src="/pics/map.png" width="600" height="400" alt="Map"><figcaption>The network in 1850.</figcaption></figure>
<img src="/pixel.gif" width="1" height="1">
<ul><li>Milk</li><li>Coal</li></ul>
<div class="share-tools">Share this</div>
<aside class="related">Related stories</aside>
</article></main>
<footer>Copyright The Rail Review</footer></body></html>"""


def test_reader(folder):
    failures = []
    found = capture.page_reader("http://example.test/a/iron-roads", READER_PAGE)
    kinds = [(block["t"], block.get("text") or block.get("src")) for block in found["blocks"]]
    want = [
        ("p", "The first lines were short, cheap and local."),
        ("h", "Faster goods"),
        ("p", "Within a decade, perishable goods crossed the country in a night."),
        ("q", "The timetable became the clock of the nation."),
        ("img", "http://example.test/pics/map.png"),
        ("li", "Milk"),
        ("li", "Coal"),
    ]
    if kinds != want:
        failures.append(f"the reader should keep only the article: {kinds}")
    if found["blocks"][4].get("caption") != "The network in 1850.":
        failures.append(f"a figure should keep its caption: {found['blocks'][4]}")
    if (found["title"], found["byline"], found["date"], found["site"], found["image"]) != (
        "Iron Roads",
        "Arthur Hale",
        "2020-05-04",
        "The Rail Review",
        "http://example.test/pics/lead.jpg",
    ):
        failures.append(f"the reader should keep the page details: {found}")
    essay = folder / "Reader.txt"
    essay.write_text("title: Reader\n---\n", encoding="utf-8")
    pages = []
    original = capture.fetch_page
    capture.fetch_page = lambda url: pages.append(url) or READER_PAGE
    try:
        fields = {"type": "website", "url": "http://example.test/a/iron-roads"}
        first = capture.source_view(essay, fields)
        second = capture.source_view(essay, fields)
        fresh = capture.source_view(essay, fields, refresh=True)
    finally:
        capture.fetch_page = original
    if first["cached"] or not second["cached"] or fresh["cached"] or len(pages) != 2 or second["blocks"] != first["blocks"]:
        failures.append(f"a page should be read once and then kept as a snapshot: {len(pages)} {first['cached']} {second['cached']}")
    if capture.listing(essay):
        failures.append("snapshots should not show up as evidence")
    book = capture.source_view(essay, {"type": "book", "title": "Iron Roads"})
    if book.get("kind") != "book" or book.get("cover"):
        failures.append(f"a book without an ISBN should open without the web: {book}")
    try:
        capture.source_view(essay, {"type": "website", "url": "http://127.0.0.1:9/missing"})
        failures.append("a page that cannot load should raise")
    except ValueError as error:
        if str(error) != "Couldn't load this page":
            failures.append(f"the failure should be plain: {error}")
    quote = capture.source_quote(essay, {"ref": "@hale2020", "text": "  the clock of\n the nation ", "locator": "para. 3", "url": "http://example.test/a"})
    if quote.get("kind") != "quote" or quote.get("text") != "the clock of the nation" or quote.get("locator") != "para. 3" or quote.get("ref") != "@hale2020":
        failures.append(f"a quote should keep its citation and place: {quote}")
    return failures


TESTS = [test_cf_html, test_dib, test_meta, test_paste, test_reader, test_match, test_pdf, test_save, test_ocr, test_sidecars, test_routes]
SERVE = None


def main():
    global SERVE
    failures, passed = [], 0
    with tempfile.TemporaryDirectory() as home:
        SERVE = serve_module(Path(home))
        for test in TESTS:
            with tempfile.TemporaryDirectory() as temp:
                found = test(Path(temp))
            if found:
                failures += [f"{test.__name__}: {line}" for line in found]
                print(f"FAIL {test.__name__}")
            else:
                passed += 1
                print(f"ok   {test.__name__}")
        SERVE.STATE.pool.shutdown(wait=False)
    print(f"{passed}/{len(TESTS)} passed")
    if failures:
        print("\n".join(failures))
        sys.exit(1)
    print("OK: clipboard parsing, page details, pasted sources, quote matching, PDF snapshots and evidence files all hold")


if __name__ == "__main__":
    main()
