import json
import os
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent
TEMP = Path(tempfile.mkdtemp(prefix="manicule-home-thumbs-")).resolve()
DATA = TEMP / "data"
ESSAYS = TEMP / "essays"
DATA.mkdir()
ESSAYS.mkdir()
for key in [key for key in os.environ if key.startswith(("MANICULE_", "ESSAY_BUILDER_"))]:
    os.environ.pop(key)
os.environ["MANICULE_DATA"] = str(DATA)
os.environ["MANICULE_ESSAYS"] = str(ESSAYS)
sys.path.insert(0, str(STUDIO))
sys.path.insert(0, str(HERE))

import pymupdf  # noqa: E402
from PIL import Image, ImageStat  # noqa: E402

import fileops  # noqa: E402
import serve  # noqa: E402

PROSE = "The harbour keeper wrote in the logbook every night, and the harbour master read it each morning. " * 6


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def essay(name):
    path = ESSAYS / f"{name}.txt"
    path.write_text(f"title: {name}\n---\n\n# One\n\nText.\n", encoding="utf-8")
    return path


def pdf(name, size=(595, 842), words=PROSE, type_size=11):
    path = TEMP / f"{name}.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page(width=size[0], height=size[1])
        page.insert_text((72, 96), "Industrial towns", fontsize=20)
        page.insert_textbox(pymupdf.Rect(72, 120, size[0] - 72, size[1] - 72), words, fontsize=type_size)
        doc.save(str(path))
    return path


def made(path, at=""):
    end = time.time() + 10
    while time.time() < end:
        file = serve.thumb_file(path, at)
        if file is not None and file.suffix == ".webp":
            return file
        time.sleep(0.05)
    raise AssertionError(f"no WebP thumbnail was written for {path.name}{at}")


def webp(file):
    head = file.read_bytes()[:12]
    return head[:4] == b"RIFF" and head[8:12] == b"WEBP"


def legacy(path, at=""):
    file = serve.THUMBS / Path(serve.thumb_name(path, at)).with_suffix(".png")
    file.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (369, 522), (52, 96, 70)).save(file)
    return file


def fetch(server, url):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{server.server_address[1]}{url}", timeout=5) as reply:
            return reply.status, reply.headers.get("Content-Type"), reply.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("Content-Type"), b""


def started():
    server = ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_home_thumbnails_are_sharp_webp():
    path = essay("Sharp")
    serve.STATE.path = path
    serve.STATE.make_thumb(pdf("sharp"))
    file = made(path)
    with Image.open(file) as image:
        size = image.size
    check(webp(file), f"the Home thumbnail should be WebP: {file.name}")
    check(size[0] >= serve.THUMB_WIDTH, f"the Home thumbnail should be at least {serve.THUMB_WIDTH} px wide for a 2x screen: {size}")
    check(size[1] >= round(serve.THUMB_WIDTH * 297 / 210) - 1, f"the Home thumbnail should cover a full page height: {size}")
    check(file.stat().st_size < 120 * 1024, f"the Home thumbnail should stay light: {file.stat().st_size // 1024} KB")
    check(serve.thumb_url(path).startswith(f"/thumb/{file.name}?t="), f"the thumbnail address should point at the WebP: {serve.thumb_url(path)}")


def test_wide_pages_still_cover_the_card():
    path = essay("Wide")
    serve.STATE.path = path
    serve.STATE.make_thumb(pdf("wide", (842, 595)))
    with Image.open(made(path)) as image:
        size = image.size
    check(size[1] >= round(serve.THUMB_WIDTH * 297 / 210) - 1, f"a landscape page should be drawn tall enough to fill the portrait card: {size}")


def showing(path, file):
    number, output = serve.STATE.drawings.place()
    shutil.copyfile(file, output)
    serve.STATE.register(number, path, output, 144, "window")
    serve.STATE.drawings.drop(number)
    return number


def test_the_hero_page_is_sharp_webp():
    path = essay("Hero")
    serve.STATE.path = path
    showing(path, pdf("hero"))
    old = legacy(path, "-at")
    url = serve.STATE.peek_page(0)["url"]
    file = serve.THUMBS / url.split("?")[0].rsplit("/", 1)[1]
    with Image.open(file) as image:
        size = image.size
    check(url.startswith("/thumb/") and file.suffix == ".webp" and webp(file), f"the hero page should be WebP: {url}")
    check(size[0] >= serve.THUMB_WIDTH, f"the hero page should be at least {serve.THUMB_WIDTH} px wide: {size}")
    check(not old.exists(), "the old PNG hero page should be replaced")


def test_a_document_opened_during_a_build_keeps_its_own_picture():
    first, second = essay("Slow"), essay("Next")
    real = serve.build.studio_build

    def slow(path, source, output, go_on):
        check(Path(path) == first, f"the build should be for the document it was asked for: {path}")
        shutil.copyfile(pdf("slow"), output)
        serve.STATE.path = second
        return {"pdf": True, "regions": {}, "title": "Slow"}

    serve.STATE.path = first
    serve.build.studio_build = slow
    try:
        serve.STATE.render(first.read_text(encoding="utf-8"), owner=str(first))
        serve.STATE.thumb_done()
        check(serve.thumb_url(second) is None or serve.thumb_url(second) == "", f"the next document should not get this picture: {serve.thumb_url(second)}")
        check(bool(serve.thumb_url(first)), "the picture belongs to the document that was built")
        check(serve.STATE.peek_page(0)["url"] == "", "the open page of the next document should not come from the last one")
        serve.STATE.path = first
        check(bool(serve.STATE.peek_page(0)["url"]), "the first document should still have its open page")
    finally:
        serve.build.studio_build = real


def test_old_png_thumbnails_keep_working():
    path = essay("Older")
    old = legacy(path)
    url = serve.thumb_url(path)
    check(url.startswith(f"/thumb/{old.name}?t="), f"an old PNG thumbnail should still be listed: {url!r}")
    server = started()
    try:
        status, kind, body = fetch(server, url)
        check(status == 200 and kind == "image/png" and body[:4] == b"\x89PNG", f"an old PNG thumbnail should still be served: {status} {kind}")
        serve.STATE.path = path
        serve.STATE.make_thumb(pdf("older"))
        fresh = made(path)
        end = time.time() + 5
        while old.exists() and time.time() < end:
            time.sleep(0.05)
        check(not old.exists(), "the old PNG should go once the WebP is written")
        check(serve.thumb_url(path).startswith(f"/thumb/{fresh.name}?t="), "the list should now point at the WebP")
        status, kind, body = fetch(server, url)
        check(status == 200 and kind == "image/webp" and body[8:12] == b"WEBP", f"an address saved before the update should still show a picture: {status} {kind}")
        status, kind, body = fetch(server, f"/thumb/{Path(serve.thumb_name(path, '-at')).with_suffix('.png').name}")
        check(status == 404, "a missing hero page should stay missing")
        status, kind, body = fetch(server, f"/thumb/{fresh.stem}.txt")
        check(status == 404, "only pictures should be served from the thumbnail folder")
    finally:
        server.shutdown()
        server.server_close()


def test_renames_carry_old_and_new_pictures():
    source, middle, target = essay("Before"), ESSAYS / "Middle.txt", ESSAYS / "After.txt"
    old = legacy(source)
    serve.STATE.path = source
    serve.STATE.make_thumb(pdf("before"))
    made(source)
    legacy(source, "-at")
    fileops.move_thumb(serve, source, middle)
    check(serve.thumb_file(middle) is not None and serve.thumb_file(middle).suffix == ".webp", "a move should carry the WebP thumbnail")
    check(serve.thumb_file(middle, "-at") is not None, "a move should carry an old PNG hero page")
    check(not old.exists() and serve.thumb_file(source) is None, "nothing should be left under the old name")
    fileops.move_thumb(serve, middle, target)
    check(serve.thumb_file(target) is not None and serve.thumb_file(target, "-at") is not None, "a second move should carry both pictures")


def test_unchanged_first_page_is_not_redrawn():
    path = essay("Steady")
    serve.STATE.path = path
    source = pdf("steady")
    serve.STATE.make_thumb(source)
    file = made(path)
    stamp = file.stat().st_mtime_ns
    time.sleep(0.05)
    serve.STATE.make_thumb(source)
    time.sleep(0.5)
    check(file.stat().st_mtime_ns == stamp, "typing on later pages should not redraw the Home thumbnail")


def flat(shade):
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 80), False)
    pixmap.clear_with(shade)
    return pixmap


def shade_of(file):
    with Image.open(file) as image:
        return ImageStat.Stat(image.convert("L")).mean[0]


def test_an_older_thumbnail_never_wins():
    path = essay("Race")
    target = serve.THUMBS / serve.thumb_name(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    turns = [serve.thumb_turn(target) for _ in range(8)]
    with ThreadPoolExecutor(8) as pool:
        kept = list(pool.map(lambda turn: serve.save_thumb(flat(turn * 20), target, turn), reversed(turns)))
    check(sum(1 for item in kept if item) == 1, f"only the newest drawing should be kept: {kept}")
    check(abs(shade_of(target) - turns[-1] * 20) < 3, f"the newest drawing should win, not one that finished later: {shade_of(target):.0f}")
    check(not list(serve.THUMBS.glob("*.part")), "every drawing should clean up its own temporary file")


def test_the_hero_page_is_quick():
    path = essay("Quick")
    serve.STATE.path = path
    showing(path, pdf("quick", words=PROSE * 8, type_size=8))
    took = []
    for _ in range(3):
        began = time.perf_counter()
        url = serve.STATE.peek_page(0)["url"]
        took.append(time.perf_counter() - began)
    check(url.startswith("/thumb/") and ".webp" in url, f"the hero page should be WebP: {url}")
    check(min(took) < 0.1, f"Home waits 160 ms for the page where you stopped, so drawing it must be quick: {[round(item * 1000) for item in took]} ms")


def test_delete_undo_and_copy_carry_both_kinds():
    path = essay("Held")
    serve.STATE.path = None
    fresh = serve.THUMBS / serve.thumb_name(path)
    fresh.parent.mkdir(parents=True, exist_ok=True)
    fresh.write_bytes(b"RIFF\x00\x00\x00\x00WEBPfresh")
    old = legacy(path, "-at")
    token = fileops.hold(serve, path)
    held = DATA / "deleted" / token
    check(not fresh.exists() and not old.exists(), "deleting should take both pictures along")
    check((held / "thumb.webp").is_file() and (held / "thumb-at.png").is_file(), f"the bin should keep each picture in its own format: {sorted(item.name for item in held.iterdir())}")
    back = Path(serve.STATE.untrash(token))
    check(back == path and fresh.read_bytes().endswith(b"fresh") and old.is_file() and not held.exists(), "undo should bring both pictures back")
    twin = ESSAYS / "Held twin.txt"
    shutil.copyfile(path, twin)
    fileops.copy_history(serve, path, twin)
    check(serve.thumb_file(twin) is not None and serve.thumb_file(twin).suffix == ".webp" and serve.thumb_file(twin, "-at") is not None, "a copy should keep both pictures")
    gone = DATA / "deleted" / "1-old"
    gone.mkdir(parents=True)
    (gone / "origin.json").write_text(f'{{"path": {json.dumps(str(ESSAYS / "Before update.txt"))}}}', encoding="utf-8")
    (gone / "Before update.txt").write_text("title: Before update\n---\n\nText.\n", encoding="utf-8")
    Image.new("RGB", (40, 56), (52, 96, 70)).save(gone / "thumb.png")
    back = Path(serve.STATE.untrash("1-old"))
    check(serve.thumb_file(back) is not None and serve.thumb_file(back).suffix == ".png" and not gone.exists(), "a document deleted before the update should get its old picture back")


def test_a_missing_picture_is_drawn_from_the_document():
    path = ESSAYS / "Unpictured.txt"
    path.write_text(f"title: Unpictured\ncover: no\ncontents: no\n---\n\n# Harbour\n\n{PROSE}\n", encoding="utf-8")
    outside = TEMP / "Outside.txt"
    outside.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    serve.STATE.path = None
    check(serve.STATE.first_page(str(outside)) == {} and serve.thumb_file(outside) is None, "only the owner's listed documents may be drawn")
    before = (path.read_bytes(), path.stat().st_mtime_ns)
    got = serve.STATE.first_page(str(path))
    file = serve.thumb_file(path)
    check(got.get("thumb", "").startswith("/thumb/") and got.get("pages", 0) >= 1, f"a missing picture should be drawn with its page count: {got}")
    check(file is not None and webp(file), f"the drawn picture should be the usual WebP thumbnail: {file}")
    with Image.open(file) as image:
        check(image.width >= serve.THUMB_WIDTH, f"the drawn picture should be as sharp as one made while editing: {image.size}")
    check((path.read_bytes(), path.stat().st_mtime_ns) == before, "drawing a picture must never touch the document")
    check(serve.STATE.first_page(str(path)) == {"thumb": serve.thumb_url(path)}, "a document that has a picture is not drawn again")
    check(not list(serve.STATE.work.glob("first-*")), "drawing should leave no work files behind")


TESTS = [
    test_a_missing_picture_is_drawn_from_the_document,
    test_home_thumbnails_are_sharp_webp,
    test_wide_pages_still_cover_the_card,
    test_the_hero_page_is_sharp_webp,
    test_a_document_opened_during_a_build_keeps_its_own_picture,
    test_old_png_thumbnails_keep_working,
    test_renames_carry_old_and_new_pictures,
    test_unchanged_first_page_is_not_redrawn,
    test_an_older_thumbnail_never_wins,
    test_the_hero_page_is_quick,
    test_delete_undo_and_copy_carry_both_kinds,
]


def main():
    only = sys.argv[1:]
    failed = []
    started_at = time.time()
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
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        serve.STATE.path = None
        shutil.rmtree(TEMP, ignore_errors=True)
    print(f"\n{len(TESTS) - len(failed)} passed, {len(failed)} failed in {time.time() - started_at:.0f}s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
