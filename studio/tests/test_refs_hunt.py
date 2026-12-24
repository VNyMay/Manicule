import html
import json
import re
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, centre_of, check, new_source, open_sources, pick_type, press, type_into  # noqa: E402
from hands import click, key, write  # noqa: E402

sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "studio"))

from lib import checks, citations, lookup  # noqa: E402
from lib.parse import compile_text  # noqa: E402

STYLES = ("apa", "mla", "harvard", "chicago", "chicago-notes", "ieee")


def plain(text):
    return re.sub(r"<[^>]+>", "", text)


def listed(style, **fields):
    entry = citations.Entry("k", fields)
    entry.number = 1
    return plain(citations.REFERENCE[style](entry))


def expect(style, wanted, **fields):
    shown = listed(style, **fields)
    check(shown == wanted, f"{style}\n     wanted {wanted}\n     got    {shown}")


def printed(style, sources, body):
    text = f"title: T\ncitations: {style}\ncover: no\n---\n\n# A\n\n{body}\n\n# References\n\n:::bibliography\n:::\n\n:::sources\n{sources}\n:::\n"
    page = compile_text(Path("t.txt"), text, True)[2]
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    return tuple(re.sub(r"\s+", " ", plain(html.unescape(part).replace("</p>", " | "))) for part in page.split('<div class="bibwrap">'))


BOOK = {"type": "book", "author": "van der Berg, Jan; Smith, Mary-Jane", "year": "2010", "title": "A title of a book", "publisher": "Oxford University Press", "city": "Oxford", "edition": "2"}


def test_a_book_reads_as_its_style_guide_prints_it():
    expect("apa", "van der Berg, J., & Smith, M.-J. (2010). A title of a book (2nd ed.). Oxford University Press.", **BOOK)
    expect("mla", "van der Berg, Jan, and Mary-Jane Smith. A title of a book. 2nd ed., Oxford University Press, 2010.", **BOOK)
    expect("harvard", "van der Berg, J. and Smith, M.-J. (2010) A title of a book. 2nd edn. Oxford: Oxford University Press.", **BOOK)
    expect("chicago", "van der Berg, Jan, and Mary-Jane Smith. 2010. A title of a book. 2nd ed. Oxford: Oxford University Press.", **BOOK)
    expect("chicago-notes", "van der Berg, Jan, and Mary-Jane Smith. A title of a book. 2nd ed. Oxford: Oxford University Press, 2010.", **BOOK)
    expect("ieee", "J. van der Berg and M.-J. Smith, A title of a book, 2nd ed. Oxford: Oxford University Press, 2010.", **BOOK)
    for typed, wanted in (("1", "1st"), ("2nd", "2nd"), ("3rd ed.", "3rd"), ("4th edition", "4th"), ("11", "11th"), ("22", "22nd"), ("Revised", "Revised")):
        shown = listed("apa", **{**BOOK, "edition": typed})
        check(f"({wanted} ed.)" in shown, f"an edition typed as {typed!r} should print {wanted} ed.: {shown}")


def test_edited_and_translated_books_name_the_people():
    edited = {"type": "book", "editor": "Hygum, Erik; Pedersen, Peter Moller", "year": "2010", "title": "Early education", "publisher": "Hans Reitzels"}
    leads = {
        "apa": "Hygum, E., & Pedersen, P. M. (Eds.). (2010).",
        "mla": "Hygum, Erik, and Peter Moller Pedersen, editors.",
        "harvard": "Hygum, E. and Pedersen, P.M. (eds.) (2010)",
        "chicago": "Hygum, Erik, and Peter Moller Pedersen, eds. 2010.",
        "chicago-notes": "Hygum, Erik, and Peter Moller Pedersen, eds.",
        "ieee": "E. Hygum and P. M. Pedersen, Eds.,",
    }
    turned = {**edited, "author": "Kant, Immanuel", "editor": "", "translator": "Guyer, Paul; Wood, Allen"}
    helpers = {
        "apa": "(P. Guyer & A. Wood, Trans.)",
        "mla": "Translated by Paul Guyer and Allen Wood,",
        "harvard": "Translated by P. Guyer and A. Wood.",
        "chicago": "Translated by Paul Guyer and Allen Wood.",
        "chicago-notes": "Translated by Paul Guyer and Allen Wood.",
        "ieee": "P. Guyer and A. Wood, Trans.",
    }
    for style in STYLES:
        shown = listed(style, **edited)
        check(shown.startswith(leads[style]), f"{style}: a book with only editors should start with them: {shown}")
        shown = listed(style, **turned)
        check(helpers[style] in shown and shown.count("Kant") == 1, f"{style}: the translators are missing: {shown}")
    entry = citations.Entry("k", edited)
    check(plain(citations.cite_group([("k", False, "")], {"k": entry}, "apa", {})) == "(Hygum & Pedersen, 2010)", "a book with only editors is cited by its editors")
    chapter = {"type": "chapter", "author": "Aron, L.", "year": "2019", "title": "Interpersonal", "book": "Foundations", "pages": "5"}
    for style in STYLES:
        shown = listed(style, **chapter)
        check("Foundations" in shown and not re.search(r"edited by|Eds?\.|\(eds?\.|, ,|\. ,|,\.", shown), f"{style}: a chapter with no editor should leave the editor out: {shown}")


def test_names_of_every_kind_are_read_right():
    names = {
        "Rowling, J.K.": "Rowling, J. K.",
        "J.K. Rowling": "Rowling, J. K.",
        "Ludwig van Beethoven": "van Beethoven, L.",
        "King, Martin Luther, Jr.": "King, M. L., Jr.",
        "Martin Luther King Jr.": "King, M. L., Jr.",
        "García Márquez, Gabriel": "García Márquez, G.",
        "Ångström, Ærø": "Ångström, Æ.",
        "Jean-Paul Sartre": "Sartre, J.-P.",
        "Plato": "Plato",
        "{Department of Health and Social Care}": "Department of Health and Social Care",
        "World Health Organization": "World Health Organization",
        "Royal Society of Chemistry": "Royal Society of Chemistry",
        "Smith, John and Jones, Mary": "Smith, J., & Jones, M.",
        "John Smith and Mary Jones": "Smith, J., & Jones, M.",
        "Smith, John; {Bank of England}": "Smith, J., & Bank of England",
        "John Smith, Jane Doe, and Ali Khan": "Smith, J., Doe, J., & Khan, A.",
        "Martin Luther King, Jr.": "King, M. L., Jr.",
        "van der Berg, Jan Pieter, and John Smith": "van der Berg, J. P., & Smith, J.",
        "García Márquez, Gabriel J., and John Smith": "García Márquez, G. J., & Smith, J.",
        "Ibn Khaldun": "Ibn Khaldun",
        "طه حسين؛ أحمد أمين": "حسين, ط., & أمين, أ.",
        "طه حسين، أحمد أمين": "حسين, ط., & أمين, أ.",
        "طه حسين و أحمد أمين": "حسين, ط., & أمين, أ.",
        "ابن رشد، محمد": "ابن رشد, م.",
        "U.S. Food and Drug Administration": "U.S. Food and Drug Administration",
        "World Bank and John Smith": "World Bank, & Smith, J.",
    }
    for typed, wanted in names.items():
        shown = listed("apa", type="book", author=typed, year="2020", title="T")
        shown = shown.split(" (2020)")[0]
        check(shown == wanted or shown == f"{wanted}.", f"{typed!r} should print as {wanted!r}, got {shown!r}")


def test_marks_never_double_and_titles_stay_whole():
    for style in STYLES:
        for title in ("Why?", "Look back!", "The end."):
            shown = listed(style, type="article", author="Rowling, J.K.", year="2019", title=title, container="Nature", volume="8", pages="207")
            check(not re.search(r"[?!.]”?[.,](?!\s?\w\.)|\.\.|, ,", shown.replace("J.K.", "").replace("J. K.", "").replace("no.", "").replace("vol.", "")), f"{style}: doubled marks: {shown}")
            check("pp." not in shown, f"{style}: one page is p., not pp.: {shown}")
        shown = listed(style, type="book", author="Ray, A.", year="2019", title="Waiting ... for the .NET runtime", publisher="Knopf")
        check("Waiting ... for the .NET runtime" in shown, f"{style}: the title was changed: {shown}")
        shown = listed(style, type="article", author="Ray, A.", year="2019", title="T", container="Nature", volume="vol. 8", issue="no. 3", pages="pp. 20-31", doi="doi:10.1/x")
        check(not re.search(r"vol\. vol\.|no\. no\.|pp\. pp\.|doi:doi|doi: doi|org/doi", shown) and "20–31" in shown, f"{style}: typed labels should not print twice: {shown}")


def test_web_pages_without_author_or_date_follow_each_style():
    page = {"type": "website", "title": "Climate change", "container": "BBC News", "url": "https://bbc.co.uk/x", "accessed": "2026-06-01"}
    expect("apa", "Climate change. (n.d.). BBC News. Retrieved June 1, 2026, from https://bbc.co.uk/x", **page)
    expect("mla", "“Climate change.” BBC News, https://bbc.co.uk/x. Accessed 1 June 2026.", **page)
    expect("harvard", "Climate change (no date) BBC News. Available at: https://bbc.co.uk/x (Accessed: 1 June 2026).", **page)
    expect("chicago", "“Climate change.” n.d. BBC News. Accessed June 1, 2026. https://bbc.co.uk/x.", **page)
    expect("chicago-notes", "“Climate change.” BBC News. Accessed June 1, 2026. https://bbc.co.uk/x.", **page)
    expect("ieee", "“Climate change,” BBC News. Accessed: Jun. 1, 2026. [Online]. Available: https://bbc.co.uk/x", **page)
    entry = citations.Entry("k", page)
    shown = plain(citations.cite_group([("k", False, "")], {"k": entry}, "harvard", {}))
    check(shown == "(Climate change, no date)", f"Harvard should say no date in the text as in the list: {shown}")


def test_newspapers_keep_their_day_in_every_style():
    story = {"type": "newspaper", "author": "Carey, Benedict", "date": "2019-03-22", "title": "Can we forget?", "newspaper": "The New York Times", "pages": "A1"}
    days = {"apa": "(2019, March 22)", "mla": "22 Mar. 2019, p. A1", "harvard": "22 March, p. A1", "chicago": "March 22, 2019", "chicago-notes": "March 22, 2019", "ieee": "Mar. 22, 2019, p. A1"}
    for style in STYLES:
        shown = listed(style, **story)
        check(days[style] in shown, f"{style}: the day of the newspaper is missing: {shown}")


def test_page_ranges_are_as_short_as_each_guide_wants():
    wanted = {
        "573-599": ("573–99", "573–99"),
        "103–104": ("103–04", "103–4"),
        "200-210": ("200–10", "200–210"),
        "395-401": ("395–401", "395–401"),
        "1496-1504": ("1496–504", "1496–504"),
        "96-117": ("96–117", "96–117"),
        "e123-e130": ("e123–e130", "e123–e130"),
        "12": ("12", "12"),
    }
    paper = {"type": "article", "author": "May, Robert", "year": "1976", "title": "Simple models", "journal": "Nature", "volume": "261"}
    for typed, (mla, chicago) in wanted.items():
        shown = listed("mla", **paper, pages=typed)
        check(shown.endswith(f" {mla}."), f"mla, {typed}: {shown}")
        for style in ("chicago", "chicago-notes"):
            shown = listed(style, **paper, pages=typed)
            check(shown.endswith(f": {chicago}."), f"{style}, {typed}: {shown}")
        full = typed.replace("-", "–")
        for style in ("apa", "harvard", "ieee"):
            shown = listed(style, **paper, pages=typed)
            check(full in shown, f"{style} keeps every digit of {typed}: {shown}")
    many = citations.Entry("k", {**paper, "author": "; ".join(f"{name}, A." for name in ("Ash", "Bell", "Cole", "Dunn", "Eyre", "Fox", "Gray"))})
    check("A. Ash <em>et al.</em>, " in citations.REFERENCE["ieee"](many), citations.REFERENCE["ieee"](many))


def test_broken_dates_print_and_never_stop_the_paper():
    for date in ("2019-13-45", "2019-02-31", "20190322", "March", "0000", "2019-00-00", "c. 1850", "Spring 2019", "2019/2020", "44 BC"):
        for style in STYLES:
            for kind in ("newspaper", "website", "book", "article"):
                shown = listed(style, type=kind, author="A, B", date=date, title="T", container="J", accessed=date, url="https://x.org")
                check(" T" in shown or "“T" in shown or "‘T" in shown, f"{style} {kind}: the date {date!r} broke the entry: {shown}")


def test_same_names_and_years_are_told_apart():
    sources = "\n\n".join(
        [
            "@a\ntype: book\nauthor: Smith, John\nyear: 2020\ntitle: Alpha\npublisher: P",
            "@b\ntype: book\nauthor: Smith, John\nyear: 2020\ntitle: Beta\npublisher: P",
            "@c\ntype: book\nauthor: Smith, John; Jones, Mary\nyear: 2020\ntitle: Gamma\npublisher: P",
        ]
    )
    other = "\n\n@d\ntype: book\nauthor: Smith, Anna\nyear: 2021\ntitle: Delta\npublisher: P"
    body, refs = printed("apa", sources + other, "One [@a]. Two [@b]. Three [@c]. Four [@d].")
    for wanted in ("One (J. Smith, 2020a).", "Two (J. Smith, 2020b).", "Three (J. Smith & Jones, 2020).", "Four (A. Smith, 2021)."):
        check(wanted in body, f"{wanted} is missing: {body}")
    for wanted in ("Smith, J. (2020a).", "Smith, J. (2020b).", "Smith, J., & Jones, M. (2020)."):
        check(wanted in refs, f"{wanted} is missing: {refs}")
    body, _ = printed("mla", sources, "One [@a, 4]. Two [@b, 5].")
    check("(Smith, Alpha 4)" in body and "(Smith, Beta 5)" in body, f"MLA tells two works by one author apart by title: {body}")
    body, _ = printed("apa", sources, "Both [@a; @b].")
    check("Both (Smith, 2020a, 2020b)." in body, f"one author with two works is named once: {body}")
    dated = "@a\ntype: website\nauthor: Lee, Bo\ndate: 2020-03-01\ntitle: Alpha\nurl: https://x.org/a\n\n@b\ntype: website\nauthor: Lee, Bo\ndate: 2020-05-01\ntitle: Beta\nurl: https://x.org/b"
    body, refs = printed("apa", dated, "One [@a]. Two [@b].")
    check("(2020a, March 1)" in refs and "(2020b, May 1)" in refs, f"a full date keeps its letter: {refs}")


def test_a_source_right_under_another_is_still_a_source():
    body, refs = printed("apa", "@a\ntype: book\nauthor: Lee, Bo\nyear: 2020\ntitle: One\n@b\ntype: book\nauthor: Ray, Cy\nyear: 2021\ntitle: Two", "A [@a]. B [@b].")
    check("A (Lee, 2020). B (Ray, 2021)." in body, f"a source with no empty line above it was lost: {body}")


def test_the_list_is_in_the_order_a_reader_expects():
    sources = "\n\n".join(
        f"@{key}\ntype: book\nauthor: {author}\nyear: {year}\ntitle: {title}\npublisher: P"
        for key, author, year, title in (
            ("z", "Zuse, Konrad", "1990", "Zed"),
            ("e", "Élan, Marie", "1990", "Accent"),
            ("f", "Foster, Ann", "1990", "Forest"),
            ("s2", "Smith, John; Jones, Mary", "1980", "Pair"),
            ("s1", "Smith, John", "1999", "Alone later"),
            ("s0", "Smith, John", "1970", "Alone sooner"),
            ("sa", "Smith, Anna", "2020", "Anna"),
            ("t", "", "2000", "The apple tree"),
        )
    )
    keys = "z e f s2 s1 s0 sa t".split()
    expected = ["The apple tree", "Accent", "Forest", "Anna", "Alone sooner", "Alone later", "Pair", "Zed"]
    by_title = ["The apple tree", "Accent", "Forest", "Anna", "Alone later", "Alone sooner", "Pair", "Zed"]
    for style in ("apa", "harvard", "chicago", "mla"):
        _, refs = printed(style, sources, "One [" + "; ".join(f"@{key}" for key in keys) + "].")
        order = sorted(expected, key=refs.index)
        wanted = by_title if style == "mla" else expected
        check(order == wanted, f"{style}: the list is out of order: {order}")
    body, refs = printed("ieee", sources, "One [@z]. Two [@e]. Again [@z].")
    check("One [1]. Two [2]. Again [1]." in body, f"IEEE numbers follow the text: {body}")
    check(refs.index("Zuse") < refs.index("Élan"), f"the IEEE list follows the numbers: {refs}")


def test_a_short_note_and_a_first_note_follow_chicago():
    entry = citations.Entry("k", {"type": "article", "author": "Rowling, J.K.", "year": "2019", "title": "Why?", "container": "Nature", "volume": "8", "pages": "200-207"})
    check(plain(citations.chicago_note(entry, "12", True)) == "J.K. Rowling, “Why?” Nature 8 (2019): 12.", f"first note: {plain(citations.chicago_note(entry, '12', True))}")
    check(plain(citations.chicago_note(entry, "12", False)) == "Rowling, “Why?” 12.", f"short note: {plain(citations.chicago_note(entry, '12', False))}")
    entry = citations.Entry("k", {"type": "article", "author": "Lee, Bo", "year": "2019", "title": "Steam", "container": "Nature", "volume": "8"})
    check(plain(citations.chicago_note(entry, "12", False)) == "Lee, “Steam,” 12.", f"the comma goes inside the marks: {plain(citations.chicago_note(entry, '12', False))}")


BIB = r"""
@article{one, author={M{\"u}ller, J{\"o}rg and {Bank of England}}, title={On {DNA} and caf{\'e}s}, journal={Nature}, year=2019, volume=8, number=3, pages={20--31}, doi={10.1/x}}
@incollection{two, author="Aron, L.", editor="Lynch, Ann and Cole, Cat", title="Inner", booktitle="Outer", publisher="Routledge", address="London", year="2019", pages="1--20"}
@book{three,
  title = {A \& B},
  translator = {Guyer, Paul},
  author = {Kant, Immanuel},
  publisher = {CUP},
  year = {1998},
  edition = {2}
}
@techreport{four, author={Ray, Ann}, title={Report}, institution={NASA}, number={TM-12}, year={2001}}
"""


def test_library_files_keep_people_accents_and_numbers():
    entries = citations.load_bibtex(BIB)
    check(set(entries) == {"one", "two", "three", "four"}, f"every entry of the file should be read: {sorted(entries)}")
    shown = {key: html.unescape(plain(citations.apa_reference(entry))) for key, entry in entries.items()}
    check(shown["one"] == "Müller, J., & Bank of England. (2019). On DNA and cafés. Nature, 8(3), 20–31. https://doi.org/10.1/x", shown["one"])
    check(shown["two"] == "Aron, L. (2019). Inner. In A. Lynch & C. Cole (Eds.), Outer (pp. 1–20). Routledge.", shown["two"])
    check(shown["three"] == "Kant, I. (1998). A & B (P. Guyer, Trans.; 2nd ed.). CUP.", shown["three"])
    check("NASA" in shown["four"] and "TM-12" in shown["four"], shown["four"])


def test_looked_up_people_keep_their_whole_name():
    for typed, wanted in {
        "Ludwig van Beethoven": "van Beethoven, Ludwig",
        "Martin Luther King Jr.": "King, Martin Luther, Jr.",
        "Simone de Beauvoir": "de Beauvoir, Simone",
        "J. R. R. Tolkien": "Tolkien, J. R. R.",
        "World Health Organization": "{World Health Organization}",
        "By Ann Smith": "Smith, Ann",
    }.items():
        shown = lookup.person(typed)
        check(shown == wanted, f"{typed!r} should become {wanted!r}, got {shown!r}")


TABLE = "\n\n:::table\ncaption: Steam and coal\n| a | b |\n|---|---|\n| 1 | 2 |\n:::\n"
REFERENCES = "\n\n# References\n\n:::bibliography\n:::\n\n:::sources\n@smith2020\ntype: book\nauthor: Smith, John\nyear: 2020\ntitle: Steam\npublisher: P\n:::\n"


def found(body, head="title: Steam and its cities", **more):
    result = checks.run(Path("t.txt"), f"{head}\n---\n\n# One\n\n{body}\n", ib=bool(more), **more)
    return [(item["line"], item["text"]) for item in result["findings"] if item["level"] != "ok"]


def test_check_never_blames_correct_writing():
    for line in (
        "Let $a$ and $b$ and $c$ be numbers, where the sum of $n$ of them is small.",
        "Duran Duran played in Baden Baden and gave her her book back.",
        "See the [the archive](https://x.org) the next day.",
        "Nous nous sommes levés tôt et vous vous êtes couchés tard.",
        "Please write your name on the form. The subject of the letter was steam. This is the answer you expect.",
    ):
        check(not found(line), f"correct writing was blamed: {found(line)}")
    for words in ("Table 1", "table 1", "Table\u00a01", "TABLE 1", "Table 1a", "Tab. 1", "le tableau 1", "الجدول ١"):
        check(not found(f"As {words} shows, steam grew.{TABLE}"), f"{words!r} mentions the table: {found(f'As {words} shows, steam grew.{TABLE}')}")
    for words in ("Tables 1 and 2", "tables 1–2", "Tables 1, 2, and 3", "Tables 1 to 3", "الجدولين ١ و٢"):
        check(not found(f"As {words} show, steam grew.{TABLE}{TABLE}"), f"{words!r} mentions both tables: {found(f'As {words} show, steam grew.{TABLE}{TABLE}')}")
    for title in ("The Name of the Rose", "Where is your data?", "Here and now", "البخار والمدن"):
        texts = [text for _, text in found("Some words.", head=f"title: {title}", task="essay")]
        check(not any("title" in text.lower() for text in texts), f"{title!r} is a title: {texts}")
    for question in ("How does your diet change your sleep?", "ما هو أثر البخار في المدن؟"):
        texts = [text for _, text in found("Some words.", head=f"title: Data\nquestion: {question}", task="science-ia")]
        check(not any("research question" in text for text in texts), f"{question!r} is a question: {texts}")


def test_check_points_at_real_slips_until_they_are_fixed():
    check(found("One line.\n\nIt was the the end.") == [(8, "Repeated word: “the the”")], f"a doubled word: {found('One line.' + chr(10) * 2 + 'It was the the end.')}")
    check(not found("One line.\n\nIt was the end."), "a fixed word should go quiet")
    shown = found(f"As Table 1 and Table 12 show.{TABLE}{TABLE}")
    check([text for _, text in shown] == ["Table 2 is never mentioned"], f"only the second table is not mentioned: {shown}")
    shown = found(f"As @smth2020 says, and [@smith2020] too.{REFERENCES}")
    check(shown == [(6, "No source for [@smth2020]")], f"a name in the text with no source behind it: {shown}")
    shown = found(f"Write to @radio about it.{REFERENCES}")
    check([text for _, text in shown] == ["Source never cited: Smith 2020"], f"a handle is not a citation, and the source has its name: {shown}")
    shown = [text for _, text in found("Your name\n\nIntroduce the topic, give the context a reader needs, and end with a clear thesis.", head="title: Essay", task="essay")]
    check(any("Starter text" in text for text in shown) and any("title" in text.lower() for text in shown), f"the starter's own words are still found: {shown}")


STEAM = "\n\n".join(f"Paragraph {number} speaks of steam and coal and the towns that grew around them." for number in range(1, 7))
PAGE = f"title: Steam and its cities\ncitations: apa\ncover: no\ncontents: no\n---\n\n# One\n\n{STEAM}{TABLE}{REFERENCES}"


def opened(app, text):
    app.essay.write_text(text, encoding="utf-8")
    app.js(f"openPath({json.dumps(str(app.essay))})")
    app.wait(f"S.source.includes({json.dumps(text.splitlines()[-3])}) && S.source.includes({json.dumps(text.split(chr(10) * 2)[2][:40])})", 20, "the test document")
    app.settled(60)


def picked(app, start, first, last):
    app.js(
        f"""(() => {{ const ed = FLOW.editor; let at = null;
        ed.state.doc.descendants((n, p) => {{ if (at === null && n.isTextblock && n.textContent.startsWith({json.dumps(start)})) at = p + 1; }});
        ed.commands.setTextSelection({{ from: at + {first}, to: at + {last} }}); ed.commands.focus(); }})()"""
    )


def left(app):
    app.js("setTimeout(() => (location.href = 'about:blank'), 0); 0")
    time.sleep(1.5)
    return app.essay.read_text(encoding="utf-8")


def test_editing_a_source_keeps_what_the_form_does_not_show(app):
    app.fresh()
    opened(app, PAGE.replace("publisher: P\n", "publisher: P\neditor: Hale, Arthur; Lindqvist, Maya\nmedium: Microfilm\nnumber: TM-12\n"))
    open_sources(app)
    press(app, "#panel .srcs-card[data-key=smith2020]")
    app.wait("!!document.querySelector('#panel .srcf-f[data-name=editor] .srcf-person')", 10, "the editors in plain sight")
    names = app.js("[...document.querySelectorAll('#panel .srcf-f[data-name=editor] input')].map((box) => box.value)")
    check(names == ["Arthur", "Hale", "Maya", "Lindqvist"], f"both editors should be in the form: {names}")
    type_into(app, "#panel input[data-name=title]", "Steam again")
    app.wait("S.source.includes('title: Steam again')", 10, "the new title")
    kept = app.js("S.source")
    for line in ("editor: Hale, Arthur; Lindqvist, Maya", "medium: Microfilm", "number: TM-12", "publisher: P"):
        check(line in kept, f"{line!r} was lost by editing the title: {kept[-400:]}")
    check(app.errors() == "[]", app.errors())


def test_a_book_takes_editors_and_an_organisation_with_and_in_its_name(app):
    app.fresh()
    open_sources(app)
    new_source(app)
    pick_type(app, "Book")
    check(app.js("document.querySelectorAll('#panel .srcf-person').length") == 1, "a new book starts with one author row")
    press(app, "#panel .srcf-open")
    time.sleep(0.5)
    click(app, "document.querySelector('#panel .srcf-f[data-name=editor] .srcf-more[data-org=\"0\"]')")
    time.sleep(0.2)
    app.browser.type("Ludwig van Beethoven")
    app.browser.key("Tab")
    app.js("document.querySelector('#panel .srcf-f[data-name=translator]').scrollIntoView({ block: 'end' })")
    click(app, "document.querySelector('#panel .srcf-f[data-name=translator] .srcf-more[data-org=\"1\"]')")
    time.sleep(0.2)
    app.browser.type("Department of Health and Social Care")
    app.wait("(() => { const box = document.activeElement.getBoundingClientRect(); return box.bottom < document.querySelector('#panel').getBoundingClientRect().bottom - 30; })()", 3, "the new row to come into view")
    type_into(app, "#panel input[data-name=title]", "Letters")
    type_into(app, "#panel input[data-name=date]", "1999")
    app.wait("/van Beethoven, L. \\(Ed.\\). \\(1999\\). Letters \\(Department of Health and Social Care, Trans.\\)/.test(document.querySelector('#panel .srcs-print').innerText)", 10, "the finished reference")
    press(app, "#panel [data-save]")
    app.wait("S.source.includes('editor: van Beethoven, Ludwig') && S.source.includes('translator: {Department of Health and Social Care}')", 10, "the new source")
    check(app.errors() == "[]", app.errors())


def test_check_opens_the_source_and_keeps_its_switch_by_its_rows(app):
    app.fresh()
    opened(app, PAGE)
    click(app, "document.querySelector('#checkBtn')")
    app.wait("[...document.querySelectorAll('#checkSheet .check-row')].some((row) => row.innerText.includes('never cited'))", 20, "the findings")
    before = app.js("document.querySelector('#checkSheet .check-mute').previousElementSibling.innerText")
    check("never mentioned" in before, f"the switch for mentions belongs under the mention rows, not under {before!r}")
    row = "[...document.querySelectorAll('#checkSheet .check-row')].find((row) => row.innerText.includes('never cited'))"
    check("Smith 2020" in app.js(f"{row}.innerText"), "the row should name the source as a reader knows it")
    click(app, row)
    app.wait("SRC.key === 'smith2020' && !!document.querySelector('#panel:not([hidden], .leaving) .srcs-one')", 10, "the source itself to open")
    check(app.errors() == "[]", app.errors())


def test_comments_typed_just_before_leaving_are_kept(app):
    app.fresh()
    opened(app, PAGE)
    picked(app, "Paragraph 3", 0, 11)
    app.js("flowNoteAdd()")
    app.wait("!!document.activeElement.closest('.note-card')", 5, "the new comment")
    write(app, "Check this", 0.01)
    text = left(app)
    check('"t":"Check this"' in text, f"the last words of a comment were lost: {[line for line in text.splitlines() if line.startswith('%%')]}")
    app.browser.go(app.url)
    app.wait("document.readyState === 'complete' && typeof openPath === 'function' && !!S.name", 20, "the app again")
    opened(app, text)
    click(app, "document.querySelector('.note-card .note-body')")
    click(app, "document.querySelector('.note-card .note-reply-box')")
    write(app, "A half reply", 0.01)
    text = left(app)
    check('"t":"A half reply"' in text, f"an answer that was not sent yet was lost: {[line for line in text.splitlines() if line.startswith('%%')]}")


def test_only_the_comment_in_use_stays_open(app):
    app.fresh()
    opened(app, PAGE)
    for number in (1, 3, 5):
        picked(app, f"Paragraph {number}", 0, 11)
        app.js("flowNoteAdd()")
        app.wait(f"document.querySelectorAll('.note-card').length === {(number + 1) // 2}", 5, "the new comment")
        time.sleep(0.3)
        write(app, "Look", 0.01)
        time.sleep(0.4)
        shown = app.js("[...document.querySelectorAll('.note-card')].map((card) => card.classList.contains('on'))")
        check(shown.count(True) == 1, f"only the new comment should be open: {shown}")
    picked(app, "Paragraph 6", 0, 0)
    app.js("(() => { let at = null; FLOW.editor.state.doc.descendants((n, p) => { if (at === null && n.type.name === 'figureBlock') at = p; }); FLOW.editor.commands.setNodeSelection(at); flowNoteAdd(); })()")
    app.wait("document.querySelector('#toast').innerText.includes('Select some text first')", 5, "a plain answer when there is no text to comment on")
    check(app.errors() == "[]", app.errors())


ENGINE_TESTS = [
    test_a_book_reads_as_its_style_guide_prints_it,
    test_edited_and_translated_books_name_the_people,
    test_names_of_every_kind_are_read_right,
    test_marks_never_double_and_titles_stay_whole,
    test_web_pages_without_author_or_date_follow_each_style,
    test_newspapers_keep_their_day_in_every_style,
    test_page_ranges_are_as_short_as_each_guide_wants,
    test_broken_dates_print_and_never_stop_the_paper,
    test_same_names_and_years_are_told_apart,
    test_a_source_right_under_another_is_still_a_source,
    test_the_list_is_in_the_order_a_reader_expects,
    test_a_short_note_and_a_first_note_follow_chicago,
    test_library_files_keep_people_accents_and_numbers,
    test_looked_up_people_keep_their_whole_name,
    test_check_never_blames_correct_writing,
    test_check_points_at_real_slips_until_they_are_fixed,
]
APP_TESTS = [
    test_editing_a_source_keeps_what_the_form_does_not_show,
    test_a_book_takes_editors_and_an_organisation_with_and_in_its_name,
    test_check_opens_the_source_and_keeps_its_switch_by_its_rows,
    test_comments_typed_just_before_leaving_are_kept,
    test_only_the_comment_in_use_stays_open,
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
