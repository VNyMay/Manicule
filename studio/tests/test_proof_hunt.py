import io
import json
import random
import sys
import tempfile
import time
import traceback
import zipfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e2e import ROOT, App, check  # noqa: E402
from hands import window  # noqa: E402

sys.path[:0] = [str(ROOT / "studio"), str(ROOT / "engine")]
import ebfile  # noqa: E402
import process  # noqa: E402
import record  # noqa: E402

TEXT = "title: Rivers\n---\n\n# One\n\nRivers carry grain.\n"
LATER = f"{TEXT}\n# Two\n\nBoats came later and carried coal, wool and timber.\n"


def written():
    essay = Path(tempfile.mkdtemp(prefix="manicule-proof-hunt-")) / "Rivers.txt"
    essay.write_text(LATER, encoding="utf-8")
    clock = record.CLOCK
    try:
        for moment, kind, text in ((1700000000, "open", TEXT), (1700000300, "type", LATER), (1700100300, "type", f"{LATER}\nThe end.\n")):
            record.CLOCK = lambda moment=moment: float(moment)
            record.append(essay, {"kind": kind, "words": len(text.split()), "delta": 1, "detail": {"text": text}})
    finally:
        record.CLOCK = clock
    return essay


def reads(text, run):
    keep = record.read
    record.read = lambda _: text
    try:
        return run()
    finally:
        record.read = keep


def test_a_damaged_record_never_stops_proof():
    essay = written()
    first, *rest = record.read(record.path_for(essay)).splitlines(keepends=True)
    cases = {
        "nothing": "",
        "half a line": first[: len(first) // 2],
        "empty bytes": "\0\0\0\n" + first,
        "half a letter": first.replace("grain", "gr\\ud800in"),
        "endless number": first.replace('"words":', '"words": 1e999, "was":'),
        "no number": first.replace('"words":', '"words": NaN, "was":'),
        "far future": first.replace("1700000000000", "99999999999999999999"),
        "before time": first.replace("1700000000000", "-99999999999999"),
        "no time": first.replace('"t":', '"when":'),
    }
    for name, broken in cases.items():
        text = broken + "".join(rest)
        try:
            summary = reads(text, lambda: record.summary(essay))
            story = reads(text, lambda: record.story(essay))
            made = reads(text, lambda: process.build(essay))
        except Exception:
            check(False, f"{name}: {traceback.format_exc(limit=-2)}")
        check(name == "nothing" or not summary["ok"], f"{name}: a damaged record must not pass as sound")
        check(json.dumps([summary, story], allow_nan=False) and "# Timeline" in made, f"{name}: the page should still open")
    stray = essay.with_name("stray.bin")
    stray.write_bytes(b"\xff\xfe\x00\n" + first.encode("utf-8"))
    check(len(record.events(record.read(stray))) == 1, "the lines that can be read should still be read")


def test_updating_how_i_wrote_this_keeps_every_word():
    essay = written()
    first = process.build(essay)
    check(process.build(essay, first) == first, "nothing should change when nobody wrote in it")
    check(" 2023. 5 min of writing" in first or " 2023. 6 min of writing" in first, f"the line under the title should read as sentences: {first[:900]}")
    mine = first.replace("# Timeline\n", "I began on paper.\nThen here.\n\n# My notes\n\nMy question changed.\n\n:::box\nA box of mine.\n:::\n\n:::text\nsize: 14\n---\nBig words of mine.\n:::\n\n# Timeline {#days}\n")
    mine = mine.replace("# Looking back\n", "Under the timeline.\n\n```\ncode of mine\n\n# not a heading\n```\n\n# Looking back\n\nI enjoyed it.\n")
    again = process.build(essay, mine)
    for words in ("I began on paper.\nThen here.", "# My notes\n\nMy question changed.", ":::box\nA box of mine.\n:::", ":::text\nsize: 14\n---\nBig words of mine.\n:::", "Under the timeline.\n\n```\ncode of mine\n\n# not a heading\n```", "I enjoyed it."):
        check(again.count(words) == 1, f"{words!r} should be kept once: {again}")
    order = [again.index(words) for words in ("I began on paper.", "# Timeline", "Under the timeline.", "# Looking back", "I enjoyed it.")]
    check(order == sorted(order), f"every word should stay where it was: {order}")
    for part in ("HOW I WROTE THIS", "of writing over", "Writing time |", process.GROWTH, "| What changed |", "| What worked |"):
        check(again.count(part) == 1, f"{part} should be there once: {again}")
    check(process.build(essay, again) == again, "a second update should change nothing")
    older = mine.replace(process.TITLE.upper(), "HOW THIS DEVELOPED").replace(f"title: {process.TITLE}", "title: How this developed").replace("# Looking back", "# Map changes\n\nMine under the map.\n\n# Looking back")
    renewed = process.build(essay, older)
    check("DEVELOPED" not in renewed and renewed.count("\nRivers\n") == 1 and "Mine under the map." in renewed and "# Map changes" not in renewed, f"a document made by an older version should be renewed the same way: {renewed}")
    bare = process.build(essay, mine, parts={"timeline": False, "reflect": False})
    check("I began on paper." in bare and "Under the timeline." in bare, "words should stay when a part is switched off")


def test_writing_past_midnight_counts_for_both_days():
    essay = Path(tempfile.mkdtemp(prefix="manicule-proof-hunt-")) / "Night.txt"
    began = datetime(2023, 11, 15, 23, 40).timestamp()
    clock = record.CLOCK
    text = "title: Night\n---\n\n"
    try:
        for number in range(11):
            record.CLOCK = lambda number=number: began + number * 240
            text += "Five more words every time. " if number else ""
            record.append(essay, {"kind": "type" if number else "open", "words": number * 5, "delta": 28 if number else 0, "detail": {"text": text}})
    finally:
        record.CLOCK = clock
    essay.write_text(text, encoding="utf-8")
    made = process.build(essay, now=datetime(2023, 12, 1))
    rows = [line.split(" | ")[:3] for line in made.splitlines() if line.startswith("| Wed 15 Nov |") or line.startswith("| Thu 16 Nov |")]
    check(rows == [["| Wed 15 Nov", "20 min", "20 (+20)"], ["| Thu 16 Nov", "20 min", "50 (+30)"]], f"each day should show its own time and words: {rows}")
    check("40 min of writing over 2 days." in made and "| 16 Nov | 50 |" in made, f"the night should count as two days: {made[:900]}")


def test_a_long_document_is_compared_quickly():
    before = [word for number in range(3000) for word in f"Sentence {number} says something short".split()]
    after = [*before[:40], "changed", *before[43:], "and", "one", "more"]
    began = time.time()
    found = process.churn(before, after)
    check(found == (4, 3), f"only the changed words should count: {found}")
    check(time.time() - began < 1, f"comparing two long versions took {time.time() - began:.1f}s")


def shared():
    essay = written()
    picture = essay.parent / "images" / "map.png"
    picture.parent.mkdir()
    picture.write_bytes(random.Random(1).randbytes(4000))
    copy = essay.with_name("Rivers.manicule")
    ebfile.pack(essay, copy)
    check(ebfile.verify(copy)["ok"], f"a fresh copy should pass: {ebfile.verify(copy)}")
    return copy


def test_a_damaged_review_copy_says_so():
    copy = shared()
    whole = copy.read_bytes()
    chance = random.Random(7)
    for number in range(120):
        data = bytearray(whole)
        if number % 3:
            for _ in range(3):
                data[chance.randrange(len(data))] = chance.randrange(256)
        else:
            data = data[: chance.randrange(len(data))]
        copy.write_bytes(data)
        try:
            ebfile.title(copy)
            ebfile.verify(copy)
            ebfile.unpack(copy, copy.parent / "opened")
        except ValueError as error:
            check(str(error) in (ebfile.NOT_OURS, "This file is damaged", "This file is not safe to open", "This file is too large to open"), f"a damaged copy should say so in plain words: {error!r}")
        except Exception:
            check(False, traceback.format_exc(limit=-2))
    at = whole.index(b"images/map.png") + 2000
    copy.write_bytes(whole[:at] + bytes(4) + whole[at + 4 :])
    state = ebfile.verify(copy)
    check(not state["ok"] and state["reasons"] == ["images/map.png is damaged"], f"the damaged part should be named: {state['reasons']}")
    opened = ebfile.unpack(copy, copy.parent / "opened")
    check(opened.read_text(encoding="utf-8") == LATER, "one damaged picture should not cost the document")


def test_an_edited_copy_never_passes_without_its_code():
    copy = shared()
    whole = copy.read_bytes()
    for seal in (b"{}", b"[]", b"", b"\xff\xfe", b'{"code": [1]}', b'{"code": null, "head": [1]}'):
        with zipfile.ZipFile(io.BytesIO(whole)) as old, zipfile.ZipFile(copy, "w") as new:
            for name in old.namelist():
                new.writestr(name, seal if name == "seal.json" else b"title: Rivers\n---\n\nSomeone else.\n" if name == "essay.txt" else old.read(name))
        state = ebfile.verify(copy)
        check(not state["ok"] and state["reasons"], f"a changed copy with the code {seal} must not pass")


def test_a_damaged_record_can_still_be_shared():
    essay = written()
    hurt = essay.with_name("hurt.bin")
    hurt.write_bytes(b"\xff\xfe\n")
    keep = record.path_for
    record.path_for = lambda _: hurt
    try:
        ebfile.pack(essay, essay.with_name("Hurt.manicule"))
    finally:
        record.path_for = keep
    state = ebfile.verify(essay.with_name("Hurt.manicule"))
    check(not state["ok"] and state["reasons"] == ["The writing record is broken at line 1"], f"the copy should say its record is broken: {state['reasons']}")


def test_dates_under_the_chart_never_overlap(app):
    app.fresh()
    day = 86400000
    first = int(datetime(2023, 11, 15, 12).timestamp() * 1000)
    for lengths in ((1, 90, 2), (90, 1, 2), (1, 1, 90), (40, 40, 40), (1, 1, 1, 1, 90), (90, 1, 1, 1, 1)):
        sessions = [{"start": first + index * day, "minutes": minutes, "words": 10, "known": True} for index, minutes in enumerate(lengths)]
        points = [[item["start"] + share * item["minutes"] * 60000, 10 * (index + share)] for index, item in enumerate(sessions) for share in (0, 1)]
        for width in (320, 700, 1000):
            found = app.js(
                f"(() => {{ const box = document.createElement('div'); box.style.cssText = 'position:fixed;left:0;top:0;width:{width}px'; box.className = 'pf-plotbox'; box.innerHTML = proofChart({json.dumps({'sessions': sessions, 'points': points, 'words': 30})}, {width}).html; document.body.append(box);"
                " const spots = [...box.querySelectorAll('.pf-tick')].filter((node) => /[a-z]/i.test(node.textContent)).map((node) => { const spot = node.getBoundingClientRect(); return [spot.left, spot.right, node.textContent]; }); box.remove(); return spots; })()"
            )
            check(len(found) > 1 and all(after[0] - before[1] > 6 for before, after in zip(found, found[1:])), f"dates should stand apart, {lengths} at {width}: {found}")


def test_how_i_wrote_this_draws_its_title_once(app):
    app.fresh()
    window(app, 1138, 667, 1.5)
    essay = written()
    target = app.essay.parent / "Rivers" / "Rivers - How I wrote this.txt"
    target.parent.mkdir(exist_ok=True)
    target.write_text(process.build(essay), encoding="utf-8")
    app.js(f"openPath({json.dumps(str(target))})")
    app.wait("(S.path || '').includes('How I wrote this') && !!FLOW.editor && !!FLOW.pageInfo && FLOW.rectsSource === S.source && !!document.querySelector('.pg-band')", 40, "the pages to be drawn")
    missing = app.js("S.ranges.filter((range) => range.kind === 'text' && !(S.regions[String(range.id)] || []).length).map((range) => range.start)")
    check(missing == [], f"every text should be found on its page: {missing}")
    band, words = app.js("(() => { const zoom = flowSeenZoom(); const page = S.pages[0]; return [document.querySelector('.pg-band').getBoundingClientRect().height / zoom / FLOW_L, S.regions[String(S.ranges[0].id)][0].y0]; })()")
    check(band <= words, f"the picture of the top margin should stop above the first words: {band} and {words}")


TESTS = [
    test_a_damaged_record_never_stops_proof,
    test_updating_how_i_wrote_this_keeps_every_word,
    test_writing_past_midnight_counts_for_both_days,
    test_a_long_document_is_compared_quickly,
    test_a_damaged_review_copy_says_so,
    test_an_edited_copy_never_passes_without_its_code,
    test_a_damaged_record_can_still_be_shared,
    test_dates_under_the_chart_never_overlap,
    test_how_i_wrote_this_draws_its_title_once,
]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    only = sys.argv[1:]
    chosen = [test for test in TESTS if not only or any(word in test.__name__ for word in only)]
    failed = []
    app = None
    try:
        for test in chosen:
            began = time.time()
            try:
                if test.__code__.co_argcount:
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
