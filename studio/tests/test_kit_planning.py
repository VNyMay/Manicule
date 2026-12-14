import json
import re
import subprocess
import sys
import tempfile
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, check

from lib.kits.planning_calc import (
    CalcError,
    Money,
    amount,
    due_date,
    format_clock,
    format_date,
    loan_schedule,
    parse_clock,
    parse_date,
    parse_duration,
    parse_month,
)
from lib.parse import compile_text

HEAD = "title: T\ncover: no\ncontents: no\n---\n\nBefore.\n\n"
DUMP = """
const fs = require('fs');
const out = [];
const registerKit = (spec) => spec.kinds.forEach((k) => out.push({ kind: k.kind, group: spec.group, lines: k.template, starter: k.starter || null, hasBody: k.hasBody !== false, caption: k.caption !== false, options: (k.options || []).map((o) => o.key) }));
new Function('registerKit', fs.readFileSync('kit-planning.js', 'utf8'))(registerKit);
process.stdout.write(JSON.stringify(out));
"""

EXPECT = {
    "calendar": ["March 2027", "Spring fair", "Committee meeting"],
    "timetable": ["Open day", "Keynote", "09:30\u201311:00", "Advice clinic"],
    "agenda": ["18:30\u201319:40", "18:45", "19:10", "Close", "Sam Lee"],
    "milestones": ["Pilot opens", "Today", "15 Jan 2027"],
    "roadmap": ["Mobile app", "Q4", "Marketing"],
    "status": ["4 in all: 1 done, 1 on track, 1 at risk, 1 off track.", "Off track"],
    "minutes": [
        "Minutes of the last meeting",
        "Decision",
        "Book marshals",
        "30 Mar 2027",
        "Sam Okoro",
    ],
    "actions": ["Overdue", "1 of 3 done, 1 overdue at 1 Apr 2027."],
    "raci": ["Accountable", "Sign-off"],
    "risks": ["Very high", "L likelihood, I impact"],
    "riskmatrix": ["Likelihood", "Almost certain", "Severe", "R4"],
    "issues": ["2 of 3 still open.", "In progress"],
    "versions": ["Budget updated after review", "10 Jan 2027"],
    "decisions": ["D2", "Move the fair to June"],
    "okr": ["O1", "63%", "71%", "43%"],
    "kpi": [
        "15% on last year",
        "57% on last year",
        "2 pts on last year",
        "14% on last year",
    ],
    "budget": [
        "Total income",
        "7,200.00",
        "7,400.00",
        "Surplus",
        "3,900.00",
        "4,070.00",
        "170.00",
        "Budget (\u00a3)",
    ],
    "invoice": [
        "Invoice",
        "INV-1042",
        "14 April 2027",
        "\u00a32,190.00",
        "VAT at 20%",
        "\u00a3438.00",
        "\u00a32,628.00",
        "Bill to",
    ],
    "quotation": [
        "Quotation",
        "Valid until",
        "02-05-2027",
        "\u20ac\u00a04.731,10",
        "\u20ac\u00a0821,10",
        "24 m\u00b2",
    ],
    "receipt": ["Receipt", "Total paid", "$58.00", "Paid by"],
    "pricelist": ["\u00a335", "\u00a370\u201395", "from \u00a360", "Weekdays only"],
    "expenses": ["117.10", "84 miles at \u00a30.45", "37.80", "Expense claim"],
    "pnl": [
        "Gross profit",
        "78,000.00",
        "Operating profit",
        "28,000.00",
        "Profit before tax",
        "26,500.00",
        "Profit for the year",
        "21,500.00",
        "12,700.00",
        "(42,000.00)",
    ],
    "balancesheet": [
        "Net current assets",
        "20,000.00",
        "Net assets",
        "34,000.00",
        "29,100.00",
        "Total equity",
    ],
    "loan": [
        "668.19",
        "1,036.65",
        "16,036.65",
        "1 Dec 2028",
        "23 payments of \u00a3668.19 a month",
    ],
    "bmc": ["Key partners", "Revenue streams", "Flour mill"],
    "leancanvas": ["Unfair advantage", "Built with club secretaries"],
    "eisenhower": ["Do first", "Not urgent", "Redesign the logo"],
    "moscow": ["Must have", "Won't have", "Mobile app"],
    "persona": ["Maya Patel", "42 years old", "Frustrations"],
    "journeymap": ["First session", "Opportunities", "Loyalty discount"],
    "comparison": ["Rival B", "30 days", "partly"],
    "pricing": ["$29", "per month", "Whole company"],
    "proscons": ["Pros outweigh cons, 5 to 4.", "Car park"],
    "decisionmatrix": ["Weighted total", "19", "23", "20", "School scores highest."],
    "forcefield": ["Total 9", "Total 6", "Driving forces"],
    "scorecard": ["Learning and growth", "Monthly workshops"],
    "contact": [
        "Ana Silva",
        "Events secretary, Hilltop Running Club",
        "events@hilltop.example",
    ],
    "team": ["Treasurer", "raj@hilltop.example"],
    "jobdesc": [
        "Events coordinator",
        "Reports to",
        "30 April 2027",
        "Manage budgets and suppliers",
    ],
    "interview": ["Interview scorecard", "Score (1 to 5)", "Recommend"],
}
MARKS = {
    "milestones": ("<polygon", 5),
    "roadmap": ('rx="3"', 6),
    "riskmatrix": ("<circle", 4),
    "journeymap": ("<circle", 4),
    "forcefield": ("<polygon", 5),
    "calendar": ('class="pl-cal-d"', 31),
    "timetable": ('class="pl-tt-on"', 6),
    "interview": ("<i>", 20),
}
SEARCH = {
    "invoice": "invoice",
    "bill": "invoice",
    "quotation": "quotation",
    "estimate": "quotation",
    "receipt": "receipt",
    "minutes": "minutes",
    "agenda": "agenda",
    "budget": "budget",
    "risk register": "risks",
    "risk matrix": "riskmatrix",
    "mortgage": "loan",
    "loan": "loan",
    "rota": "timetable",
    "month calendar": "calendar",
    "okr": "okr",
    "kpi": "kpi",
    "raci": "raci",
    "business model": "bmc",
    "lean canvas": "leancanvas",
    "persona": "persona",
    "customer journey": "journeymap",
    "pros and cons": "proscons",
    "weighted": "decisionmatrix",
    "price list": "pricelist",
    "pricing": "pricing",
    "expenses": "expenses",
    "profit and loss": "pnl",
    "balance sheet": "balancesheet",
    "roadmap": "roadmap",
    "milestones": "milestones",
    "rag": "status",
    "action items": "actions",
    "issue log": "issues",
    "version history": "versions",
    "decision log": "decisions",
    "eisenhower": "eisenhower",
    "moscow": "moscow",
    "force field": "forcefield",
    "balanced scorecard": "scorecard",
    "contact card": "contact",
    "team list": "team",
    "job description": "jobdesc",
    "interview": "interview",
    "feature comparison": "comparison",
}
BAD = {
    "calendar": [
        ["month: Smarch"],
        ["month: March 2027", "---", "32: Party"],
        ["month: February 2027", "---", "28-30: Trip"],
    ],
    "timetable": [
        ["Mon 10:00-09:00: Backwards"],
        ["Monday morning: Maths"],
        ["Mon 09:00-10:00: A", "Mon 09:30-10:30: B"],
    ],
    "agenda": [
        ["start: 25:99", "---", "Welcome | 5"],
        ["start: 18:00", "---", "Welcome | soon | Chair"],
    ],
    "milestones": [
        ["sometime: Launch"],
        ["today: yesterday-ish", "---", "2027-01-01: Start"],
    ],
    "roadmap": [["Mobile app: Q5"], ["Mobile app: Q3-Q1"]],
    "status": [["Website | purple | Notes"]],
    "minutes": [],
    "actions": [
        ["as-of: soonish", "---", "Book | Raj | 1 May 2027"],
        ["Book | Raj | 1 May 2027 | banana"],
    ],
    "raci": [
        ["Design | A | R"],
        ["roles: Lead, Client", "---", "Design | A | X"],
        ["roles: Lead", "---", "Design | A | R | C"],
    ],
    "risks": [
        ["Flood | 9 | 4"],
        ["scale: 7", "---", "Flood | 2 | 2"],
        ["Flood | often | 3"],
    ],
    "riskmatrix": [["Flood | 2 | huge"]],
    "issues": [
        ["Leak | whenever | Ana"],
        ["Leak | high | Ana | 2 March 2027 | sideways"],
    ],
    "versions": [["1.0 | a | b | c | d | e"]],
    "decisions": [["12 March 2027"]],
    "okr": [["Members | 1 | 2 | 3"], ["# Grow", "Members | lots"]],
    "kpi": [["Members | 138 | many"], ["Members | 138 | 120 | sideways"]],
    "budget": [["Venue | abc"], ["Venue"], ["Venue | 1 | 2 | 3"]],
    "invoice": [
        ["Design | many | 450"],
        ["tax: 150%", "---", "Design | 1 | 450"],
        ["due: someday", "---", "Design | 1 | 450"],
        ["Design"],
        ["currency: Dollars please", "---", "Design | 1 | 450"],
    ],
    "quotation": [["valid: whenever", "---", "Design | 1 | 450"]],
    "receipt": [["Fee | 1 | 3/0"]],
    "pricelist": [["columns: 5", "---", "Cut | 35"]],
    "expenses": [
        ["2 March 2027 | Train | 46.80"],
        ["9 March 2027 | Drive | Mileage | 84"],
        ["Someday | Lunch | Meals | 10"],
    ],
    "pnl": [
        ["# Snacks", "Crisps | 10"],
        ["Sales | 100"],
        ["years: 2026, 2025, 2024", "---", "# Revenue", "Sales | 100 | 90"],
    ],
    "balancesheet": [["# Assets of mystery", "Cash | 10"]],
    "loan": [
        ["amount: 15000", "rate: 6.5"],
        ["amount: 15000", "rate: lots", "term: 3 years"],
        ["amount: 15000", "rate: 5", "term: 3 years", "frequency: daily"],
        ["amount: -5", "rate: 5", "term: 2 years"],
        ["amount: 1000", "rate: 5", "term: forever"],
    ],
    "bmc": [["Snacks: crisps"]],
    "leancanvas": [["Dreams: big"]],
    "eisenhower": [["Someday: nap"]],
    "moscow": [["Might have: chat"]],
    "persona": [["name: Maya", "photo: images/nowhere.jpg"]],
    "journeymap": [
        ["stages: A, B", "---", "Feeling: 5; 1"],
        ["stages: A", "---", "Doing: one; two"],
    ],
    "comparison": [["columns: Us, Them", "highlight: Nobody", "---", "Price | 1 | 2"]],
    "pricing": [["---", "Price | 9 | 29"]],
    "proscons": [["Nice view | 3"], ["+ Nice view | lots"]],
    "decisionmatrix": [
        ["Cost | 1 | 2 | 3"],
        ["options: A, B", "---", "Cost | 1 | 2"],
        ["options: A, B", "scale: 5", "---", "Cost | 1 | 9 | 2"],
    ],
    "forcefield": [["+ Morale | 9"], ["Morale | 3"]],
    "scorecard": [["Grow | Revenue | 10% | Shop | Extra"]],
    "contact": [["name: Ana", "---", "Phone me"]],
    "team": [["columns: 7", "---", "Ana | Chair"]],
    "jobdesc": [],
    "interview": [
        ["scale: 5", "---", "Teamwork | 1 | 9"],
        ["scale: 12", "---", "Teamwork | 1"],
    ],
}
WARNED = {
    "raci": [["roles: Lead, Client", "---", "Design | A | A"]],
    "balancesheet": [["# Current assets", "Cash | 100", "# Equity", "Capital | 90"]],
}


def templates():
    done = subprocess.run(
        ["node", "-e", DUMP],
        cwd=ROOT / "studio",
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(done.stdout)


def build(lines, folder):
    path = Path(folder) / "a.txt"
    src = HEAD + "\n".join(lines) + "\n\nAfter.\n"
    path.write_text(src, encoding="utf-8")
    _, _, body, _, report = compile_text(path, src)
    return body, report


def block(kind, lines):
    return [f":::{kind}", *lines, ":::"]


def plain(body):
    return re.sub(
        r"[ \t\r\n]+",
        " ",
        re.sub(r"<[^>]+>", " ", body.replace("&#x27;", "'").replace("&amp;", "&")),
    )


def test_amounts_and_money_formats():
    check(amount("1,234.56") == Decimal("1234.56"), "English grouping")
    check(amount("1.234,56", "de") == Decimal("1234.56"), "German grouping")
    check(
        amount("1.234", "de") == Decimal("1234"),
        "a German dot with three digits groups thousands",
    )
    check(
        amount("1.234", "en") == Decimal("1.234"), "an English dot is a decimal point"
    )
    check(
        amount("12.50", "de") == Decimal("12.50"),
        "a dot with two digits is a decimal point anywhere",
    )
    check(
        amount("1 234,56", "fr") == Decimal("1234.56"), "French spaces group thousands"
    )
    check(amount("(500)") == Decimal("-500"), "brackets mean minus")
    check(amount("4 x 85") == Decimal("340"), "times")
    check(amount("1200 + 300 - 50") == Decimal("1450"), "plus and minus")
    check(amount("(2 + 3) * 4") == Decimal("20"), "brackets in a sum")
    check(amount("10% * 200") == Decimal("20"), "percent")
    check(amount("2.5k") == Decimal("2500"), "thousands suffix")
    check(amount("\u00a31,200") == Decimal("1200"), "currency signs are ignored")
    check(amount("\u221250") == Decimal("-50"), "a typographic minus")
    for bad in ("1200 1350", "3/0", "abc", "2 +", "__import__('os')"):
        try:
            amount(bad)
        except CalcError:
            continue
        raise AssertionError(f"'{bad}' should not be read as an amount")
    m = Decimal("1234.5")
    cases = [
        (Money("GBP", "en")(m), "\u00a31,234.50"),
        (Money("EUR", "de")(m), "1.234,50\u00a0\u20ac"),
        (Money("EUR", "fr")(m), "1\u202f234,50\u00a0\u20ac"),
        (Money("EUR", "nl")(m), "\u20ac\u00a01.234,50"),
        (Money("CHF", "de-ch")(m), "CHF\u00a01\u2019234.50"),
        (Money("JPY", "ja")(m), "\u00a51,235"),
        (Money("INR", "en-in")(Decimal("12345678")), "\u20b91,23,45,678.00"),
        (Money("EUR", "es")(Decimal("1234")), "1234,00\u00a0\u20ac"),
        (Money("EGP", "en")(Decimal("99")), "EGP\u00a099.00"),
        (Money("KWD", "en")(Decimal("1.2345")), "KWD\u00a01.235"),
        (Money("USD", "en")(Decimal("-3")), "\u2212$3.00"),
        (Money("USD", "en")(Decimal("-3"), brackets=True), "($3.00)"),
        (Money("", "en").plain(Decimal("2.675")), "2.68"),
        (Money("EUR", "en").span(Decimal(70), Decimal(95), 0), "\u20ac70\u201395"),
        (
            Money("EUR", "fr").span(Decimal(70), Decimal(95), 0),
            "70\u201395\u00a0\u20ac",
        ),
    ]
    for got, want in cases:
        check(got == want, f"money format: got {got!r}, want {want!r}")


def test_dates_times_and_loans():
    check(parse_date("15 Jan 2027") == date(2027, 1, 15), "day month year")
    check(parse_date("January 15, 2027") == date(2027, 1, 15), "month day year")
    check(parse_date("03/04/2027") == date(2027, 4, 3), "day first outside the US")
    check(
        parse_date("03/04/2027", "en-us") == date(2027, 3, 4), "month first in the US"
    )
    check(parse_date("31 February 2027") is None, "an impossible date")
    check(
        parse_month("2027-03") == (2027, 3) and parse_month("March 2027") == (2027, 3),
        "months",
    )
    check(due_date("30 days", date(2027, 3, 15)) == date(2027, 4, 14), "30 days later")
    check(
        format_date(date(2027, 3, 5), "en", True) == "5 March 2027", "long English date"
    )
    check(format_date(date(2027, 3, 5), "en-us") == "Mar 5, 2027", "US date")
    check(format_date(date(2027, 3, 5), "de") == "05.03.2027", "German date")
    check(
        parse_clock("2:30pm") == 870
        and parse_clock("14.30") == 870
        and parse_clock("9") is None,
        "clock times",
    )
    check(
        format_clock(870, True) == "2:30\u2009pm" and format_clock(540) == "09:00",
        "clock formats",
    )
    check(
        parse_duration("1h 30") == 90
        and parse_duration("90m") == 90
        and parse_duration("1:15") == 75,
        "durations",
    )
    payment, rows = loan_schedule(Decimal(10000), Decimal(5), 12)
    check(
        payment == Decimal("856.07"),
        f"10,000 at 5% over a year is 856.07 a month, not {payment}",
    )
    check(
        sum(r["principal"] for r in rows) == Decimal(10000)
        and rows[-1]["balance"] == 0,
        "the loan is paid off exactly",
    )
    check(sum(r["interest"] for r in rows) == Decimal("272.89"), "total interest")
    payment, rows = loan_schedule(Decimal(1200), Decimal(0), 12)
    check(
        payment == Decimal(100) and all(r["interest"] == 0 for r in rows),
        "an interest-free loan",
    )
    payment, rows = loan_schedule(Decimal(250000), Decimal("4.2"), 300)
    check(
        payment == Decimal("1347.36") and rows[-1]["balance"] == 0 and len(rows) == 300,
        f"a 25-year mortgage: {payment}",
    )


def test_every_block_builds_and_prints_its_figures():
    found = templates()
    kinds = [t["kind"] for t in found]
    check(
        len(kinds) >= 40 and set(EXPECT) <= set(kinds),
        f"every planning block is registered: {sorted(set(EXPECT) - set(kinds))}",
    )
    with tempfile.TemporaryDirectory() as folder:
        for item in found:
            body, report = build(item["lines"], folder)
            check(
                not report.errors and not report.warnings,
                f"{item['kind']} example should build cleanly: {report.errors + report.warnings}",
            )
            shown = plain(body)
            for text in EXPECT[item["kind"]]:
                check(
                    text in shown,
                    f"{item['kind']} should print {text!r}: {shown[:900]}",
                )
            if item["kind"] in MARKS:
                mark, count = MARKS[item["kind"]]
                check(
                    body.count(mark) >= count,
                    f"{item['kind']} should draw {count} x {mark}, drew {body.count(mark)}",
                )


def test_examples_print_in_the_pdf():
    found = templates()
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        lines = ["title: Planning", "cover: no", "contents: no", "---", "", "# All", ""]
        for item in found:
            lines += item["lines"] + [""]
        (folder / "all.txt").write_text("\n".join(lines), encoding="utf-8")
        done = subprocess.run(
            [
                sys.executable,
                str(ROOT / "engine" / "build.py"),
                str(folder / "all.txt"),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=600,
        )
        check(done.returncode == 0, f"the PDF should build: {done.stderr[-600:]}")
        import pymupdf

        pdf = pymupdf.open(next(folder.glob("*.pdf")))
        text = " ".join(page.get_text() for page in pdf)
        text = re.sub(r"\s+", " ", text)
        pdf.close()
        for words in (
            "\u00a32,628.00",
            "Profit for the year",
            "Net assets",
            "Surplus",
            "Weighted total",
            "Pros outweigh cons",
            "Total 9",
            "Likelihood",
            "Spring fair",
            "19:40",
            "Overdue",
            "Very high",
            "Customer segments",
            "Do first",
            "Must have",
            "Maya Patel",
            "Recommend",
            "Payment",
        ):
            check(words in text, f"the PDF should contain {words!r}")


def test_empty_blocks_print_nothing_and_report_nothing():
    with tempfile.TemporaryDirectory() as folder:
        for item in templates():
            body, report = build(block(item["kind"], []), folder)
            check(
                not report.errors and not report.warnings,
                f"an empty {item['kind']} should not be a problem: {report.errors}",
            )
            check(
                "pl-" not in body.split("Before.")[1].split("After.")[0],
                f"an empty {item['kind']} should print nothing",
            )


def test_bad_input_gives_plain_problems_not_crashes():
    with tempfile.TemporaryDirectory() as folder:
        for kind, cases in BAD.items():
            for lines in cases:
                body, report = build(block(kind, lines), folder)
                problems = report.errors + report.warnings
                check(problems, f"{kind} {lines} should report a problem")
                words = " ".join(str(p) for p in problems)
                check(
                    "could not be made" not in words and "Traceback" not in words,
                    f"{kind} {lines} crashed: {words}",
                )
        for kind, cases in WARNED.items():
            for lines in cases:
                _, report = build(block(kind, lines), folder)
                check(
                    report.warnings and not report.errors,
                    f"{kind} {lines} should warn: {report.errors} {report.warnings}",
                )


def test_computed_figures_follow_the_input():
    with tempfile.TemporaryDirectory() as folder:
        body, _ = build(
            block(
                "invoice",
                [
                    "currency: EUR",
                    "locale: de",
                    "tax: 19%",
                    "paid: 100",
                    "---",
                    "Beratung | 3 | 120",
                    "Fahrt | 1 | 45,50 | 7",
                ],
            ),
            folder,
        )
        shown = plain(body)
        for text in (
            "405,50\u00a0\u20ac",
            "68,40\u00a0\u20ac",
            "3,19\u00a0\u20ac",
            "477,09\u00a0\u20ac",
            "377,09\u00a0\u20ac",
            "Amount due",
        ):
            check(
                text in shown,
                f"invoice with two tax rates should print {text!r}: {shown}",
            )
        body, _ = build(
            block(
                "agenda",
                [
                    "start: 6:30pm",
                    "clock: 12",
                    "---",
                    "Welcome | 5",
                    "Talk | 1h 30 | Dr Lee",
                    "Lunch | 45",
                    "Panel | 25",
                ],
            ),
            folder,
        )
        shown = plain(body)
        for text in (
            "6:30\u2009pm",
            "6:35\u2009pm",
            "8:05\u2009pm",
            "8:50\u2009pm",
            "9:15\u2009pm",
        ):
            check(text in shown, f"agenda times should run on: {text!r} in {shown}")
        body, _ = build(
            block("budget", ["---", "Rent | 1200 | 1250", "Food | 300 | 280"]), folder
        )
        shown = plain(body)
        check(
            "1,500.00" in shown
            and "1,530.00" in shown
            and "30.00 A" in shown
            and "Surplus" not in shown,
            f"a cost-only budget totals its lines: {shown}",
        )
        body, _ = build(
            block(
                "interview",
                [
                    "candidate: Jo",
                    "---",
                    "Communication | 2 | 4",
                    "Planning | 2 | 5",
                    "Teamwork | 1 | 3",
                    "Sector | 1 | 2",
                ],
            ),
            folder,
        )
        check("23 of 30 (77%)" in plain(body), f"interview totals: {plain(body)}")
        body, _ = build(
            block(
                "risks",
                ["sort: yes", "---", "Small | 1 | 1", "Big | 5 | 5", "Mid | 3 | 3"],
            ),
            folder,
        )
        order = [m for m in re.findall(r">(R\d)</td>", body)]
        check(
            order == ["R2", "R3", "R1"],
            f"risks sorted by score keep their numbers: {order}",
        )
        body, report = build(
            block(
                "loan",
                [
                    "amount: 2400",
                    "rate: 0",
                    "term: 1 year",
                    "frequency: quarterly",
                    "start: January 2027",
                ],
            ),
            folder,
        )
        shown = plain(body)
        check(
            not report.errors and "600.00" in shown and "1 Oct 2027" in shown,
            f"quarterly payments are three months apart: {shown}",
        )
        body, _ = build(
            block(
                "pnl", ["---", "# Revenue", "Sales | 1000", "# Expenses", "Rent | 1500"]
            ),
            folder,
        )
        check(
            "Net loss" in plain(body) and "(500.00)" in plain(body),
            f"a loss is named and bracketed: {plain(body)}",
        )
        body, _ = build(
            block("timetable", ["---", "Wed 09:00-10:00: B", "Mon 09:00-11:00: A"]),
            folder,
        )
        check(
            body.index(">Mon<") < body.index(">Wed<") and 'rowspan="2"' in body,
            "days sort Monday first and a two-hour session spans two rows",
        )
        body, _ = build(
            block("calendar", ["month: February 2027", "start: sunday"]), folder
        )
        check(
            body.count('class="pl-cal-d"') == 28
            and body.index(">Sun<") < body.index(">Mon<"),
            "February 2027 has 28 days and can start on Sunday",
        )


def find_kind(app, kind):
    return app.js(f"TEMPLATES.find((t) => t.kind === {json.dumps(kind)} && t.lines)")


def test_offered_in_insert_and_found_by_words(app):
    app.fresh()
    app.settled(60)
    found = app.js(
        "((cases) => Object.entries(cases).map(([word, kind]) => [word, kind, insertFind(insertItems(), word, 8).map((item) => item.kind || item.id)]))(%s)"
        % json.dumps(SEARCH)
    )
    missing = [
        f"{word} -> {kind}: {hits}" for word, kind, hits in found if kind not in hits
    ]
    check(
        not missing,
        "Insert search should find each block by the words people type:\n"
        + "\n".join(missing),
    )
    listed = app.js(
        "insertItems().filter((item) => ['Planning', 'Money', 'People'].includes(item.group)).length"
    )
    check(
        listed >= 29,
        f"the Planning, Money and People groups should be offered: {listed}",
    )
    previews = [
        kind
        for kind in EXPECT
        if not (ROOT / "studio" / "previews" / f"{kind}.webp").is_file()
    ]
    check(not previews, f"every block needs a preview image: {previews}")
    helpless = app.js(
        "((kinds) => kinds.filter((k) => !HELP[k] || HELP[k].length !== 2))(%s)"
        % json.dumps(list(EXPECT))
    )
    check(not helpless, f"every block needs help text: {helpless}")


def test_panels_round_trip_and_never_show_only_raw_text(app):
    app.fresh()
    app.settled(60)
    result = app.js("""((kinds) => {
      const bad = [];
      const normal = (lines) => lines.map((line) => line.replace(/\\s+/g, ' ').trim()).filter(Boolean).join('|');
      kinds.forEach((kind) => {
        const template = TEMPLATES.find((t) => t.kind === kind && t.lines);
        const model = parseBlock(kind, template.lines);
        const back = serializeBlock(model);
        if (normal(back) !== normal(template.lines)) bad.push(`${kind}: block text changed: ${back.join(' / ')}`);
        if (rowSpec(kind)) {
          const items = rowItems(kind, model.body);
          if (!items) { bad.push(`${kind}: the rows editor cannot read the example`); return; }
          const raw = items.filter((item) => item.type === 'raw');
          if (raw.length) bad.push(`${kind}: rows kept as raw text ${raw.map((r) => r.text).join(' / ')}`);
          if (normal(rowLines(kind, items)) !== normal(model.body)) bad.push(`${kind}: rows changed the text: ${rowLines(kind, items).join(' / ')}`);
        }
        S.panel = { range: { id: `t-${kind}`, start: 1, end: template.lines.length, kind, uid: 'probe' }, model };
        try { renderPanel(); } catch (error) { bad.push(`${kind}: ${error.message}`); return; }
        const panel = document.querySelector('#panel');
        const hasBody = template.lines.includes('---') || model.body.length;
        if (hasBody && !panel.querySelector('.rw .rw-row:not(.rw-labels)')) bad.push(`${kind}: no row editor`);
        if (hasBody && panel.querySelector('.rw-sec textarea, .sec > textarea') && !panel.querySelector('.rw')) bad.push(`${kind}: only raw text`);
      });
      S.panel = null;
      closePanel();
      return bad;
    })(%s)""" % json.dumps(list(EXPECT)))
    check(
        not result,
        "planning panels should round-trip and show real rows:\n" + "\n".join(result),
    )


def test_inserting_a_block_starts_empty_and_fills_from_the_panel(app):
    app.fresh()
    app.settled(60)
    for kind in ("invoice", "minutes", "budget"):
        app.caret_to_paragraph("Newcomen")
        app.js(
            f"flowInsertTemplate(TEMPLATES.find((t) => t.id === {json.dumps(kind)})); 0"
        )
        app.wait(f"S.source.includes(':::{kind}')", 10, f"the {kind} block in the text")
        app.settled(60)
        check(
            not app.js("(S.errors || []).length"),
            f"a new {kind} is not an error: {app.js('S.errors')}",
        )
        added = re.search(rf"^:::{kind}\n(.*?)^:::$", app.js("S.source"), re.M | re.S)
        check(
            added and not re.sub(r"(?m)^id: .*$", "", added.group(1)).strip(),
            f"a new {kind} should start empty: {added.group(0) if added else None}",
        )
        if kind != "budget":
            app.js("closePanel && closePanel(); closeSheet && closeSheet(); 0")
            time.sleep(0.3)
    app.wait(
        "!!S.panel && S.panel.range.kind === 'budget' && !!document.querySelector('#panel .rw')",
        10,
        "the new budget's panel with its rows",
    )
    app.js(
        "(() => { const add = [...document.querySelectorAll('#panel .rw-foot button')].find((b) => b.textContent.trim() === 'Line'); add.click(); })()"
    )
    time.sleep(0.4)
    app.js(
        "(() => { const row = [...document.querySelectorAll('#panel .rw-row:not(.rw-labels)')].pop(); const inputs = row.querySelectorAll('input'); const put = (el, v) => { el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); }; put(inputs[0], 'Venue'); put(inputs[1], '1200'); put(inputs[2], '1350'); })()"
    )
    app.wait(
        "/:::budget\\n((id: [\\w-]+\\n)?---\\n)?Venue \\| 1200 \\| 1350\\n:::/.test(S.source)",
        10,
        "the typed budget line in the text",
    )
    app.settled(60)
    check(
        not app.js("(S.errors || []).length"),
        f"the filled budget builds: {app.js('S.errors')}",
    )


ENGINE = [
    test_amounts_and_money_formats,
    test_dates_times_and_loans,
    test_every_block_builds_and_prints_its_figures,
    test_examples_print_in_the_pdf,
    test_empty_blocks_print_nothing_and_report_nothing,
    test_bad_input_gives_plain_problems_not_crashes,
    test_computed_figures_follow_the_input,
]
BROWSER = [
    test_offered_in_insert_and_found_by_words,
    test_panels_round_trip_and_never_show_only_raw_text,
    test_inserting_a_block_starts_empty_and_fills_from_the_panel,
]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    wanted = sys.argv[1:]
    chosen = lambda test: not wanted or any(word in test.__name__ for word in wanted)
    passed, failed = 0, 0

    def run(test, *args):
        nonlocal passed, failed
        started = time.time()
        name = test.__name__[5:]
        try:
            test(*args)
            passed += 1
            print(f"  pass  {name}  ({time.time() - started:.1f}s)")
        except AssertionError as error:
            failed += 1
            print(f"  FAIL  {name}  {error}")

    for test in filter(chosen, ENGINE):
        run(test)
    browser = list(filter(chosen, BROWSER))
    if browser:
        app = App()
        try:
            for test in browser:
                run(test, app)
        finally:
            app.close()
    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
