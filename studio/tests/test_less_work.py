import os
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMP = Path(tempfile.mkdtemp(prefix="manicule-less-work-")).resolve()
DATA, ESSAYS = TEMP / "data", TEMP / "essays"
DATA.mkdir()
ESSAYS.mkdir()
for key in [key for key in os.environ if key.startswith(("MANICULE_", "ESSAY_BUILDER_"))]:
    os.environ.pop(key)
os.environ.update(MANICULE_DATA=str(DATA), MANICULE_ESSAYS=str(ESSAYS), MANICULE_HOME=str(TEMP), MANICULE_STAMPS="off")
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent.parent / "engine")]

import pymupdf  # noqa: E402
from PIL import Image  # noqa: E402

import build  # noqa: E402
import saving  # noqa: E402
import serve  # noqa: E402
from lib import cdp, parse, util  # noqa: E402

LINE = "The harbour keeper wrote in the logbook every night, and the harbour master read it each morning. "
STATE = serve.STATE


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def essay(name, body, head="cover: no\ncontents: yes"):
    path = ESSAYS / f"{name}.txt"
    path.write_text(f"title: {name}\n{head}\n---\n\n{body}\n", encoding="utf-8")
    return path


def noted(count=24):
    return "# Harbour\n\n" + "\n\n".join(f"Line {at}. {LINE * 3}" + (f"So it is said.^[Note {at} of the harbour book, page {at}.]" if at % 3 == 0 else "") for at in range(count))


class Counted:
    def __init__(self, owner, name, before=None):
        self.owner, self.name, self.before = owner, name, before
        self.calls = []

    def __enter__(self):
        self.real = getattr(self.owner, self.name)

        def run(*args, **kwargs):
            self.calls.append(args)
            if self.before:
                self.before(len(self.calls))
            return self.real(*args, **kwargs)

        setattr(self.owner, self.name, run)
        return self.calls

    def __exit__(self, *_):
        setattr(self.owner, self.name, self.real)


def printed(prints, work):
    prints.clear()
    work()
    return len(prints)


def sheets(pdf):
    with pymupdf.open(pdf) as doc:
        return [[word for word in re.sub(r"@@[\w-]+@@", " ", page.get_text()).split() if "@@" not in word] for page in doc]


def test_an_edit_beside_footnotes_needs_one_print():
    path = essay("Notes", noted())
    text = path.read_text(encoding="utf-8")
    with Counted(cdp, "print_pdf") as prints:
        first = printed(prints, lambda: build.studio_build(path, text, TEMP / "notes.pdf"))
        check(first <= 3, f"a first drawing with footnotes needs three prints at most, not {first}")
        letter = printed(prints, lambda: build.studio_build(path, text.replace("Line 4. The", "Line 4. Then"), TEMP / "notes.pdf"))
        check(letter == 1, f"a letter in an essay with footnotes needs one print, not {letter}")
        path.write_text(text.replace("Line 4. The", "Line 4. Then"), encoding="utf-8")
        export = printed(prints, lambda: build.build(path, TEMP / "notes-export.pdf"))
        check(export == 2, f"an export with footnotes needs a check and a print, not {export}")
    check(sheets(TEMP / "notes.pdf") == sheets(TEMP / "notes-export.pdf"), "the export should have the pages of the screen")


def test_a_header_needs_no_new_print():
    path = essay("Header", "# Harbour\n\n" + "\n\n".join([LINE * 5] * 14), "cover: no\nheader: Old\nfooter: Old\nwatermark:\ncontents: yes")
    text = path.read_text(encoding="utf-8")
    build.studio_build(path, text, TEMP / "header.pdf")
    changed = text.replace("header: Old", "header: The keeper | | {section}").replace("footer: Old", "footer: | {page} of {pages} |").replace("watermark:", "watermark: DRAFT")
    with Counted(cdp, "print_pdf") as prints:
        used = printed(prints, lambda: build.studio_build(path, changed, TEMP / "header.pdf"))
        shown = [" ".join(words) for words in sheets(TEMP / "header.pdf")]
        check(used == 0, f"a header, a footer and a watermark are put on the pages that are there, without {used} prints")
        check(all("DRAFT" in page for page in shown) and all("The keeper" in page and "Harbour" in page for page in shown[1:]), f"they should be on every page: {[page[:60] for page in shown]}")
        real = build.fonts.installed_stamp
        build.fonts.installed_stamp = lambda: ["another font was installed"]
        try:
            check(printed(prints, lambda: build.studio_build(path, changed, TEMP / "header.pdf")) >= 1, "a new font on the computer should print the pages again")
        finally:
            build.fonts.installed_stamp = real
        cdp.SESSION.stop()
        check(printed(prints, lambda: build.studio_build(path, changed, TEMP / "header.pdf")) >= 1, "kept prints should go with the browser that made them")


def test_a_section_name_in_the_header_shows_before_the_export():
    path = essay("Sections", "# Harbour\n\n" + "\n\n".join([LINE * 5] * 14), "cover: no\ncontents: no\nheader: Now in {section}")
    build.studio_build(path, path.read_text(encoding="utf-8"), TEMP / "sections.pdf")
    build.build(path, TEMP / "sections-export.pdf")
    for name in ("sections", "sections-export"):
        pages = [" ".join(words) for words in sheets(TEMP / f"{name}.pdf")]
        check(all("Now in Harbour" in page for page in pages), f"{name}: every page should name its section: {[page[-40:] for page in pages]}")


def test_a_heavy_pdf_comes_in_pieces():
    page = TEMP / "heavy.html"
    page.write_text(f"<html><body>{f'<p>{LINE * 9}</p>' * 40}</body></html>", encoding="utf-8")
    cdp.print_pdf(page, TEMP / "one.pdf", True)
    cdp.SESSION.size = cdp.HEAVY + 1
    piece, cdp.PIECE = cdp.PIECE, 5000
    try:
        with Counted(cdp.SESSION, "send") as sent:
            cdp.print_pdf(page, TEMP / "pieces.pdf", True)
        reads = [call for call in sent if call[0] == "IO.read"]
        check(len(reads) > 3 and sent[-1][0] == "IO.close", f"the pages of a heavy essay should come in pieces: {[call[0] for call in sent]}")
        check(cdp.SESSION.size == (TEMP / "pieces.pdf").stat().st_size < cdp.HEAVY, "and a light one in one go again")
    finally:
        cdp.PIECE = piece
        del cdp.SESSION.send
    with pymupdf.open(TEMP / "one.pdf") as one, pymupdf.open(TEMP / "pieces.pdf") as pieces:
        check([page.get_pixmap(dpi=50).samples for page in one] == [page.get_pixmap(dpi=50).samples for page in pieces], "both ways should give the same pages")


def test_a_replaced_picture_is_printed_again():
    folder = ESSAYS / "images"
    folder.mkdir(exist_ok=True)
    Image.new("RGB", (900, 500), "red").save(folder / "sign.png")
    path = essay("Picture", f"# Harbour\n\n{LINE}\n\n:::figure\nsrc: images/sign.png\ncaption: The sign.\nid: sign\n:::\n\nSee @fig:sign.")
    text = path.read_text(encoding="utf-8")

    def colour():
        build.studio_build(path, text, TEMP / "picture.pdf")
        with pymupdf.open(TEMP / "picture.pdf") as doc:
            page = doc[len(doc) - 1]
            box = page.get_image_info()[0]["bbox"]
            return page.get_pixmap().pixel(int((box[0] + box[2]) / 2), int((box[1] + box[3]) / 2))

    first = colour()
    Image.new("RGB", (900, 500), "blue").save(folder / "sign.png")
    again = colour()
    check(first[0] > 200 > first[2] and again[2] > 200 > again[0], f"the page should show the picture that is on the disk now: {first} then {again}")
    small = util.picture_width(folder / "sign.png")
    Image.new("RGB", (333, 200), "blue").save(folder / "sign.png")
    check((small, util.picture_width(folder / "sign.png")) == (900, 333), "the kept size of a picture should go when the picture changes")


def test_a_print_is_kept_only_while_all_it_shows_is_the_same():
    folder = ESSAYS / "Kept prints"
    folder.mkdir(exist_ok=True)

    def paint(name, colour):
        Image.new("RGB", (900, 500), colour).save(folder / name, "JPEG")

    def colours(pdf):
        with pymupdf.open(pdf) as doc:
            page = doc[0]
            return [page.get_pixmap(clip=item["bbox"]).pixel(20, 20) for item in page.get_image_info()]

    (folder / "Kept.txt").write_text(f"title: Kept\ncover: no\ncontents: no\n---\n\n# Picture\n\n:::figure\nsrc: photo.jfif\nwidth: 50%\n:::\n\n{LINE}\n", encoding="utf-8")
    paint("photo.jfif", "red")
    build.build(folder / "Kept.txt", TEMP / "kept.pdf")
    paint("photo.jfif", "blue")
    build.build(folder / "Kept.txt", TEMP / "kept.pdf")
    check(colours(TEMP / "kept.pdf")[0][2] > 200, f"an export should show the picture that is on the disk now: {colours(TEMP / 'kept.pdf')}")
    faces = build.MODULES / "katex" / "dist" / "fonts"
    font, page = folder / "face.woff2", TEMP / "face.html"
    look = lambda: build.stamped(f'@font-face{{font-family:Own;src:url("{font.as_uri()}") format("woff2")}}p{{font:40pt Own}}')
    made = []
    for face in ("KaTeX_Main-Regular", "KaTeX_Typewriter-Regular"):
        shutil.copyfile(faces / f"{face}.woff2", font)
        page.write_text(f"<html><head><style>{look()}</style></head><body><p>Harbour master</p></body></html>", encoding="utf-8")
        build.print_pdf(page, TEMP / "face.pdf", True)
        with pymupdf.open(TEMP / "face.pdf") as doc:
            made.append(doc[0].get_pixmap(dpi=50).samples)
    check(made[0] != made[1], "a font replaced in its place should be printed")
    paint("side.jfif", "red")
    page.write_text(f'<html><body><img src="{(folder / "side.jfif").as_uri()}?v=0123456789"></body></html>', encoding="utf-8")
    check(build.print_key(page, True) is None, "a picture that changed since the page was made leaves nothing certain")
    for link, again in ((f'<img src="{(folder / "side.jfif").as_uri()}">', 0), ('<img src="https://example.com/a.png">', 1), (f'<img src="{(folder / "missing.png").as_uri()}">', 1), ('<div style="background:url(beside.png)"></div>', 1)):
        page.write_text(f"<html><body><p>{LINE}</p>{link}</body></html>", encoding="utf-8")
        with Counted(cdp, "print_pdf") as prints:
            for _ in range(2):
                build.print_pdf(page, TEMP / "link.pdf", True)
            check(len(prints) == 1 + again, f"a print is only used again when everything in it is known: {link[:40]}, {len(prints)} prints")
    page.write_text(f'<html><body><p>{LINE}</p><img src="{(folder / "side.jfif").as_uri()}"></body></html>', encoding="utf-8")
    paint("side.jfif", "blue")
    with Counted(cdp, "print_pdf") as prints:
        build.print_pdf(page, TEMP / "link.pdf", True)
        check(len(prints) == 1, "a changed picture should be printed again, whatever its address says")


def test_the_page_number_font_is_in_the_file_once():
    path = essay("Fonts", "# Harbour\n\n" + "\n\n".join([LINE * 6] * 24), "cover: no\ncontents: yes\nheader: The keeper | | {title}\nwatermark: DRAFT")
    build.studio_build(path, path.read_text(encoding="utf-8"), TEMP / "fonts.pdf")
    with pymupdf.open(TEMP / "fonts.pdf") as doc:
        found = {font[0] for page in doc for font in page.get_fonts() if font[4] == "PageNo"}
        pages = len(doc)
    check(pages > 4 and len(found) == 1, f"one font for all the {pages} pages, not {len(found)}")


def render(path, text, page, stamp, out):
    out["result"] = STATE.render(text, stamp=stamp, owner=str(path), page=page)


def drawing(path, text, page, stamp):
    started, go = threading.Event(), threading.Event()

    def before(_):
        started.set()
        go.wait(20)

    counted, out = Counted(cdp, "print_pdf", before), {}
    prints = counted.__enter__()
    thread = threading.Thread(target=render, args=(path, text, page, stamp, out))
    thread.start()
    check(started.wait(60), "the drawing should reach its first print")

    def finish():
        go.set()
        thread.join(120)
        counted.__exit__()
        return out["result"], len(prints)

    return finish


def test_a_newer_edit_stops_an_older_drawing():
    path = essay("Edits", noted(18))
    text = path.read_text(encoding="utf-8")
    STATE.open(path)
    now = time.time() * 1000
    finish = drawing(path, text + "\nOne more line.\n", "window", now)
    saved = STATE.save(text + "\nOne more line, and another.\n", stamp=now + 900, owner=str(path), page="window")
    check(saved.get("ok") and saved.get("rev"), f"the newer words should be saved while the older drawing works: {saved}")
    result, prints = finish()
    check(result.get("dropped") and "pages" not in result and not result.get("fatal"), f"the older drawing should stop: {list(result)}")
    check(result.get("rev") == saving.rev(text + "\nOne more line.\n"), "the answer should still say what was saved")
    check(prints == 1, f"nothing should be printed after the newer edit: {prints}")
    check("and another" in path.read_text(encoding="utf-8"), "the newer words should stay in the file")
    check(not STATE.look(str(path), "window", saved["rev"])["changed"], "a stopped drawing is not a change from outside")
    again = STATE.render(text + "\nOne more line, and another.\n", stamp=now + 1500, owner=str(path), page="window", base=saved["rev"])
    check(again.get("pages") and not again.get("conflict"), "the next drawing should be a normal one")


def test_only_a_newer_edit_of_the_same_window_stops_a_drawing():
    path = essay("Windows", noted(12))
    text = path.read_text(encoding="utf-8")
    STATE.open(path)
    now = time.time() * 1000
    finish = drawing(path, text, "one", now)
    STATE.save(text, stamp=now + 500, owner=str(path), page="one")
    check(finish()[0].get("pages"), "saving the same words again should not stop the drawing")
    finish = drawing(path, text + "\nMore.\n", "one", now + 1000)
    STATE.save(text + "\nOther words.\n", stamp=now + 1500, owner=str(path), page="two", base=saving.rev(text + "\nMore.\n"))
    check(finish()[0].get("pages"), "words from another window should not stop this drawing")


def test_opening_another_essay_stops_the_drawing_before_it():
    first, second = essay("Left", noted(18)), essay("Next", "# Harbour\n\nText.")
    STATE.open(first)
    finish = drawing(first, first.read_text(encoding="utf-8"), "window", time.time() * 1000)
    STATE.open(second)
    result, prints = finish()
    check(result.get("dropped") and prints == 1, f"nobody waits for the first essay any more: {list(result)}, {prints} prints")
    shown = STATE.render(second.read_text(encoding="utf-8"), stamp=time.time() * 1000, owner=str(second), page="window")
    check(shown.get("pages") and shown.get("title") == "Next", "the second essay should have its own pages")
    STATE.open(first)
    finish = drawing(first, first.read_text(encoding="utf-8"), "window", time.time() * 1000)
    STATE.path = None
    check(finish()[0].get("pages"), "going Home should let the drawing end, for the card and the next opening")


def calm():
    STATE.path = None
    STATE.render_at = STATE.wrote_at = 0


def fresh_card(name):
    path = essay(name, noted(9))
    thumb = serve.thumb_file(path)
    if thumb:
        thumb.unlink()
    return path


def test_a_card_waits_for_the_essay_in_front():
    path = fresh_card("Card")
    calm()
    started, go, out = threading.Event(), threading.Event(), {}

    def before(_):
        started.set()
        go.wait(20)

    counted = Counted(cdp, "print_pdf", before)
    prints = counted.__enter__()
    try:
        thread = threading.Thread(target=lambda: out.update(STATE.first_page(str(path))))
        thread.start()
        check(started.wait(60), "the card should be drawn when nothing else happens")
        with STATE.front():
            go.set()
            thread.join(60)
        check(out == {"later": True} and len(prints) == 1, f"the card should step aside at once: {out}, {len(prints)} prints")
    finally:
        counted.__exit__()
    check(not serve.thumb_url(path), "a card that stepped aside has no picture yet")
    calm()
    check(STATE.first_page(str(path)).get("thumb"), "it gets its picture when it asks again")


def test_the_drawing_of_a_card_opens_its_essay():
    path = fresh_card("Shared")
    text = path.read_text(encoding="utf-8")
    calm()
    check(STATE.first_page(str(path)).get("pages"), "the card should know its pages")
    STATE.open(path)
    with Counted(cdp, "print_pdf") as prints:
        shown = STATE.redrawn(text, str(path), "window")
        check(shown.get("same") and shown["pages"] and not prints, f"the essay should open on the pages of its card: {list(shown)[:8]}")
        picture = STATE.picture(shown["pages"][0]["url"].rsplit("/", 1)[-1])
        check(picture and len(picture) > 1000, "its page pictures should come from the kept pages")
    drawn = STATE.render(text, stamp=time.time() * 1000, owner=str(path), page="window")
    for key in ("regions", "ranges", "labels", "words", "settings", "title", "fontStamp", "sectionWords"):
        check(json_like(shown.get(key)) == json_like(drawn.get(key)), f"the kept drawing should be the one a normal drawing makes: {key}")
    check(
        [(page["w"], page["h"], page["label"], page.get("footnotes")) for page in shown["pages"]] == [(page["w"], page["h"], page["label"], page.get("footnotes")) for page in drawn["pages"]],
        "with the same pages and footnotes",
    )
    thumb = serve.thumb_file(path)
    thumb.unlink()
    calm()
    serve.DRAWN.keep()
    with Counted(build, "studio_build") as builds:
        check(STATE.first_page(str(path)).get("thumb") and not builds, "a card of an essay that was drawn takes its picture from that drawing")


def json_like(value):
    import json

    return json.dumps(value, sort_keys=True, default=str)


def test_an_essay_opened_during_its_card_uses_that_drawing():
    path = fresh_card("Meanwhile")
    text = path.read_text(encoding="utf-8")
    calm()
    started, go, out, shown = threading.Event(), threading.Event(), {}, {}

    def before(_):
        started.set()
        go.wait(20)

    counted = Counted(build, "compiled")
    with counted as compiles, Counted(cdp, "print_pdf", before):
        card = threading.Thread(target=lambda: out.update(STATE.first_page(str(path))))
        card.start()
        check(started.wait(60), "the card should be drawn")
        STATE.open(path)
        window = threading.Thread(target=lambda: shown.update(STATE.redrawn(text, str(path), "window")))
        window.start()
        time.sleep(0.3)
        go.set()
        card.join(60)
        window.join(60)
    check(out.get("thumb") and shown.get("same") and shown.get("pages"), f"one drawing should serve both: {out}, {list(shown)[:5]}")
    check(len(compiles) == 1, f"the essay should be read once, not {len(compiles)} times")


def test_words_and_the_first_drawing_read_the_essay_once():
    table = ESSAYS / "rows.csv"
    table.write_text("Year,Ships\n1901,3\n1902,5\n", encoding="utf-8")
    path = essay("Opening", noted(9) + "\n\n:::table\nsrc: rows.csv\ncaption: Ships.\nid: ships\n:::\n\nSee @tbl:ships.")
    text = path.read_text(encoding="utf-8")
    STATE.open(path)
    with Counted(parse, "compile_text") as compiles:
        words = serve.opening_words(text, str(path))
        drawn = STATE.render(text, stamp=time.time() * 1000, owner=str(path), page="window")
        check(len(compiles) == 1, f"the word count and the drawing should share one reading, not {len(compiles)}")
        check(words == drawn["words"], f"both should count the same words: {words} and {drawn['words']}")
        serve.DRAWN.keep()
        check(serve.opening_words(text, str(path)) == words and len(compiles) == 1, "the count of a kept drawing needs no reading")
        serve.opening_words(text + "\nNew.\n", str(path))
        time.sleep(0.05)
        table.write_text("Year,Ships\n1901,3\n1902,77\n", encoding="utf-8")
        output = TEMP / "opening.pdf"
        build.studio_build(path, text + "\nNew.\n", output)
        check(any("77" in page for page in sheets(output)), "a table changed in between should be read again")


def test_node_rests_without_the_browser():
    path = essay("Resting", f"# Harbour\n\n{LINE} So $a^2 = 4$.")
    text = path.read_text(encoding="utf-8")
    cdp.SESSION.stop()

    def missing(*_):
        raise RuntimeError("Chrome did not start")

    real, cdp.SESSION.start = cdp.SESSION.start, missing
    try:
        made = build.studio_build(path, text, TEMP / "resting.pdf")
        check(made.get("pages") and not cdp.SESSION.alive(), "the pages should still come from the plain browser")
        node = build.WORKER.process
        cdp.rested()
        check(node.poll() is None, "Node should stay while it is in use")
        build.WORKER.used -= cdp.IDLE + 1
        with build.WORKER.lock:
            cdp.rested()
        check(node.poll() is None, "Node should never be stopped in the middle of its work")
        cdp.rested()
        check(node.poll() is not None and build.WORKER.process is None, "Node should rest when nobody needs it, also without the browser")
        check(cdp.WATCHING, "someone should be looking after it")
    finally:
        cdp.SESSION.start = real


TESTS = [
    test_an_edit_beside_footnotes_needs_one_print,
    test_a_header_needs_no_new_print,
    test_a_section_name_in_the_header_shows_before_the_export,
    test_a_heavy_pdf_comes_in_pieces,
    test_a_replaced_picture_is_printed_again,
    test_a_print_is_kept_only_while_all_it_shows_is_the_same,
    test_the_page_number_font_is_in_the_file_once,
    test_a_newer_edit_stops_an_older_drawing,
    test_only_a_newer_edit_of_the_same_window_stops_a_drawing,
    test_opening_another_essay_stops_the_drawing_before_it,
    test_a_card_waits_for_the_essay_in_front,
    test_the_drawing_of_a_card_opens_its_essay,
    test_an_essay_opened_during_its_card_uses_that_drawing,
    test_words_and_the_first_drawing_read_the_essay_once,
    test_node_rests_without_the_browser,
]


def main():
    only = sys.argv[1:]
    failed = []
    try:
        for test in TESTS:
            if only and not any(word in test.__name__ for word in only):
                continue
            began = time.time()
            try:
                test()
                print(f"  pass  {test.__name__}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed.append(test.__name__)
                print(f"  FAIL  {test.__name__}  {type(error).__name__}: {error}", flush=True)
    finally:
        STATE.path = None
        cdp.SESSION.stop()
        build.WORKER.rest()
        shutil.rmtree(TEMP, ignore_errors=True)
    sys.stdout.flush()
    os._exit(1 if failed else 0)


if __name__ == "__main__":
    main()
