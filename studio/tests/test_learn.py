import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

CORE = ("write", "cite", "insert", "export")

STATE = """(() => {
  const run = LEARN.run;
  const card = document.querySelector('.learn-card.on:not(.away)');
  const step = run ? run.lesson.steps[run.index] : null;
  const flat = (box) => (box ? [box.left, box.top, box.right, box.bottom].map(Math.round) : null);
  const hand = typeof MANI !== 'undefined' && MANI.shown && MANI.layer && !MANI.layer.classList.contains('away') ? maniHandBox() : null;
  return {
    at: run ? `${run.lesson.id}.${step ? step.id : '-'}` : '',
    phase: run ? run.phase : '',
    level: run ? run.level : 0,
    aim: LEARN.aim ? LEARN.aim.name : '',
    text: card ? card.querySelector('.learn-text').textContent : '',
    buttons: card ? [...card.querySelectorAll('button')].filter((el) => el.getClientRects().length).map((el) => el.textContent) : [],
    reached: run ? [...run.reached] : [],
    card: flat(card && card.getBoundingClientRect()),
    hand: flat(hand),
    target: flat(LEARN.aim && LEARN.aim.target ? learnBox(LEARN.aim.target) : null),
  };
})()"""

FAULTS = """(() => {
  const out = [];
  const run = LEARN.run;
  if (!run || run.held) return out;
  const hit = (a, b) => Boolean(a && b && a.left < b.right - 1 && a.right > b.left + 1 && a.top < b.bottom - 1 && a.bottom > b.top + 1);
  const node = document.querySelector('.learn-card.on:not(.away)');
  const card = node && node.getBoundingClientRect();
  const hand = MANI.shown && MANI.layer && !MANI.layer.classList.contains('away') ? maniHandBox() : null;
  const target = LEARN.aim && LEARN.aim.target && run.phase === 'step' ? learnBox(LEARN.aim.target) : null;
  if (!card) return ['no card'];
  if (run.phase === 'step' && !target) out.push('points at nothing');
  if (card.left < 0 || card.top < 0 || card.right > innerWidth || card.bottom > innerHeight) out.push('card off the screen');
  if (hit(card, target)) out.push('card on the target');
  if (hit(hand, target)) out.push('hand on the target');
  if (hit(hand, card)) out.push('hand on the card');
  if (hand && target && Math.hypot(Math.max(target.left - hand.right, hand.left - target.right, 0), Math.max(target.top - hand.bottom, hand.top - target.bottom, 0)) > 70) out.push('hand far from the target');
  const manis = [...document.querySelectorAll('.mani-hand, img[src*="mani/"]')].filter((el) => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden' && Number(getComputedStyle(el).opacity) > 0.05);
  if (manis.length > 1) out.push(`${manis.length} hands on screen`);
  const dom = FLOW.editor && FLOW.editor.view.dom;
  const open = (query) => [...document.querySelectorAll(query)].filter((el) => el.getClientRects().length);
  const over = open('.xp-sheet, #panel, .fmenu').map((el) => el.getBoundingClientRect());
  if (!dom || !dom.getClientRects().length || open('.src-box, #palette, #aiHub').length) return out;
  const walk = document.createTreeWalker(dom, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const text = walk.currentNode;
    if (!text.data.trim() || text.parentElement.closest('button, [role="toolbar"]')) continue;
    const range = document.createRange();
    range.selectNodeContents(text);
    for (const box of range.getClientRects()) {
      if (box.width < 2 || over.some((sheet) => hit(sheet, box))) continue;
      if (hit(card, box)) out.push(`card on "${text.data.slice(0, 24)}"`);
      if (hit(hand, box)) out.push(`hand on "${text.data.slice(0, 24)}"`);
    }
  }
  return [...new Set(out)];
})()"""

WORDS = "FLOW.editor.state.doc.textContent"


def now(app):
    return app.js(STATE)


def press(app, selector, timeout=10):
    app.wait(f"(() => {{ const el = document.querySelector({json.dumps(selector)}); if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; }})()", timeout, f"{selector} to show")
    spot, still = None, 0
    for _ in range(40):
        here = app.js(f"(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect(); return [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)]; }})()")
        still = still + 1 if here == spot else 0
        if still >= (6 if "learn-card" in selector else 1):
            break
        spot = here
        time.sleep(0.1)
    app.browser.click(*spot)


def press_text(app, selector, text, timeout=10):
    found = f"[...document.querySelectorAll({json.dumps(selector)})].find((el) => el.textContent.trim().startsWith({json.dumps(text)}) && el.getClientRects().length)"
    app.wait(f"Boolean({found})", timeout, f"{text} in {selector}")
    app.js(f"{found}.scrollIntoView({{ block: 'nearest' }}); 0")
    time.sleep(0.3)
    app.browser.click(*app.js(f"(() => {{ const r = {found}.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()"))


def size(app, width, height):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})


def new_user(app):
    app.fresh()
    app.js("learnStop(); ['studio.toured', 'studio.learn', 'studio.learnDoc'].forEach((key) => localStorage.removeItem(key)); 0")


def practice(app, lesson=""):
    new_user(app)
    app.js("learnCourse(); 0" if not lesson else f"learnRun({json.dumps(lesson)}); 0")
    app.wait("Boolean(LEARN.run && document.querySelector('.learn-card.on'))", 25, "the lesson to start")


def at(app, step, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        state = now(app)
        if state["at"] == step and state["phase"] == "step" and state["text"]:
            tidy(app, step)
            return now(app)
        time.sleep(0.1)
    raise AssertionError(f"the lesson never came to {step}: {now(app)}")


def ended(app, lesson, timeout=15):
    app.wait(f"!LEARN.run || (LEARN.run.lesson.id === {json.dumps(lesson)} && LEARN.run.phase === 'end')", timeout, f"the {lesson} lesson to end, still at {now(app)}")


def reached(app, step, timeout=8):
    app.wait(f"Boolean(LEARN.run && LEARN.run.reached.has({json.dumps(step)}))", timeout, f"{step} to be ticked, still at {now(app)}")


def tidy(app, label):
    still = "!LEARN.run || LEARN.run.phase !== 'step' || (Boolean(LEARN.aim) && Boolean(LEARN.spot) && LEARN.spot.name === LEARN.aim.name)"
    last, same, faults = None, 0, ["never came to rest"]
    for _ in range(30):
        state = now(app)
        here = (state["card"], state["hand"], state["target"])
        same = same + 1 if here == last and app.js(f"({still}) && !MANI.tweens.length") else 0
        last = here
        if same >= 2:
            faults = app.js(FAULTS)
            if not faults:
                return
        time.sleep(0.12)
    raise AssertionError(f"at {label}: {faults} {now(app)}")


def show_me(app):
    app.js("LEARN.run.help = true; learnPaint(); 0")
    press(app, ".learn-card .learn-go")


def source_by_hand(app, title="Bees and flowers", author="Ada Moss"):
    press(app, "#sourcesBtn")
    time.sleep(0.8)
    if not app.js("Boolean(learnFind('sourceTitle'))"):
        app.wait("Boolean(learnFind('sourceNew'))", 8, "Add source")
        app.browser.click(*app.js("(() => { const b = learnBox(learnFind('sourceNew')); return [b.left + b.width / 2, b.top + b.height / 2]; })()"))
    app.wait("Boolean(learnFind('sourceTitle'))", 8, "the title of the source")
    for name, words in (("sourceTitle", title), ("sourceAuthor", author)):
        app.browser.click(*app.js(f"(() => {{ const b = learnBox(learnFind('{name}')); return [b.left + b.width / 2, b.top + b.height / 2]; }})()"))
        time.sleep(0.2)
        app.browser.type(words)
    time.sleep(0.4)
    app.browser.click(*app.js("(() => { const b = learnBox(learnFind('sourceSave')); return [b.left + b.width / 2, b.top + b.height / 2]; })()"))


def add_source(app):
    app.js("addSource({ type: 'book', title: 'A small book', author: 'Ada Moss', year: '2020', date: '2020', publisher: 'Reed' }); 0")


def caret_after_sentence(app):
    app.js("learnCaretTo(learnFacts().sentence); 0")
    time.sleep(0.2)


def table_tile(app):
    press(app, "#fbar .fpick.addmenu")
    app.wait("Boolean(learnFind('insertTable'))", 8, "Table in Insert")
    app.js("learnFind('insertTable').el.scrollIntoView({ block: 'nearest' }); 0")
    time.sleep(0.5)
    app.browser.click(*app.js("(() => { const b = learnFind('insertTable').el.getBoundingClientRect(); return [b.left + b.width / 2, b.top + Math.min(50, b.height / 2)]; })()"))


def type_in_cell(app):
    app.wait("Boolean(learnFind('cell'))", 8, "a table on the page")
    time.sleep(0.6)
    app.browser.click(*app.js("(() => { const b = learnBox(learnFind('cell')); return [b.left + b.width / 2, b.top + b.height / 2]; })()"))
    time.sleep(0.4)
    app.browser.type("Bees")


def test_a_new_user_is_offered_hands_on_lessons_not_a_slideshow(app):
    new_user(app)
    app.js("startTour(); 0")
    app.wait("!!document.querySelector('.learn-offer .learn-go')", 10, "the lesson offer")
    check(not app.js("!!document.querySelector('.tour')"), "a new user should get the hands-on offer, not the passive tour")
    check(app.js("localStorage.getItem('studio.toured') === '1'"), "the passive tour should not start later on its own")
    check(app.js("!!document.querySelector('.learn-offer .learn-not')"), "the offer needs a way to say no")
    press(app, ".learn-offer .learn-go")
    state = at(app, "write.title", 25)
    check(state["text"] == "Type a title", f"the first step should be one short action: {state}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_a_person_finishes_the_course_by_doing_it(app):
    new_user(app)
    before = json.loads(app.js("JSON.stringify({ path: S.path, source: S.source })"))
    app.js("learnCourse(); 0")
    at(app, "write.title", 25)
    check(app.js("S.path") != before["path"], "the course should run in its own practice page")
    app.browser.type("Hello this is the title")
    at(app, "write.heading")
    press(app, "#fbar .fpick.style")
    at(app, "write.heading")
    press_text(app, ".fmenu button", "Heading")
    at(app, "write.sentence")
    app.browser.key("End")
    app.browser.key("Enter")
    app.browser.type("Bees dance to talk to each other.")
    ended(app, "write")
    check("Next: add a source" in now(app)["buttons"], f"the end of a lesson needs one clear next button: {now(app)}")
    press(app, ".learn-card .learn-go")
    at(app, "cite.source")
    source_by_hand(app)
    at(app, "cite.cite")
    app.browser.type(" @")
    app.wait("Boolean(learnCiteRow())", 6, "the list of sources")
    at(app, "cite.cite")
    app.browser.key("Enter")
    ended(app, "cite")
    press(app, ".learn-card .learn-go")
    at(app, "insert.block")
    table_tile(app)
    at(app, "insert.cell")
    type_in_cell(app)
    ended(app, "insert")
    press(app, ".learn-card .learn-go")
    at(app, "export.open")
    press(app, "#export")
    at(app, "export.save")
    app.browser.key("Escape")
    app.wait("Boolean(document.querySelector('.learn-final .learn-keep'))", 15, "the last card")
    check(app.js("document.querySelectorAll('.learn-final .learn-got .done').length") == 4, "all four lessons should be ticked at the end")
    words = app.js(WORDS)
    press(app, ".learn-final .learn-keep")
    app.wait("!document.querySelector('.learn-final')", 6, "the last card to close")
    check(app.js(WORDS) == words, "keeping the page should not change its words")
    check(app.js("headerValue('title')") == "Hello this is the title", f"the kept page should be named after its title: {app.js('headerValue(`title`)')}")
    check(app.js("FLOW.editor.state.doc.content.content.filter((node, i, all) => node.isTextblock && !node.content.size && i < all.length - 1).length") == 0, "the kept page should have no empty lines")
    app.js(f"openPath({json.dumps(before['path'])}); 0")
    app.wait(f"S.path === {json.dumps(before['path'])}", 15, "the user's own document to open again")
    check(app.js("S.source") == before["source"], "the lessons should never touch the user's own document")
    done = app.js("JSON.parse(localStorage.getItem('studio.learn')).done")
    check(all(done.get(lesson) for lesson in CORE), f"every lesson should count as done: {done}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def write_with_menu(app):
    app.browser.type("My bees")
    at(app, "write.heading")
    press(app, "#fbar .fpick.style")
    press_text(app, ".fmenu button", "Heading")
    at(app, "write.sentence")
    app.browser.key("End")
    app.browser.key("Enter")
    app.browser.type("Bees dance to talk.")


def write_with_hash(app):
    app.browser.type("# My bees")
    app.browser.key("Enter")
    app.browser.type("Bees dance to talk.")


def write_with_title_field(app):
    press(app, "#title")
    app.js("document.getElementById('title').select(); 0")
    app.browser.type("My bees")
    app.browser.key("Enter")
    at(app, "write.heading")
    check("heading" in now(app)["text"].lower(), f"a named page still needs a heading: {now(app)}")
    app.js("FLOW.editor.commands.focus('start'); 0")
    app.browser.type("# Dancing")
    at(app, "write.sentence")
    app.browser.key("Enter")
    app.browser.type("Bees dance to talk.")


def write_in_one_go(app):
    app.js("FLOW.editor.commands.insertContent([{ type: 'heading', attrs: { level: 1 }, content: [{ type: 'text', text: 'My bees' }] }, { type: 'paragraph', content: [{ type: 'text', text: 'Bees dance to talk.' }] }]); 0")


def cite_by_hand(app):
    source_by_hand(app)
    at(app, "cite.cite")
    app.browser.type(" @")
    app.wait("Boolean(learnCiteRow())", 6, "the list of sources")
    app.browser.key("Enter")


def cite_with_example(app):
    press(app, "#sourcesBtn")
    app.wait("Boolean(learnFind('sourceTitle') || learnFind('sourceNew'))", 8, "Sources")
    app.js("LEARN.run.help = true; learnPaint(); 0")
    press(app, ".learn-card .learn-go")
    at(app, "cite.cite", 25)
    app.browser.type(" @")
    app.wait("Boolean(learnCiteRow())", 6, "the list of sources")
    time.sleep(0.6)
    app.browser.click(*app.js("(() => { const b = learnBox(learnCiteRow()); return [b.left + b.width / 2, b.top + b.height / 2]; })()"))


def cite_from_elsewhere(app):
    add_source(app)
    at(app, "cite.cite")
    caret_after_sentence(app)
    app.js("(() => { const key = [...srcTaken()][0]; FLOW.editor.commands.insertContent({ type: 'chip', attrs: { kind: 'cite', src: `[@${key}]`, label: '(Moss, 2020)' } }); })(); 0")


def insert_from_menu(app):
    table_tile(app)
    at(app, "insert.cell")
    type_in_cell(app)


def insert_with_slash(app):
    caret_after_sentence(app)
    app.browser.key("Enter")
    app.browser.type("/table")
    app.wait("Boolean(document.querySelector('.fmenu.fslash'))", 6, "the / list")
    time.sleep(0.5)
    app.browser.key("Enter")
    at(app, "insert.cell")
    type_in_cell(app)


def insert_an_image(app):
    app.js("FLOW.editor.commands.insertContentAt(FLOW.editor.state.doc.content.size, { type: 'figureBlock', attrs: { kind: 'figure', src: ':::figure\\nslot: A bee\\ncaption: A bee\\n:::' } }); 0")


def export_and_cancel(app):
    press(app, "#export")
    at(app, "export.save")
    app.browser.key("Escape")


def export_with_button(app):
    press(app, "#export")
    at(app, "export.save")
    press(app, ".xp-sheet .xp-kinds [role='radio']")
    time.sleep(0.4)
    app.js("window.__real = api; api = (path, body) => (/export|download|save-as|choose/.test(path) ? Promise.resolve({ error: 'stopped by the test' }) : __real(path, body)); 0")
    press(app, ".xp-sheet .xp-go")
    time.sleep(1)
    if app.js("Boolean(document.querySelector('.fp-back'))"):
        app.browser.key("Escape")


def export_from_elsewhere(app):
    app.js("window.__real = api; api = (path, body) => (/export|download|save-as|choose/.test(path) ? Promise.resolve({ error: 'stopped by the test' }) : __real(path, body)); exportAs('pdf'); 0")
    time.sleep(1)
    if app.js("Boolean(document.querySelector('.fp-back'))"):
        app.browser.key("Escape")


WAYS = {
    "write": (write_with_menu, write_with_hash, write_with_title_field, write_in_one_go),
    "cite": (cite_by_hand, cite_with_example, cite_from_elsewhere),
    "insert": (insert_from_menu, insert_with_slash, insert_an_image),
    "export": (export_and_cancel, export_with_button, export_from_elsewhere),
}


def every_way(app, lesson):
    for way in WAYS[lesson]:
        practice(app, lesson)
        try:
            way(app)
            ended(app, lesson)
        except AssertionError as error:
            raise AssertionError(f"{way.__name__}: {error}") from error
        check(app.errors() == "[]", f"{way.__name__}: page errors {app.errors()}")


def test_writing_can_be_done_in_four_ways(app):
    every_way(app, "write")


def test_citing_can_be_done_in_three_ways(app):
    every_way(app, "cite")


def test_inserting_can_be_done_in_three_ways(app):
    every_way(app, "insert")


def test_exporting_can_be_done_in_three_ways(app):
    every_way(app, "export")


def test_a_page_with_a_heading_and_a_sentence_is_never_asked_for_them(app):
    practice(app)
    at(app, "write.title")
    app.js("learnPause(); 0")
    write_in_one_go(app)
    app.js("window.__asked = []; const paint = learnPaint; learnPaint = function () { const result = paint.apply(this, arguments); const card = document.querySelector('.learn-card .learn-text'); if (card && card.textContent) __asked.push(card.textContent); return result; }; learnRun('write', LEARN_CORE.slice()); 0")
    state = at(app, "cite.source", 20)
    asked = app.js("__asked")
    check(state["text"] == "Open Sources" and set(asked) == {"Open Sources"}, f"the first card should be the first thing that is really not done: {asked}")
    check({"write.title", "write.heading", "write.sentence"} <= set(state["reached"]), f"what is on the page should be ticked: {state}")


def test_words_typed_before_the_card_are_seen(app):
    practice(app)
    at(app, "write.title")
    app.js("learnPause(); FLOW.editor.commands.focus('start'); 0")
    app.browser.type("Typed too")
    app.js("window.__asked = []; const paint = learnPaint; learnPaint = function () { const result = paint.apply(this, arguments); const card = document.querySelector('.learn-card .learn-text'); if (card && card.textContent) __asked.push(card.textContent); return result; }; learnBegin({ lesson: 'write', course: LEARN_CORE.slice(), page: true }, S.path); 0")
    app.browser.type(" early")
    at(app, "write.heading")
    check("Type a title" not in app.js("__asked"), f"a title that is already there should not be asked for: {app.js('__asked')}")


def test_steps_in_any_order_are_ticked(app):
    practice(app)
    at(app, "write.title")
    add_source(app)
    reached(app, "cite.source")
    app.js("FLOW.editor.commands.focus('start'); 0")
    app.browser.type("Bees dance to talk to each other.")
    reached(app, "write.sentence")
    insert_an_image(app)
    reached(app, "insert.block")
    at(app, "write.heading")
    show_me(app)
    reached(app, "write.heading", 20)
    at(app, "cite.cite", 20)
    check(app.js(WORDS).count("Bees dance to talk to each other.") == 1, "Show me should leave the person's own sentence as it was")
    app.js("learnPass(); 0")
    app.wait("LEARN.run && LEARN.run.lesson.id === 'cite' && LEARN.run.phase === 'end'", 8, "the end of the cite lesson")
    check("Next: export it" in now(app)["buttons"], f"a lesson that is already done should not be offered: {now(app)}")


def test_show_me_does_every_step(app):
    for width, height in ((1707, 1000), (1280, 720)):
        size(app, width, height)
        try:
            practice(app)
            for step in ("write.title", "write.heading", "write.sentence", "cite.source", "cite.cite", "insert.block", "insert.cell", "export.open"):
                lesson = step.split(".")[0]
                if now(app)["phase"] == "end":
                    press(app, ".learn-card .learn-go")
                at(app, step)
                show_me(app)
                reached(app, step, 25)
                if step in ("write.sentence", "cite.cite", "insert.cell"):
                    ended(app, lesson)
                    tidy(app, f"the end of {lesson} at {width}x{height}")
            at(app, "export.save")
            app.browser.key("Escape")
            app.wait("Boolean(document.querySelector('.learn-final .learn-keep'))", 15, "the last card")
            check("How bees talk" in app.js(WORDS), "the sample page should have its title")
            check(app.errors() == "[]", f"page errors: {app.errors()}")
        finally:
            size(app, 1280, 760)


def test_the_course_works_on_a_phone(app):
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
    try:
        practice(app)
        check(app.js("Boolean(learnFind('more'))"), "the lessons can no longer find the phone menu")
        for step in ("write.title", "write.heading", "write.sentence", "cite.source", "insert.block", "insert.cell", "export.open"):
            if now(app)["phase"] == "end":
                tidy(app, f"the end before {step}")
                press(app, ".learn-card .learn-go")
            at(app, step)
            if step in ("write.heading", "insert.block"):
                app.js("document.activeElement.blur(); 0")
                app.wait("LEARN.aim && LEARN.aim.name === 'text' && Boolean(LEARN.aim.target)", 6, "Mani to point at the text when the phone hides its bar")
                tidy(app, f"{step} with the keyboard down")
                app.js("learnCaretTo(learnFacts().title); 0")
                app.wait("LEARN.aim && LEARN.aim.name !== 'text' && Boolean(LEARN.aim.target)", 6, "Mani to go on when the bar is back")
            app.js("learnShow(); 0")
            reached(app, step, 30)
            if step in ("write.sentence", "cite.source", "insert.cell"):
                ended(app, step.split(".")[0])
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
        size(app, 1280, 760)


def test_show_me_keeps_the_persons_words(app):
    practice(app, "write")
    app.browser.type("Hello this is the title")
    at(app, "write.heading")
    show_me(app)
    at(app, "write.sentence", 20)
    app.browser.key("End")
    app.browser.key("Enter")
    app.browser.type("My own words stay here.")
    ended(app, "write")
    words = app.js("[learnFacts().title.text, learnFacts().sentence.text]")
    app.js("learnRun('cite'); 0")
    at(app, "cite.source", 20)
    check(app.js("[learnFacts().title.text, learnFacts().sentence.text]") == words, "starting a lesson should not add or change words")
    show_me(app)
    at(app, "cite.cite", 25)
    show_me(app)
    ended(app, "cite", 25)
    text = app.js("learnFacts().sentence.text")
    check(words == ["Hello this is the title", "My own words stay here."] and text.replace(" ", "").startswith("Myownwordsstayhere"), f"only a citation should be added: {text}")
    check(not app.js("(PR.events || []).some((event) => event.via === 'mani')"), "sample words are not suggestions that were kept")


def test_reloading_in_the_middle_goes_on(app):
    practice(app)
    at(app, "write.title")
    app.browser.type("My bees")
    at(app, "write.heading")
    app.wait("!S.dirty && S.lastSent === S.source", 15, "the page to be saved")
    app.browser.go(app.url)
    app.wait("document.readyState === 'complete' && typeof learnState === 'function'", 20, "the app")
    state = at(app, "write.heading", 30)
    check("write.title" in state["reached"], f"what was done should stay done: {state}")


def test_the_card_can_be_pressed_while_it_stands_still(app):
    practice(app, "write")
    at(app, "write.title")
    put = "(() => { const { left, top } = LEARN.card.dataset; learnPut({ card: { left: Number(left) + %d, top: Number(top) }, hand: null, ring: null }); return LEARN.card.classList.contains('going'); })()"
    time.sleep(0.5)
    check(app.js(put % 0) is False, "a card that stays where it is should take a press at once")
    check(app.js(put % 60) is True, "a card on its way should let presses through")


def test_going_away_and_back(app):
    practice(app)
    at(app, "write.title")
    app.browser.type("My bees")
    at(app, "write.heading")
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home') && !document.querySelector('.learn-card.on') && !LEARN.run", 10, "the lesson to leave with the page")
    app.wait("!MANI.shown", 3, "Mani to leave Home alone")
    app.js("openPath(learnPageGet()); 0")
    at(app, "write.heading", 25)
    app.js("modeSet('think'); 0")
    app.wait("LEARN.aim && LEARN.aim.name === 'write'", 8, "Mani to point back to Write")
    check(now(app)["text"] == "Go back to Write", f"away from the page the way back is the step: {now(app)}")
    app.js("modeSet('write'); 0")
    at(app, "write.heading")


def test_every_step_can_be_passed_and_left(app):
    seen = []
    for stop in range(5):
        practice(app)
        for index in range(stop + 1):
            app.wait(f"!LEARN.run || (LEARN.run.phase === 'step' && Boolean(LEARN.aim) && {json.dumps(seen[:index])}.every((step) => learnKey(LEARN.run.lesson, learnStep()) !== step))", 12, f"a new step after {seen[:index]}")
            state = now(app)
            check("Next" in state["buttons"] and "Skip all" in state["buttons"], f"every step needs Next and a way out: {state}")
            if index == len(seen):
                seen.append(state["at"])
            if index < stop:
                press(app, ".learn-card .learn-next")
        press(app, ".learn-card .learn-skip")
        app.wait("!LEARN.run && !document.querySelector('.learn-card, .learn-ring')", 6, f"the lesson to close at {seen[-1]}")
        app.wait("!MANI.shown", 3, f"Mani to leave too at {seen[-1]}")
        app.js("FLOW.editor.commands.focus('end'); 0")
        app.browser.type("Free")
        check("Free" in app.js(WORDS), f"the page should be free to write on after leaving at {seen[-1]}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    check(len({step.split(".")[0] for step in seen}) == 4, f"passing every step should walk through every lesson: {seen}")


def test_the_end_only_says_what_was_done(app):
    practice(app)
    at(app, "write.title")
    app.browser.type("Only some plain words that I wrote here.")
    reached(app, "write.sentence")
    app.wait("LEARN.run.phase === 'step'", 6, "the next step")
    while app.js("LEARN.run.lesson.id === 'write' && LEARN.run.phase !== 'end'"):
        app.js("learnPass(); 0")
        time.sleep(0.3)
    check(now(app)["text"] == "You have some text", f"no heading was made, so the end should not claim one: {now(app)}")


def test_help_comes_within_the_time_limits(app):
    practice(app)
    at(app, "write.title")
    started = time.time()
    app.wait("LEARN.run.level === 1", 9, "Mani to show it more clearly")
    check(time.time() - started < 8, "the first help should come after about 6 seconds")
    app.wait("LEARN.run.level === 2 && [...document.querySelectorAll('.learn-card button')].some((el) => el.textContent === 'Show me' && el.getClientRects().length)", 9, "Show me")
    check(time.time() - started < 14, "Show me should come after about 12 seconds")
    for step in ("write.title", "write.heading", "write.sentence", "cite.source", "cite.cite", "insert.block", "insert.cell", "export.open"):
        if now(app)["phase"] == "end":
            press(app, ".learn-card .learn-go")
        at(app, step)
        app.js("LEARN.movedAt -= 12000; LEARN.typedAt -= 12000; learnClock(); 0")
        app.wait("Boolean(document.querySelector('.learn-card .learn-go')) && document.querySelector('.learn-card .learn-go').textContent === 'Show me' && learnSeen(document.querySelector('.learn-card .learn-go'))", 3, f"Show me at {step}")
        press(app, ".learn-card .learn-go")
        reached(app, step, 25)
        if step in ("write.sentence", "cite.cite", "insert.cell"):
            ended(app, step.split(".")[0])


def test_typing_forever_still_gets_help(app):
    practice(app, "write")
    app.browser.type("My bees")
    at(app, "write.heading")
    app.js("LEARN.run.since -= 29000; learnClock(); 0")
    for _ in range(12):
        app.browser.type("a")
        time.sleep(0.15)
    app.wait("LEARN.run.level === 2", 4, "help after 30 seconds, typing or not")


def test_near_misses_are_told(app):
    practice(app, "write")
    app.browser.type("My bees")
    at(app, "write.heading")
    app.js("FLOW.editor.chain().selectAll().toggleBold().run(); 0")
    app.wait("LEARN.aim && LEARN.aim.text === 'For a heading, press this and pick Heading'", 6, f"a word about bold, got {now(app)}")
    app.js("learnRun('cite'); 0")
    at(app, "cite.source", 20)
    add_source(app)
    check(at(app, "cite.cite")["text"] == "Press Enter, then write a sentence", f"with only a title there is nothing to cite yet: {now(app)}")
    app.browser.type("@")
    app.wait("LEARN.aim && LEARN.aim.text === 'Put a space before @'", 6, f"a word about the space, got {now(app)}")


def test_typing_after_adding_a_table_goes_into_the_table(app):
    practice(app, "insert")
    at(app, "insert.block")
    table_tile(app)
    app.wait("Boolean(SHEET.root) && document.activeElement.matches('.sheet-table td')", 8, "the caret to wait in the first box")
    for letter in "bees":
        app.browser.press_text(letter)
    ended(app, "insert")
    check(app.js("learnFacts().filled"), "what is typed after adding a table belongs in the table")
    app.js("learnLeave(); 0")
    time.sleep(1)
    check(app.js("Boolean(learnFacts().table)"), "the table should still be there after the lesson")


def test_a_closed_menu_is_opened_first(app):
    practice(app, "insert")
    at(app, "insert.block")
    check(now(app)["aim"] == "insert", f"with Insert closed Mani points at its button: {now(app)}")
    press(app, "#fbar .fpick.addmenu")
    app.wait("LEARN.aim && LEARN.aim.name === 'insertTable'", 6, "Mani to move on to Table")
    tidy(app, "Insert open")
    app.browser.key("Escape")
    app.wait("LEARN.aim && LEARN.aim.name === 'insert'", 6, "Mani to come back to the button when the menu closes")


def test_mani_follows_what_he_points_at(app):
    practice(app, "write")
    at(app, "write.title")
    before = now(app)
    size(app, 1100, 720)
    try:
        time.sleep(1.2)
        tidy(app, "a smaller window")
        after = now(app)
        check(after["target"] != before["target"] and after["card"] != before["card"], f"the card should move with the page: {before} {after}")
        jumps = app.js(
            """(async () => { const list = []; const until = performance.now() + 900; document.querySelector('#fbar .fpick.style').click(); FLOW.editor.commands.insertContent('Hop'); while (performance.now() < until) { const box = MANI.shown ? maniHandBox() : null; if (box) list.push([box.left, box.top]); await new Promise(requestAnimationFrame); } let most = 0; for (let i = 1; i < list.length; i += 1) most = Math.max(most, Math.hypot(list[i][0] - list[i - 1][0], list[i][1] - list[i - 1][1])); return most; })()"""
        )
        check(jumps < 260, f"Mani should move, not jump: {jumps}px in one frame")
    finally:
        size(app, 1280, 760)


def test_every_place_the_lessons_point_at_exists(app):
    practice(app)
    at(app, "write.title")
    app.js("learnStop(); 0")
    write_in_one_go(app)
    add_source(app)
    app.js("FLOW.editor.commands.insertContentAt(FLOW.editor.state.doc.content.size, { type: 'figureBlock', attrs: { kind: 'table', src: ':::table\\n---\\n| | |\\n|---|---|\\n| | |\\n:::' } }); 0")
    time.sleep(1.2)
    missing = []
    seen = set()

    def look(*names):
        for name in names:
            seen.add(name)
            end = time.time() + 6
            while time.time() < end and not app.js(f"Boolean(learnFind({json.dumps(name)}))"):
                time.sleep(0.15)
            if not app.js(f"Boolean(learnFind({json.dumps(name)}))"):
                missing.append(name)

    look("write", "think", "edit", "print", "line", "text", "titleEnd", "citeSpot", "style", "sources", "insert", "cell", "export", "check")
    app.js("FLOW.editor.commands.focus('start'); learnCaretTo(learnFacts().sentence); FLOW.editor.commands.splitBlock(); LEARN.facts = null; 0")
    look("under")
    press(app, "#fbar .fpick.style")
    look("heading")
    app.browser.key("Escape")
    time.sleep(0.4)
    app.js("FLOW.editor.commands.focus(); 0")
    app.browser.type("Words @")
    look("citeRow", "newSource")
    app.browser.key("Escape")
    press(app, "#fbar .fpick.addmenu")
    look("insertTable")
    app.browser.key("Escape")
    time.sleep(0.5)
    press(app, "#sourcesBtn")
    time.sleep(1)
    if app.js("Boolean(learnFind('sourceNew'))"):
        look("sourceNew")
        app.browser.click(*app.js("(() => { const b = learnBox(learnFind('sourceNew')); return [b.left + b.width / 2, b.top + b.height / 2]; })()"))
    seen.update(("sourceNew", "more"))
    look("sourceTitle", "sourceAuthor", "sourceSave")
    app.browser.key("Escape")
    time.sleep(0.6)
    app.js("typeof closeSourceLookup === 'function' && closeSourceLookup(true); xpOpen(document.getElementById('export')); 0")
    look("exportKinds", "exportGo")
    app.browser.key("Escape")
    time.sleep(0.5)
    app.js("learnOpenAi(); 0")
    look("aiKind", "aiCopy", "aiPaste")
    app.js("aiClose(); modeSet('think'); 0")
    look("thesis")
    app.js("modeSet('write'); 0")
    left = [name for name in app.js("Object.keys(LEARN_PLACES)") if name not in seen]
    check(not missing, f"the lessons can no longer find: {missing}")
    check(not left, f"places without a check: {left}")


def test_a_missing_place_is_never_a_dead_end(app):
    practice(app)
    at(app, "write.title")
    app.browser.type("My bees")
    at(app, "write.heading")
    app.js("LEARN_PLACES.style.find = ['.not-there']; LEARN_PLACES.style.named = []; learnSoon(0); 0")
    app.wait("LEARN.aim && !LEARN.aim.target && document.querySelector('.learn-card .learn-next').classList.contains('solid')", 8, "Next to take over when a place is gone")
    press(app, ".learn-card .learn-next")
    at(app, "write.sentence")


def test_throwing_the_page_away(app):
    practice(app)
    at(app, "write.title")
    app.browser.type("Only a test")
    time.sleep(1.5)
    path = app.js("S.path")
    app.js("LEARN_CORE.forEach((id) => learnLesson(id).steps.forEach((step) => LEARN.run.skipped.add(`${id}.${step.id}`))); learnFinal(); 0")
    press(app, ".learn-final .learn-drop")
    app.wait(f"S.path && S.path !== {json.dumps(path)}", 20, "a new page to open")
    app.wait("[...document.querySelectorAll('#toast')].some((el) => el.getClientRects().length && el.textContent.includes('thrown away'))", 15, "a way to undo it")
    check(not Path(path).exists(), "the practice page should be gone")
    check(app.js("learnPageGet()") == "", "the next course should start on a clean page")


def test_nothing_opens_on_top_of_a_first_lesson(app):
    new_user(app)
    app.js("localStorage.removeItem('studio.seen-version'); learnOffer(); 0")
    press(app, ".learn-offer .learn-go")
    at(app, "write.title", 25)
    time.sleep(3)
    check(not app.js("Boolean(document.querySelector('.whatsnew') && document.querySelector('.whatsnew').getClientRects().length)"), "What's new should wait")
    app.js("learnTip('export', document.querySelector('#export')); 0")
    time.sleep(1)
    check(not app.js("Boolean(document.querySelector('.learn-tip.on'))"), "a tip with a second Mani should not show in a lesson")


def test_calm_motion_works_too(app):
    app.browser.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    try:
        practice(app, "write")
        for step in ("write.title", "write.heading", "write.sentence"):
            at(app, step)
            show_me(app)
            reached(app, step, 20)
        ended(app, "write")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.browser.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "no-preference"}]})


def test_the_optional_lessons_run(app):
    for lesson, steps in {"print": ("look", "back"), "think": ("open", "claim", "back"), "check": ("open",)}.items():
        practice(app, lesson)
        for step in steps:
            app.wait(f"!LEARN.run || LEARN.run.phase === 'end' || LEARN.run.reached.has('{lesson}.{step}') || (learnStep() && learnStep().id === '{step}' && LEARN.run.phase === 'step' && Boolean(LEARN.aim))", 15, f"{lesson}.{step}")
            if app.js(f"Boolean(LEARN.run) && !LEARN.run.reached.has('{lesson}.{step}')"):
                show_me(app)
                app.wait(f"!LEARN.run || LEARN.run.reached.has('{lesson}.{step}')", 20, f"{lesson}.{step} to be shown, still at {now(app)}")
        ended(app, lesson)
        check(app.errors() == "[]", f"{lesson}: page errors {app.errors()}")


def test_learn_on_home_shows_progress_and_reopens_a_lesson(app):
    new_user(app)
    app.js("localStorage.setItem('studio.learn', JSON.stringify({ offered: true, done: { write: true, cite: true } })); goHome(); 0")
    app.wait("document.querySelectorAll('#learnCard .learn-row.done').length === 2", 15, "the Learn card on Home with two lessons done")
    state = json.loads(app.js("JSON.stringify({ rows: document.querySelectorAll('#learnCard .learn-row').length, progress: document.querySelector('#learnCard .learn-progress').textContent })"))
    check(state == {"rows": app.js("LEARN_LESSONS.length"), "progress": "2/4"}, f"Home should show lesson progress: {state}")
    press(app, "#learnCard .learn-home-more")
    app.wait("document.querySelector('#learnCard').classList.contains('open')", 5, "the lesson list to open")
    press(app, "#learnCard .learn-row[data-lesson='check']")
    at(app, "check.open", 30)


def test_a_first_use_tip_shows_once(app):
    new_user(app)
    app.js("localStorage.setItem('studio.learn', JSON.stringify({ offered: true })); localStorage.setItem('studio.toured', '1'); 0")
    tip = "!!document.querySelector('.learn-tip[data-tip=insert]')"
    for again in (False, True):
        press(app, "#fbar .fpick.addmenu")
        app.wait("learnSeen(document.getElementById('palette'))", 5, "Insert")
        time.sleep(0.6)
        app.js("conceal(document.getElementById('palette')); 0")
        if again:
            time.sleep(1.5)
            check(not app.js(tip), "a first-use tip should only show once")
        else:
            app.wait(tip, 5, "the Insert tip once Insert is closed")
            app.js("learnTipClose(); 0")
            time.sleep(0.6)
            app.js("learnSave({ tipAt: 0 }); 0")


TIP_HITS = """(() => { const t = document.querySelector('.learn-tip.on').getBoundingClientRect(); const over = learnBoxes(LEARN_PANELS).concat(learnControls()).filter((r) => Math.min(r.right, t.right) - Math.max(r.left, t.left) > 2 && Math.min(r.bottom, t.bottom) - Math.max(r.top, t.top) > 2); return { hits: over.length, inside: t.left >= 0 && t.top >= 0 && t.right <= innerWidth && t.bottom <= innerHeight, at: [t.left, t.top, t.right, t.bottom] }; })()"""


def test_tips_stay_clear_and_rest_a_minute(app):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1707, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
    new_user(app)
    app.js("localStorage.setItem('studio.learn', JSON.stringify({ offered: true })); localStorage.setItem('studio.toured', '1'); modeSet('think'); 0")
    app.wait("!!document.querySelector('.learn-tip.on[data-tip=think]')", 8, "the Think tip")
    time.sleep(0.5)
    spot = app.js(TIP_HITS)
    check(spot["hits"] == 0 and spot["inside"], f"the Think tip should cover no panel and no button: {spot}")
    app.js("learnTipClose(); modeSet('proof'); 0")
    time.sleep(2.2)
    check(not app.js("!!document.querySelector('.learn-tip')"), "a second tip should not follow within a minute")
    check(not app.js("(learnState().tips || {}).proof"), "a tip that did not show should stay for later")
    app.js("modeSet('write'); 0")
    app.wait("modeNow() === 'write'", 5, "Write")
    time.sleep(0.6)
    app.js("learnSave({ tipAt: Date.now() - 61000 }); modeSet('proof'); 0")
    app.wait("!!document.querySelector('.learn-tip.on[data-tip=proof]')", 8, "the Proof tip a minute later")
    time.sleep(0.5)
    spot = app.js(TIP_HITS)
    check(spot["hits"] == 0 and spot["inside"], f"the Proof tip should cover no panel and no button: {spot}")
    app.js("learnTipClose(); modeSet('write'); 0")
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.6)


def test_a_tip_leaves_with_the_place_it_is_about(app):
    new_user(app)
    app.js("localStorage.setItem('studio.learn', JSON.stringify({ offered: true })); localStorage.setItem('studio.toured', '1'); modeSet('think'); 0")
    app.wait("!!document.querySelector('.learn-tip.on[data-tip=think]')", 8, "the Think tip")
    app.js("modeSet('proof'); 0")
    app.wait("modeNow() === 'proof' && !document.querySelector('.learn-tip[data-tip=think]')", 3, "the Think tip to leave with Think")
    app.js("modeSet('write'); 0")
    app.wait("modeNow() === 'write'", 5, "Write")
    time.sleep(1.5)
    check(not app.js("!!document.querySelector('.learn-tip:is([data-tip=think], [data-tip=proof])')"), "no Think or Proof tip belongs in Write")


def test_help_answers_can_show_me(app):
    new_user(app)
    app.js("localStorage.setItem('studio.learn', JSON.stringify({ offered: true })); localStorage.setItem('studio.toured', '1'); helpOpen('How do I cite a source?'); 0")
    app.wait("!!document.querySelector('#helpSheet .help-q[open] .help-show')", 5, "Show me in the cite answer")
    press(app, "#helpSheet .help-q[open] .help-show")
    at(app, "cite.source", 25)
    check(not app.js("!!document.querySelector('#helpSheet:not(.leaving)')"), "Help should close when a lesson starts")


FOLLOW = """(() => { window.SEEN = []; const look = () => { if (!window.SEEN) return; const aim = LEARN.aim; const ring = document.querySelector('.learn-ring'); const card = document.querySelector('.learn-card');
  if (aim && aim.target && ring && ring.classList.contains('on') && +getComputedStyle(ring).opacity > 0.3) { const a = ring.getBoundingClientRect(); const b = learnBox(aim.target); const c = card.getBoundingClientRect();
    SEEN.push([aim.name, Math.round(b ? Math.max(Math.abs((a.left + a.right) / 2 - (b.left + b.right) / 2), Math.abs((a.top + a.bottom) / 2 - (b.top + b.bottom) / 2)) : 999), Math.round(c.left) >= 0 && c.right <= innerWidth && c.top >= 0 && c.bottom <= innerHeight, Boolean(aim.target.el.closest('.iv-sec') && aim.target.el.closest('.iv-sec') !== document.querySelector('#palette .iv-sec'))]); }
  requestAnimationFrame(look); }; look(); return 1; })()"""


def test_the_outline_stays_on_the_tile_while_the_pointer_moves(app):
    practice(app, "insert")
    at(app, "insert.block")
    app.js("localStorage.setItem('studio.insert.recent', JSON.stringify(['timeline', 'quote', 'map', 'definition', 'checklist'])); 0")
    app.js(FOLLOW)
    press(app, "#fbar .fpick.addmenu")
    app.wait("Boolean(LEARN.aim && LEARN.aim.name === 'insertTable' && document.querySelector('.learn-ring.on'))", 8, "the outline on Table and Image")
    tile = app.js("(() => { const r = learnFind('insertTable').el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    for step in range(12):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": tile[0] + step * 24, "y": tile[1] + step * 4})
        time.sleep(0.12)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": tile[0], "y": tile[1]})
    time.sleep(1.5)
    seen = app.js("(() => { const all = SEEN; window.SEEN = null; return all; })()")
    tiles = [row for row in seen if row[0] == "insertTable"]
    assert tiles and tiles == [row for row in seen[seen.index(tiles[0]):]], f"the lesson should keep pointing at Table and Image: {sorted(set(row[0] for row in seen))}"
    assert max(row[1] for row in tiles) <= 3, f"the outline should sit on the tiles in every frame: {max(row[1] for row in tiles)} px away"
    assert all(row[2] for row in seen), "the card should never leave the window"
    assert not any(row[3] for row in tiles), "the outline should be on the first suggestions, not further down the list"


TESTS = [value for name, value in list(globals().items()) if name.startswith("test_")]


def main():
    app = App()
    failed = ran = 0
    only = sys.argv[1:]
    try:
        for test in TESTS:
            if only and not any(word in test.__name__ for word in only):
                continue
            ran += 1
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{ran - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
