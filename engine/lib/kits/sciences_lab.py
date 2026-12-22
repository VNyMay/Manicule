import json
import math
import re
from pathlib import Path

from . import FIGURE_KEYS
from .sciences_base import choice, finish, new_canvas, start, table_out
from .svgtools import GREY, INK, Plane, clean, fmt, mix, number, split_items, text_width

GHS = json.loads(
    (Path(__file__).with_name("sciences_ghs.json")).read_text(encoding="utf-8")
)
HAZARDS = [
    ("explos", "GHS01", "explosive", ("explosive", "explosives", "explos")),
    ("flamme", "GHS02", "flammable", ("flammable", "flame", "fire")),
    (
        "rondflam",
        "GHS03",
        "oxidising",
        ("oxidising", "oxidizing", "oxidiser", "oxidizer"),
    ),
    (
        "bottle",
        "GHS04",
        "gas under pressure",
        ("gas", "compressed", "pressure", "cylinder"),
    ),
    ("acid", "GHS05", "corrosive", ("corrosive", "corrosion")),
    ("skull", "GHS06", "acute toxicity", ("toxic", "skull", "poison", "acute")),
    (
        "exclam",
        "GHS07",
        "harmful or irritant",
        ("harmful", "irritant", "exclamation", "caution"),
    ),
    (
        "silhouette",
        "GHS08",
        "serious health hazard",
        ("health", "carcinogen", "silhouette"),
    ),
    (
        "pollu",
        "GHS09",
        "hazardous to the environment",
        ("environment", "environmental", "pollutant", "aquatic"),
    ),
]
HAZARD_KEYS = FIGURE_KEYS | {"show", "codes", "labels"}


def find_hazard(text):
    key = text.strip().lower()
    for item in HAZARDS:
        if key == item[1].lower() or key in item[3] or key == item[2]:
            return item
    return None


def pictogram(canvas, kind, x, y, size):
    art = GHS[kind]
    view = [float(v) for v in art["viewBox"].split()]
    scale = size / view[2]
    canvas.add(
        f'<g transform="translate({fmt(x)} {fmt(y)}) scale({scale:.5f})">{art["body"]}</g>'
    )


def draw_hazards(doc, body, line):
    opts, rows = start(doc, body, line, HAZARD_KEYS)
    text = opts.get("show") or ", ".join(ln.text for ln in rows)
    chosen = []
    for piece in split_items(text or "", ",;"):
        item = find_hazard(piece)
        if item is None:
            doc.report.error(
                line.where,
                f"'{piece}' is not a hazard pictogram (use flammable, toxic, corrosive, harmful, oxidising, explosive, gas, health, environment)",
            )
            continue
        if item not in chosen:
            chosen.append(item)
    if not chosen:
        doc.report.error(
            line.where, "hazards needs pictograms, like 'show: flammable, corrosive'"
        )
        return
    size, gap, per_row = 70.0, 16.0, 5
    labels = opts.flag("labels", True)
    codes = opts.flag("codes", False)
    cell = 100.0
    columns = min(per_row, len(chosen))
    row_h = size + (30 if labels else 0) + (14 if codes else 0) + 12
    lines_n = math.ceil(len(chosen) / per_row)
    canvas = new_canvas(doc, columns * (cell + gap) - gap + 8, lines_n * row_h)
    for index, item in enumerate(chosen):
        row, col = divmod(index, per_row)
        in_row = min(per_row, len(chosen) - row * per_row)
        offset = (columns - in_row) * (cell + gap) / 2
        x = 4 + offset + col * (cell + gap)
        y = 4 + row * row_h
        pictogram(canvas, item[0], x + (cell - size) / 2, y, size)
        below = y + size + 10
        if labels:
            words_ = item[2].split()
            first, second = words_, []
            while text_width(" ".join(first), 10.5) > cell - 4 and len(first) > 1:
                second.insert(0, first.pop())
            for k, text in enumerate([" ".join(first), " ".join(second)]):
                if text:
                    canvas.text(x + cell / 2, below + k * 13, text, 10.5)
                    last = below + k * 13
            below = last + 14
        if codes:
            canvas.text(x + cell / 2, below, item[1], 9.5, fill="#555")
    share = min(86.0, 86.0 * canvas.width / 480)
    doc.emit_figure(opts, line, canvas.svg(), "draw", f"{share:.0f}%")
    opts.finish(HAZARD_KEYS)


RISK_KEYS = FIGURE_KEYS | {"columns", "place", "size", "style"}


def draw_riskassessment(doc, body, line):
    opts, rows = start(doc, body, line, RISK_KEYS)
    heads = split_items(opts.get("columns") or "Hazard, Risk, Precaution", ",;")
    if not 2 <= len(heads) <= 5:
        doc.report.error(line.where, "columns lists two to five headings")
        return
    out = [heads]
    for ln in rows:
        cells = [c.strip() for c in ln.text.split("|")]
        if len(cells) == 1:
            name, colon, rest = ln.text.partition(":")
            cells = [name.strip()] + (
                [c.strip() for c in rest.replace("\u061b", ";").split(";")] if colon else []
            )
        if len(cells) > len(heads):
            doc.report.error(
                ln.where,
                f"this row has {len(cells)} parts but there are {len(heads)} columns",
            )
            continue
        out.append(cells + [""] * (len(heads) - len(cells)))
    if len(out) < 2:
        doc.report.error(
            line.where,
            "riskassessment needs rows, like 'Ethanol | catches fire | keep away from flames'",
        )
        return
    table_out(doc, opts, line, out, RISK_KEYS, align=" ".join("l" for _ in heads))


VARIABLE_KEYS = FIGURE_KEYS | {
    "independent",
    "dependent",
    "controlled",
    "place",
    "size",
    "style",
}
KIND_NAMES = {
    "independent": "Independent",
    "iv": "Independent",
    "dependent": "Dependent",
    "dv": "Dependent",
    "controlled": "Controlled",
    "control": "Controlled",
    "cv": "Controlled",
    "fixed": "Controlled",
}


def draw_variables(doc, body, line):
    opts, rows = start(doc, body, line, VARIABLE_KEYS)
    entries = []
    for key, value in opts.pairs:
        if key in {"independent", "dependent", "controlled"}:
            entries.append((KIND_NAMES[key], value, None))
    for ln in rows:
        kind, colon, rest = ln.text.partition(":")
        name = KIND_NAMES.get(kind.strip().lower()) if colon else None
        if not name:
            doc.report.error(
                ln.where,
                f"start the line with independent:, dependent: or controlled: (not '{ln.text.strip()[:30]}')",
            )
            continue
        entries.append((name, rest.strip(), ln))
    if not entries:
        doc.report.error(
            line.where,
            "variables needs lines like 'independent: Temperature | water bath at 20 to 60 °C'",
        )
        return
    order = {"Independent": 0, "Dependent": 1, "Controlled": 2}
    entries.sort(key=lambda item: order[item[0]])
    out = [["Type", "Variable", "How it is changed, measured or kept the same"]]
    previous = None
    for kind, text, _ in entries:
        variable, _, how = text.partition("|")
        out.append(
            [
                ("^^" if kind == previous else f"**{kind}**"),
                variable.strip(),
                how.strip(),
            ]
        )
        previous = kind
    table_out(doc, opts, line, out, VARIABLE_KEYS, align="l l l")


RESULT_KEYS = FIGURE_KEYS | {
    "independent",
    "dependent",
    "uncertainty",
    "mean",
    "spread",
    "decimals",
    "place",
    "size",
    "style",
}


def places_of(text):
    text = clean(text)
    return len(text.split(".")[1]) if "." in text else 0


def draw_results(doc, body, line):
    opts, rows = start(doc, body, line, RESULT_KEYS)
    data = []
    for ln in rows:
        name, colon, rest = ln.text.partition(":")
        values = re.findall(r"-?\d+(?:\.\d+)?", clean(rest)) if colon else []
        if not colon or not name.strip() or not values:
            doc.report.error(
                ln.where,
                f"cannot read '{ln.text.strip()[:40]}' (write '0.10: 45.2, 44.8, 46.0')",
            )
            continue
        data.append((name.strip(), values))
    if not data:
        doc.report.error(
            line.where,
            "results needs rows, like '0.10: 45.2, 44.8, 46.0' (the value you changed, then each trial)",
        )
        return
    trials = max(len(v) for _, v in data)
    independent = (opts.get("independent") or "Independent variable").strip()
    dependent = (opts.get("dependent") or "Measurement").strip()
    unc = (opts.get("uncertainty") or "").strip()
    show_mean = opts.flag("mean", trials > 1)
    show_spread = opts.flag("spread", trials > 1)
    unit = dependent.split("/", 1)[1].strip() if "/" in dependent else ""
    places = int(
        number(opts.get("decimals") or "")
        or max(places_of(v) for _, vs in data for v in vs)
    )
    head = f"{dependent} ± {unc}" if unc else dependent
    first = [independent, head] + ["<<"] * (trials - 1)
    second = ["^^"] + (
        [f"Trial {i + 1}" for i in range(trials)] if trials > 1 else ["^^"]
    )
    if show_mean:
        first.append(f"Mean{(' / ' + unit) if unit else ''}")
        second.append("^^")
    if show_spread:
        first.append(f"± half range{(' / ' + unit) if unit else ''}")
        second.append("^^")
    out = [first, second] if trials > 1 else [first]
    for name, values in data:
        cells = values + [""] * (trials - len(values))
        numbers_ = [float(v) for v in values]
        row = [name] + cells
        if show_mean:
            row.append(f"{sum(numbers_) / len(numbers_):.{places}f}")
        if show_spread:
            row.append(f"{(max(numbers_) - min(numbers_)) / 2:.{places}f}")
        out.append(row)
    extra = [["header-rows", "2"]] if trials > 1 else []
    table_out(
        doc,
        opts,
        line,
        out,
        RESULT_KEYS,
        align=" ".join(["l"] + ["r"] * (len(out[0]) - 1)),
        extra=extra,
    )


PLANETS = [
    ("Mercury", "4 879", "0.330", "0.387", "0.241", "3.7", "167", "5 429", "4 222.6"),
    ("Venus", "12 104", "4.87", "0.723", "0.615", "8.9", "464", "5 243", "2 802.0"),
    ("Earth", "12 756", "5.97", "1.000", "1.000", "9.8", "15", "5 514", "24.0"),
    ("Mars", "6 792", "0.642", "1.524", "1.881", "3.7", "−65", "3 934", "24.7"),
    ("Jupiter", "142 984", "1 898", "5.20", "11.86", "23.1", "−110", "1 326", "9.9"),
    ("Saturn", "120 536", "568", "9.57", "29.45", "9.0", "−140", "687", "10.7"),
    ("Uranus", "51 118", "86.8", "19.17", "84.0", "8.7", "−195", "1 270", "17.2"),
    ("Neptune", "49 528", "102", "30.18", "164.8", "11.0", "−200", "1 638", "16.1"),
]
PLANET_COLUMNS = {
    "diameter": (1, "Diameter / km"),
    "mass": (2, "Mass / 10^24 kg"),
    "distance": (3, "Distance from the Sun / AU"),
    "period": (4, "Orbital period / years"),
    "gravity": (5, "Surface gravity / m s^-2"),
    "temperature": (6, "Mean temperature / °C"),
    "density": (7, "Density / kg m^-3"),
    "day": (8, "Length of day / hours"),
}
PLANET_KEYS = FIGURE_KEYS | {"show", "place", "size", "style"}


def draw_planets(doc, body, line):
    opts, _ = start(doc, body, line, PLANET_KEYS)
    wanted = re.findall(
        r"[a-z]+", (opts.get("show") or "diameter mass distance period gravity").lower()
    )
    columns = []
    for word in wanted:
        if word in PLANET_COLUMNS:
            columns.append(PLANET_COLUMNS[word])
        elif word not in {"and"}:
            doc.report.error(
                line.where, f"show can list: {', '.join(PLANET_COLUMNS)} (not '{word}')"
            )
    if not columns:
        return
    out = [["Planet"] + [title for _, title in columns]]
    for planet in PLANETS:
        out.append([planet[0]] + [planet[index] for index, _ in columns])
    if not opts.get("source"):
        opts.pairs.append(["source", "NASA Planetary Fact Sheet"])
    table_out(
        doc, opts, line, out, PLANET_KEYS, align=" ".join(["l"] + ["r"] * len(columns))
    )


LAYER_KEYS = FIGURE_KEYS | {"show"}
EARTH = [
    ("crust", 0, 35, "solid rock, thicker under continents"),
    ("upper mantle", 35, 660, "solid, partly molten near the top"),
    ("lower mantle", 660, 2890, "solid rock"),
    ("outer core", 2890, 5150, "liquid iron and nickel"),
    ("inner core", 5150, 6371, "solid iron and nickel"),
]
ATMOSPHERE = [
    (0, 15.0),
    (11, -56.5),
    (20, -56.5),
    (32, -44.5),
    (47, -2.5),
    (51, -2.5),
    (71, -58.5),
    (84.9, -86.3),
    (90, -86.3),
    (100, -78.0),
    (110, -33.0),
    (120, 87.0),
]
SPHERES = [
    ("troposphere", 0, 11),
    ("stratosphere", 11, 50),
    ("mesosphere", 50, 85),
    ("thermosphere", 85, 120),
]


def draw_earthlayers(doc, body, line):
    opts, _ = start(doc, body, line, LAYER_KEYS)
    show = choice(doc, opts, "show", ["earth", "atmosphere"], "earth", line)
    if show == "atmosphere":
        canvas = new_canvas(doc, 480, 300)
        plane = Plane(canvas, (70, 16, 440, 256), (-100, 100), (0, 120))
        left, top, right, bottom = plane.box
        for index, (name, low, high) in enumerate(SPHERES):
            y1, y2 = plane.py(high), plane.py(low)
            canvas.rect(
                left,
                y1,
                right - left,
                y2 - y1,
                mix(canvas.accent, 0.08 + 0.08 * (index % 2)),
                "none",
                0,
            )
            canvas.text(right - 6, (y1 + y2) / 2, name, 10.5, "end", weight="bold")
            if index:
                canvas.line(left, y2, right, y2, GREY, 0.7, "3 3")
                pause = {1: "tropopause", 2: "stratopause", 3: "mesopause"}[index]
                canvas.text(
                    right - 6, y2 - 6, pause, 8.5, "end", fill="#555", italic=True
                )
        canvas.rect(
            plane.px(-98),
            plane.py(35),
            plane.px(-66) - plane.px(-98),
            plane.py(15) - plane.py(35),
            mix(canvas.accent, 0.3),
            canvas.accent,
            0.8,
        )
        canvas.lines(plane.px(-82), plane.py(25), ["ozone", "layer"], 8.5, fill=INK)
        data = "M" + " L".join(
            f"{fmt(plane.px(t))},{fmt(plane.py(h))}" for h, t in ATMOSPHERE
        )
        canvas.path(data, "none", INK, 2.4)
        plane.axes(
            "",
            "",
            False,
            False,
            [-100, -50, 0, 50, 100],
            [0, 20, 40, 60, 80, 100, 120],
            size=9.5,
        )
        canvas.text((left + right) / 2, 286, "Temperature / °C", 11, italic=True)
        canvas.text(24, (top + bottom) / 2, "Altitude / km", 11, italic=True, angle=-90)
        finish(doc, opts, line, canvas, LAYER_KEYS)
        return
    canvas = new_canvas(doc, 480, 262)
    cx, cy, radius = 16.0, 250.0, 236.0
    scale = radius / 6371
    shades = [0.55, 0.12, 0.22, 0.38, 0.6]
    for index, (name, top_d, bottom_d, note) in enumerate(EARTH):
        outer = (6371 - top_d) * scale
        fill = INK if index == 0 else mix(canvas.accent, shades[index])
        canvas.path(
            f"M{fmt(cx)},{fmt(cy)} L{fmt(cx)},{fmt(cy - outer)} A{fmt(outer)},{fmt(outer)} 0 0 1 {fmt(cx + outer)},{fmt(cy)} Z",
            fill,
            "none",
            0,
        )
    canvas.path(
        f"M{fmt(cx)},{fmt(cy)} L{fmt(cx)},{fmt(cy - radius)} A{fmt(radius)},{fmt(radius)} 0 0 1 {fmt(cx + radius)},{fmt(cy)} Z",
        "none",
        INK,
        1.2,
    )
    label_x = 290.0
    ys = [26, 76, 126, 176, 226]
    for (name, top_d, bottom_d, note), y, angle in zip(EARTH, ys, (62, 52, 38, 26, 12)):
        mid_r = (
            radius - 0.6 if name == "crust" else (6371 - (top_d + bottom_d) / 2) * scale
        )
        a = math.radians(angle)
        px, py = cx + mid_r * math.cos(a), cy - mid_r * math.sin(a)
        canvas.path(
            f"M{fmt(px)},{fmt(py)} L{fmt(label_x - 10)},{fmt(y)} L{fmt(label_x - 4)},{fmt(y)}",
            "none",
            GREY,
            0.8,
        )
        canvas.circle(px, py, 2, "#fff", INK, 1)
        canvas.text(label_x, y - 6, name, 10.5, "start", weight="bold")
        canvas.text(
            label_x, y + 7, f"{top_d}–{bottom_d} km, {note}", 9, "start", fill="#555"
        )
    finish(doc, opts, line, canvas, LAYER_KEYS)
