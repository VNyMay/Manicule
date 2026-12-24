import re
from functools import lru_cache
from pathlib import Path

SHEETS = Path(__file__).resolve().parent.parent / "css"
PAGE_SHEETS = {"citations", "document", "layout", "quiz"}
PIECE = re.compile(r"\.([\w-]+)|:not\(\.([\w-]+)\)|:(first-child|last-child|empty)|:nth-child\((\d+)\)|(\*|^[a-z][\w-]*)")
SIDES = ("top", "right", "bottom", "left")


def names(el):
    return set((el.get("class") or "").split())


def compound(text):
    text, mark = re.subn(r"^(.*\bli)::before$", r"\1", text)
    tests, rest = [("mark", "")] if mark else [], PIECE.sub("", text)
    if rest.strip():
        return None
    for has, lacks, place, nth, tag in PIECE.findall(text):
        tests.append(("has", has) if has else ("lacks", lacks) if lacks else ("place", place) if place else ("nth", int(nth)) if nth else ("tag", tag))
    return tests


def fits(el, tests):
    for kind, wanted in tests:
        if kind == "has" and wanted not in names(el) or kind == "lacks" and wanted in names(el):
            return False
        if kind == "tag" and wanted not in {"*", el.tag}:
            return False
        if kind == "nth" and sum(1 for other in el.itersiblings(preceding=True) if isinstance(other.tag, str)) != wanted - 1:
            return False
        if kind == "place":
            if wanted == "empty" and (len(el) or (el.text or "").strip()):
                return False
            if wanted != "empty" and any(isinstance(other.tag, str) for other in el.itersiblings(preceding=wanted == "first-child")):
                return False
    return True


def declarations(text):
    found = {}
    for part in text.split(";"):
        key, _, value = part.partition(":")
        if key.strip() and value.strip():
            found[key.strip().lower()] = value.replace("!important", "").strip()
    return found


@lru_cache(maxsize=1)
def rules():
    found, order = {}, 0
    for sheet in sorted(SHEETS.glob("*.css")):
        if sheet.stem in PAGE_SHEETS:
            continue
        text = re.sub(r"/\*.*?\*/", "", sheet.read_text(encoding="utf-8"), flags=re.S)
        for selectors, body in re.findall(r"([^{}@;]+)\{([^{}]*)\}", text):
            look = declarations(body)
            for selector in re.split(r",(?![^()]*\))", selectors):
                parts = re.split(r"\s*([>+])\s*|\s+", selector.strip())
                steps = [(parts[index - 1] if index else "", compound(parts[index])) for index in range(0, len(parts), 2) if parts[index]]
                if not steps or any(tests is None for _, tests in steps):
                    continue
                order += 1
                weight = (sum(kind != "tag" for _, tests in steps for kind, _ in tests), sum(kind == "tag" for _, tests in steps for kind, _ in tests), order)
                last = steps[-1][1]
                if ("mark", "") in last:
                    look = {"mark": look["content"]} if "counter" not in look.get("content", "counter") else {}
                key = next((f".{wanted}" for kind, wanted in last if kind == "has"), next((wanted for kind, wanted in last if kind == "tag"), "*"))
                found.setdefault(key, []).append((weight, steps, look))
    return found


def matches(el, steps):
    link, tests = steps[-1]
    if not fits(el, tests):
        return False
    if len(steps) == 1:
        return True
    if link == ">":
        above = el.getparent()
        return above is not None and matches(above, steps[:-1])
    if link == "+":
        before = next((other for other in el.itersiblings(preceding=True) if isinstance(other.tag, str)), None)
        return before is not None and matches(before, steps[:-1])
    return any(matches(above, steps[:-1]) for above in el.iterancestors())


def look(el, values):
    kept = []
    for key in (*(f".{name}" for name in names(el)), el.tag, "*"):
        kept += [(weight, rule) for weight, steps, rule in rules().get(key, ()) if matches(el, steps)]
    merged = {}
    for rule in [rule for _, rule in sorted(kept, key=lambda item: item[0])] + [declarations(el.get("style") or "")]:
        for name, value in rule.items():
            if name in {"margin", "padding"}:
                parts = re.findall(r"[^\s()]+(?:\([^()]*(?:\([^()]*\)[^()]*)*\))?", value)
                spread = [parts[0], parts[1 % len(parts)], parts[2] if len(parts) > 2 else parts[0], parts[3] if len(parts) > 3 else parts[1 % len(parts)]]
                merged.update({f"{name}-{side}": part for side, part in zip(SIDES, spread)})
            elif name == "border":
                merged.update({f"border-{side}": value for side in SIDES})
            else:
                merged[name] = value
    values.update({name: value for name, value in merged.items() if name.startswith("--")})
    return {name: filled(value, values) for name, value in merged.items() if not name.startswith("--")}


def worked(found):
    left, unit, sign, right, other = found.groups()
    if sign in "+-" and unit != other or sign == "/" and other or sign == "*" and unit and other:
        return found.group(0)
    left, right, unit = float(left), float(right), unit or other
    return f"{left + right if sign == '+' else left - right if sign == '-' else left * right if sign == '*' else left / right:g}{unit}"


def filled(value, values):
    while "var(" in value:
        made = re.sub(r"var\(\s*(--[\w-]+)\s*(?:,([^()]*))?\)", lambda found: values.get(found.group(1)) or (found.group(2) or "").strip(), value)
        if made == value:
            break
        value = made
    return re.sub(r"calc\(\s*([\d.]+)([a-z%]*)\s*([-+*/])\s*([\d.]+)([a-z%]*)\s*\)", worked, value)


def bake(root, values):
    held, made = {}, []
    for el in root.iter():
        if isinstance(el.tag, str):
            held[el] = dict(held.get(el.getparent(), values))
            made.append((el, look(el, held[el])))
    for el, found in made:
        if found:
            el.set("style", ";".join(f"{name}:{value}" for name, value in found.items()))


def tracks(template):
    template = re.sub(r"repeat\(\s*(\d+)\s*,\s*((?:[^()]|\([^()]*\))+)\)", lambda found: " ".join([found.group(2)] * int(found.group(1))), template)
    found = []
    for track in re.findall(r"[^\s()]+(?:\([^()]*\))?", template):
        inner = re.fullmatch(r"minmax\([^,]+,\s*(.+)\)", track)
        found.append(inner.group(1) if inner else track)
    return found
