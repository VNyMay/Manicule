import base64
import http.server
import json
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "studio"))

from e2e import App

KINDS = ["crop", "banner", "fullpage", "sidecap", "labelled", "beforeafter", "photogrid", "portrait", "screenshot", "linkcard", "videocard", "readinglist", "bookcard", "socialpost", "barcode", "wifi", "vcard", "eventqr", "icons", "flags"]
HEAD = "title: Media test\ncover: no\ncontents: no\n---\n\n# Media\n\nSome words before.\n\n"
SAMPLES = {
    "crop": ([":::crop", "src: pics/wide.jpg", "ratio: 1:1", "shape: circle", "focus: top", "zoom: 1.4", "caption: A round crop.", ":::"], ["km-crop", "km-circle", "Figure 1"]),
    "banner": ([":::banner", "src: pics/wide.jpg", "source: Photo: test", ":::"], ["km-banner", "Photo: test"]),
    "fullpage": ([":::fullpage", "src: pics/wide.jpg", "caption: A whole page.", ":::"], ["km-plate", "A whole page."]),
    "sidecap": ([":::sidecap", "src: pics/wide.jpg", "side: left", "width: 50%", "caption: Beside the picture.", ":::"], ["km-sidecap", "km-cap-left", "Beside the picture."]),
    "labelled": ([":::labelled", "src: pics/wide.jpg", "style: labels", "scale: 10 cm = 20%", "---", "20%, 30% | Left part", "80%, 60% | Right part", "50%, 50% | Middle", ":::"], ["km-label-svg", "Left part", "10 cm"]),
    "beforeafter": ([":::beforeafter", "before: pics/wide.jpg", "after: pics/tall.jpg", "ratio: 3:2", "style: split", "labels: Then, Now", ":::"], ["km-split", "Then", "Now"]),
    "photogrid": ([":::photogrid", "layout: feature", "cols: 3", "---", "pics/wide.jpg | One", "pics/tall.jpg | Two", "pics/wide.jpg | Three", ":::"], ["km-feature", "km-has-sub", "Three"]),
    "portrait": ([":::portrait", "src: pics/tall.jpg", "name: Ada Lovelace", "role: Mathematician", "quote: yes", "---", "Words she said.", ":::"], ["km-pt-quote", "Ada Lovelace", "Words she said."]),
    "screenshot": ([":::screenshot", "src: pics/wide.jpg", "address: https://www.example.com/a/page?utm_source=x", ":::"], ["km-browser", "example.com/a/page"]),
    "linkcard": ([":::linkcard", "link: https://example.com/story", "title: A story", "site: Example", "image: pics/wide.jpg", ":::"], ["km-link", "A story", "example.com/story"]),
    "videocard": ([":::videocard", "link: https://www.youtube.com/watch?v=aqz-KE-bpKQ", "title: A film", "channel: Blender", "length: 10:34", "image: pics/wide.jpg", ":::"], ["km-video", "10:34", "Blender"]),
    "readinglist": ([":::readinglist", "numbers: yes", "---", "First | https://example.com/one | A note", "https://example.org/two", ":::"], ["km-reading", "A note", "example.org/two"]),
    "bookcard": ([":::bookcard", "isbn: 978-0-306-40615-7", "title: A Book", "author: A. Writer", "publisher: Press", "year: 2001", "cover: pics/tall.jpg", "---", "A short note.", ":::"], ["km-book", "A Book", "A short note."]),
    "socialpost": ([":::socialpost", "name: City Museum", "handle: citymuseum", "date: 3 May 2026", "platform: Post", "link: https://example.com/p/1", "---", "Opening on Saturday.", ":::"], ["km-post", "@citymuseum", "Opening on Saturday."]),
    "barcode": ([":::barcode", "type: ean13", "---", "5901234123457 | Shelf", ":::"], ["km-code-svg", "Shelf"]),
    "wifi": ([":::wifi", "network: Cafe Guest", "password: tea-and-cake", "label: Guest Wi-Fi", ":::"], ["km-wifi", "Cafe Guest", "tea-and-cake"]),
    "vcard": ([":::vcard", "name: Ada Lovelace", "job: Analyst", "email: ada@example.com", ":::"], ["km-vcard", "Ada Lovelace", "ada@example.com"]),
    "eventqr": ([":::eventqr", "title: Spring concert", "start: 2027-03-14 19:00", "end: 21:00", "place: Town Hall", ":::"], ["km-event", "Sunday 14 March 2027, 19:00 to 21:00", "Town Hall"]),
    "icons": ([":::icons", "layout: list", "colour: accent", "---", "truck | Free delivery | Always", "leaf | Recycled", ":::"], ["km-icons", "Free delivery", "var(--accent)"]),
    "flags": ([":::flags", "---", "France", "Japan | Host", "England", ":::"], ["km-flags", "Japan", "Host"]),
}
BAD = [
    ([":::crop", "src: pics/wide.jpg", "ratio: wide-ish", ":::"], "ratio must look like"),
    ([":::crop", "src: pics/missing.jpg", ":::"], "image not found"),
    ([":::crop", "src: pics/wide.jpg", "focus: somewhere", ":::"], "focus must be"),
    ([":::labelled", "src: pics/wide.jpg", "---", "here | Label", ":::"], "across%, down%"),
    ([":::labelled", "src: pics/wide.jpg", "---", "120%, 30% | Off", ":::"], "off the picture"),
    ([":::beforeafter", "before: pics/wide.jpg", ":::"], "needs both pictures"),
    ([":::photogrid", "cols: 9", "---", "pics/wide.jpg", ":::"], "cols must be"),
    ([":::barcode", "type: ean13", "---", "5901234123458", ":::"], "check digit"),
    ([":::barcode", "type: ean13", "---", "59012", ":::"], "needs 12 digits"),
    ([":::barcode", "type: laser", "---", "123", ":::"], "type must be one of"),
    ([":::wifi", "network: Home", "security: magic", ":::"], "security must be"),
    ([":::vcard", "name: Ada", "email: not-an-address", ":::"], "does not look like an email"),
    ([":::eventqr", "title: Party", "start: someday", ":::"], "start must be a date"),
    ([":::eventqr", "title: Party", "start: 2027-03-14 19:00", "end: 2027-03-13 10:00", ":::"], "ends before it starts"),
    ([":::icons", "---", "truk | Delivery", ":::"], "did you mean 'truck'"),
    ([":::flags", "---", "Atlantis", ":::"], "no flag found"),
    ([":::videocard", "link: https://example.com/v", "length: long", ":::"], "length must look like"),
    ([":::readinglist", "---", "Just a title", ":::"], "needs a web address"),
    ([":::bookcard", "title: A", "isbn: 12345", ":::"], "10 or 13 digits"),
]
SCANS = [
    ("ean13", "5901234123457", "EAN-13", "5901234123457"),
    ("ean8", "96385074", "EAN-8", "96385074"),
    ("upca", "036000291452", "UPC-A EAN-13", "036000291452"),
    ("upce", "01234565", "UPC-E EAN-13", "012345000065"),
    ("isbn", "978-0-306-40615-7", "EAN-13", "9780306406157"),
    ("code128", "MANICULE-2026", "Code 128", "MANICULE-2026"),
    ("code39", "HELLO-39", "Code 39", "HELLO-39"),
    ("itf14", "15400141288763", "ITF", "15400141288763"),
    ("datamatrix", "https://example.com/dm", "Data Matrix", "https://example.com/dm"),
    ("pdf417", "Manicule PDF417", "PDF417", "Manicule PDF417"),
    ("aztec", "Aztec 42", "Aztec", "Aztec 42"),
]


def pictures(folder):
    from PIL import Image, ImageDraw

    pics = folder / "pics"
    pics.mkdir(parents=True, exist_ok=True)
    for name, size in (("wide.jpg", (1800, 1200)), ("tall.jpg", (1000, 1400))):
        image = Image.new("RGB", size, (70, 110, 150))
        draw = ImageDraw.Draw(image)
        for k in range(0, size[0], 60):
            draw.rectangle([k, 0, k + 30, size[1]], fill=(200, 160 - k % 120, 90))
        image.save(pics / name, quality=90)


def compiled(folder, lines, name="a.txt"):
    from lib.parse import compile_text

    path = folder / name
    text = HEAD + "\n".join(lines) + "\n\nSome words after.\n"
    path.write_text(text, encoding="utf-8")
    _, _, body, _, report = compile_text(path, text)
    return body, report


def built(folder, text, name):
    import subprocess

    path = folder / f"{name}.txt"
    path.write_text(text, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(path), str(folder / f"{name}.pdf")], capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert done.returncode == 0, f"the document should build: {done.stdout[-600:]}{done.stderr[-600:]}"
    return folder / f"{name}.pdf", done.stdout + done.stderr


def decoded(pdf):
    import pymupdf
    import zxingcpp
    from PIL import Image

    found = []
    with pymupdf.open(pdf) as doc:
        for page in doc:
            pix = page.get_pixmap(dpi=300)
            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            for item in zxingcpp.read_barcodes(image):
                xs = [item.position.top_left.x, item.position.top_right.x, item.position.bottom_left.x, item.position.bottom_right.x]
                found.append((str(item.format), item.text, (max(xs) - min(xs)) / 300 * 25.4))
    return found


def test_every_block_builds_and_prints_what_it_should():
    from lib.kits import KIT_DIRECTIVES, KITS

    owners = [kit.__module__ for kit in KITS if set(KINDS) & set(getattr(kit, "DIRS", ()))]
    assert owners == ["lib.kits.media"], f"media block names must belong to the media kit only: {owners}"
    missing = set(KINDS) - KIT_DIRECTIVES
    assert not missing, f"blocks not registered: {missing}"
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        pictures(folder)
        for kind in KINDS:
            lines, wanted = SAMPLES[kind]
            body, report = compiled(folder, lines)
            assert not report.errors, f"{kind} should build cleanly: {report.errors}"
            noisy = [item for item in report.warnings if "dpi" not in item]
            assert not noisy, f"{kind} should not warn: {noisy}"
            for word in wanted:
                assert word in body, f"{kind} should print '{word}'"
        body, _ = compiled(folder, [":::labelled", "src: pics/wide.jpg", "---", "10%, 10% | A", "20%, 20% | B", "30%, 30% | C", ":::"])
        assert body.count('class="km-mark"') == 3, "three numbered markers should be drawn"
        body, _ = compiled(folder, [":::icons", "---", "truck | A", "leaf | B", "phone | C", ":::"])
        assert body.count('class="km-glyph"') == 3, "three icons should be drawn"
        body, _ = compiled(folder, [":::flags", "---", "France", "Kenya", ":::"])
        assert body.count('class="km-flag"') == 2, "two flags should be drawn"


def test_empty_starters_print_nothing():
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        for kind in KINDS:
            body, report = compiled(folder, [f":::{kind}", ":::"])
            assert not report.errors, f"an empty {kind} must not be an error: {report.errors}"
            assert "km-" not in body, f"an empty {kind} must print nothing"


def test_bad_options_give_plain_problems():
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        pictures(folder)
        for lines, words in BAD:
            body, report = compiled(folder, lines)
            said = " ".join(report.errors + report.warnings)
            assert words in said, f"{lines[0]} with a bad option should say '{words}', said: {said[:300]}"
            assert "Traceback" not in said and "Error:" not in said.replace("ERROR", ""), f"problems must be plain words: {said[:200]}"


def test_every_code_scans_at_its_printed_size():
    rows = "\n\n".join(f":::barcode\ntype: {kind}\n---\n{value}\n:::" for kind, value, _, _ in SCANS)
    extra = (
        ":::wifi\nnetwork: Cafe Guest\npassword: tea;and,cake\n:::\n\n"
        ":::vcard\nname: Ada Lovelace\njob: Analyst\norg: Engines\nphone: +44 20 7946 0000\nemail: ada@example.com\nweb: https://example.com\naddress: 12 Harbour Road, London\n:::\n\n"
        ":::eventqr\ntitle: Spring concert\nstart: 2027-03-14 19:00\nend: 21:00\nplace: Town Hall\n:::\n\n"
        ":::readinglist\nqr: yes\n---\nOne | https://example.com/a-long-address/with/several/parts\n:::\n"
    )
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        pdf, _ = built(folder, HEAD + rows + "\n\n" + extra, "codes")
        found = decoded(pdf)
    texts = {text for _, text, _ in found}
    for kind, value, form, text in SCANS:
        hits = [item for item in found if item[1].endswith(text) or item[1] == text]
        assert hits, f"the {kind} code '{value}' must scan; found {sorted(texts)}"
        assert any(name in item[0] for item in hits for name in form.split()), f"{kind} scanned as the wrong type: {hits}"
    ean = next(item for item in found if item[1] == "5901234123457")
    assert abs(ean[2] - 31.35) < 1.0, f"an EAN-13 at medium size must be 31.35 mm of bars wide (100%), not {ean[2]:.2f} mm"
    assert "WIFI:T:WPA;S:Cafe Guest;P:tea\\;and\\,cake;;" in texts, f"the Wi-Fi code must carry the network: {texts}"
    assert any(text.startswith("BEGIN:VCARD") and "FN:Ada Lovelace" in text and "EMAIL:ada@example.com" in text for text in texts), "the contact code must scan as a vCard"
    assert any(text.startswith("BEGIN:VEVENT") and "DTSTART:20270314T190000" in text and "DTEND:20270314T210000" in text for text in texts), "the event code must scan as a calendar event"
    assert "https://example.com/a-long-address/with/several/parts" in texts, "the reading list QR must carry the full address"


def test_code_text_stays_with_its_code():
    import re

    values = [(kind, value) for kind, value, _, _ in SCANS] + [("isbn", "978-0-306-40615-7+51299"), ("ean13", "5901234123457+12")]
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        for kind, value in values:
            for size in ("small", "medium", "large"):
                body, report = compiled(folder, [":::barcode", f"type: {kind}", f"size: {size}", "text: yes", "---", value, ":::"])
                assert not report.errors, f"{kind} {value}: {report.errors}"
                svg = re.search(r'<svg class="km-code-svg" viewBox="0 0 ([\d.]+) ([\d.]+)"(.*?)</svg>', body, re.S)
                width, height = float(svg.group(1)), float(svg.group(2))
                for x, y in re.findall(r'<text x="([\d.-]+)" y="([\d.-]+)"', svg.group(3)):
                    assert -6 <= float(x) <= width + 6 and 0 < float(y) <= height + 0.5, f"{kind} {value} ({size}): text at {x}, {y} falls outside the code ({width} x {height})"


def test_full_page_picture_reaches_the_paper_edges():
    import pymupdf

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        pictures(folder)
        pdf, _ = built(folder, HEAD + ":::fullpage\nsrc: pics/wide.jpg\n:::\n\nAfter.\n", "plate")
        with pymupdf.open(pdf) as doc:
            boxes = [(page.rect, [block["bbox"] for block in page.get_text("dict")["blocks"] if block["type"] == 1]) for page in doc]
            words = [page.get_text().split() for page in doc]
    plate = [(index, rect, found[0]) for index, (rect, found) in enumerate(boxes) if found]
    assert plate, "the full-page picture should be in the PDF"
    index, rect, box = plate[0]
    assert box[0] <= 1 and box[1] <= 1 and box[2] >= rect.width - 1 and box[3] >= rect.height - 1, f"the picture should cover the whole sheet: {box} on {rect}"
    assert not any(word.isdigit() for word in words[index]), f"the full-page picture must not carry a page number: {words[index]}"
    assert str(index + 2) in words[index + 1], f"numbering should continue after the picture page: {words[index + 1]}"


def test_printed_words_are_never_doubled():
    import pymupdf

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        pictures(folder)
        text = HEAD + "\n\n".join("\n".join(SAMPLES[kind][0]) for kind in ("labelled", "linkcard", "wifi", "icons")) + "\n"
        pdf, _ = built(folder, text, "words")
        with pymupdf.open(pdf) as doc:
            words = " ".join(page.get_text() for page in doc)
    for word in ("10 cm", "Left part", "A story", "Cafe Guest", "Free delivery"):
        assert words.count(word) == 1, f"'{word}' should be in the PDF text once, found {words.count(word)} times"


def test_document_qr_scans_at_every_size():
    import segno

    link = "https://example.com/register/for-the-spring-concert?seat=12"
    modules = len(segno.make(link, error="m", micro=False).matrix)
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        text = HEAD + "\n\n".join(f":::qr\nlink: {link}\nsize: {size}\nlabel: {size}\n:::" for size in ("small", "medium", "large")) + "\n"
        pdf, _ = built(folder, text, "qr")
        found = sorted(item[2] for item in decoded(pdf) if item[1] == link)
    assert len(found) == 3, f"all three :::qr sizes must scan, {len(found)} did"
    for got, size in zip(found, (22, 32, 46)):
        want = size * modules / (modules + 8)
        assert abs(got - want) < want * 0.06, f"a {size} mm :::qr should print its code {want:.1f} mm wide, not {got:.1f} mm"


def test_codes_are_drawn_by_one_shared_helper():
    allowed = ROOT / "engine" / "lib" / "codes.py"
    found = []
    for path in sorted((ROOT / "engine").rglob("*.py")):
        if path == allowed or "node_modules" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        for word in ("segno.make", "svg_inline", "create_barcode", "crispEdges"):
            if word in text:
                found.append(f"{path.relative_to(ROOT)}: {word}")
    assert not found, f"QR codes and barcodes must be drawn by engine/lib/codes.py: {found}"


def kit_examples():
    import subprocess

    dump = "const fs = require('fs'); const out = []; const registerKit = (spec) => spec.kinds.forEach((k) => out.push([k.kind, k.template || []])); for (const f of fs.readdirSync('.').filter((f) => /^kit-(?!bundle).*\\.js$/.test(f))) new Function('registerKit', fs.readFileSync(f, 'utf8'))(registerKit); process.stdout.write(JSON.stringify(out));"
    done = subprocess.run(["node", "-e", dump], cwd=ROOT / "studio", capture_output=True, check=True)
    return json.loads(done.stdout.decode("utf-8"))


def test_no_kit_prints_a_word_twice():
    import pymupdf

    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        pictures(folder)
        kept = []
        for kind, lines in kit_examples():
            if not lines:
                continue
            probe = folder / "probe.txt"
            text = HEAD + "\n".join(lines) + "\n"
            probe.write_text(text, encoding="utf-8")
            _, _, _, _, report = compile_text(probe, text)
            if not report.errors:
                kept.append("\n".join(lines))
        assert len(kept) > 150, f"most kit examples should build: {len(kept)}"
        pdf, _ = built(folder, HEAD + "\n\n".join(kept) + "\n", "every-kit")
        doubled = []
        with pymupdf.open(pdf) as doc:
            for number, page in enumerate(doc, 1):
                seen = {}
                for x0, y0, x1, y1, word, *_ in page.get_text("words"):
                    key = (word, round(x0), round(y0))
                    if key in seen and len(word) > 1:
                        doubled.append(f"page {number}: '{word}'")
                    seen[key] = True
    assert not doubled, f"text must be printed once, these words sit on top of a copy of themselves: {doubled[:20]}"


def test_halos_become_backing_rectangles():
    from lib.halos import settle

    svg = '<svg viewBox="0 0 100 50" style="font-size:12px"><text x="50" y="20" text-anchor="middle" fill="#111" stroke="#fff" stroke-width="3" paint-order="stroke">Label</text></svg>'
    out = settle(f"<p>{svg}</p>")
    assert "paint-order" not in out and 'stroke="#fff"' not in out.split("<text")[1], f"the text itself must lose its halo stroke: {out}"
    assert out.count("<text") == 1 and "<rect" in out and ">Label</text>" in out, f"one text and one backing rectangle: {out}"


def test_picture_search_is_offline_safe_and_saves_into_the_document():
    import kit_media

    assert kit_media.AGENT == "Manicule/1.0", "the user agent must stay plain"
    saved = kit_media.COMMONS, kit_media.OPENVERSE
    kit_media.COMMONS = "http://127.0.0.1:9/api.php"
    kit_media.OPENVERSE = "http://127.0.0.1:9/images/"
    try:
        for source in ("commons", "openverse"):
            answer = kit_media.handle("pictures", {"query": "lighthouse", "source": source}, None)
            assert "offline" in answer.get("error", "").lower(), f"offline search must say so plainly: {answer}"
    finally:
        kit_media.COMMONS, kit_media.OPENVERSE = saved
    picture = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
    seen = {}

    class Serve(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen["agent"] = self.headers.get("User-Agent")
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.end_headers()
            self.wfile.write(picture)

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Serve)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as temp:
            essay = Path(temp) / "Essay.txt"
            essay.write_text("title: T\n---\n", encoding="utf-8")
            item = {"source": "openverse", "id": f"http://127.0.0.1:{server.server_port}/p.png", "title": "A Harbour, at Dusk!", "credit": "Photo: x"}
            first = kit_media.handle("picture", {"item": item}, essay)
            again = kit_media.handle("picture", {"item": item}, essay)
            assert first.get("path") == "assets/a-harbour-at-dusk.png", f"the picture should be saved in the document's assets folder: {first}"
            assert again.get("path") == first["path"], "the same picture should not be saved twice"
            assert (Path(temp) / first["path"]).read_bytes() == picture
            assert first["credit"] == "Photo: x"
    finally:
        server.shutdown()
    assert seen.get("agent") == "Manicule/1.0", f"downloads must send the plain user agent: {seen}"
    credit = kit_media.credit_line("Cat (1)", "Ann", "CC BY 2.0", "https://creativecommons.org/licenses/by/2.0/", "https://example.com/cat (1)", "Openverse (Flickr)")
    assert credit == 'Photo: ["Cat (1)"](https://example.com/cat%20%281%29) by Ann, [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/), via Openverse (Flickr)', credit


def test_icons_and_flags_can_be_searched():
    import kit_media

    names = [item["name"] for item in kit_media.handle("icons", {"query": "bike"}, None)["items"]]
    assert "bike" in names[:3], f"searching bike should find the bike icon first: {names[:5]}"
    assert kit_media.handle("icons", {"query": ""}, None)["items"], "an empty search should show common icons"
    flags = [item["name"] for item in kit_media.handle("flags", {"query": "jap"}, None)["items"]]
    assert flags and flags[0] == "Japan", f"searching jap should find Japan: {flags[:3]}"


def test_blocks_are_offered_and_found_by_their_words(app):
    app.fresh()
    found = app.js(
        """(() => {
        const ask = { crop: 'crop', banner: 'banner', fullpage: 'full page', sidecap: 'side caption', labelled: 'label', beforeafter: 'before after', photogrid: 'gallery',
          portrait: 'portrait', screenshot: 'screenshot', linkcard: 'link card', videocard: 'youtube', readinglist: 'further reading', bookcard: 'isbn', socialpost: 'tweet',
          barcode: 'barcode', wifi: 'wifi', vcard: 'contact', eventqr: 'calendar', icons: 'icons', flags: 'flags', freepicture: 'free picture' };
        const items = insertItems();
        const out = {};
        Object.entries(ask).forEach(([id, words]) => {
          const item = items.find((entry) => entry.id === id);
          out[id] = [Boolean(item), item ? item.group : '', insertFind(items, words, 14).some((entry) => entry.id === id), Boolean(HELP[id])];
        });
        return out;
      })()"""
    )
    bad = {key: value for key, value in found.items() if value != [True, "Media", True, True]}
    assert not bad, f"every media block should be in Insert under Media, found by its words and have help: {bad}"


def test_panels_round_trip_the_source(app):
    app.fresh()
    report = app.js(
        f"window.__kinds = {KINDS!r};"
        """(() => {
        const out = [];
        TEMPLATES.filter((item) => window.__kinds.includes(item.kind) && item.lines).forEach((item) => {
          const model = parseBlock(item.kind, item.lines);
          const again = serializeBlock(model);
          const box = document.createElement('div');
          let crash = '';
          try { PANELS[item.kind](model, box, { kind: item.kind, id: 0 }); } catch (error) { crash = String(error); }
          const after = serializeBlock(model);
          out.push([item.kind, again.join('\\n') === item.lines.join('\\n'), after.join('\\n') === item.lines.join('\\n'), crash, model.rows.filter((row) => row.raw === undefined).length > 0 || model.body.length > 0]);
        });
        return out;
      })()"""
    )
    assert len(report) == len(KINDS), f"every media block should have a template: {[row[0] for row in report]}"
    bad = [row for row in report if not (row[1] and row[2] and not row[3] and row[4])]
    assert not bad, f"panels must read the block and write it back unchanged: {bad}"


def test_panel_edits_reach_the_document(app):
    app.fresh()
    pictures(app.folder)
    app.caret_to_paragraph("Newcomen")
    app.js("flowInsertBlocks([':::labelled', 'src: pics/wide.jpg', '---', '20%, 30% | Saddle', ':::'], 'labelled'); 0")
    app.settled(60)
    from e2e import open_block

    open_block(app, "labelled")
    app.wait("!!document.querySelector('#panel .km-board img') && document.querySelector('#panel .km-board img').naturalWidth > 0", 15, "the label board")
    app.js("document.querySelector('#panel .km-board img').scrollIntoView({ block: 'center' }); 0")
    time.sleep(0.8)
    x, y = app.js("(() => { const r = document.querySelector('#panel .km-board img').getBoundingClientRect(); return [r.left + r.width * 0.75, r.top + r.height * 0.5]; })()")
    app.browser.click(x, y)
    try:
        app.wait("/7[45](\\.\\d)?%, (49|50)(\\.\\d)?% \\| /.test(S.source)", 15, "a label where the picture was clicked")
    except AssertionError:
        under = app.js(f"(() => {{ const e = document.elementFromPoint({x}, {y}); return e ? e.outerHTML.slice(0, 120) : null; }})()")
        raise AssertionError(f"clicking the picture should add a label (under the pointer: {under}; body {app.js('S.panel && S.panel.model.body')})")
    time.sleep(0.6)
    app.browser.type("Wheel")
    app.wait("/7[45](\\.\\d)?%, (49|50)(\\.\\d)?% \\| Wheel/.test(S.source)", 15, "the typed label in the document")
    assert app.js("document.querySelectorAll('#panel .km-pin').length") == 2, "the board should show a pin for each label"


def test_search_dialog_types_finds_and_inserts_with_credit(app):
    app.fresh()
    png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    (app.folder / "assets").mkdir(exist_ok=True)
    (app.folder / "assets" / "found.png").write_bytes(base64.b64decode(png))
    app.js(
        "window.__asked = []; window.__api = api; api = async (path, body) => { if (!path.startsWith('/api/kit/media/')) return window.__api(path, body); window.__asked.push([path, body]);"
        f" if (path.endsWith('/pictures')) return {{ items: Array.from({{ length: 24 }}, (_, n) => ({{ source: 'commons', id: 'File:' + n, title: 'Harbour ' + n, creator: 'Ann', licence: 'CC BY 4.0', thumb: 'data:image/png;base64,{png}', credit: 'Photo: Harbour ' + n + ' by Ann, CC BY 4.0, via Wikimedia Commons' }})) }};"
        " return { path: 'assets/found.png', credit: body.item.credit }; }; 0"
    )
    app.caret_to_paragraph("Newcomen")
    app.js("mediaInsertFree(); 0")
    app.wait("!!(document.activeElement && document.activeElement.closest('.km-box'))", 5, "the search field to take focus")
    app.browser.type("harbour")
    assert app.js("document.activeElement.value") == "harbour", "typing must go in order (the caret must not jump back)"
    app.browser.key("Enter")
    app.wait("document.querySelectorAll('.km-result.ready').length === 24", 10, "the results")
    assert app.js("window.__asked[0][1].query") == "harbour"
    app.wait("document.querySelector('.km-box').classList.contains('full')", 5, "the dialog to grow")
    x, y = app.js("(() => { const r = document.querySelectorAll('.km-result')[2].getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(x, y)
    assert "CC BY 4.0" in app.js("document.querySelector('.km-credit').textContent"), "the licence should show before inserting"
    assert not app.js("document.querySelector('.km-insert').disabled")
    app.js("document.querySelector('.km-insert').click()")
    app.wait("/src: assets\\/found.png/.test(S.source) && /source: Photo: Harbour 2 by Ann, CC BY 4.0, via Wikimedia Commons/.test(S.source)", 15, "the picture with its credit")
    app.wait("!document.querySelector('.km-back')", 5, "the dialog to close")
    app.js("api = window.__api; 0")


def test_text_fields_beside_a_segmented_control_keep_their_width(app):
    app.fresh()
    rows = {
        "field": "h('div', { style: 'display:flex;gap:8px' }, h('div', { class: 'field', style: 'flex:1' }, h('input', { type: 'text', id: 'tt' })), segmented([{ value: 'a', label: 'Alpha' }, { value: 'b', label: 'Beta' }], 'a', () => {}))",
        "inline-row": "h('div', { class: 'inline-row' }, h('div', { class: 'field' }, h('input', { type: 'text', id: 'tt' })), segmented([{ value: 'km', label: 'km' }, { value: 'mi', label: 'mi' }], 'km', () => {}))",
    }
    for name, code in rows.items():
        app.js(f"(() => {{ const b = h('div', {{ id: 'segprobe', style: 'position:fixed;left:40px;top:40px;width:420px;z-index:9999;background:#fff' }}, {code}); document.body.append(b); document.getElementById('tt').focus(); }})()")
        time.sleep(0.4)
        app.browser.type("harbour")
        width = app.js("(() => { const i = document.getElementById('tt'); const s = getComputedStyle(i); return i.getBoundingClientRect().width - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight); })()")
        typed = app.js("document.getElementById('tt').value")
        app.js("document.getElementById('segprobe').remove(); 0")
        assert width > 60, f"{name}: a text field beside a segmented control must keep room to type, it has {width:.0f}px"
        assert typed == "harbour", f"{name}: typing beside a segmented control must stay in order, got '{typed}'"


def run(tests, app=None):
    failed = 0
    for test in tests:
        started = time.time()
        try:
            test(app) if app is not None and test.__code__.co_argcount else test()
            print(f"  pass  {test.__name__.removeprefix('test_')}  ({time.time() - started:.1f}s)", flush=True)
        except AssertionError as error:
            failed += 1
            print(f"  FAIL  {test.__name__.removeprefix('test_')}  {error}", flush=True)
    return failed


def main():
    words = sys.argv[1:]
    plain = [test_every_block_builds_and_prints_what_it_should, test_empty_starters_print_nothing, test_bad_options_give_plain_problems, test_every_code_scans_at_its_printed_size, test_code_text_stays_with_its_code, test_full_page_picture_reaches_the_paper_edges, test_printed_words_are_never_doubled, test_document_qr_scans_at_every_size, test_codes_are_drawn_by_one_shared_helper, test_halos_become_backing_rectangles, test_no_kit_prints_a_word_twice, test_picture_search_is_offline_safe_and_saves_into_the_document, test_icons_and_flags_can_be_searched]
    browser = [test_blocks_are_offered_and_found_by_their_words, test_panels_round_trip_the_source, test_panel_edits_reach_the_document, test_search_dialog_types_finds_and_inserts_with_credit, test_text_fields_beside_a_segmented_control_keep_their_width]
    pick = lambda tests: [test for test in tests if not words or any(word in test.__name__ for word in words)]
    failed = run(pick(plain))
    chosen = pick(browser)
    total = len(pick(plain)) + len(chosen)
    if chosen:
        app = App()
        try:
            failed += run(chosen, app)
        finally:
            app.close()
    print(f"\n{total - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
