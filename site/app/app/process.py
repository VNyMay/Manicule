import difflib
import re
from datetime import datetime, timedelta
from pathlib import Path

import record
import saving

TITLE = "How I wrote this"
OLD_TITLE = "How this developed"
SUFFIX = f" - {TITLE}"
OLD_SUFFIX = f" - {OLD_TITLE}"
WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
OPTION = re.compile(r"^[a-z][\w-]*:\s")
ATTRS = re.compile(r"\{[^{}]*\}")
CITE = re.compile(r"\[[^\[\]]*@[^\[\]]*\]")
HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*$")
SPECIAL = re.compile(r"([\\`*_$#\[\]{}|~@<>])")
BIG_CUT = 150
SHORT = 90


def target_for(essay_path):
    essay = Path(essay_path)
    older = essay.with_name(f"{essay.stem}{OLD_SUFFIX}.txt")
    target = essay.with_name(f"{essay.stem}{SUFFIX}.txt")
    return older if older.is_file() and not target.is_file() else target


def is_process(path):
    return Path(str(path or "")).stem.endswith((SUFFIX, OLD_SUFFIX))


MATH = re.compile(r"(?<![\\$])\$(?=[^\s$])((?:\\.|[^$\\\n])+?)(?<=[^\s\\])\$(?!\d)")


def plain(text):
    from lib.mathtext import bare_text

    text = " ".join(str(text).split())
    parts, last = [], 0
    for match in MATH.finditer(text):
        parts.append(SPECIAL.sub(r"\\\1", bare_text(text[last : match.start()])))
        parts.append(match.group(0))
        last = match.end()
    parts.append(SPECIAL.sub(r"\\\1", bare_text(text[last:])))
    return "".join(parts)


def clip(text, most=SHORT):
    text = " ".join(str(text).split())
    if len(text) <= most:
        return text
    cut = text[: most - 1]
    return (cut[: cut.rfind(" ")] if " " in cut[most // 2 :] else cut).rstrip(" ,;:.–-") + "…"


def header(text):
    lines = text.replace("\r\n", "\n").split("\n")
    for index, line in enumerate(lines):
        if line.strip() == "---":
            return lines[:index], lines[index + 1 :]
        if line.strip() and not re.match(r"^[\w-]+\s*:", line.strip()):
            break
    return [], lines


def setting(text, key):
    head, _ = header(text)
    for line in head:
        name, _, value = line.partition(":")
        if name.strip().lower() == key:
            return value.strip()
    return ""


def without_sources(lines):
    out, skip = [], False
    for line in lines:
        bare = line.strip()
        if bare in (":::sources", ":::bibliography") or bare.startswith((":::sources ", ":::bibliography ")):
            skip = True
            continue
        if skip:
            if bare == ":::":
                skip = False
            continue
        out.append(line)
    return out


def body_lines(text):
    return without_sources(header(text)[1])


def words_of(text):
    kept = []
    for line in body_lines(text):
        bare = line.strip()
        if not bare or bare.startswith((":::", "%%")) or bare == "---" or OPTION.match(bare):
            continue
        kept.append(CITE.sub(" ", ATTRS.sub(" ", bare)))
    return WORD.findall(" ".join(kept))


def headings_of(text):
    found = []
    for line in body_lines(text):
        match = HEADING.match(line.strip())
        if match:
            name = ATTRS.sub("", match.group(2)).strip()
            if name:
                found.append(name)
    return found


def churn(before, after):
    start, most = 0, min(len(before), len(after))
    while start < most and before[start] == after[start]:
        start += 1
    end = 0
    while end < most - start and before[-1 - end] == after[-1 - end]:
        end += 1
    before, after = before[start : len(before) - end], after[start : len(after) - end]
    added = removed = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, before, after, autojunk=len(before) * len(after) > 25_000_000).get_opcodes():
        if tag in ("replace", "delete"):
            removed += i2 - i1
        if tag in ("replace", "insert"):
            added += j2 - j1
    return added, removed


def sources_of(text):
    entries, current, inside = {}, None, False
    for line in header(text)[1]:
        bare = line.strip()
        if bare == ":::sources" or bare.startswith(":::sources "):
            inside = True
            continue
        if not inside:
            continue
        if bare == ":::":
            inside = False
            current = None
            continue
        if bare.startswith("@"):
            current = bare[1:].split()[0]
            entries[current] = {}
            continue
        if current and ":" in bare:
            name, _, value = bare.partition(":")
            entries[current][name.strip().lower()] = value.strip()
    return entries


def source_label(entry):
    from lib import citations

    source = citations.Entry("", entry)
    family = [name.org or name.family for name in source.authors or source.editors]
    who = " and ".join(family) if len(family) < 3 else f"{family[0]} et al."
    title = clip(entry.get("title") or "", 70)
    lead = ", ".join(part for part in (who, source.year) if part)
    return f"{plain(lead)}, *{plain(title)}*" if lead and title else plain(lead or title or "Untitled")


def when(seconds, year=None):
    moment = datetime.fromtimestamp(seconds)
    label = f"{moment:%a} {moment.day} {moment:%b}"
    return label if year in (None, moment.year) else f"{label} {moment.year}"


def long_day(moment):
    return f"{moment.day} {moment:%B} {moment.year}"


def clock(seconds):
    moment = datetime.fromtimestamp(seconds)
    return f"{moment.hour % 12 or 12}:{moment:%M} {'PM' if moment.hour >= 12 else 'AM'}"


def length(minutes):
    total = round(minutes or 0)
    if total < 1:
        return "under a minute"
    if total < 60:
        return f"{total} min"
    return f"{total // 60}h {total % 60:02d}m"


def count(value, one, many=None):
    return f"{value:,} {one if value == 1 else many or one + 's'}"


def day_key(ms):
    return datetime.fromtimestamp(ms / 1000).date()


def by_day(sessions):
    days = {}
    for item in sessions:
        start = datetime.fromtimestamp(item["start"] / 1000)
        left = item["minutes"]
        while True:
            midnight = datetime.combine(start.date() + timedelta(days=1), datetime.min.time())
            part = min(left, (midnight - start).total_seconds() / 60)
            days[start.date()] = days.get(start.date(), 0) + part
            left -= part
            if left < 0.1:
                break
            start = midnight
    return days


def gather(essay):
    items = record.events(record.read(record.path_for(essay)))
    days, order, last_text, last_words = {}, [], None, None
    for index, (event, detail, ops, state) in enumerate(record.replay(items)):
        if record.stamped(event) or not record.moment_of(event):
            continue
        key = day_key(record.moment_of(event))
        if key not in days:
            days[key] = {
                "start_words": last_words,
                "start_text": last_text,
                "end_words": None,
                "end_text": None,
                "known": False,
                "pastes": 0,
                "cited": 0,
                "ai": 0,
                "outside": False,
                "shared": False,
                "named": [],
                "refs": [],
            }
            order.append(key)
        day = days[key]
        words = record.whole(event.get("words"))
        if day["start_words"] is None:
            day["start_words"] = words
        day["end_words"] = words
        last_words = words
        if state is not None:
            text = bytes(state).decode("utf-16-le", "replace")
            if day["start_text"] is None and event.get("kind") == "open" and isinstance(detail.get("base"), str):
                day["start_text"] = text
            day["end_text"] = text
            day["known"] = True
            last_text = text
        if detail.get("outside"):
            day["outside"] = True
        kind = event.get("kind")
        if kind == "paste" and detail.get("from") == "ai":
            day["ai"] += 1
            day["ai_words"] = record.whole(event.get("words"))
            day["ai_kind"] = "outline" if record.outline(detail) else "draft"
        elif kind == "paste" and not record.slight(event):
            day["pastes"] += 1
            day["cited"] += record.cited(items, index)
        if kind == "cite" and detail.get("ref"):
            day["refs"].append(str(detail["ref"]))
        if record.sealed(event):
            day["shared"] = True
        elif kind == "milestone" and isinstance(event.get("detail"), str) and event["detail"].strip():
            day["named"].append(event["detail"].strip())
    return items, days, order


def map_versions(essay):
    try:
        import maphistory
    except ImportError:
        return []
    try:
        maphistory.settle(essay)
        found = [item for item in maphistory.versions(essay) if item.get("ok", True)]
    except Exception:
        return []
    out = []
    for index, item in enumerate(found):
        seconds = item.get("time")
        if not isinstance(seconds, (int, float)):
            try:
                seconds = datetime.fromisoformat(str(item.get("at"))).timestamp()
            except ValueError:
                continue
        change = maphistory.diff(found[index - 1]["board"], item["board"]) if index else None
        out.append({"time": float(seconds), "board": item["board"], "change": change})
    return out


def ideas(board):
    inbox = set(board["inbox"])
    return [node for node in board["nodes"] if node.get("kind") != "thesis" and str(node.get("id")) not in inbox]


def idea(node):
    return f"“{plain(clip(node.get('text') or ''))}”"


def map_line(change):
    parts = []
    if change["added"]:
        parts.append(f"{len(change['added'])} added")
    if change["dropped"]:
        parts.append(f"{len(change['dropped'])} dropped")
    if change["moved"]:
        parts.append(f"{len(change['moved'])} moved")
    if change["reworded"]:
        parts.append(f"{len(change['reworded'])} reworded")
    return ", ".join(parts)


PARTS = ("chart", "timeline", "map", "sources", "reflect")
ACCENT = "#3f4bb8"
SECTIONS = ("Timeline", "Idea board", "Sources", "Looking back")
OLD_SECTIONS = {"Map changes": "Idea board"}
NOTHING = "Nothing recorded yet."
GROWTH = "Words at the end of each writing day."
WRITING = re.compile(r" of writing over [\d,]+ days?\.$")
COLUMNS = re.compile(r"\|\s*(What changed|First cited)\s*\|")


def wanted(parts):
    if not isinstance(parts, dict):
        return set(PARTS)
    return {name for name in PARTS if parts.get(name, True)}


def day_label(key, year):
    return when(datetime.combine(key, datetime.min.time()).timestamp(), year)


def cell(text):
    return str(text).replace("|", "\\|")


def timeline(essay, text, summary, versions, now):
    items, days, order = gather(essay)
    minutes = by_day(summary.get("sessions") or [])
    maps = {}
    for index, version in enumerate(versions):
        maps.setdefault(datetime.fromtimestamp(version["time"]).date(), []).append(index)
    entries = sources_of(text)
    first_cite = {}
    for key in order:
        for ref in days[key]["refs"]:
            first_cite.setdefault(ref, key)
    rows, chart = [], []
    for key in sorted({*order, *maps, *minutes}):
        day = days.get(key)
        writing = length(minutes[key]) if key in minutes else ""
        words, notes = "", []
        if day and (writing or day["outside"]):
            start, end = day["start_words"] or 0, day["end_words"] or 0
            change = end - start
            words = f"{end:,}" + (f" ({'+' if change > 0 else '−'}{abs(change):,})" if change else "")
            if day["known"] and day["start_text"] is not None and day["end_text"] is not None:
                added, removed = churn(words_of(day["start_text"]), words_of(day["end_text"]))
                if removed >= BIG_CUT or (start and removed >= 0.2 * start and removed >= 40):
                    notes.append("**Major revision**")
                if added or removed:
                    notes.append(f"{count(added, 'word')} added, {removed:,} cut")
                old_heads, new_heads = headings_of(day["start_text"]), headings_of(day["end_text"])
                fresh = [name for name in new_heads if name not in old_heads]
                gone = [name for name in old_heads if name not in new_heads]
                if fresh:
                    notes.append(f"New {'section' if len(fresh) == 1 else 'sections'}: {', '.join(plain(clip(name, 50)) for name in fresh[:4])}")
                if gone:
                    notes.append(f"Removed {'section' if len(gone) == 1 else 'sections'}: {', '.join(plain(clip(name, 50)) for name in gone[:4])}")
            elif not day["known"]:
                notes.append("Word counts only")
            chart.append((key, end))
        if day and day["pastes"]:
            cited = "cited" if day["cited"] >= day["pastes"] else f"{day['cited']} cited" if day["cited"] else "not cited"
            notes.append(f"{count(day['pastes'], 'paste')}, {cited}")
        if day and day["ai"]:
            notes.append(f"Started from an AI {day.get('ai_kind', 'draft')} ({count(day.get('ai_words', 0), 'word')})")
        if day and day["outside"]:
            notes.append("Edited outside Manicule")
        if key in maps:
            total = {"added": [], "dropped": [], "moved": [], "reworded": []}
            for index in maps[key]:
                change = versions[index]["change"]
                if change is None:
                    notes.append(f"Idea board started, {count(len(ideas(versions[index]['board'])), 'idea')}")
                    continue
                for name in total:
                    total[name] += change[name]
            if map_line(total):
                notes.append(f"Idea board: {map_line(total)}")
        cited_today = [ref for ref, first in first_cite.items() if first == key and ref in entries]
        if cited_today:
            names = [source_label(entries[ref]).split(", *")[0] for ref in cited_today[:4]]
            notes.append(f"First cited: {'; '.join(names)}{f' and {len(cited_today) - 4} more' if len(cited_today) > 4 else ''}")
        if day and day["named"]:
            notes.extend(plain(clip(name, 60)) for name in day["named"][:3])
        if day and day["shared"]:
            notes.append("Shared for review")
        if not (writing or words or notes):
            continue
        rows.append({"date": day_label(key, now.year), "writing": writing, "words": words, "notes": ". ".join(notes) + "." if notes else "No changes."})
    return rows, chart, first_cite, days


def bare_day(label):
    return re.sub(r"\s+\d{4}$", "", label.strip())


def reflections(old):
    kept, tail, in_timeline, in_tail = {}, [], False, False
    for line in old.replace("\r\n", "\n").split("\n"):
        bare = line.strip()
        if in_tail:
            tail.append(line)
            continue
        if bare.startswith("# ") and ATTRS.sub("", bare[2:]).strip() == "Looking back":
            in_tail = True
            continue
        if bare.startswith("|") and bare.endswith("|"):
            cells = [item.strip() for item in re.split(r"(?<!\\)\|", bare[1:-1])]
            names = [item.lower() for item in cells]
            if names and names[0] == "date" and names[-1] == "reflection":
                in_timeline = True
                continue
            if in_timeline and len(cells) >= 3 and cells[0] and not set(cells[0]) <= set(":- "):
                if cells[-1]:
                    kept[bare_day(cells[0])] = cells[-1]
            continue
        if bare.startswith(":::") and bare != ":::table":
            in_timeline = False
    while tail and not tail[-1].strip():
        tail.pop()
    while tail and not tail[0].strip():
        tail.pop(0)
    return kept, tail


def blocks_of(lines):
    from lib.parse import DIRECTIVE, NO_BODY

    found, block, end = [], [], ""
    for line in [*lines, ""]:
        bare = line.strip()
        opens = DIRECTIVE.match(bare)
        if end:
            block.append(line)
            if bare != end:
                continue
            end = ""
        elif opens or bare.startswith("```"):
            found.append(block)
            block = [line]
            end = "```" if not opens else "" if opens.group(1).lower() in NO_BODY else ":::"
            if end:
                continue
        elif bare and not bare.startswith("# "):
            block.append(line)
            continue
        found.append(block)
        block = []
        if bare.startswith("# "):
            found.append([line])
    return [block for block in [*found, block] if block]


def own_words(old):
    title = re.sub(rf"^({TITLE}|{OLD_TITLE}): ", "", setting(old, "title"))
    found, kept = {}, []
    for block in blocks_of(header(old)[1]):
        first = block[0].strip()
        name = ATTRS.sub("", first[2:]).strip() if first.startswith("# ") else ""
        name = OLD_SECTIONS.get(name, name)
        if name in SECTIONS:
            found[name], kept = found.get(name, []) + kept, []
            if name == SECTIONS[-1]:
                return found
        elif not made_here("\n".join(block), title):
            kept += [*block, ""]
    found[SECTIONS[-1]] = kept
    return found


def made_here(block, title):
    said = block.split("\n---\n", 1)[-1].removesuffix("\n:::").strip()
    if block.startswith(":::text"):
        named = "\nsize: 24\nfont: Lora\n" in block
        return named or said in (TITLE.upper(), OLD_TITLE.upper(), title) or bool(WRITING.search(said))
    if block.startswith(":::kpi"):
        return said.startswith("Writing time |")
    if block.startswith(":::chart"):
        return f"caption: {GROWTH}" in block
    if block.startswith(":::table"):
        return bool(COLUMNS.search(block))
    return block in (NOTHING, ":::spacer 2mm")


def span(start, end):
    first, last = datetime.fromtimestamp(start), datetime.fromtimestamp(end)
    if first.date() == last.date():
        return long_day(first)
    if (first.year, first.month) == (last.year, last.month):
        return f"{first.day} to {last.day} {last:%B} {last.year}"
    if first.year == last.year:
        return f"{first.day} {first:%B} to {last.day} {last:%B} {last.year}"
    return f"{long_day(first)} to {long_day(last)}"


def text_block(lines, **options):
    head = [f"{key}: {value}" for key, value in options.items()]
    return [":::text", *head, "---", *lines, ":::", ""]


def map_rows(versions, year):
    rows = []
    for version in versions:
        moment = version["time"]
        when_ = f"{day_label(datetime.fromtimestamp(moment).date(), year)}, {clock(moment)}"
        change = version["change"]
        if change is None:
            board = version["board"]
            thesis = next((node for node in board["nodes"] if node.get("kind") == "thesis"), None)
            nodes = ideas(board)
            said = f"First map, {count(len(nodes), 'idea')}"
            if thesis and str(thesis.get("text") or "").strip():
                said += f". Main idea: {idea(thesis)}"
            rows.append((when_, said))
            continue
        parts = []
        for label, key in (("Added", "added"), ("Dropped", "dropped"), ("Moved", "moved")):
            if change[key]:
                more = f" and {len(change[key]) - 4} more" if len(change[key]) > 4 else ""
                parts.append(f"{label} {', '.join(idea(node) for node in change[key][:4])}{more}")
        for item in change["reworded"][:4]:
            parts.append(f"Reworded “{plain(clip(item['old'], 60))}” to “{plain(clip(item['new'], 60))}”")
        rows.append((when_, ". ".join(parts) + "." if parts else "Layout only."))
    return rows


def build(essay_path, old=None, now=None, parts=None):
    essay = Path(essay_path)
    now = now or datetime.now()
    show = wanted(parts)
    text = essay.read_text(encoding="utf-8-sig")
    summary = record.summary(essay)
    versions = map_versions(essay) if "map" in show else []
    rows, chart, first_cite, days = timeline(essay, text, summary, versions, now)
    kept, tail = reflections(old or "")
    own = own_words(old or "")

    def words_before(name):
        return [line for part in SECTIONS[: SECTIONS.index(name) + 1] for line in own.pop(part, [])]

    name = setting(text, "title") or essay.stem
    paper = setting(text, "paper")
    out = [f"title: {TITLE}: {plain(name)}"]
    if setting(text, "author"):
        out.append(f"author: {setting(text, 'author')}")
    out += [
        f"date: {long_day(now)}",
        *([f"paper: {paper}"] if paper else []),
        "font: Source Sans 3",
        "heading-font: Lora",
        "font-size: 10.5",
        "line-spacing: 1.4",
        "paragraph-spacing: 6",
        "table-size: 9.5",
        "heading-style: bold",
        "heading-numbers: no",
        "h2-size: 12",
        "cover: no",
        "contents: no",
        "section-breaks: no",
        "justify: no",
        f"accent: {ACCENT}",
        "figure-mentions: no",
        "smart-quotes: yes",
        "---",
        "",
    ]
    sessions = summary.get("sessions") or []
    started = summary.get("started")
    last = max((item["start"] + item["minutes"] * 60000 for item in sessions), default=started)
    writing_days = len(by_day(sessions))
    dates = span(started / 1000, last / 1000) if started else long_day(now)
    out += text_block([TITLE.upper()], size=9, weight=700, spacing=1.6, color=ACCENT)
    out += text_block([plain(name)], size=24, font="Lora", weight=600, line=1.15)
    out += text_block([f"{dates}. {length(summary.get('minutes') or 0).capitalize()} of writing over {count(writing_days, 'day')}."], size=11, color="#555a66")
    out += [":::spacer 2mm", ""]
    cited = len([key for key in sources_of(text) if key in first_cite])
    tiles = [
        ("Writing time", length(summary.get("minutes") or 0)),
        ("Sessions", f"{len(sessions):,}"),
        ("Words now", f"{record.whole(summary.get('words')):,}"),
        ("Sources cited", f"{cited:,}") if sources_of(text) else ("Writing days", f"{writing_days:,}"),
    ]
    out += [":::kpi", "---", *[f"{label} | {value}" for label, value in tiles], ":::", ""]
    if "chart" in show and len(chart) >= 2:
        out += [":::chart", "type: line", f"caption: {GROWTH}", "ylabel: Words", "ratio: 16:5", "width: 100%", "---", "| Day | Words |", "|:--|--:|"]
        out += [f"| {key.day} {key:%b} | {words} |" for key, words in chart]
        out += [":::", ""]
    reflect = "reflect" in show
    if "timeline" in show:
        out += [*words_before("Timeline"), "# Timeline", ""]
        if rows:
            if reflect:
                out += [":::table", "widths: 14 10 13 36 27", "style: ruled", "split: yes", "---", "| Date | Time | Words | What changed | Reflection |", "|:--|:--|--:|:--|:--|"]
                out += [f"| {row['date']} | {row['writing']} | {row['words']} | {cell(row['notes'])} | {kept.get(bare_day(row['date']), '')} |" for row in rows]
            else:
                out += [":::table", "widths: 14 10 13 63", "split: yes", "---", "| Date | Time | Words | What changed |", "|:--|:--|--:|:--|"]
                out += [f"| {row['date']} | {row['writing']} | {row['words']} | {cell(row['notes'])} |" for row in rows]
            out += [":::", ""]
        else:
            out += [NOTHING, ""]
    if versions:
        out += [*words_before("Idea board"), "# Idea board", "", ":::table", "widths: 22 78", "split: yes", "---", "| When | What changed |", "|:--|:--|"]
        out += [f"| {when_} | {cell(said)} |" for when_, said in map_rows(versions, now.year)]
        out += [":::", ""]
    entries = sources_of(text)
    if "sources" in show and entries:
        out += [*words_before("Sources"), "# Sources", "", ":::table", "widths: 62 19 19", "split: yes", "---", "| Source | Accessed | First cited |", "|:--|:--|:--|"]

        def order(item):
            key, entry = item
            first = first_cite.get(key)
            return (first is None, first or datetime.max.date(), entry.get("accessed") or "", key)

        for key, entry in sorted(entries.items(), key=order):
            accessed = entry.get("accessed") or ""
            try:
                accessed = when(datetime.fromisoformat(accessed).timestamp(), now.year) if accessed else ""
            except ValueError:
                accessed = plain(accessed)
            first = first_cite.get(key)
            out.append(f"| {cell(source_label(entry))} | {accessed} | {day_label(first, now.year) if first else 'Not cited yet'} |")
        out += [":::", ""]
    out += words_before("Looking back")
    if reflect:
        out += ["# Looking back", ""]
        if any(line.strip() for line in tail):
            out += tail + [""]
        else:
            out += [":::table", "widths: 50 50", "style: ruled", "---", "| What worked | What I would change |", "|:--|:--|", "|  |  |", ":::", ""]
    return "\n".join(out).rstrip("\n") + "\n"


def make(essay_path, parts=None):
    essay = Path(essay_path)
    if is_process(essay):
        raise ValueError("This document already tells how you wrote it")
    target = target_for(essay)
    old = target.read_text(encoding="utf-8-sig") if target.is_file() else ""
    saving.write(target, build(essay, old, parts={**(parts or {}), "reflect": True}))
    return target


def info(essay_path):
    target = target_for(essay_path)
    if not target.is_file():
        return {"exists": False, "name": target.name}
    return {"exists": True, "name": target.name, "path": str(target), "changed": round(target.stat().st_mtime * 1000)}


def preview(state, parts=None, dpi=144):
    import hashlib

    import build as engine

    essay = Path(state.path)
    target = target_for(essay)
    old = target.read_text(encoding="utf-8-sig") if target.is_file() else ""
    source = build(essay, old, parts=parts)
    key = hashlib.sha1(f"{essay}|{source}".encode("utf-8")).hexdigest()[:16]
    output = state.work / f"pd{key}.pdf"
    if not output.is_file():
        try:
            engine.studio_build(target, source, output)
        except SystemExit as error:
            return {"error": str(error), **info(essay)}
    if not output.is_file():
        return {"error": "The pages could not be drawn", **info(essay)}
    with state.lock:
        pages, _ = state.rasterise(output, f"pd{key}", max(72, min(200, int(dpi or 144))))
    return {"pages": pages, **info(essay)}


def export(state, parts=None, path=""):
    import shutil

    import build as engine

    essay = Path(state.path)
    target = target_for(essay)
    old = target.read_text(encoding="utf-8-sig") if target.is_file() else ""
    folder = state.work / "process"
    folder.mkdir(exist_ok=True)
    draft = folder / target.name
    draft.write_text(build(essay, old, parts=parts), encoding="utf-8", newline="\n")
    output = state.work / "export" / f"{target.stem}.pdf"
    output.parent.mkdir(exist_ok=True)
    try:
        engine.build(draft, output)
    except SystemExit as error:
        return {"error": str(error)}
    if not output.is_file():
        return {"error": "No PDF was produced"}
    if path:
        chosen = Path(path)
        if not chosen.is_absolute() or not chosen.parent.is_dir():
            return {"error": "Choose a folder that exists"}
        try:
            shutil.copyfile(output, chosen)
        except OSError:
            return {"error": f"Could not save {chosen.name}. Is it open in another app?"}
    return {"name": output.name, "path": path}
