import re

import pymupdf

OPERATOR = re.compile(rb"/([\w.-]+)\s*<<\s*/MCID\s+(\d+)\s*>>\s*BDC|(\bB(?:DC|MC)\b)|(\bEMC\b)")
INK = re.compile(rb"\b(?:Tj|TJ|Do|sh|f\*?|S|B\*?)\b")
PIECE = re.compile(r"<<.*?>>|\d+ \d+ R|\d+", re.S)
SPOT = re.compile(r"\[\s*(\d+) 0 R\s*/XYZ\s+([-\d.]+)\s+([-\d.]+)\s+([-\w.]+)\s*\]")
KINDS = ("Font", "ExtGState", "XObject", "Pattern", "Shading", "ColorSpace", "Properties")


def trimmed(doc, number, clip):
    doc.fullcopy_page(number)
    copy = doc[-1].xref
    doc.xref_set_key(copy, "StructParents", "null")
    page = doc[-1]
    box, edge, cuts = page.rect, 1.0, 0
    for cut in (
        pymupdf.Rect(box.x0, box.y0, box.x1, clip.y0 - edge),
        pymupdf.Rect(box.x0, clip.y1 + edge, box.x1, box.y1),
        pymupdf.Rect(box.x0, clip.y0, clip.x0 - edge, clip.y1),
        pymupdf.Rect(clip.x1 + edge, clip.y0, box.x1, clip.y1),
    ):
        if cut.width > 0.5 and cut.height > 0.5:
            page.add_redact_annot(cut)
            cuts += 1
    if cuts:
        page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    return copy, page.read_contents()


def renumbered(content, offset):
    opened, tags = [], []
    for found in OPERATOR.finditer(content):
        if found.group(4):
            if opened:
                begun = opened.pop()
                if begun:
                    tags.append((begun, INK.search(content, begun.end(), found.start()) is not None))
            continue
        opened.append(found if found.group(2) else None)
    used = []
    for tag, inked in sorted(tags, key=lambda item: -item[0].start()):
        number = int(tag.group(2))
        if inked:
            used.append(number)
        fresh = b"/%s <</MCID %d>>BDC" % (tag.group(1), number + offset) if inked else b"/Artifact BMC"
        content = content[: tag.start()] + fresh + content[tag.end() :]
    return content, used


def placed(content, clip, height, right, up):
    return b"q 1 0 0 1 %.3f %.3f cm %.3f %.3f %.3f %.3f re W n\n%s\nQ\n" % (right, up, clip.x0, height - clip.y1, clip.width, clip.height, content)


def resources(doc, page):
    kind, value = doc.xref_get_key(page, "Resources")
    return (int(value.split()[0]), "") if kind == "xref" else (page, "Resources/")


def named(doc, spot, path, kind):
    found, value = doc.xref_get_key(spot, f"{path}{kind}")
    if found == "xref":
        value = doc.xref_object(int(value.split()[0]), compressed=True)
    return dict(re.findall(r"/([^\s/<>\[\]()]+)\s+(\d+) 0 R", value if found in {"dict", "xref"} else ""))


def adopt(doc, page, copy, content):
    home, lead = resources(doc, page)
    spot, path = resources(doc, copy)
    for kind in KINDS:
        here = named(doc, home, lead, kind)
        for name, target in named(doc, spot, path, kind).items():
            label = name
            if kind == "XObject" and here.get(name, target) != target:
                label = f"{name}x{target}"
                content = re.sub(rb"/%s(\s+Do\b)" % re.escape(name.encode()), rb"/%s\1" % label.encode(), content)
            if label not in here:
                doc.xref_set_key(home, f"{lead}{kind}/{label}", f"{target} 0 R")
    return content


def annotations(doc, page):
    kind, value = doc.xref_get_key(page, "Annots")
    if kind == "xref":
        value = doc.xref_object(int(value.split()[0]), compressed=True)
    return [int(found) for found in re.findall(r"(\d+) 0 R", value)] if kind in {"array", "xref"} else []


def box_of(doc, annotation):
    return [float(part) for part in re.findall(r"-?[\d.]+", doc.xref_get_key(annotation, "Rect")[1])]


def shift_box(doc, annotation, right, up):
    x0, y0, x1, y1 = box_of(doc, annotation)
    doc.xref_set_key(annotation, "Rect", f"[{x0 + right:.3f} {y0 + up:.3f} {x1 + right:.3f} {y1 + up:.3f}]")


def parents(doc, node):
    kids = re.search(r"/Kids\s*\[([^\]]*)\]", doc.xref_object(node, compressed=True))
    if kids:
        return {key: value for kid in re.findall(r"(\d+) 0 R", kids.group(1)) for key, value in parents(doc, int(kid)).items()}
    listed = doc.xref_get_key(node, "Nums")[1]
    return {int(key): int(target) for key, target in re.findall(r"(\d+) (\d+) 0 R", listed)}


def retag(doc, moved, gone, homes):
    root = doc.xref_get_key(doc.pdf_catalog(), "StructTreeRoot")
    if root[0] != "xref":
        return
    owners = {}
    for item in range(1, doc.xref_length()):
        if doc.xref_get_key(item, "Type")[1] != "/StructElem":
            continue
        page = doc.xref_get_key(item, "Pg")[1].split()[0]
        page = int(page) if page.isdigit() else 0
        kids = doc.xref_get_key(item, "K")[1]
        if page not in gone and not any(f"/Pg {old} 0 R" in kids for old in gone):
            continue
        fresh = []
        for piece in PIECE.findall(kids):
            home, number = re.search(r"/Pg (\d+) 0 R", piece), re.search(r"/(?:MCID|Obj) (\d+)|^(\d+)$", piece)
            home = int(home.group(1)) if home else page
            number = int(number.group(1) or number.group(2)) if number else None
            if number is None or home not in gone:
                fresh.append(piece)
            elif "/Obj " in piece:
                fresh += [f"<</Type/OBJR/Obj {number} 0 R/Pg {homes[number]} 0 R>>"] if number in homes else []
            elif (home, number) in moved:
                place, fresh_number = moved[home, number]
                fresh.append(f"<</Type/MCR/Pg {place} 0 R/MCID {fresh_number}>>")
                owners.setdefault(place, {})[fresh_number] = item
        doc.xref_set_key(item, "K", f"[{' '.join(fresh)}]")
        if page in gone:
            doc.xref_set_key(item, "Pg", "null")
    tree = doc.xref_get_key(int(root[1].split()[0]), "ParentTree")
    listed = parents(doc, int(tree[1].split()[0])) if tree[0] == "xref" else {}
    for page, found in owners.items():
        spot = listed.get(int(doc.xref_get_key(page, "StructParents")[1]) if doc.xref_get_key(page, "StructParents")[0] == "int" else -1)
        if spot is None:
            continue
        row = re.findall(r"\d+ 0 R|null", doc.xref_object(spot, compressed=True))
        row += ["null"] * (max(found) + 1 - len(row))
        for number, item in found.items():
            row[number] = f"{item} 0 R"
        doc.update_object(spot, f"[{' '.join(row)}]")


def move_targets(doc, moves):
    def moved(found):
        page, height = int(found.group(1)), float(found.group(3))
        return f"[{page} 0 R/XYZ {found.group(2)} {height + moves[page](height):.3f} {found.group(4)}]" if page in moves else found.group(0)

    names = doc.xref_get_key(doc.pdf_catalog(), "Dests")
    if names[0] == "xref":
        spot = int(names[1].split()[0])
        doc.update_object(spot, SPOT.sub(moved, doc.xref_object(spot, compressed=True)))
    for item in range(1, doc.xref_length()):
        kind, value = doc.xref_get_key(item, "Dest")
        if kind == "array" and SPOT.search(value):
            doc.xref_set_key(item, "Dest", SPOT.sub(moved, value))


def place_notes(raw, output, grouped, notes, margin, gap):
    start, spots = notes[0][0], []
    with pymupdf.open(raw) as src, pymupdf.open(raw) as doc:
        pages = [page.xref for page in doc]
        moves, tags, homes, gone = {}, {}, {}, set(pages[start:])
        for number, cuts in grouped.items():
            page, box = pages[number], src[number].rect
            streams, slices, position, up, empty = [], [], 0.0, 0.0, 0.0
            for rect, serials in cuts:
                slices.append((position, rect.y0, up))
                up += rect.height
                position = rect.y1
                spare = rect.height - sum(notes[serial - 1][1].height for serial in serials) - (gap if serials else 0)
                empty += spare if spare > 3 or not serials else 0
            slices.append((position, box.height, up))
            count = 0
            for top, bottom, lift in slices:
                if bottom - top > 0.5:
                    clip = pymupdf.Rect(0, top, box.width, bottom)
                    content, used = renumbered(adopt(doc, page, *trimmed(doc, number, clip)), 0)
                    count = max([count, *(tag + 1 for tag in used)])
                    streams.append(placed(content, clip, box.height, 0, lift))

            def lifted(height, slices=slices, tall=box.height):
                return next((lift for top, bottom, lift in slices if top <= tall - height <= bottom), 0)

            moves[page] = lifted
            held = annotations(doc, page)
            for annotation in held:
                _, low, _, high = box_of(doc, annotation)
                shift_box(doc, annotation, 0, lifted((low + high) / 2))
            cursor = box.height - margin - up + empty + gap
            left, line = notes[0][1].x0, box.height - cursor + gap / 2
            if any(serials for _, serials in cuts):
                streams.append(b"/Artifact BMC q .35 .35 .35 RG .5 w %.3f %.3f m %.3f %.3f l S Q EMC\n" % (left, line, left + 0.28 * (box.width - 2 * left), line))
            for serial in (serial for _, serials in cuts for serial in serials):
                spot, rect = notes[serial - 1]
                tall = src[spot].rect.height
                rise = box.height - tall - cursor + rect.y0
                content, used = renumbered(adopt(doc, page, *trimmed(doc, spot, rect)), count)
                tags.update({(pages[spot], tag): (page, tag + count) for tag in used})
                count = max([count, *(tag + count + 1 for tag in used)])
                streams.append(placed(content, rect, tall, 0, rise))
                for annotation in annotations(doc, pages[spot]):
                    _, low, _, high = box_of(doc, annotation)
                    if annotation not in homes and rect.y0 <= tall - (low + high) / 2 <= rect.y1:
                        shift_box(doc, annotation, 0, rise)
                        homes[annotation] = page
                        held.append(annotation)
                spots.append([number, serial, round(cursor, 2), round(cursor + rect.height, 2)])
                cursor += rect.height
            stream = doc.get_new_xref()
            doc.update_object(stream, "<<>>")
            doc.update_stream(stream, b"".join(streams))
            doc.xref_set_key(page, "Contents", f"{stream} 0 R")
            if held:
                doc.xref_set_key(page, "Annots", f"[{' '.join(f'{annotation} 0 R' for annotation in held)}]")
        retag(doc, tags, gone, homes)
        move_targets(doc, moves)
        forget_targets(doc, gone)
        doc.delete_pages(start, len(doc) - 1)
        doc.save(output)
    return spots


def forget_targets(doc, gone):
    names = doc.xref_get_key(doc.pdf_catalog(), "Dests")
    if names[0] == "xref":
        spot = int(names[1].split()[0])
        doc.update_object(spot, re.sub(r"/[^\s/<>\[\]()]+\s*\[\s*(\d+) 0 R[^\]]*\]", lambda found: "" if int(found.group(1)) in gone else found.group(0), doc.xref_object(spot, compressed=True)))


def label_of(rules, number):
    rule = max((rule for rule in rules if rule["startpage"] <= number), key=lambda rule: rule["startpage"], default=None)
    return rule and {**rule, "firstpagenum": (rule.get("firstpagenum") or 1) + number - rule["startpage"]}


def calm(path):
    with open(path, "r+b") as file:
        spot = file.read().rfind(b"/PageMode/UseAttachments")
        if spot >= 0:
            file.seek(spot)
            file.write(b"/PageMode/UseNone       ")


def keep_pages(doc, kept):
    rules, labels = doc.get_page_labels(), []
    for place, number in enumerate(kept):
        label, before = label_of(rules, number), labels[-1] if labels else None
        follows = before and label and all(before.get(key) == label.get(key) for key in ("prefix", "style")) and before["firstpagenum"] + place - before["startpage"] == label["firstpagenum"]
        if label and not follows:
            labels.append({**label, "startpage": place})
    out = [number for number in range(len(doc)) if number not in kept]
    gone = {doc[number].xref for number in out}
    retag(doc, {}, gone, {})
    forget_targets(doc, gone)
    if out:
        doc.delete_pages(out)
    order = sorted(kept)
    for place, number in enumerate(kept):
        if order[place] != number:
            doc.move_page(order.index(number), place)
            order.remove(number)
            order.insert(place, number)
    entries, level = [], 0
    for depth, title, page, *rest in doc.get_toc(simple=False):
        if page > 0:
            level = min(depth, level + 1)
            entries.append([level, title, page, *rest])
    doc.set_toc(entries)
    if labels:
        doc.set_page_labels(labels)
