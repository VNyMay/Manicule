import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, centre_of, check  # noqa: E402

ROWS = "[...document.querySelectorAll('#checkSheet .check-row')].map((row) => row.textContent)"


def test_mention_warnings_turn_off_from_the_check_panel(app):
    app.fresh()
    text = app.essay.read_text(encoding="utf-8").replace("\r\n", "\n")
    app.essay.write_text(text.replace("collected in @fig:dates.", "collected below."), encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && S.source.includes('collected below.')", 20, "the edited essay")
    app.settled(60)
    app.js("checkOpen()")
    app.wait("!!document.querySelector('#checkSheet .check-mute')", 30, "the mention switch")
    rows = app.js(ROWS)
    check(any("is never mentioned" in row for row in rows), f"Check should warn about the unmentioned figure: {rows}")
    app.js("document.querySelector('#checkSheet .check-mute').scrollIntoView({ block: 'nearest' })")
    time.sleep(0.3)
    app.browser.click(*centre_of(app, "#checkSheet .check-mute"))
    app.wait("S.source.includes('figure-mentions: no')", 10, "the switch to be written in the settings")
    app.wait(f"!{ROWS}.some((row) => row.includes('is never mentioned'))", 30, "the warnings to go")
    check(not app.js("!!document.querySelector('#checkSheet .check-mute')"), "the switch should go with the warnings")
    app.settled(60)
    check(not app.js("(S.issues || []).some((item) => /never mentioned/.test(item.text))"), "the render should stop warning too")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [test_mention_warnings_turn_off_from_the_check_panel]


def main():
    app = App()
    failed = 0
    try:
        for test in TESTS:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(TESTS) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
