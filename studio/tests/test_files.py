import json
import os
import shutil
import sys
import tempfile
import time
import tracemalloc
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

os.environ["MANICULE_REVEAL"] = "off"

import browse
import fileops
from e2e import App, files_close, files_drag, files_go, files_mouse, files_open, files_point


def post(app, route, body):
    return app.js(f"fetch({json.dumps(route)}, {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: {json.dumps(json.dumps(body))} }}).then(async (r) => [r.status, await r.json()])")


def plain_text(text):
    return "WinError" not in text and "Errno" not in text and not text.startswith(("OSError", "FileNotFoundError", "PermissionError"))


def test_listing_sorts_before_it_cuts():
    with tempfile.TemporaryDirectory() as raw:
        folder = Path(raw)
        for index in range(8):
            (folder / f"a{index}.txt").write_text("x", encoding="utf-8")
        (folder / "zz folder").mkdir()
        saved = browse.LIMIT
        browse.LIMIT = 5
        try:
            answer = browse.listing(str(folder))
        finally:
            browse.LIMIT = saved
        names = [item["name"] for item in answer["items"]]
        assert names[0] == "zz folder", f"folders must survive the cut: {names}"
        assert names[1:] == ["a0.txt", "a1.txt", "a2.txt", "a3.txt"], names
        assert answer["more"] and answer["total"] == 9, answer


def test_folder_read_errors_are_plain_words():
    with tempfile.TemporaryDirectory() as raw:
        saved = browse.os.scandir

        def broken(path):
            error = OSError(22, "The network name cannot be found")
            error.winerror = 64
            raise error

        browse.os.scandir = broken
        try:
            try:
                browse.listing(raw)
                raise AssertionError("a broken folder should refuse")
            except ValueError as error:
                assert plain_text(str(error)), str(error)
        finally:
            browse.os.scandir = saved
    locked = PermissionError(13, "The process cannot access the file")
    locked.winerror = 32
    for error in (locked, FileNotFoundError(2, "gone"), FileExistsError(17, "there"), OSError(5, "odd")):
        assert plain_text(fileops.plain(error)), fileops.plain(error)


def test_previews_read_only_the_head_of_a_zip():
    with tempfile.TemporaryDirectory() as raw:
        path = Path(raw) / "huge.docx"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr("word/document.xml", "<w:p><w:t>Opening line</w:t></w:p>" + " " * 60_000_000)
        tracemalloc.start()
        lines = browse.docx_lines(path)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        assert lines["lines"] == ["Opening line"], lines
        assert peak < 8_000_000, f"reading a preview should not inflate the whole file: {peak} bytes"


def test_save_keeps_the_suggested_name_and_enter_saves(app):
    app.fresh()
    folder = app.temp / "save only files"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    for name in ("Alpha.pdf", "Beta.pdf"):
        (folder / name).write_bytes(b"%PDF-1.4\n")
    try:
        app.js(f"window.__saved = undefined; chooseFiles({{ save: true, title: 'Save', purpose: 'export', ext: 'pdf', name: 'My report.pdf', start: {json.dumps(str(folder))} }}).then((out) => {{ window.__saved = out ? out.map((item) => item.path) : null; }}); 0")
        app.wait("FP.node && FP.listing && FP.cards.length === 2", 15, "the save picker to list the folder")
        time.sleep(0.5)
        value = app.js("FP.ui.name.value")
        assert value == "My report", f"opening a folder must never replace the suggested name: {value!r}"
        assert app.js("document.activeElement === FP.ui.name"), "the name field should have focus"
        app.browser.key("Enter")
        app.wait("window.__saved !== undefined", 10, "Enter in the name field to save")
        saved = app.js("window.__saved")
        assert saved and saved[0].endswith("My report.pdf"), f"Enter should save under the typed name: {saved}"
        app.js(f"window.__saved = undefined; chooseFiles({{ save: true, title: 'Save', purpose: 'export', ext: 'pdf', name: 'Alpha.pdf', start: {json.dumps(str(folder))} }}).then((out) => {{ window.__saved = out ? out.map((item) => item.path) : null; }}); 0")
        app.wait("FP.node && FP.listing && FP.cards.length === 2", 15, "the save picker again")
        time.sleep(0.5)
        app.browser.key("Enter")
        app.wait("FP.confirm === true", 5, "a replace check")
        seen = app.js("[FP.ui.go.textContent, FP.ui.go.classList.contains('danger'), FP.shown[FP.focus] && FP.shown[FP.focus].name, window.__saved === undefined]")
        assert seen == ["Replace", True, "Alpha.pdf", True], f"replacing should ask first and point at the file: {seen}"
        app.browser.key("Enter")
        app.wait("window.__saved !== undefined", 10, "the second Enter to replace")
        assert app.js("window.__saved")[0].endswith("Alpha.pdf")
        assert app.errors() == "[]", app.errors()
    finally:
        if app.js("!!FP.node"):
            app.browser.key("Escape")
        shutil.rmtree(folder, ignore_errors=True)


def test_sort_dropdown_opens_from_the_keyboard(app):
    app.fresh()
    files_open(app)
    app.js("FV.ui.sort.focus(); 0")
    app.browser.key("ArrowDown")
    app.wait("!!openMenu", 5, "ArrowDown on the sort control to open its menu")
    app.browser.key("Escape")
    app.wait("!openMenu", 5, "Escape to close the menu")
    assert app.js("!!FV.node"), "closing the menu should keep Files open"
    files_close(app)
    folder = app.temp / "pick sort"
    folder.mkdir(exist_ok=True)
    (folder / "a.png").write_bytes(b"")
    try:
        app.js(f"localStorage.setItem('studio.pick.image', {json.dumps(str(folder))}); chooseFiles({{ accept: 'image/*', purpose: 'image' }}); 0")
        app.wait("FP.node && FP.listing", 10, "the picker")
        app.js("FP.ui.sort.focus(); 0")
        app.browser.key("ArrowDown")
        app.wait("!!openMenu", 5, "ArrowDown on the picker sort control")
        app.browser.key("Escape")
        app.wait("!openMenu", 5, "the picker menu to close")
        app.browser.key("Escape")
        app.wait("!FP.node", 5, "the picker to close")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_copy_never_follows_links(app):
    import _winapi

    app.fresh()
    outside = app.temp / "outside copy"
    far = app.temp / "far away"
    shutil.rmtree(outside, ignore_errors=True)
    shutil.rmtree(far, ignore_errors=True)
    (outside / "src").mkdir(parents=True)
    far.mkdir()
    (outside / "src" / "real.txt").write_text("title: Real\n---\n\nWords.\n", encoding="utf-8")
    (far / "secret.txt").write_text("should not travel", encoding="utf-8")
    _winapi.CreateJunction(str(outside / "src"), str(outside / "src" / "loop"))
    _winapi.CreateJunction(str(far), str(outside / "src" / "elsewhere"))
    try:
        started = time.time()
        status, answer = post(app, "/api/files_copy", {"paths": [str(outside / "src")], "to": str(app.essays)})
        assert status == 200 and answer.get("made"), answer
        made = Path(answer["made"][0])
        names = sorted(path.name for path in made.iterdir())
        assert names == ["real.txt"], f"links must not be copied or followed: {names}"
        assert time.time() - started < 10, "a looping link must not stall the copy"
    finally:
        for link in (outside / "src" / "loop", outside / "src" / "elsewhere"):
            if link.exists() or link.is_junction():
                os.rmdir(link)
        shutil.rmtree(outside, ignore_errors=True)
        shutil.rmtree(far, ignore_errors=True)
        shutil.rmtree(app.essays / "src", ignore_errors=True)


def test_reveal_checks_where_it_was_asked_from(app):
    app.fresh()
    route = f"{app.url}api/reveal"

    def ask(body, host=None):
        headers = {"Content-Type": "application/json"}
        if host:
            headers["Host"] = host
        request = urllib.request.Request(route, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.loads(reply.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read() or b"{}")

    status, answer = ask({"path": str(app.essay)}, host="evil.example")
    assert status == 403, f"a request from another site must be refused: {status} {answer}"
    status, answer = ask({"path": str(app.temp / "nowhere" / "x.txt")})
    assert answer.get("error") and plain_text(answer["error"]), f"a missing path should be refused in words: {answer}"
    status, answer = ask({"path": "\\\\server\\share\\x.txt"})
    assert answer.get("error"), f"network paths should be refused: {answer}"
    status, answer = ask({"path": str(app.essay)})
    assert status == 200 and answer.get("ok") and Path(answer["path"]) == app.essay.resolve(), answer


def test_restoring_a_picture_keeps_it_out_of_recent(app):
    app.fresh()
    picture = app.essays / "Holiday.png"
    picture.write_bytes(b"\x89PNG\r\n\x1a\n")
    keep = app.essays / "Keep.txt"
    keep.write_text("title: Keep\n---\n\nWords.\n", encoding="utf-8")
    try:
        status, answer = post(app, "/api/files_trash", {"paths": [str(picture)]})
        assert status == 200 and answer.get("undo"), answer
        token = answer["undo"][0]
        status, back = post(app, "/api/untrash", {"tokens": ["bogus-token", token]})
        assert status == 200 and len(back.get("restored") or []) == 1 and back.get("failed") == 1, back
        assert picture.is_file(), "the picture should come back"
        recent = app.js("fetch('/api/state').then((r) => r.json())").get("recent") or []
        library = [item["path"] for item in post(app, "/api/library", {})[1]["items"]]
        assert str(picture) not in recent and str(picture) not in library, f"a picture is not a document: {recent} {library}"
        status, lost = post(app, "/api/untrash", {"tokens": ["bogus-token"]})
        assert status == 200 and lost.get("error") and plain_text(lost["error"]), f"a lost token should fail in words: {status} {lost}"
    finally:
        picture.unlink(missing_ok=True)
        keep.unlink(missing_ok=True)


def test_locked_files_fail_in_plain_words_and_keep_undo(app):
    app.fresh()
    loose = app.essays / "Loose.txt"
    held = app.essays / "Held.txt"
    for path in (loose, held):
        path.write_text("title: X\n---\n\nWords.\n", encoding="utf-8")
    handle = open(held, "rb")
    try:
        status, answer = post(app, "/api/files_rename", {"path": str(held), "name": "Renamed"})
        assert answer.get("error") and plain_text(answer["error"]), f"a locked rename should fail in words: {answer}"
        status, answer = post(app, "/api/files_trash", {"paths": [str(loose), str(held)]})
        assert len(answer.get("undo") or []) == 1 and answer.get("failed") and plain_text(answer["failed"]), f"what was deleted should keep its undo: {answer}"
        assert not list((app.data / "deleted").glob("*/Held.txt")), "a failed delete must not leave a held copy"
        handle.close()
        post(app, "/api/untrash", {"tokens": answer["undo"]})
        assert loose.is_file()
    finally:
        handle.close()
        loose.unlink(missing_ok=True)
        held.unlink(missing_ok=True)


def test_thumbnail_cache_lets_go_of_old_pictures(app):
    from PIL import Image

    app.fresh()
    folder = app.temp / "thumb cache"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    items = []
    for index in range(5):
        path = folder / f"p{index}.png"
        Image.new("RGB", (60, 40), (40 * index, 90, 160)).save(path)
        items.append({"path": str(path), "name": path.name, "kind": "image", "modified": index, "size": path.stat().st_size})
    try:
        result = app.js(
            f"""(async () => {{
              const keep = FP.thumbCap; FP.thumbs.clear(); FP.thumbCap = 3;
              let gone = 0; const revoke = URL.revokeObjectURL; URL.revokeObjectURL = (url) => {{ gone += 1; revoke(url); }};
              for (const item of {json.dumps(items)}) await fpThumb(item, 96);
              await new Promise((done) => setTimeout(done, 100));
              const size = FP.thumbs.size;
              const fetcher = window.fetch; window.fetch = () => Promise.reject(new Error('offline'));
              const lost = {{ path: {json.dumps(str(folder / 'p0.png'))}, name: 'p0.png', kind: 'image', modified: 99, size: 1 }};
              const made = await fpThumb(lost, 96);
              window.fetch = fetcher; URL.revokeObjectURL = revoke; FP.thumbCap = keep;
              return [size, gone, made, FP.thumbs.has(`${{lost.path}}|99|1|96`)];
            }})()"""
        )
        assert result[0] <= 3 and result[1] >= 2, f"old thumbnails should be released: {result}"
        assert result[2] is None and result[3] is False, f"a failed thumbnail must not stay cached: {result}"
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_files_recovers_when_the_server_is_unreachable(app):
    app.fresh()
    extra = app.essays / "Spare.txt"
    extra.write_text("title: Spare\n---\n\nWords.\n", encoding="utf-8")
    try:
        files_open(app)
        files_go(app, app.essays)
        app.js("window.__api = api; api = (path, body) => path === '/api/files_trash' ? Promise.reject(new Error('offline')) : window.__api(path, body); 0")
        app.js("(() => { const card = FV.cards.find((c) => c.querySelector('.fp-name').textContent === 'Spare'); fvFocus(Number(card.dataset.i), { select: true }); })(); 0")
        app.browser.key("Delete")
        app.wait("document.querySelector('.fv-note').classList.contains('shown')", 5, "a note that the delete failed")
        time.sleep(0.5)
        seen = app.js("(() => { const card = FV.cards.find((c) => c.querySelector('.fp-name').textContent === 'Spare'); return [getComputedStyle(card).opacity, card.getAnimations().length, document.querySelector('.fv-note').textContent]; })()")
        assert seen[0] == "1" and seen[1] == 0 and plain_text(seen[2]), f"a failed delete must leave the card visible: {seen}"
        assert extra.is_file()
        files_close(app)
        app.js("api = (path, body) => path === '/api/files_places' ? Promise.reject(new Error('offline')) : window.__api(path, body); FV.places = null; FV.held.clear(); openFiles(); 0")
        app.wait("!!FV.node && !document.querySelector('.fv-back .fp-empty').hidden && !!document.querySelector('.fv-back .fp-retry')", 10, "a way to try again")
        app.js("api = window.__api; document.querySelector('.fv-back .fp-retry').click(); 0")
        app.wait("FV.listing && FV.cards.length > 0 && document.querySelector('.fv-back .fp-empty').hidden", 10, "Try again to load the files")
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        app.js("if (window.__api) api = window.__api; 0")
        extra.unlink(missing_ok=True)


def test_big_folders_say_what_is_shown_and_crumbs_never_clip(app):
    app.fresh()
    big = app.essays / "Big folder"
    deep = app.essays / "A rather long folder name for testing" / "Another quite long folder name" / "Third long folder name here" / "Fourth folder with a long name" / "Last one"
    shutil.rmtree(big, ignore_errors=True)
    big.mkdir()
    (big / "zz first folder").mkdir()
    for index in range(browse.LIMIT + 4):
        (big / f"note {index:04d}.csv").write_bytes(b"")
    deep.mkdir(parents=True, exist_ok=True)
    try:
        files_open(app)
        started = time.time()
        files_go(app, big)
        took = time.time() - started
        seen = app.js("[FV.shown[0].name, !document.querySelector('.fv-back .fp-more').hidden, document.querySelector('.fv-back .fp-more').textContent]")
        assert seen[0] == "zz first folder" and seen[1] and seen[2].startswith("Showing 3,000 of 3,005"), f"a cut listing should keep folders and say so: {seen}"
        assert took < 12, f"a folder of {browse.LIMIT} items should open quickly: {took:.1f}s"
        for width in (1280, 900):
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": 760, "deviceScaleFactor": 1, "mobile": False})
            files_go(app, deep)
            time.sleep(0.3)
            clip = app.js("(() => { const row = document.querySelector('.fv-back .fp-crumbs'); return [row.scrollWidth - row.clientWidth, document.querySelector('.fv-back .fp-crumb.here').textContent]; })()")
            assert clip[0] <= 1 and clip[1] == "Last one", f"crumbs must fit without clipping at {width}px: {clip}"
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
        files_close(app)
    finally:
        shutil.rmtree(big, ignore_errors=True)
        shutil.rmtree(app.essays / "A rather long folder name for testing", ignore_errors=True)


def test_list_header_sorts_and_lines_up(app):
    app.fresh()
    folder = app.essays / "Header bench"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    (folder / "Sub").mkdir()
    for name, size in (("b small.csv", 10), ("a big.csv", 900), ("c middle.csv", 400)):
        (folder / name).write_bytes(b"x" * size)
    try:
        files_open(app)
        files_go(app, folder)
        app.js("localStorage.removeItem('studio.files.rev'); fvViewPick('list'); 0")
        time.sleep(0.6)
        assert app.js("getComputedStyle(FV.ui.head).display") == "flex", "the list should show column headers"
        app.js("FV.ui.head.querySelector('[data-sort=size]').click(); 0")
        time.sleep(0.5)
        names = app.js("FV.shown.map((item) => item.name)")
        assert names == ["Sub", "a big.csv", "c middle.csv", "b small.csv"], f"Size should sort largest first, folders on top: {names}"
        app.js("FV.ui.head.querySelector('[data-sort=size]').click(); 0")
        time.sleep(0.5)
        names = app.js("FV.shown.map((item) => item.name)")
        assert names == ["Sub", "b small.csv", "c middle.csv", "a big.csv"], f"a second click should reverse: {names}"
        assert app.js("FV.ui.sort.textContent.trim() === 'Size' && FV.ui.head.querySelector('[data-sort=size]').classList.contains('rev')"), "the sort control and header should agree"
        gaps = app.js(
            """(() => {
              const card = FV.cards.find((c) => !c.item.dir);
              const inner = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el); return [r.left + parseFloat(s.paddingLeft), r.right - parseFloat(s.paddingRight)]; };
              const col = (key) => inner(FV.ui.head.querySelector(`[data-sort=${key}]`));
              const box = (sel) => { const r = card.querySelector(sel).getBoundingClientRect(); return [r.left, r.right]; };
              return [col('name')[0] - box('.fp-name')[0], col('size')[1] - box('.fp-size')[1], col('kind')[0] - box('.fp-kind')[0], col('modified')[1] - box('.fp-when')[1]];
            })()"""
        )
        assert all(abs(gap) <= 1.5 for gap in gaps), f"headers should line up with their columns: {gaps}"
        app.js("fvViewPick('grid'); 0")
        time.sleep(0.4)
        assert app.js("getComputedStyle(FV.ui.head).display") == "none", "the grid has no column headers"
        app.js("fpSortBy(FV, 'files', () => fvApply({ flip: true }), 'name', false); 0")
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


LIT = """(() => [
  document.documentElement.hasAttribute('data-hover-still'),
  [...document.querySelectorAll('.feel-light.on')].length + [...document.querySelectorAll('.fv-card:hover')].filter((card) => getComputedStyle(card).backgroundColor !== 'rgba(0, 0, 0, 0)').length,
  [...document.querySelectorAll('.menu-hl.on, .glide-hl.on')].filter((hl) => !hl.parentElement.querySelector('.kb, .active, [aria-selected=true]')).length,
  Boolean(document.getElementById('tip') && document.getElementById('tip').classList.contains('shown')),
])()"""


def test_nothing_lights_under_a_parked_cursor(app):
    app.fresh()
    files_mouse(app, "mouseMoved", 500, 330)
    time.sleep(0.3)
    files_open(app)
    time.sleep(0.8)
    seen = app.js(LIT)
    assert seen[0] and seen[1:] == [0, 0, False], f"opening Files under a parked cursor must light nothing: {seen}"
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": 500, "y": 330, "deltaX": 0, "deltaY": 240})
    time.sleep(0.8)
    seen = app.js(LIT)
    assert seen[0] and seen[1:] == [0, 0, False], f"scrolling under a parked cursor must light nothing: {seen}"
    app.js("fvApply({ flip: true }); 0")
    time.sleep(0.5)
    assert app.js(LIT)[1:] == [0, 0, False], "a re-render under a parked cursor must light nothing"
    files_mouse(app, "mouseMoved", 504, 334)
    time.sleep(0.5)
    seen = app.js(LIT)
    assert not seen[0] and seen[1] == 1, f"moving the mouse should light the item under it: {seen}"
    assert app.js("(() => { const light = document.querySelector('.feel-light.on'); return light ? getComputedStyle(light).transitionDuration !== '0s' : getComputedStyle(document.querySelector('.fv-card:hover')).transitionDuration.split(', ')[0] !== '0s'; })()"), "the light should keep its glide"
    x, y = app.js("(() => { const r = FV.ui.sort.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    files_mouse(app, "mouseMoved", x, y)
    app.js("FV.ui.sort.click(); 0")
    app.wait("!!openMenu", 5, "the sort menu")
    time.sleep(0.6)
    seen = app.js(LIT)
    assert seen[2] == 0 and not seen[3], f"a menu opening under a parked cursor must light nothing: {seen}"
    row = app.js("(() => { const r = [...document.querySelectorAll('.menu-list button')].pop().getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    files_mouse(app, "mouseMoved", row[0], row[1])
    time.sleep(0.4)
    assert app.js("[...document.querySelectorAll('.menu-hl.on, .glide-hl.on')].length") >= 1, "moving onto a menu row should light it"
    app.browser.key("Escape")
    files_close(app)
    assert app.errors() == "[]", app.errors()


def test_drives_have_labels_and_letters():
    found = browse.drives()
    assert found, "at least one drive should be listed"
    if sys.platform == "win32":
        system = os.environ.get("SystemDrive", "C:").upper()
        assert any(item["path"].upper().startswith(system) for item in found), found
        assert all(item["name"].endswith(f"({item['path'][:2]})") and item["icon"] in ("drive", "usb", "network") for item in found), found


def menu_pick(app, label):
    app.wait("!!document.querySelector('.ctx-menu')", 5, "the context menu")
    app.js(f"[...document.querySelectorAll('.ctx-menu button')].find((el) => el.textContent.trim() === {json.dumps(label)}).click(); 0")
    time.sleep(0.5)


def right_click(app, x, y):
    for kind in ("mousePressed", "mouseReleased"):
        app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "right", "clickCount": 1})


def test_sidebar_pins_folders_and_lists_drives(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.files.pins'); localStorage.setItem('studio.files.view', 'grid'); 0")
    first = app.essays / "Pin me"
    second = app.essays / "Drag me"
    for folder in (first, second):
        folder.mkdir(exist_ok=True)
    try:
        files_open(app)
        files_go(app, app.essays)
        drives = app.js("fetch('/api/browse_places', { method: 'POST' }).then((r) => r.json()).then((info) => info.drives.map((item) => item.path))")
        shown = app.js("[...document.querySelectorAll('.fv-back .fv-drive')].map((el) => el.dataset.loc)")
        assert shown == drives and app.js("[...document.querySelectorAll('.fv-back .fv-side-head')].map((el) => el.textContent)") == ["This PC", "Cloud"], f"every drive should be listed under This PC, then the way to connect a cloud: {shown} {drives}"
        right_click(app, *files_point(app, "Pin me"))
        menu_pick(app, "Pin to sidebar")
        pins = app.js("[...document.querySelectorAll('.fv-back .fv-pin')].map((el) => [el.textContent.trim(), el.dataset.loc])")
        assert pins == [["Pin me", str(first)]], f"the folder should be pinned: {pins}"
        assert json.loads(app.js("localStorage.getItem('studio.files.pins')")) == [str(first)], "pins should be saved with the other preferences"
        side = app.js("(() => { const r = FV.ui.side.getBoundingClientRect(); return [r.left + r.width / 2, r.bottom - 40]; })()")
        files_drag(app, files_point(app, "Drag me"), side)
        app.wait("document.querySelectorAll('.fv-back .fv-pin').length === 2", 5, "dragging a folder onto the sidebar to pin it")
        assert second.is_dir() and first.is_dir(), "pinning must never move the folder"
        app.js("document.querySelector('.fv-back .fv-pin').click(); 0")
        app.wait(f"FV.listing && fpSame(FV.loc, {json.dumps(str(first))})", 5, "a pin to open its folder")
        box = app.js("(() => { const r = document.querySelector('.fv-back .fv-pin').getBoundingClientRect(); return [r.left + 30, r.top + r.height / 2]; })()")
        right_click(app, *box)
        menu_pick(app, "Unpin")
        assert app.js("[...document.querySelectorAll('.fv-back .fv-pin')].map((el) => el.textContent.trim())") == ["Drag me"], "Unpin should remove only that pin"
        files_close(app)
        files_open(app)
        assert app.js("[...document.querySelectorAll('.fv-back .fv-pin')].map((el) => el.textContent.trim())") == ["Drag me"], "pins should survive closing Files"
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        app.js("localStorage.removeItem('studio.files.pins'); 0")
        shutil.rmtree(first, ignore_errors=True)
        shutil.rmtree(second, ignore_errors=True)


DROP = """((names) => {
  const pane = FV.ui.pane;
  const data = new DataTransfer();
  names.forEach((name) => data.items.add(new File(['a,b\\n1,2\\n'], name, { type: 'text/csv' })));
  pane.dispatchEvent(new DragEvent('dragover', { dataTransfer: data, bubbles: true, cancelable: true }));
  const lit = pane.classList.contains('fv-target');
  pane.dispatchEvent(new DragEvent('drop', { dataTransfer: data, bubbles: true, cancelable: true }));
  return lit;
})"""


def test_files_dropped_from_the_desktop_land_here(app):
    app.fresh()
    folder = app.essays / "Drop here"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    (folder / "Scores.csv").write_bytes(b"x")
    try:
        files_open(app)
        files_go(app, folder)
        assert app.js(f"{DROP}(['Scores.csv', 'Notes.csv'])"), "the pane should light while files are held over it"
        app.wait("FV.cards.length === 3 && !FV.ui.pane.classList.contains('fv-target')", 10, "the dropped files to appear")
        names = sorted(path.name for path in folder.iterdir())
        assert names == ["Notes.csv", "Scores 2.csv", "Scores.csv"], f"drops should never overwrite: {names}"
        assert app.js("FV.shown.filter((item) => FV.picked.has(item.path)).map((item) => item.name).sort()") == ["Notes.csv", "Scores 2.csv"], "what was dropped should be selected"
        never = app.temp / "never opened"
        never.mkdir(exist_ok=True)
        status, answer = post(app, "/api/files_take", {"parent": str(never), "name": "Away.csv", "data": ""})
        assert answer.get("error") and not (never / "Away.csv").exists(), f"the server must refuse a folder nobody opened: {answer}"
        files_go(app, never)
        assert app.js(f"{DROP}(['Away.csv'])"), "a folder opened in Files should take a drop"
        app.wait("FV.cards.length === 1", 10, "the drop to land in the opened folder")
        assert (never / "Away.csv").is_file()
        status, answer = post(app, "/api/files_take", {"parent": str(app.data), "name": "Away.csv", "data": ""})
        assert answer.get("error") and not (app.data / "Away.csv").exists(), f"the app data folder must stay closed: {answer}"
        status, answer = post(app, "/api/files_take", {"parent": str(folder), "name": "../Escape.csv", "data": ""})
        assert not (app.essays / "Escape.csv").exists(), f"a name must never climb out of the folder: {answer}"
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        shutil.rmtree(app.temp / "never opened", ignore_errors=True)
        (app.essays / "Escape.csv").unlink(missing_ok=True)


UNIT = [test_listing_sorts_before_it_cuts, test_folder_read_errors_are_plain_words, test_previews_read_only_the_head_of_a_zip, test_drives_have_labels_and_letters]
def test_files_shows_the_newest_documents_and_picks_nothing(app):
    app.fresh()
    shelf = app.essays / "Shelf of three"
    shelf.mkdir(exist_ok=True)
    try:
        for index, name in enumerate(["Oldest page", "Middle page", "Newest page", "Second newest page"]):
            path = shelf / f"{name}.txt"
            path.write_text(f"title: {name}\n---\n\n# One\n\nWords.\n", encoding="utf-8")
            stamp = time.time() - {0: 9000, 1: 6000, 2: 30, 3: 3000}[index]
            os.utime(path, (stamp, stamp))
        files_open(app)
        files_go(app, shelf)
        app.wait("document.querySelectorAll('.fv-late-row').length === 3", 8, "the newest documents")
        seen = app.js("({ names: [...document.querySelectorAll('.fv-late-row')].map((row) => row.textContent), picked: FV.picked.size, bar: [...document.querySelectorAll('.fv-back .fv-close')].length })")
        assert [next(name for name in ("Newest page", "Second newest page", "Middle page") if text.startswith(name)) for text in seen["names"]] == ["Newest page", "Second newest page", "Middle page"], f"the three newest should be listed, newest first: {seen}"
        assert seen["picked"] == 0, f"Files should never pick something by itself: {seen}"
        files_go(app, app.essays)
        seen = app.js("[FV.picked.size, FV.focus >= 0 && FV.cards[FV.focus].querySelector('.fp-name').textContent]")
        assert seen == [0, "Shelf of three"], f"going up should mark the folder you came from without picking it: {seen}"
        files_close(app)
    finally:
        shutil.rmtree(shelf, ignore_errors=True)


LIVE = [
    test_files_shows_the_newest_documents_and_picks_nothing,
    test_save_keeps_the_suggested_name_and_enter_saves,
    test_sort_dropdown_opens_from_the_keyboard,
    test_copy_never_follows_links,
    test_reveal_checks_where_it_was_asked_from,
    test_restoring_a_picture_keeps_it_out_of_recent,
    test_locked_files_fail_in_plain_words_and_keep_undo,
    test_thumbnail_cache_lets_go_of_old_pictures,
    test_files_recovers_when_the_server_is_unreachable,
    test_big_folders_say_what_is_shown_and_crumbs_never_clip,
    test_list_header_sorts_and_lines_up,
    test_nothing_lights_under_a_parked_cursor,
    test_sidebar_pins_folders_and_lists_drives,
    test_files_dropped_from_the_desktop_land_here,
]


def main():
    words = sys.argv[1:]
    chosen = [test for test in UNIT + LIVE if not words or any(word in test.__name__ for word in words)]
    failed = 0
    app = None
    try:
        for test in chosen:
            started = time.time()
            try:
                if test in LIVE:
                    if app is None:
                        app = App()
                    test(app)
                else:
                    test()
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {type(error).__name__}: {error}", flush=True)
    finally:
        if app:
            app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
