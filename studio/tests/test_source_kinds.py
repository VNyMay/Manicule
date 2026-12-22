import json
import re
import sys
import tempfile
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, check  # noqa: E402

sys.path.insert(0, str(ROOT / "engine"))

from lib import checks, citations, lookup  # noqa: E402
from lib.parse import compile_text  # noqa: E402

INTERVIEW = {"type": "interview", "author": "Clauser, John F.", "interviewer": "Jane Smith", "date": "2010-05-03", "title": "The physicist who tested Bell", "container": "Physics World", "url": "https://example.org/clauser", "accessed": "2026-12-19"}
THESIS = {"type": "thesis", "author": "Thim, Anna", "year": "2018", "title": "Measurement and meaning", "school": "University of Copenhagen", "degree": "PhD", "url": "https://example.org/thim"}
MASTERS = {**THESIS, "degree": "MSc thesis"}
VIDEO = {"type": "video", "author": "{Kurzgesagt}", "date": "2020-03-03", "title": "The egg", "container": "YouTube", "url": "https://www.youtube.com/watch?v=abc123", "accessed": "2026-12-19"}

DEGREE = {"apa": "Doctoral dissertation", "mla": "PhD dissertation", "harvard": "PhD thesis", "chicago": "PhD diss.", "chicago-notes": "PhD diss.", "ieee": "Ph.D. dissertation"}
ASKED = {"apa": "Interview by J. Smith", "mla": "Interview by Jane Smith", "harvard": "Interview by J. Smith", "chicago": "Interview by Jane Smith", "chicago-notes": "Interview by Jane Smith", "ieee": "interview by J. Smith"}


def plain(text):
    return re.sub(r"<[^>]+>", "", text)


def test_interviews_name_the_interviewer_in_every_style():
    for style in citations.STYLES:
        shown = plain(citations.REFERENCE[style](citations.Entry("clauser2010", INTERVIEW)))
        check(ASKED[style] in shown, f"{style}: the interviewer is missing: {shown}")
        check("Physics World" in shown and "Clauser" in shown, f"{style}: the interviewee or the outlet is missing: {shown}")
    note = plain(citations.chicago_note(citations.Entry("clauser2010", INTERVIEW), "", True))
    check("interview by Jane Smith" in note, f"the first note should say who asked: {note}")


def test_theses_name_the_degree_and_university_in_every_style():
    for style in citations.STYLES:
        shown = plain(citations.REFERENCE[style](citations.Entry("thim2018", THESIS)))
        check(DEGREE[style] in shown, f"{style}: the degree should read {DEGREE[style]!r}: {shown}")
        check("University of Copenhagen" in shown, f"{style}: the university is missing: {shown}")
        check("2018" in shown and "Thim" in shown, f"{style}: author or year missing: {shown}")
        masters = plain(citations.REFERENCE[style](citations.Entry("thim2018", MASTERS)))
        check("Master’s thesis" in masters or "M.S. thesis" in masters, f"{style}: a master's thesis should say so: {masters}")
    note = plain(citations.chicago_note(citations.Entry("thim2018", THESIS), "12", True))
    check("(PhD diss., University of Copenhagen, 2018), 12" in note, f"the Chicago note should carry degree, school, year and page: {note}")
    gaps = citations.gaps(citations.Entry("thim2018", {**THESIS, "school": ""}), "apa")
    check(any(label == "university" for label, _ in gaps), f"a thesis with no university should ask for one: {gaps}")


def test_videos_carry_the_full_date_and_ask_for_a_watched_date():
    shown = plain(citations.apa_reference(citations.Entry("egg", VIDEO)))
    check("(2020, March 3)" in shown and "[Video]" in shown and "YouTube" in shown, f"APA video reference: {shown}")
    gaps = citations.gaps(citations.Entry("egg", {**VIDEO, "accessed": ""}), "mla")
    check(("watched date", ["accessed"]) in gaps, f"an MLA video with no viewing date should ask when it was watched: {gaps}")


def test_locators_print_section_paragraph_and_time_per_style():
    want = {
        "apa": ["p. 12", "para. 4", "Section 2", "12:34", "Section 2, para. 4"],
        "mla": ["12", "par. 4", "sec. 2", "00:12:34", "sec. 2, par. 4"],
        "harvard": ["p. 12", "para. 4", "section 2", "12:34", "section 2, para. 4"],
        "chicago": ["12", "para. 4", "sec. 2", "12:34", "sec. 2, para. 4"],
        "ieee": ["p. 12", "para. 4", "Sec. 2", "12:34", "Sec. 2, para. 4"],
    }
    for style, expected in want.items():
        got = [citations.locator_text(text, style) for text in ("12", "para. 4", "sec. 2", "12:34", "sec. 2, para. 4")]
        check(got == expected, f"{style}: {got} != {expected}")
    check(citations.locator_text("1:02:03-1:03:00", "mla") == "01:02:03–01:03:00", "MLA time ranges use hh:mm:ss")
    check(citations.locator_text("paras. 4-6", "apa") == "paras. 4–6", "paragraph ranges are plural")


def write_essay(text):
    folder = Path(tempfile.mkdtemp(prefix="manicule-sources-"))
    essay = folder / "Essay.txt"
    essay.write_text(text, encoding="utf-8")
    return essay


def listed_essay(style):
    return write_essay(
        f"""citations: {style}

# One

Bell tested it [@clauser2010, para. 4] and a video showed it [@egg2020, 12:34].

:::sources
@clauser2010
type: interview
author: Clauser, John F.
interviewer: Jane Smith
date: 2010-05-03
title: The physicist who tested Bell
container: Physics World

@thim2018
type: thesis
author: Thim, Anna
year: 2018
title: Measurement and meaning
school: University of Copenhagen
degree: PhD

@egg2020
type: video
author: {{Kurzgesagt}}
date: 2020-03-03
title: The egg
container: YouTube
url: https://www.youtube.com/watch?v=abc123
accessed: 2026-12-19
:::

# References

:::bibliography
all: yes
:::
"""
    )


def test_listing_every_source_says_which_are_not_cited():
    essay = listed_essay("ieee")
    compiler, head, body, title, report = compile_text(essay)
    check("[0]" not in body, "an uncited source listed with all: yes must not be numbered [0]")
    check(re.search(r'<span class="refnum">\[3\]</span>[^<]*A\. Thim', body), "the uncited thesis should be numbered after the cited sources")
    check("interview by J. Smith" in body, "the interview should cite its interviewer in IEEE")
    found = checks.run(essay, essay.read_text(encoding="utf-8"), ib=False)["findings"]
    texts = [item["text"] for item in found]
    check(any(text.startswith("Listed but not cited in the text: Thim 2018") for text in texts), f"the check should name the uncited source: {texts}")
    check(not any("Source never cited" in text for text in texts), "with all: yes nothing should be flagged as a problem")
    essay = listed_essay("apa")
    body = compile_text(essay)[2]
    check("para. 4" in body and "12:34" in body, "paragraph and time locators should print in the text")
    check("[Doctoral dissertation, University of Copenhagen]" in body, "the thesis should print in APA form")


def test_video_links_lose_the_timestamp_and_keep_the_watch_page():
    check(lookup.video_link("https://youtu.be/dQw4w9WgXcQ?t=42") == "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "short links become watch pages")
    check(lookup.video_link("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=42s&list=x") == "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "timestamps and playlists are dropped")
    check(lookup.video_link("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "shorts become watch pages")


def demo_source(app, kind):
    return app.js(f"Object.entries(srcEntries()).filter(([k, f]) => (f.type || 'book') === {json.dumps(kind)}).map(([k]) => k)[0] || null")


def add_sources(app, extra):
    app.js(
        f"""(() => {{ const all = lines(); const at = all.findIndex((t) => /^:::\\s*sources\\b/.test(t.trim()));
        const close = all.findIndex((t, i) => i > at && t.trim() === ':::');
        setRangeLines({{ start: close + 1, end: close }}, {json.dumps(extra)}); schedule(50); }})()"""
    )
    app.settled()


def test_interview_and_thesis_can_be_picked_when_adding_a_source(app):
    app.fresh()
    app.js("openSourceLookup()")
    app.wait("!!document.querySelector('#panel .srcf-types .drop')", 10, "the new source form")
    app.js("document.querySelector('#panel .srcf-types .drop').click()")
    app.wait("!!document.querySelector('.menu')", 5, "the menu with every type")
    labels = app.js("[...document.querySelectorAll('.menu .list-row')].map((b) => b.textContent.trim())")
    check("Interview" in labels and "Thesis" in labels, f"the menu should offer Interview and Thesis: {labels}")
    app.js("[...document.querySelectorAll('.menu .list-row')].find((b) => b.textContent.trim() === 'Interview').click()")
    time.sleep(0.6)
    names = app.js("[...document.querySelectorAll('#panel .srcf-f')].filter((f) => f.getClientRects().length).map((f) => f.querySelector('label').textContent)")
    check(names[:2] == ["Interviewee", "Interviewer"], f"an interview asks for who answered and who asked: {names}")
    app.js("closePanel(); 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_citation_card_offers_section_paragraph_and_time(app):
    app.fresh()
    chip = "(() => { let at = null; FLOW.editor.state.doc.descendants((n, p) => { if (at === null && n.type.name === 'chip' && n.attrs.kind === 'cite' && /^\\[@[^,;\\]]+\\]$/.test(n.attrs.src)) at = p; }); return at; })()"
    pos = app.js(chip)
    check(pos is not None, "the demo essay should have a citation")
    key = app.js(f"FLOW.editor.state.doc.nodeAt({pos}).attrs.src").strip("[]@")

    def open_card():
        app.js(f"FLOW.editor.view.nodeDOM({pos}).scrollIntoView({{ block: 'center' }})")
        time.sleep(0.4)
        spot = app.js(f"(() => {{ const r = FLOW.editor.view.nodeDOM({pos}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
        app.browser.click(spot[0], spot[1])
        app.wait("!!document.querySelector('.fcite .fcite-kind')", 10, "the citation card with a locator kind")
        app.wait("!document.querySelector('.fcite').getAnimations({ subtree: true }).some((a) => a.playState === 'running')", 5, "the card to settle")
        time.sleep(0.2)

    open_card()
    check(app.js("document.querySelector('.fcite .fcite-kind').textContent.trim()") == "Page", "a book citation starts on Page")
    kind = app.js("(() => { const r = document.querySelector('.fcite .fcite-kind').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(kind[0], kind[1])
    app.wait("document.querySelectorAll('.menu:not(.leaving) .list-row').length === 4", 5, "the menu of locators")
    time.sleep(0.4)
    names = app.js("[...document.querySelectorAll('.menu:not(.leaving) .list-row')].map((b) => b.textContent.trim())")
    spot = app.js("(() => { const r = [...document.querySelectorAll('.menu:not(.leaving) .list-row')].find((b) => /^Para/.test(b.textContent.trim())).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(spot[0], spot[1])
    time.sleep(0.5)
    check(app.js("document.querySelector('.fcite .fcite-kind').textContent.trim()").startswith("Para"), f"picking Paragraph should show it: {names}")
    check(app.js("document.activeElement === document.querySelector('.fcite .fcite-page')"), "the number box keeps the caret")
    app.browser.type("4")
    app.browser.key("Enter")
    time.sleep(0.5)
    check(f"[@{key}, para. 4]" in app.js("S.source"), "the citation should store the paragraph")
    app.settled()
    label = app.js(f"FLOW.editor.view.nodeDOM({pos}).textContent")
    check("para. 4" in label, f"the chip should show the paragraph, got {label!r}")
    open_card()
    check(app.js("document.querySelector('.fcite .fcite-kind').textContent.trim()") == "Paragraph", "reopening keeps Paragraph")
    check(app.js("document.querySelector('.fcite .fcite-page').value") == "4", "reopening shows the bare number")
    app.js("const i = document.querySelector('.fcite .fcite-page'); i.focus(); i.select()")
    app.browser.type("1:05")
    time.sleep(0.4)
    check(app.js("document.querySelector('.fcite .fcite-kind').textContent.trim()") == "Time", "typing a clock time switches to Time")
    app.browser.key("Enter")
    time.sleep(0.5)
    check(f"[@{key}, 1:05]" in app.js("S.source"), "the citation should store the time")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_uncited_sources_are_marked_and_videos_show_when_watched(app):
    app.fresh()
    add_sources(app, ["", "@egg2020", "type: video", "author: {Kurzgesagt}", "date: 2020-03-03", "title: The egg", "container: YouTube", "url: https://www.youtube.com/watch?v=abc123", "accessed: 2026-12-19"])
    app.js("openSourcesPanel()")
    app.wait("!!document.querySelector('#panel .srcs-card[data-key=egg2020]')", 10, "the new source in the panel")
    use = "document.querySelector('#panel .srcs-card[data-key=egg2020] .srcs-use').textContent"
    check(app.js(use) == "Not cited", f"an uncited source is marked Not cited: {app.js(use)}")
    others = app.js("[...document.querySelectorAll('#panel .srcs-card:not([data-key=egg2020]) .srcs-use')].map((n) => n.textContent)")
    check(others and all(text.startswith("Cited ") for text in others), f"sources cited in the demo essay say so: {others}")
    app.caret_to_paragraph("Newcomen")
    app.js("(() => { const ed = FLOW.editor; const n = ed.schema.nodes.chip.create({ kind: 'cite', src: '[@egg2020]', label: '(Kurzgesagt, 2020)' }); ed.view.dispatch(ed.state.tr.replaceSelectionWith(n)); })()")
    app.wait(f"{use} === 'Cited 1\\u00d7'", 15, "the row to count the citation")
    app.js("openSource('egg2020')")
    app.wait("!!document.querySelector('#panel .srcs-one .srcf')", 5, "the page of the video")
    time.sleep(0.4)
    app.js("(() => { const more = document.querySelector('#panel .srcf-open'); if (more && more.getAttribute('aria-expanded') !== 'true') more.click(); })()")
    time.sleep(0.5)
    watched = app.js("(() => { const f = [...document.querySelectorAll('#panel .srcf-f')].find((f) => f.querySelector('label').textContent === 'Watched'); return f ? [f.getClientRects().length, f.textContent + [...f.querySelectorAll('input')].map((i) => i.value).join(' ')] : null; })()")
    check(watched and watched[0] and "2026" in watched[1], f"the page of a video shows when it was watched: {watched}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_book_quotes_keep_their_page_and_cite_it(app):
    app.fresh()
    key = demo_source(app, "book")
    if not key:
        add_sources(app, ["", "@ashton1948", "title: The Industrial Revolution", "author: Ashton, T. S.", "year: 1948", "publisher: Oxford University Press"])
        key = "ashton1948"
    app.caret_to_paragraph("Newcomen")
    app.js(f"openSourcePeek({json.dumps(key)})")
    app.wait("!!document.querySelector('.sview .sview-qadd')", 25, "the Quotes section of the book")
    app.js("document.querySelector('.sview .sview-qadd').click()")
    app.wait("!!document.querySelector('.sview .sview-qtext')", 5, "the quote form")
    app.js("document.querySelector('.sview .sview-qtext').focus()")
    app.browser.type("Steam changed the rhythm of work")
    app.js("document.querySelector('.sview .sview-qpage').focus()")
    app.browser.type("112")
    app.browser.key("Enter")
    app.wait("!!document.querySelector('.sview .sview-q')", 15, "the saved quote card")
    check(app.js("document.querySelector('.sview .sview-qloc').textContent") == "p. 112", "the quote card shows its page")
    app.js("document.querySelector('.sview .sview-qcite').click()")
    app.wait("!document.querySelector('.sview')", 10, "the source view to close")
    app.wait(f"S.source.includes('“Steam changed the rhythm of work” [@{key}, 112]')", 10, "the quote and its cited page in the text")
    app.settled()
    shown = app.js(f"(() => {{ let t = ''; FLOW.editor.state.doc.descendants((n) => {{ if (n.type.name === 'chip' && n.attrs.src === '[@{key}, 112]') t = n.textContent || n.attrs.label; }}); return t; }})()")
    check("112" in shown, f"the inserted citation should carry the page, got {shown!r}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


ENGINE_TESTS = [
    test_interviews_name_the_interviewer_in_every_style,
    test_theses_name_the_degree_and_university_in_every_style,
    test_videos_carry_the_full_date_and_ask_for_a_watched_date,
    test_locators_print_section_paragraph_and_time_per_style,
    test_listing_every_source_says_which_are_not_cited,
    test_video_links_lose_the_timestamp_and_keep_the_watch_page,
]
APP_TESTS = [
    test_interview_and_thesis_can_be_picked_when_adding_a_source,
    test_citation_card_offers_section_paragraph_and_time,
    test_uncited_sources_are_marked_and_videos_show_when_watched,
    test_book_quotes_keep_their_page_and_cite_it,
]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    only = sys.argv[1:]
    chosen = [test for test in ENGINE_TESTS + APP_TESTS if not only or any(word in test.__name__ for word in only)]
    failed = []
    app = None
    try:
        for test in chosen:
            began = time.time()
            try:
                if test in APP_TESTS:
                    app = app or App()
                    test(app)
                else:
                    test()
                print(f"  pass  {test.__name__[5:]}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed.append(test.__name__)
                detail = str(error) if isinstance(error, AssertionError) else traceback.format_exc(limit=3)
                print(f"  FAIL  {test.__name__[5:]}  {detail}", flush=True)
    finally:
        if app:
            app.close()
    print(f"{len(chosen) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
