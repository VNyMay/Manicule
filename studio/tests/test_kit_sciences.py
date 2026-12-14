import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, check

HEAD = "title: Sciences\ncover: no\ncontents: no\n---\n\nBefore.\n\n"
KINDS = """
const fs = require('fs');
const kinds = [];
global.HELP = {};
global.GUIDE = {};
global.registerKit = (spec) => spec.kinds.forEach((k) => kinds.push({ kind: k.kind, group: spec.group, label: k.label, lines: k.template, words: k.words }));
eval(fs.readFileSync('kit-sciences.js', 'utf8'));
process.stdout.write(JSON.stringify({ kinds, help: Object.keys(HELP), guide: Object.keys(GUIDE) }));
"""
EXPECT = {
    "periodictable": ["Og", "[294]", "relative atomic mass", "Lanthanoids"],
    "element": ["Iron", "55.845", "Nickel"],
    "electrons": ["1s2 2s2 2p6 3s1", "(2, 8, 1)"],
    "phscale": ["Lemon juice (2.2)", "neutral"],
    "spectrum": ["CH3CO+", "Relative abundance"],
    "boltzmann": ["300 K", "400 K", "Kinetic energy"],
    "heatingcurve": ["solid + liquid", "liquid + gas", "Time / s"],
    "chromatogram": ["0.26", "0.70", "solvent front"],
    "reactionscheme": ["ethanol", "ethanal", "ethanoic acid", "reflux"],
    "dilution": ["45", "1.6"],
    "hazards": ["flammable", "corrosive"],
    "raydiagram": ["v = 16.7 cm", "real, inverted, diminished"],
    "refraction": ["25.4°", "glass, n = 1.50"],
    "motiongraphs": ["Velocity / m s", "Time / s"],
    "fieldlines": [],
    "standingwave": ["λ = 2L / 3 = 0.8 m", "f = v / λ = 300 Hz"],
    "emspectrum": ["microwaves", "visible light", "frequency / Hz"],
    "energylevels": ["656 nm", "486 nm", "122 nm"],
    "energyflow": ["efficiency = 10 / 100 = 10%"],
    "halflife": ["half-life = 5730 years", "400"],
    "decaychain": ["Th", "Pa", "230"],
    "constants": ["Planck constant", "6.62607015"],
    "siunits": ["micro", "μ"],
    "uncertainty": ["2.50", "± 0.14", "5.4%"],
    "cladogram": ["four limbs", "Lizard"],
    "codons": ["Met (start)", "Stop", "Trp"],
    "protein": ["Met", "Pro", "Val", "Arg", "Stop"],
    "cellcycle": ["S (DNA replication)", "24 h"],
    "krebs": ["α-ketoglutarate (5C)", "FADH₂", "acetyl-CoA (2C)"],
    "calvin": ["RuBP (5C)", "rubisco"],
    "dichotomouskey": ["go to 2", "Earthworm"],
    "enzyme": ["optimum 37 °C", "enzyme denatures"],
    "popgrowth": ["carrying capacity K = 1000"],
    "gel": ["Ladder", "1500", "Suspect 2"],
    "earthlayers": ["outer core", "2890–5150 km"],
    "planets": ["Jupiter", "142 984", "NASA Planetary Fact Sheet"],
    "variables": ["Independent", "Controlled"],
    "results": ["Trial 3", "45.34", "0.61"],
    "riskassessment": ["Precaution", "Ethanol"],
}
BAD = {
    "electrons": ":::electrons\nelement: Xy\n:::",
    "raydiagram": ":::raydiagram\nfocal: zero\n:::",
    "refraction": ":::refraction\nn1: 0.5\n:::",
    "standingwave": ":::standingwave\ntype: closed pipe\nharmonic: 2\n:::",
    "decaychain": ":::decaychain\nstart: Q-12\n---\nalpha\n:::",
    "spectrum": ":::spectrum\ntype: ir\n---\n5200: strong O-H\n:::",
    "energyflow": ":::energyflow\ninput: 100 J\n---\nLight: 20 J useful\nHeat: 70 J wasted\n:::",
    "uncertainty": ":::uncertainty\nresult: x = m / q\n---\nm = 2.0 ± 0.1 g\n:::",
    "chromatogram": ":::chromatogram\nfront: 5 cm\n---\nA: 6.2\n:::",
    "dichotomouskey": ":::dichotomouskey\n---\n1a Wings -> 4\n1b No wings -> Ant\n:::",
    "phscale": ":::phscale\n---\nAcid: twenty\n:::",
    "periodictable": ":::periodictable\nhighlight: Zz\n:::",
    "protein": ":::protein\ndna: TAXG\n:::",
    "dilution": ":::dilution\nstock: 1 mol dm^-3\n---\n2.5\n:::",
    "hazards": ":::hazards\nshow: sparkly\n:::",
    "results": ":::results\n---\nnothing here\n:::",
    "gel": ":::gel\n---\nLane without colon\n:::",
    "enzyme": ":::enzyme\nagainst: ph\noptimum: 20\n:::",
    "reactionscheme": ":::reactionscheme\n---\n-> heat\nCCO\n:::",
}


def kit_kinds():
    out = subprocess.run(["node", "-e", KINDS], cwd=ROOT / "studio", capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(out.stdout)


def compile_block(lines, folder):
    from lib.parse import compile_text

    path = Path(folder) / "a.txt"
    source = HEAD + "\n".join(lines) + "\n\nAfter.\n"
    path.write_text(source, encoding="utf-8")
    _, _, body, _, report = compile_text(path, source)
    return body, report


def plain(body):
    text = re.sub(r"<[^>]+>", "", body)
    return re.sub(r"\s+", " ", text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"))


def test_every_block_builds_and_prints_the_right_content():
    data = kit_kinds()
    kinds = {item["kind"]: item for item in data["kinds"]}
    check(len(kinds) >= 30, f"the kit should offer at least 30 blocks: {len(kinds)}")
    check(set(kinds) == set(EXPECT), f"every block needs a content check: {sorted(set(kinds) ^ set(EXPECT))}")
    check(set(data["help"]) >= set(kinds) and set(data["guide"]) >= set(kinds), "every block needs help and a guide entry")
    for kind in kinds:
        check((ROOT / "studio" / "previews" / f"{kind}.webp").is_file(), f"{kind} has no preview picture")
    with tempfile.TemporaryDirectory() as folder:
        for kind, item in kinds.items():
            body, report = compile_block(item["lines"], folder)
            check(not report.errors and not report.warnings, f"{kind} example should build cleanly: {report.errors + report.warnings}")
            shown = plain(body)
            for want in EXPECT[kind]:
                check(want in shown, f"{kind} should print {want!r}: {shown[:400]}")
            if kind == "fieldlines":
                check(body.count("<path") >= 12, f"field lines should draw a line per seed: {body.count('<path')}")
            if kind == "reactionscheme":
                check(body.count("<!--@SVG:") == 3, "a scheme of three molecules should draw three structures")


def test_new_blocks_start_empty_and_never_error():
    from lib.parse import compile_text

    data = kit_kinds()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "a.txt"
        for item in data["kinds"]:
            source = HEAD + f":::{item['kind']}\n:::\n\nAfter.\n"
            path.write_text(source, encoding="utf-8")
            _, _, body, _, report = compile_text(path, source)
            check(not report.errors, f"a new empty {item['kind']} should not be an error: {report.errors}")


def test_bad_options_give_plain_problems_not_crashes():
    with tempfile.TemporaryDirectory() as folder:
        for kind, source in BAD.items():
            try:
                _, report = compile_block(source.split("\n"), folder)
            except Exception as error:
                raise AssertionError(f"{kind} crashed on bad input: {type(error).__name__}: {error}")
            problems = report.errors + report.warnings
            check(problems, f"{kind} should report a problem for bad input")
            check(all(not re.search(r"Traceback|Error\b|None\b", p) for p in problems), f"{kind} problems should be plain words: {problems}")


def test_science_values_are_correct():
    from lib.kits import sciences_bio, sciences_data, sciences_phys

    config = sciences_data.config_text
    check(config(sciences_data.configuration(29)) == "1s^{2} 2s^{2} 2p^{6} 3s^{2} 3p^{6} 3d^{10} 4s^{1}", "copper is an exception: 3d10 4s1")
    check(config(sciences_data.configuration(24), short=True) == "[Ar] 3d^{5} 4s^{1}", "chromium is an exception: 3d5 4s1")
    check(config(sciences_data.configuration(26, 3), short=True) == "[Ar] 3d^{5}", "Fe3+ loses its 4s electrons first")
    check(config(sciences_data.configuration(17, -1), short=True) == "[Ne] 3s^{2} 3p^{6}", "Cl- fills the 3p subshell")
    check(sciences_data.shells(sciences_data.configuration(20)) == [2, 8, 8, 2], "calcium is 2, 8, 8, 2")
    masses = {e["symbol"]: e["mass"] for e in sciences_data.ELEMENTS}
    check(len(sciences_data.ELEMENTS) == 118 and masses["C"] == "12.011" and masses["Cl"] == "35.45" and masses["U"] == "238.03", "IUPAC masses")
    check([e["z"] for e in sciences_data.ELEMENTS] == list(range(1, 119)), "elements are numbered 1 to 118 in order")
    check(sciences_bio.amino("AUG") == "M" and sciences_bio.amino("UGG") == "W" and sciences_bio.amino("UAA") == "*" and sciences_bio.amino("GCU") == "A", "genetic code")
    check(sum(sciences_bio.amino(a + b + c) == "*" for a in "UCAG" for b in "UCAG" for c in "UCAG") == 3, "three stop codons")
    check(len({sciences_bio.amino(a + b + c) for a in "UCAG" for b in "UCAG" for c in "UCAG"}) == 21, "twenty amino acids and stop")
    lam = sciences_phys.HC / (13.598 * (1 / 4 - 1 / 9))
    check(abs(lam - 656.5) < 0.5, f"the hydrogen alpha line is 656 nm: {lam}")
    value, error = sciences_phys.round_pair(2.5, 0.135)
    check((value, error) == ("2.50", "0.14"), f"uncertainties starting with 1 keep two figures: {value} ± {error}")


def test_pdf_holds_the_worked_values():
    import pymupdf

    data = kit_kinds()
    pick = {"raydiagram", "energyflow", "uncertainty", "results", "chromatogram", "periodictable", "reactionscheme"}
    lines = []
    for item in data["kinds"]:
        if item["kind"] in pick:
            lines += item["lines"] + [""]
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "s.txt"
        source.write_text(HEAD + "\n".join(lines) + "\n", encoding="utf-8")
        done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(source), str(Path(folder) / "s.pdf")], capture_output=True, text=True, encoding="utf-8", timeout=300)
        check(done.returncode == 0, f"the PDF should build: {done.stdout[-600:]}{done.stderr[-600:]}")
        check("ERROR" not in done.stdout, f"no problems: {done.stdout[-600:]}")
        text = " ".join(page.get_text() for page in pymupdf.open(Path(folder) / "s.pdf"))
        for want in ["real, inverted, diminished", "efficiency = 10 / 100 = 10%", "45.34", "0.26", "Og", "ethanoic acid", "2.50"]:
            check(want in text, f"the PDF should contain {want!r}")


def test_insert_offers_the_blocks_and_finds_them_by_words(app):
    app.fresh()
    app.settled(60)
    data = kit_kinds()
    listed = app.js("insertItems().map((i) => i.id)")
    missing = [item["kind"] for item in data["kinds"] if item["kind"] not in listed]
    check(not missing, f"every sciences block should be in Insert: {missing}")
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(0.8)
    searches = {"periodic": "Periodic table", "lens": "Ray diagram", "snell": "Refraction", "nmr": "Spectrum", "codon": "Genetic code", "krebs": "Krebs cycle", "half-life": "Half-life curve", "risk": "Risk assessment", "ghs": "Hazard symbols", "phylogenetic": "Cladogram", "electrophoresis": "Gel electrophoresis", "suvat": "Motion graphs", "rf value": "Chromatogram", "bohr": "Electron arrangement"}
    for term, label in searches.items():
        found = app.js("""((term) => { const s = document.querySelector('#palette .palette-search'); s.value = term; s.dispatchEvent(new Event('input')); const rows = [...document.querySelectorAll('#palette .ins-results .ins-row, #palette .palette-grid button')].filter((b) => !b.hidden && b.offsetParent).map((b) => b.title || b.textContent.trim()); s.value = ''; s.dispatchEvent(new Event('input')); return rows.slice(0, 8); })(%s)""" % json.dumps(term))
        check(any(label in row for row in found), f"searching {term!r} should find {label}: {found}")
    app.js("conceal(document.getElementById('palette')); 0")


def test_panels_round_trip_the_source(app):
    app.fresh()
    app.settled(60)
    data = kit_kinds()
    result = app.js(
        """((kinds) => {
      const bad = [];
      kinds.forEach(({ kind, lines }) => {
        const model = parseBlock(kind, lines);
        S.panel = { range: { id: `t-${kind}`, start: 1, end: lines.length, kind, uid: 'probe' }, model };
        try { renderPanel(); } catch (error) { bad.push(`${kind}: ${error.message}`); return; }
        const panel = document.querySelector('#panel');
        if (panel.querySelector('.row label[title]')) bad.push(`${kind}: raw key row`);
        if (rowSpec(kind) && !panel.querySelector('.rw-sec, .rw-list, .rw-row, [class*=rw-]')) bad.push(`${kind}: rows editor missing`);
        const back = serializeBlock(model);
        const norm = (list) => list.map((l) => l.replace(/\\s+/g, ' ').trim()).filter(Boolean).join('|');
        if (norm(back) !== norm(lines)) bad.push(`${kind}: ${norm(lines)} -> ${norm(back)}`);
        if (rowSpec(kind)) {
          const items = rowItems(kind, model.body);
          if (!items) bad.push(`${kind}: rows not understood`);
          else if (norm(rowLines(kind, items)) !== norm(model.body)) bad.push(`${kind}: rows changed the content`);
        }
      });
      S.panel = null;
      closePanel();
      return bad;
    })(%s)"""
        % json.dumps([{"kind": item["kind"], "lines": item["lines"]} for item in data["kinds"]])
    )
    check(not result, f"panels should show real controls and keep the source: {result}")


def test_sources_cannot_break_out_of_the_page():
    import uuid

    from lib.science import render_music

    tune = f"X:1\nT:</script><b>{uuid.uuid4().hex}\nM:4/4\nK:C\nCDEF|GABc|"
    ok, text = render_music([tune])[0]
    check(ok and "<svg" in text, f"a tune holding </script> must still draw: {text[:300]}")


ENGINE = [
    test_sources_cannot_break_out_of_the_page,
    test_every_block_builds_and_prints_the_right_content,
    test_new_blocks_start_empty_and_never_error,
    test_bad_options_give_plain_problems_not_crashes,
    test_science_values_are_correct,
    test_pdf_holds_the_worked_values,
]
BROWSER = [test_insert_offers_the_blocks_and_finds_them_by_words, test_panels_round_trip_the_source]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    failed = 0
    for test in ENGINE:
        started = time.time()
        try:
            test()
            print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
        except AssertionError as error:
            failed += 1
            print(f"  FAIL  {test.__name__}  {error}", flush=True)
    app = App()
    try:
        for test in BROWSER:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except AssertionError as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(ENGINE) + len(BROWSER) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
