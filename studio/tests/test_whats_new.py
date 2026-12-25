import json
import sys
import time

from e2e import ROOT, App, check

NEWS = json.loads((ROOT / "studio" / "whatsnew.json").read_text(encoding="utf-8"))
VERSION = (ROOT / "studio" / "version.txt").read_text(encoding="utf-8").strip()
OPEN = f"UPDATE.info = {{ current: '{VERSION}', news: {json.dumps(NEWS)} }}; whatsNew(true); 0"
DONE = {
    "mani": "!!document.querySelector('#panel .set-wrap') && /Mani/.test(document.querySelector('#panel').textContent)",
    "learn": "!!LEARN.run && !!document.querySelector('.learn-card.on')",
    "export": "!!document.querySelector('.xp-sheet:not([hidden])')",
    "think": "document.documentElement.classList.contains('think') || !!document.querySelector('.tk-mode.on[data-mode=think], .tk-mode[aria-pressed=true][data-mode=think], .tk-mode[aria-selected=true][data-mode=think]')",
}


def test_news_is_for_this_version(app):
    check(NEWS["version"] == VERSION, f"What's new is about {NEWS['version']} but the app is {VERSION}")
    main = [item for item in NEWS["items"] if len(item) > 2]
    check(len(main) == 4, "four things lead the list")
    for title, text, more in main:
        check((ROOT / "studio" / "mani" / f"{more['pose']}.svg").is_file(), f"{title} needs its picture")
        check(len(text) <= 48, f"{title} should be one short line: {text}")


def test_every_lead_opens_its_thing(app):
    for go, arrived in DONE.items():
        app.fresh()
        app.js(OPEN)
        app.wait("document.querySelectorAll('.news-row.live').length === 4", 5, "four things to try")
        time.sleep(0.8)
        at = [item[2]["go"] for item in NEWS["items"] if len(item) > 2].index(go)
        spot = app.js(f"(() => {{ const r = document.querySelectorAll('.news-row')[{at}].getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
        app.browser.click(*spot)
        app.wait(arrived, 12, f"{go} to open")
        check(app.js("!document.querySelector('#newsSheet:not(.leaving)')"), f"{go} should close What's new")
        check(app.errors() == "[]", f"{go} raised {app.errors()}")


def test_learn_more_shows_the_lessons_to_someone_who_updated(app):
    app.fresh()
    for state in ("{}", "{\"hidden\":true}", None):
        if state is None:
            app.js("localStorage.setItem('studio.learn', JSON.stringify({ offered: true, done: Object.fromEntries(LEARN_LESSONS.map((l) => [l.id, 1])) })); 0")
        else:
            app.js(f"localStorage.setItem('studio.learn', {json.dumps(state)}); 0")
        app.js("document.getElementById('learnCard') && document.getElementById('learnCard').remove(); learnHome(true); 0")
        app.wait("document.documentElement.classList.contains('home') && !!document.querySelector('#learnCard.open .learn-row')", 12, f"the lessons on Home for {state}")


def test_it_opens_once_on_home_after_an_update(app):
    app.fresh()
    app.js(f"localStorage.setItem('studio.seen-version', '5.0.0'); UPDATE.info = {{ current: '{VERSION}', news: {json.dumps(NEWS)} }}; whatsNew(); 0")
    time.sleep(1.2)
    check(app.js("!document.querySelector('#newsSheet')"), "it must not open over a document someone writes in")
    app.js("goHome(); 0")
    app.wait("!!document.querySelector('#newsSheet:not(.leaving)')", 8, "What's new on Home after the update")
    app.browser.key("Escape")
    app.wait("!document.querySelector('#newsSheet:not(.leaving)')", 5, "Escape to close it")
    app.js("whatsNew(); 0")
    time.sleep(0.4)
    check(app.js("!document.querySelector('#newsSheet:not(.leaving)')"), "it must not come back by itself")


def test_smaller_things_wait_behind_one_row(app):
    app.fresh()
    app.js(OPEN)
    rest = [item for item in NEWS["items"] if len(item) == 2]
    app.wait("!!document.querySelector('.news-more')", 5, "the closed row")
    time.sleep(0.8)
    shown = app.js("({ label: document.querySelector('.news-more').textContent, open: document.querySelectorAll('.news-small').length && document.querySelector('.news-rest').getBoundingClientRect().height > 0 })")
    check(shown["label"] == f"{len(rest)} more" and not shown["open"], f"smaller things start closed behind one row: {shown}")
    app.js("document.querySelector('.news-more').click(); 0")
    time.sleep(0.8)
    names = app.js("[...document.querySelectorAll('.news-small b')].filter((row) => row.getBoundingClientRect().height).map((row) => row.textContent)")
    check(names == [item[0] for item in rest], f"the row opens every smaller thing: {names}")
    app.browser.key("Escape")
    time.sleep(0.4)


def test_it_fits_every_window(app):
    app.fresh()
    for width, height in ((1707, 1000), (1024, 640), (760, 560), (390, 844), (360, 640)):
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(0.5)
        app.js(OPEN)
        time.sleep(1)
        box = app.js("(() => { const c = document.querySelector('.news-card').getBoundingClientRect(), d = document.querySelector('.news-foot .pill').getBoundingClientRect(), l = document.querySelector('.news-list'); return { left: c.left, right: innerWidth - c.right, top: c.top, bottom: innerHeight - c.bottom, done: innerHeight - d.bottom, wide: l.scrollWidth - l.clientWidth }; })()")
        check(min(box["left"], box["right"], box["top"], box["bottom"], box["done"]) >= 0 and box["wide"] <= 1, f"What's new must fit {width} by {height}: {box}")
        app.browser.key("Escape")
        time.sleep(0.5)
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})


def test_the_hand_is_never_cut_off(app):
    app.fresh()
    for name in ("5.2", "5.1.4", "12.10.3"):
        app.js(f"UPDATE.info = {{ current: '{name}', news: {json.dumps(NEWS)} }}; whatsNew(true); 0")
        app.wait("!!document.querySelector('.news-point')", 5, "the hand")
        time.sleep(2.4)
        room = app.js("(() => { const art = document.querySelector('.news-art').getBoundingClientRect(); const hand = document.querySelector('.news-point').getBoundingClientRect(); const caret = document.querySelector('.news-caret').getBoundingClientRect(); return [art.right - hand.right, hand.left - caret.right, art.width]; })()")
        check(room[0] >= 6 and room[1] >= 0, f"the hand beside {name} needs its room: {room}")
        app.browser.key("Escape")
        time.sleep(0.5)


if __name__ == "__main__":
    app = App()
    failed = 0
    try:
        for test in [value for name, value in list(globals().items()) if name.startswith("test_")]:
            try:
                test(app)
                print("pass", test.__name__)
            except Exception as error:
                failed += 1
                print("FAIL", test.__name__, error)
    finally:
        app.close()
    sys.exit(1 if failed else 0)
