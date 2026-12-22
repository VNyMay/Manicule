import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

FIELD = "document.querySelector('.finput math-field')"
TYPED = {
    "E_5^(1)<E_5^(2)": "E_5^{\\left(1\\right)}<E_5^{\\left(2\\right)}",
    "x_1+x_2=5": "x_1+x_2=5",
    "x_n+1 =3": "x_{n+1}=3",
    "e^x=2": "e^{x}=2",
    "f_1(x)=3": "f_1\\left(x\\right)=3",
    "x_1/2": "\\frac{x_1}{2}",
    "x_i_2 +1": "x_{i_2+1}",
    "sum_n=1^10 n": "\\sum_{n=1}^{10}n",
    "int_0^1 x": "\\int_0^1x",
    "lim_x\t0 f": "\\lim_{x\\to0}f",
    "1/2\t+3": "\\frac12+3",
    "x_1!=2": "x_1\\ne2",
    "a<=b": "a\\le b",
    "a->b": "a\\to b",
    "a~~b": "a\\approx b",
    "X_1~N": "X_1\\sim N",
    "2pi": "2\\pi",
    "theta": "\\theta",
    "a>=b": "a\\ge b",
    "a+-b": "a\\pm b",
    "inf": "\\infty",
    "infi": "\\infty",
    "infinity": "\\infty",
    "x in f": "x\\in f",
    "sum": "\\sum_{\\placeholder{}}^{\\placeholder{}}",
    "integral0 1 x": "\\int_0^1x",
    "limitx inf f": "\\lim_{x\\to\\infty}f",
    "productn=1 5 n": "\\prod_{n=1}^5n",
    "root2": "\\sqrt2",
    "a approx b": "a\\approx b",
    "a apr b": "a\\approx b",
    "a approximately b": "a\\approx b",
    "90degrees": "90\\degree",
    "3*10^8": "3\\times10^8",
    "a*b": "a\\cdot b",
    "a propto b": "a\\propto b",
    "angle ABC": "\\angle ABC",
    "AB perp CD": "AB\\perp CD",
}


def caret(app):
    app.caret_to_paragraph("Early mechanised")
    app.wait("FLOW.editor.view.hasFocus()", 5, "the caret in the text")


def ready(app):
    app.wait(f"!!{FIELD}", 15, "the maths box")
    app.wait("document.activeElement && document.activeElement.tagName === 'MATH-FIELD'", 5, "the maths box to take the caret")
    time.sleep(0.25)


def clear(app):
    app.js(f"{FIELD}.focus(); {FIELD}.value = ''; {FIELD}.mathWalked = false; 0")
    time.sleep(0.2)


def keys(app, text):
    for char in text:
        app.browser.key("Tab") if char == "\t" else app.browser.press_text(char)


def press(app, code):
    spot = app.js(f"(() => {{ const r = document.querySelector({json.dumps(code)}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
    app.browser.click(*spot)
    time.sleep(0.12)


def value(app):
    return app.js(f"{FIELD} && {FIELD}.value")


def test_toolbar_button_opens_the_box_and_names_the_shortcut(app):
    app.fresh()
    caret(app)
    title = app.js("document.querySelector('#fbar .fbtn[data-cmd=equation]').title")
    check(title == "Equation (Ctrl+M)", f"the button should name the shortcut: {title}")
    press(app, "#fbar .fbtn[data-cmd=equation]")
    ready(app)
    keys(app, "a_1^2")
    app.browser.key("Enter")
    app.settled()
    check("$a_1^2$" in app.js("S.source"), "the equation should land in the sentence")


def test_scripts_go_where_people_expect_without_arrows(app):
    app.fresh()
    caret(app)
    app.browser.key("m", 2)
    ready(app)
    bad = []
    for text, want in TYPED.items():
        clear(app)
        keys(app, text)
        got = value(app)
        if got != want:
            bad.append(f"{text}: {got}")
    check(not bad, "; ".join(bad))
    clear(app)
    keys(app, "x_1=")
    app.browser.key("Backspace")
    app.browser.key("ArrowLeft")
    keys(app, "=2")
    check(value(app) == "x_{1=2}", f"after walking back in, the small number takes anything: {value(app)}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_shapes_fill_in_order_and_stay_still(app):
    app.fresh()
    caret(app)
    app.browser.key("m", 2)
    ready(app)
    where = "Math.round(document.querySelector('.mf-shapes').getBoundingClientRect().top)"
    top = app.js(where)
    check(app.js("document.querySelectorAll('.finput .mf-shape').length") == 9, "only what is hard to type, and the keyboard: the rest is typed")
    check("Type your equation" in app.js(f"{FIELD}.shadowRoot.textContent"), "the empty box should say what it is for")
    for steps, want in [
        (["E_5 ^(1)", ">", "<2"], "E_5^{\\left(1\\right)}<2"),
        (["1/2 +x^2"], "\\frac12+x^2"),
        (["sum", "n=1 10 ", "sqrt", "n", ">", "+1"], "\\sum_{n=1}^{10}\\sqrt{n}+1"),
        (["x_1", "@≠", "2"], "x_1\\ne2"),
        (["a", "@≈", "2"], "a\\approx2"),
        (["@nroot", "3 27 ", "=3"], "\\sqrt[3]{27}=3"),
        (["3x", "@bar", "+1"], "3\\bar{x}+1"),
        (["@vector", "a ", "+b", "@vector"], "\\vec{a}+\\vec{b}"),
        (["90", "@°"], "90\\degree"),
        (["@matrix", "1 2 3 4 ", "x"], "\\begin{pmatrix}1 & 2\\\\ 3 & 4\\end{pmatrix}x"),
        (["@cases", "x x>0 0 x<0 "], "\\begin{cases}x & x>0\\\\ 0 & x<0\\end{cases}"),
    ]:
        clear(app)
        for step in steps:
            if step == ">":
                press(app, ".mf-next")
            elif step[0] == "@":
                press(app, f".mf-shape[data-shape='{step[1:]}']")
            else:
                keys(app, step)
        check(value(app) == want, f"{steps} should give {want}: {value(app)}")
        check(app.js(where) == top, "the shapes should not move while the equation grows")
    check(app.js("document.querySelector('.mf-next').inert"), "the Space hint should rest when there is nowhere to go")


def test_box_opens_in_view_after_scrolling_away(app):
    app.fresh()
    caret(app)
    app.js("document.querySelector('#scroll').scrollTop += 2400; 0")
    time.sleep(0.5)
    app.browser.key("m", 2)
    ready(app)
    box = app.js("(() => { const r = document.querySelector('.finput').getBoundingClientRect(); return [r.top, r.bottom, document.querySelector('#fbar').getBoundingClientRect().bottom, innerHeight]; })()")
    check(box[0] >= box[2] and box[1] <= box[3], f"the box should open in view, under the toolbar: {box}")


def test_equation_block_has_the_same_shapes(app):
    app.fresh()
    caret(app)
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'equation')); 0")
    app.wait("!!document.querySelector('#panel math-field') && !!document.querySelector('#panel .mf-shapes')", 10, "the equation panel")
    names = app.js("[...document.querySelectorAll('#panel .mf-shape')].map((b) => b.title).join('|')")
    check(names == "Root of any size|Bar above, for a mean|Vector arrow|Matrix|Two cases|Degree (deg)|Not equal (!=)|About equal (apr)|Maths keyboard", f"the panel should show the same shapes: {names}")
    app.wait("document.activeElement === document.querySelector('#panel math-field')", 5, "the caret in the new equation")
    keys(app, "1/2 ")
    press(app, "#panel .mf-shape[data-shape='≈']")
    keys(app, "3")
    app.settled()
    check("\\frac12\\approx3" in app.js("S.source"), f"a shape should reach the document: {app.js('(S.source.match(/[$][$].{0,60}/g) || []).join()')[:200]}")
    inside = app.js("(() => { const p = document.querySelector('#panel').getBoundingClientRect(); return [...document.querySelectorAll('#panel .mf-shape, #panel .mf-next')].every((b) => { const r = b.getBoundingClientRect(); return r.left >= p.left && r.right <= p.right; }); })()")
    check(inside, "every sign should fit in the panel")


def test_typing_maths_in_the_text_points_at_the_button_once(app):
    app.fresh()
    app.js("learnSave({ tips: {}, tipAt: 0 }); 0")
    caret(app)
    keys(app, " x^2")
    app.wait("!!document.querySelector('.learn-tip[data-tip=equation]')", 10, "the tip")
    check("Ctrl+M" in app.js("document.querySelector('.learn-tip').textContent"), "the tip should name the shortcut")
    app.js("learnTipClose(); 0")
    time.sleep(0.4)
    app.js("learnSave({ tipAt: 0 }); 0")
    keys(app, " y^2")
    time.sleep(0.8)
    check(not app.js("!!document.querySelector('.learn-tip')"), "the tip should show once")
    check("x^2 y^2" in app.js("S.source").replace("\\^", "^") or "x^2 y^2" in app.js("FLOW.editor.getText()"), "typed text should stay as typed")


TESTS = [value for name, value in list(globals().items()) if name.startswith("test_") and callable(value)]


def main():
    words = [word for word in sys.argv[1:] if not word.startswith("-")]
    app = App()
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1707, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
    failed = 0
    ran = 0
    try:
        for test in TESTS:
            name = test.__name__[5:]
            if words and not any(word in name for word in words):
                continue
            ran += 1
            started = time.time()
            try:
                test(app)
                print(f"  pass  {name}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {name}  {error}", flush=True)
    finally:
        app.close()
    print(f"{ran - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
