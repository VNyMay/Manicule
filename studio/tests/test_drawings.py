import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from e2e import App, check
from test_opening import block

TABLE = "title: Results\ncover: no\ncontents: no\n---\n\n:::table\nsrc: results.csv\n:::\n"
DRAWS = "performance.getEntriesByType('resource').filter((item) => item.name.endsWith('/api/render')).length"


def swap(file, data):
    facts = file.stat()
    check(len(data) == facts.st_size, "the new bytes should have the old length")
    file.write_bytes(data)
    os.utime(file, ns=(facts.st_atime_ns, facts.st_mtime_ns))


def print_with(folder, name, contents, **parts):
    import pymupdf

    target = folder / name
    with pymupdf.open() as doc:
        page = doc.new_page(width=200, height=200)
        page.draw_rect(pymupdf.Rect(0, 0, 9, 9), fill=(0, 0, 0))
        page.clean_contents()

        def add(text, data=None):
            number = doc.get_new_xref()
            doc.update_object(number, text)
            if data is not None:
                doc.update_stream(number, data, new=True)
            return f"{number} 0 R"

        mask = add("<</Type/XObject/Subtype/Image/Width 1/Height 1/BitsPerComponent 8/ColorSpace/DeviceGray>>", parts.get("mask", b"a"))
        image = add(f"<</Type/XObject/Subtype/Image/Width 1/Height 1/BitsPerComponent 8/ColorSpace/DeviceGray/SMask {mask}>>", b"x")
        letters = add("<<>>", parts.get("letters", b"map"))
        font = add(f"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/ToUnicode {letters}>>")
        state = add(f"<</Type/ExtGState/ca {parts.get('opacity', '0.5')}>>")
        dots, lines = add("<</PatternType 1>>", b"dots"), add("<</PatternType 1>>", b"lines")
        if parts.get("swapped"):
            dots, lines = lines, dots
        doc.xref_set_key(page.xref, "Resources", f"<</ExtGState<</GS0 {state}>>/XObject<</X0 {image}>>/Font<</F0 {font}>>/Pattern<</P0 {dots}/P1 {lines}>>>>")
        doc.update_stream(page.get_contents()[0], contents.encode())
        doc.save(target)
    return target


def keys_of(file):
    import build
    import pymupdf

    with pymupdf.open(file) as doc:
        return [build.page_key(page) for page in doc]


def drawn_text(essay, text, folder):
    import build
    import pymupdf

    output = folder / "out.pdf"
    result = build.studio_build(essay, text, output)
    check(not result["errors"], f"the document should be drawn: {result['errors']}")
    with pymupdf.open(output) as doc:
        return result, " ".join(re.sub(r"@@[\w:-]+@@", " ", page.get_text()) for page in doc)


def test_a_page_key_knows_opacity_masks_and_fonts(_):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        square = "q /GS0 gs 0 0 90 90 re f Q"
        key = lambda **parts: keys_of(print_with(folder, f"{len(list(folder.iterdir()))}.pdf", square, **parts))
        plain = key()
        check(plain == key(), "the same page made twice should have the same key")
        for parts in ({"opacity": "0.8"}, {"mask": b"b"}, {"letters": b"other"}, {"swapped": True}):
            check(plain != key(**parts), f"the same words of a page with another {next(iter(parts))} are another page")


def test_a_drawing_on_a_screen_stays_until_another_one_replaces_it(_):
    from drawings import Drawings

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        shelf = Drawings(lambda: folder)
        save = lambda pixmap: pixmap.tobytes("png")

        def draw(name, before=0, page="window"):
            number, output = shelf.place()
            shutil.copyfile(print_with(folder.parent, f"{folder.name}-{name}.pdf", f"0 0 {len(name)} 9 re f"), output)
            keys = keys_of(output)
            shelf.add(number, name, keys, [(200, 200, "1")], 96, page, before)
            shelf.drop(number)
            return number, shelf.pages(number, 96)[0]["url"].rsplit("/", 1)[1]

        first, picture = draw("a")
        for name in ("bb", "ccc", "dddd", "eeeee"):
            draw(name, first)
        check(shelf.picture(picture, save), "a page still on the screen keeps its picture, however many drawings were thrown away")
        last, newest = draw("ffffff", first)
        draw("ggggggg", last)
        check(shelf.picture(picture, save) is None and not (folder / f"d{first}.pdf").exists(), "once another drawing is on the screen the old one goes")
        check(shelf.picture(newest, save), "and the new one stays")
        check(len(list(folder.glob("d*.pdf"))) == 2, f"only two prints should be left: {sorted(item.name for item in folder.iterdir())}")
        late, output = shelf.place()
        shutil.copyfile(print_with(folder.parent, f"{folder.name}-late.pdf", "0 0 8 8 re f"), output)
        shelf.leave("window")
        shelf.add(late, "late", keys_of(output), [(200, 200, "1")], 96, "window", last)
        shelf.drop(late)
        check(not list(folder.iterdir()), "a closed window should leave nothing behind, not even a drawing that comes after it")
        draw("back")
        check(len(list(folder.glob("d*.pdf"))) == 1, "a window that comes back keeps its drawing")


def test_restoring_one_drawing_never_takes_the_pages_of_another(_):
    from drawings import Drawings

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        shelf = Drawings(lambda: folder)
        number, output = shelf.place()
        shutil.copyfile(print_with(folder.parent, f"{folder.name}-slow.pdf", "0 0 5 5 re f"), output)
        keys = keys_of(output)

        def other():
            for turn in range(12):
                fast, place = shelf.place()
                shutil.copyfile(output, place)
                shelf.add(fast, "other", [f"{turn:040x}"], [(1, 1, "")], 96, f"window {turn}")
                shelf.drop(fast)

        thread = threading.Thread(target=other)
        thread.start()
        thread.join()
        check(output.is_file(), "a print that is still being made must not be cleaned away")
        name = shelf.add(number, "essay", keys, [(200, 200, "1")], 96, "slow window")[0]["url"].rsplit("/", 1)[1]
        shelf.drop(number)
        check(shelf.picture(name, lambda pixmap: pixmap.tobytes("png")), "its pages should be there once it is published")


def test_a_heading_named_like_a_private_mark_gets_its_page_number(_):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        for name in ("B999", "FN3", "E7", "HB12", "pn-5-hide", "ov-4", "fig-one", "one:two"):
            essay = folder / f"Test {name.replace(':', '')}.txt"
            text = "title: Test\ncover: no\ncontents: yes\n---\n\n# First\nOne.\n"
            drawn_text(essay, text, folder)
            _, words = drawn_text(essay, f"{text}\n## Second {{#{name}}}\nTwo.\n", folder)
            check("00" not in words.split("First", 2)[1], f"the contents should show the page of the heading named {name}: {words[:160]!r}")


def test_an_input_that_changes_while_it_is_drawn_is_noticed(_):
    import build
    from lib import parse

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        essay, chapter = folder / "Book.txt", folder / "chapter.txt"
        chapter.write_text("The first chapter.\n", encoding="utf-8")
        text = "title: Book\ncover: no\n---\n\n:::include chapter.txt\n"
        result, words = drawn_text(essay, text, folder)
        check("first chapter" in words and build.unmoved(result["uses"]), "a quiet folder should count as unchanged")
        read = parse.read_text

        def late(path):
            said = read(path)
            if Path(path).name == "chapter.txt":
                chapter.write_text("Another and much longer chapter.\n", encoding="utf-8")
            return said

        parse.read_text = late
        try:
            result, words = drawn_text(essay, text, folder)
        finally:
            parse.read_text = read
        check("first chapter" in words, "this drawing should have read the old chapter")
        check(not build.unmoved(result["uses"]), "and must not be taken for a drawing of the new one")


def test_bytes_count_not_dates(_):
    import build
    from lib.identity import identity, quick_same

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        table = folder / "results.csv"
        table.write_bytes(b"Name,Value\nA,100\n")
        for old in (0, 60):
            when = time.time() - old
            os.utime(table, (when, when))
            known = identity(table)
            swap(table, table.read_bytes().replace(b"100", b"900") if b"100" in table.read_bytes() else table.read_bytes().replace(b"900", b"100"))
            check(not quick_same(table, known), "the same size and the same date with other bytes is another file")
        known = json.loads(json.dumps(identity(table)))
        copy = folder / "copy.csv"
        shutil.copy2(table, copy)
        os.replace(copy, table)
        check(quick_same(table, known), "a copy with the same bytes is the same file")
        from PIL import Image

        scan = folder / "scan.tif"
        Image.new("RGB", (40, 30), "red").save(scan)
        first = build.fresh_assets(f'<img src="{scan.as_uri()}">')
        red = scan.read_bytes()
        Image.new("RGB", (40, 30), "blue").save(folder / "blue.tif")
        blue = (folder / "blue.tif").read_bytes()
        check(len(red) == len(blue), "both scans should be equally big")
        swap(scan, blue)
        check(build.fresh_assets(f'<img src="{scan.as_uri()}">') != first, "a scan with other pixels should be converted again")


def test_the_renderer_and_the_used_fonts_are_part_of_a_drawing(_):
    import build
    import serve
    from lib.identity import identity

    was = serve.ENGINE
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        for place in ("maps", "css", "lib/kits"):
            (folder / place).mkdir(parents=True)
            (folder / place / "code.mjs").write_text("one", encoding="utf-8")
        serve.ENGINE = folder
        try:
            seen = [serve.renderer_mark.__wrapped__()]
            for place in ("maps", "css", "lib/kits"):
                (folder / place / "code.mjs").write_text("two!", encoding="utf-8")
                seen.append(serve.renderer_mark.__wrapped__())
        finally:
            serve.ENGINE = was
        check(len(set(seen)) == 4, "every file that draws should count, maps too")
        face = folder / "face.woff2"
        face.write_bytes(b"old face")
        compiler = type("Compiler", (), {"bases": type("Bases", (), {"tried": {}})()})()
        uses = build.used_files(compiler, [], f'@font-face {{ src: url("{face.as_uri()}") format("woff2") }}')
        check([Path(path) for path, _ in uses] == [face] and uses[0][1] == identity(face), f"a used font file should be listed: {uses}")
        swap(face, b"new face")
        check(not build.unmoved(uses), "a font file replaced inside its folder makes the drawing old")


def test_a_half_copied_print_is_never_accepted(_):
    import drawn
    from lib.identity import digest_of

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        shelf = drawn.Drawn(folder / "drawn")
        work = folder / "work"
        work.mkdir()
        printed = work / "d1.pdf"
        printed.write_bytes(b"%PDF " + b"y" * 5000)
        put = lambda: (shelf.later("essay", "text", {"pages": [{}]}, ["k" * 40], [[1, 1, ""]], 144, printed), shelf.keep())[1]
        link, copy = os.link, shutil.copyfile

        def broken(source, target):
            Path(target).write_bytes(Path(source).read_bytes()[:2000])
            raise OSError("interrupted")

        def refused(*_):
            raise OSError("no links here")

        os.link, shutil.copyfile = refused, broken
        try:
            check(not put() and shelf.find("essay", "text") is None, "an interrupted copy should leave nothing behind")
        finally:
            shutil.copyfile = copy
        try:
            check(put() and shelf.find("essay", "text"), "the next drawing should be kept")
            kept = shelf.home("essay") / f"{digest_of(printed)}.pdf"
            kept.write_bytes(kept.read_bytes()[:2000])
            check(shelf.find("essay", "text") is None, "a print cut short should not be shown")
            check(put() and shelf.find("essay", "text"), "drawing again should mend it")
        finally:
            os.link = link


def test_a_table_replaced_with_its_old_date_is_drawn_again(app):
    app.fresh()
    essay = app.essays / "Results" / "Results.txt"
    essay.parent.mkdir(parents=True, exist_ok=True)
    table = essay.with_name("results.csv")
    table.write_bytes(b"Name,Value\nA,100\n")
    essay.write_text(TABLE, encoding="utf-8")
    place = json.dumps(str(essay))
    app.js(f"openPath({place}); 0")
    app.wait(f"S.path === {place}", 20, "the results")
    app.settled(60)
    end = time.time() + 20
    while time.time() < end and not any(place[1:-1].replace("\\\\", "\\") in item.read_text(encoding="utf-8") for item in (app.data / "drawn").glob("*/of.txt")):
        time.sleep(0.3)
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20, "Home")
    swap(table, b"Name,Value\nA,900\n")
    block(app, "/api/render")
    try:
        app.js(f"openPath({place}); 0")
        app.wait(f"S.path === {place} && !FLOW.holding", 20, "the results again")
        time.sleep(1.5)
        check(app.js("S.pages.length") == 0, "the old number must not show")
    finally:
        block(app)
    app.js("schedule(0)")
    app.settled(60)


def test_sharper_pages_of_one_document_never_land_in_another(app):
    app.fresh()
    files = []
    for name in ("One", "Two"):
        file = app.essays / name / f"{name}.txt"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"title: {name}\ncover: no\n---\n\n# {name}\n\nWords of {name}.\n", encoding="utf-8")
        files.append(json.dumps(str(file)))
    app.js(f"openPath({files[0]}); 0")
    app.wait(f"S.path === {files[0]}", 20, "the first document")
    app.settled(60)
    app.js("flowShow(false); 0")
    app.js("""(() => { const real = window.loadImage; let open; const gate = new Promise((done) => (open = done)); window.__held = 0; window.__let = () => open();
      window.loadImage = (url) => { if (!/-(?:2[0-9]|30)\\d\\.png/.test(url)) return real(url); window.__held += 1; return gate.then(() => real(url)); }; return 0; })()""")
    try:
        app.js("S.scale = 4; sharpen(); 0")
        app.wait("window.__held > 0", 10, "the sharper page to be on its way")
        app.js(f"openPath({files[1]}); 0")
        app.wait(f"S.path === {files[1]} && S.pages.length > 0 && !S.dirty && !S.building", 60, "the second document")
        before = app.js("[S.drawing, S.pages.map((page) => page.url)]")
        app.js("window.__let(); 0")
        time.sleep(1.5)
        check(app.js("[S.drawing, S.pages.map((page) => page.url)]") == before, "the first document's sharper page took the place of the second one's")
    finally:
        app.js("flowShow(true); 0")
        app.browser.go(app.url)


GATE = """(() => { const real = window.loadImage; let open; const gate = new Promise((done) => (open = done)); window.__late = ''; window.__let = () => { window.loadImage = real; open(); };
  window.loadImage = (url) => { if (window.__late && window.__late !== url) return real(url); window.__late = url; const made = real(url); return gate.then(() => made); }; return 0; })()"""


def test_an_older_preview_whose_picture_comes_late_never_replaces_a_newer_one(app):
    from PIL import Image

    app.fresh()
    file = app.essays / "Colours" / "Colours.txt"
    file.parent.mkdir(parents=True, exist_ok=True)
    picture = file.with_name("dot.png")
    Image.new("RGB", (60, 40), "red").save(picture)
    file.write_text("title: Colours\ncover: no\n---\n\n# Colours\n\nWords before it.\n\n:::figure\nsrc: dot.png\ncaption: A dot.\n:::\n", encoding="utf-8")
    place = json.dumps(str(file))
    app.js(f"openPath({place}); 0")
    app.wait(f"S.path === {place}", 20, "the document")
    app.settled(60)
    first = app.js("S.drawing")
    app.js(GATE)
    try:
        Image.new("RGB", (60, 40), "green").save(picture)
        app.js("schedule(0); 0")
        app.wait("window.__late && !S.building", 60, "the first preview to wait for its picture")
        Image.new("RGB", (60, 40), "blue").save(picture)
        app.caret_to_paragraph("Words before")
        app.browser.press_text("x")
        app.wait("S.source.includes('x')", 10, "the letter")
        app.js("FLOW.editor.commands.undo(); 0")
        app.wait(f"!S.dirty && !S.building && S.drawing > {first}", 60, "the newer preview")
        time.sleep(1.5)
        app.wait("!S.dirty && !S.building", 60, "the newest preview")
        before = app.js("[S.drawing, S.pages.map((page) => page.url)]")
        late = app.js("window.__late")
        check(late not in before[1], "the newer preview should have its own picture, or this test proves nothing")
        app.js("window.__let(); 0")
        time.sleep(1)
        now = app.js("[S.drawing, S.pages.map((page) => page.url)]")
        check(now == before, f"the older preview took the place of the newer one: {before} and {now}")
    finally:
        app.browser.go(app.url)


HANGING = "[...SHOTS.waits.values()].flatMap((nodes) => [...(nodes.keys && !Array.isArray(nodes) ? nodes.keys() : nodes.map((item) => item[0]))])"


def test_a_picture_that_never_comes_holds_no_old_pages(app):
    app.fresh()
    app.js("window.__loadImage = window.loadImage; SHOTS.typed = 1e12; window.loadImage = (url) => (url === window.__far ? new Promise(() => null) : window.__loadImage(url)); 0")
    try:
        app.js("goHome(); 0")
        app.wait("document.documentElement.classList.contains('home')", 20, "Home")
        place = json.dumps(str(app.essay))
        app.js(f"openPath({place}); 0")
        app.wait(f"S.path === {place} && S.pages.length > 3", 60, "the essay")
        app.settled(60)
        far = app.js("(window.__far = S.pages[S.pages.length - 1].url)")
        app.caret_to_paragraph("Newcomen")
        for turn in range(4):
            sent = app.js("S.lastSent")
            app.browser.press_text("x")
            app.wait(f"S.lastSent !== {json.dumps(sent)}", 60, "a preview")
            app.settled(60)
        app.js("SHOTS.typed = 1e12; 0")
        same = app.js("S.pages[S.pages.length - 1].url") == far
        counts = app.js(f"(() => {{ const nodes = {HANGING}; return [nodes.length, new Set(nodes).size, nodes.filter((node) => !node.isConnected).length]; }})()")
        check(same and counts[0] > 0, f"the last page should keep its address and still wait, or this test proves nothing: {same} {counts}")
        check(counts[2] == 0, f"pages that were thrown away should not wait for pictures: {counts[2]} of {counts[0]}")
        check(counts[0] == counts[1], f"a node should wait for one picture only: {counts}")
        app.js("window.loadImage = window.__loadImage; SHOTS.typed = 0; SHOTS.loads.delete(window.__far); document.querySelector('#scroll').scrollTop = 1e6; 0")
        app.wait("SHOTS.have.has(window.__far) && !SHOTS.waits.has(window.__far)", 20, "the last page once its picture comes")
    finally:
        app.browser.go(app.url)


TESTS = [
    test_a_page_key_knows_opacity_masks_and_fonts,
    test_a_drawing_on_a_screen_stays_until_another_one_replaces_it,
    test_restoring_one_drawing_never_takes_the_pages_of_another,
    test_a_heading_named_like_a_private_mark_gets_its_page_number,
    test_an_input_that_changes_while_it_is_drawn_is_noticed,
    test_bytes_count_not_dates,
    test_the_renderer_and_the_used_fonts_are_part_of_a_drawing,
    test_a_half_copied_print_is_never_accepted,
    test_a_table_replaced_with_its_old_date_is_drawn_again,
    test_sharper_pages_of_one_document_never_land_in_another,
    test_an_older_preview_whose_picture_comes_late_never_replaces_a_newer_one,
    test_a_picture_that_never_comes_holds_no_old_pages,
]


def main():
    wanted = sys.argv[1:]
    picked = [test for test in TESTS if not wanted or any(word in test.__name__ for word in wanted)]
    app = App() if any("app" in test.__code__.co_varnames[:1] for test in picked) else None
    failed = 0
    try:
        for test in picked:
            try:
                test(app)
                print(f"pass {test.__name__}", flush=True)
            except Exception as error:
                failed += 1
                print(f"FAIL {test.__name__}: {type(error).__name__} {error}", flush=True)
    finally:
        if app:
            app.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
