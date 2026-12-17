import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))

PROBE = r"""
import { geoArea, geoContains, geoDistance } from 'd3-geo';
import { loadWorld } from './maps/geodata.mjs';
const places = {
  Katzrin: [35.69, 32.99], Quneitra: [35.82, 33.12], 'Majdal Shams': [35.77, 33.27],
  Tiberias: [35.53, 32.79], Safed: [35.50, 32.96], 'Tel Aviv': [34.78, 32.08], Jerusalem: [35.21, 31.77], Gaza: [34.45, 31.50], Beersheba: [34.79, 31.25],
};
const out = {};
for (const detail of ['110m', '50m', '10m']) {
  for (const palestine of [false, true]) {
    const world = loadWorld(detail, palestine);
    const owner = (name) => {
      const found = world.countries.filter((c) => c.entry && geoArea(c) < 2 * Math.PI && geoContains(c, places[name]));
      return found.map((c) => c.entry.name).join('+') || 'none';
    };
    const near = (a, b) => world.borders.coordinates.some((line) => line.some((p) => geoDistance(p, a) < 0.0006) && line.some((p) => geoDistance(p, b) < 0.0006));
    out[`${detail}${palestine ? ':ps' : ''}`] = {
      names: world.countries.map((c) => c.entry && c.entry.name).filter(Boolean),
      owners: Object.fromEntries(Object.keys(places).map((name) => [name, owner(name)])),
      golanLine: world.borders.coordinates.some((line) => line.some(([x, y]) => Math.abs(x - 35.648) < 0.01 && Math.abs(y - 32.83) < 0.03)),
      ceasefire: world.borders.coordinates.some((line) => line.some(([x, y]) => x > 35.83 && x < 35.95 && y > 32.95 && y < 33.25)),
      greenLine: world.borders.coordinates.some((line) => line.some(([x, y]) => Math.abs(x - 34.95) < 0.06 && Math.abs(y - 32.3) < 0.08)),
    };
  }
}
process.stdout.write(JSON.stringify(out));
"""


def worlds():
    done = subprocess.run(["node", "--input-type=module", "-e", PROBE], cwd=ENGINE, capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def test_golan_is_syrian_at_every_detail():
    for key, world in worlds().items():
        owners = world["owners"]
        for town in ("Katzrin", "Quneitra", "Majdal Shams"):
            assert owners[town] in ("Syria", "none"), f"{key}: {town} should be in Syria, found {owners[town]}"
        assert owners["Katzrin"] == "Syria", f"{key}: Katzrin, in the middle of the Golan, should be in Syria"
        assert world["golanLine"], f"{key}: the pre-1967 line should be drawn as the border"
        assert not world["ceasefire"], f"{key}: the old ceasefire line inside Syria should not be drawn"


def test_palestine_option_replaces_israel_everywhere():
    for key, world in worlds().items():
        if not key.endswith(":ps"):
            assert "Israel" in world["names"], f"{key}: Israel should stay without the option"
            continue
        assert "Israel" not in world["names"], f"{key}: Israel should not exist with the Palestine option"
        owners = world["owners"]
        for town in ("Tel Aviv", "Jerusalem", "Beersheba", "Tiberias", "Safed"):
            assert owners[town] in ("Palestine", "none"), f"{key}: {town} should be in Palestine, found {owners[town]}"
        assert owners["Tel Aviv"] == "Palestine" and owners["Jerusalem"] == "Palestine", f"{key}: Tel Aviv and Jerusalem should be in Palestine"
        assert owners["Katzrin"] == "Syria", f"{key}: the Golan should still be Syrian"
        assert not world["greenLine"], f"{key}: no border should be drawn inside Palestine"


def test_maps_never_show_israel():
    import pymupdf

    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "a.txt"
        path.write_text("title: Map\ncover: no\ncontents: no\n---\n\n# Map\n\n:::map\nfocus: Israel\nnames: countries\ncities: 6\n:::\n\n:::map\nfocus: Middle East\nnames: countries\n---\nshade: Country, Value\nIsrael, 5\nJordan, 3\n:::\n", encoding="utf-8")
        done = subprocess.run([sys.executable, str(ENGINE / "build.py"), str(path), str(Path(temp) / "a.pdf")], capture_output=True, text=True, encoding="utf-8", timeout=600)
        assert done.returncode == 0, done.stdout[-600:] + done.stderr[-600:]
        with pymupdf.open(Path(temp) / "a.pdf") as doc:
            words = " ".join(page.get_text() for page in doc)
        assert "Palestine" in words, "the map should name Palestine"
        assert "Israel" not in words, "no map should ever name Israel"


def main():
    failed = 0
    for test in [test_golan_is_syrian_at_every_detail, test_palestine_option_replaces_israel_everywhere, test_maps_never_show_israel]:
        try:
            test()
            print("PASS", test.__name__)
        except AssertionError as error:
            failed += 1
            print("FAIL", test.__name__, "\n    ", str(error)[:1500])
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
