import hashlib
import os
import re

REFERENCE = re.compile(r"(\d+) \d+ R\b")
PLACE = re.compile(r"/(?:StructParents? \d+|Parent \d+ \d+ R)\b")
SHOWN = ("Contents", "Resources", "MediaBox", "CropBox", "Rotate", "UserUnit", "Group")


class Keys:
    def __init__(self, doc):
        self.doc = doc
        self.known = {}

    def flat(self, text):
        return REFERENCE.sub(lambda match: self.of(int(match.group(1))), PLACE.sub("", text))

    def of(self, xref):
        if xref in self.known:
            return self.known[xref]
        self.known[xref] = os.urandom(16).hex()
        try:
            digest = hashlib.sha1(self.flat(self.doc.xref_object(xref, compressed=True)).encode("utf-8", "surrogatepass"))
            if self.doc.xref_is_stream(xref):
                digest.update(self.doc.xref_stream_raw(xref) or b"")
            self.known[xref] = digest.hexdigest()
        except (RuntimeError, ValueError):
            pass
        return self.known[xref]

    def inherited(self, xref, name):
        for _ in range(40):
            kind, value = self.doc.xref_get_key(xref, name)
            if kind != "null":
                return value
            kind, value = self.doc.xref_get_key(xref, "Parent")
            if kind != "xref":
                return ""
            xref = int(value.split()[0])
        return ""

    def page(self, page):
        parts = [f"{name} {self.flat(self.inherited(page.xref, name))}" for name in SHOWN]
        return hashlib.sha1(repr((parts, tuple(page.rect))).encode("utf-8", "surrogatepass")).hexdigest()


def page_key(page):
    doc = page.parent
    keys = getattr(doc, "manicule_keys", None)
    if keys is None:
        keys = doc.manicule_keys = Keys(doc)
    return keys.page(page)
