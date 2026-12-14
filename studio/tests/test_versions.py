import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

ROWS = "[...document.querySelectorAll('#history .hv-row')].map((r) => r.innerText.replace(/\\n/g, ' | '))"


def test_named_current_version_still_says_current(app):
    app.js("openHistory(); 0")
    app.wait("!!document.querySelector('#history .hv-name-now')", 20, "version history")
    app.js("document.querySelector('#history .hv-name-now').click(); 0")
    app.wait("!!document.querySelector('#history .hv-namer .hv-input')", 10, "the name box")
    app.js("document.querySelector('#history .hv-namer .hv-input').value = 'Draft one'; document.querySelector('#history .hv-namer .pill.solid').click(); 0")
    app.wait("[...document.querySelectorAll('#history .hv-label')].some((b) => b.textContent === 'Draft one')", 20, "the named version")
    rows = app.js(ROWS)
    check(rows[0].startswith("Draft one") and "Current version" in rows[0], f"a named current version should still say it is current: {rows}")
    app.js("closeHistory(); 0")
    time.sleep(0.5)
    app.js("openHistory(); 0")
    app.wait("[...document.querySelectorAll('#history .hv-label')].some((b) => b.textContent === 'Draft one')", 20, "the named version after reopening")
    rows = app.js(ROWS)
    check("Current version" in rows[0], f"the name and the current mark should survive reopening: {rows}")
    app.js("closeHistory(); 0")


def test_word_label_matches_the_number(app):
    shown = app.js("[1, '1', 2, '2', 0, null, undefined, 'x'].map((words) => histMeta(words, 0, 0).firstChild.textContent)")
    check(shown == ["1 word", "1 word", "2 words", "2 words", "0 words", "0 words", "0 words", "0 words"], f"the word label should agree with the number it shows: {shown}")


TESTS = [
    test_named_current_version_still_says_current,
    test_word_label_matches_the_number,
]


def main():
    app = App()
    passed = failed = 0
    try:
        app.fresh()
        for test in TESTS:
            start = time.time()
            try:
                test(app)
                passed += 1
                print(f"  pass  {test.__name__[5:]}  ({time.time() - start:.1f}s)", flush=True)
            except Exception:
                failed += 1
                print(f"  FAIL  {test.__name__[5:]}\n{traceback.format_exc(limit=3)}", flush=True)
                try:
                    app.js("typeof closeHistory === 'function' && closeHistory(); 0")
                except Exception:
                    app.fresh()
    finally:
        app.close()
    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
