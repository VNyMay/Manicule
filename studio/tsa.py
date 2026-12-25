import base64
import calendar
import functools
import hashlib
import http.client
import queue
import re
import secrets
import threading
import time
import urllib.request
from pathlib import Path

ROOTS_FILE = Path(__file__).resolve().parent / "stamp-roots.pem"
SERVERS = (("DigiCert", "http://timestamp.digicert.com"), ("Sectigo", "http://timestamp.sectigo.com"))
SPACING = {"Sectigo": 15}
WAIT = 8
LOCK = threading.Lock()
LAST = {}
CHECKED = {}
KEEP = 256
SIGNED_DATA = "1.2.840.113549.1.7.2"
TST_INFO = "1.2.840.113549.1.9.16.1.4"
CONTENT_TYPE = "1.2.840.113549.1.9.3"
MESSAGE_DIGEST = "1.2.840.113549.1.9.4"
SIGNING_CERT = "1.2.840.113549.1.9.16.2.12"
SIGNING_CERT_V2 = "1.2.840.113549.1.9.16.2.47"
TIME_STAMPING = "1.3.6.1.5.5.7.3.8"
KEY_USES = "2.5.29.37"
LIMITS = "2.5.29.19"
KEY_ID = "2.5.29.14"
COMMON_NAME = "2.5.4.3"
RSA = "1.2.840.113549.1.1.1"
SHA256 = "2.16.840.1.101.3.4.2.1"
DIGESTS = {"1.3.14.3.2.26": "sha1", SHA256: "sha256", "2.16.840.1.101.3.4.2.2": "sha384", "2.16.840.1.101.3.4.2.3": "sha512"}
NAMED = {name: number for number, name in DIGESTS.items()}
SIGNATURES = {"1.2.840.113549.1.1.11": "sha256", "1.2.840.113549.1.1.12": "sha384", "1.2.840.113549.1.1.13": "sha512"}
STRONG = ("sha256", "sha384", "sha512")


def node(data, at=0):
    if at + 2 > len(data):
        raise ValueError("short")
    tag, size, head = data[at], data[at + 1], 2
    if size & 0x80:
        count = size & 0x7F
        if not 0 < count <= 4 or at + 2 + count > len(data):
            raise ValueError("length")
        size, head = int.from_bytes(data[at + 2 : at + 2 + count], "big"), 2 + count
    end = at + head + size
    if end > len(data):
        raise ValueError("length")
    return tag, bytes(data[at + head : end]), bytes(data[at:end])


def kids(body):
    found, at = [], 0
    while at < len(body):
        item = node(body, at)
        found.append(item)
        at += len(item[2])
    return found


def encode(tag, body):
    if len(body) < 0x80:
        return bytes([tag, len(body)]) + body
    size = len(body).to_bytes((len(body).bit_length() + 7) // 8, "big")
    return bytes([tag, 0x80 | len(size)]) + size + body


def oid(body):
    numbers, value = [], 0
    for byte in body:
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            numbers.append(value)
            value = 0
    if not numbers:
        return ""
    first = min(2, numbers[0] // 40)
    return ".".join(str(number) for number in [first, numbers[0] - 40 * first, *numbers[1:]])


def make_oid(text):
    numbers = [int(part) for part in text.split(".")]
    out = bytearray()
    for number in [numbers[0] * 40 + numbers[1], *numbers[2:]]:
        chunk = [number & 0x7F]
        number >>= 7
        while number:
            chunk.append(0x80 | (number & 0x7F))
            number >>= 7
        out += bytes(reversed(chunk))
    return encode(0x06, bytes(out))


def integer(body):
    return int.from_bytes(body, "big", signed=True)


def make_int(value):
    return encode(0x02, value.to_bytes(value.bit_length() // 8 + 1, "big", signed=True))


def algorithm(name):
    return encode(0x30, make_oid(NAMED[name]) + b"\x05\x00")


def moment(tag, body):
    text = body.decode("ascii")
    if not text.endswith("Z"):
        raise ValueError("zone")
    whole, _, part = text[:-1].partition(".")
    if tag == 0x17:
        year = int(whole[:2])
        whole = str(1900 + year if year >= 50 else 2000 + year) + whole[2:]
    if len(whole) != 14 or not whole.isdigit():
        raise ValueError("time")
    numbers = [int(whole[:4]), int(whole[4:6]), int(whole[6:8]), int(whole[8:10]), int(whole[10:12]), int(whole[12:14])]
    return calendar.timegm((*numbers, 0, 0, 0)) * 1000 + int((part + "000")[:3])


def common_name(name):
    for group in kids(node(name)[1]):
        for pair in kids(group[1]):
            parts = kids(pair[1])
            if oid(parts[0][1]) == COMMON_NAME:
                return parts[1][1].decode("utf-8", "replace")
    return ""


def public_key(info):
    parts = kids(info[1])
    if oid(kids(parts[0][1])[0][1]) != RSA:
        return None
    numbers = kids(node(parts[1][1][1:])[1])
    return integer(numbers[0][1]), integer(numbers[1][1])


class Cert:
    def __init__(self, data):
        body, self.raw = node(data)[1:]
        tbs, kind, signature = kids(body)[:3]
        fields = kids(tbs[1])
        fields = fields[1:] if fields[0][0] == 0xA0 else fields
        self.tbs, self.serial = tbs[2], integer(fields[0][1])
        self.issuer, self.subject = fields[2][2], fields[4][2]
        start, end = kids(fields[3][1])
        self.start, self.end = moment(start[0], start[1]), moment(end[0], end[1])
        self.kind, self.signature = oid(kids(kind[1])[0][1]), signature[1][1:]
        self.key, self.uses, self.ca, self.key_id = public_key(fields[5]), set(), False, b""
        for item in fields[6:]:
            if item[0] != 0xA3:
                continue
            for extension in kids(kids(item[1])[0][1]):
                parts = kids(extension[1])
                name, value = oid(parts[0][1]), node(parts[-1][1])[1]
                if name == KEY_USES:
                    self.uses = {oid(use[1]) for use in kids(value)}
                elif name == LIMITS:
                    flags = kids(value)
                    self.ca = bool(flags) and flags[0][0] == 0x01 and flags[0][1] != b"\x00"
                elif name == KEY_ID:
                    self.key_id = value
        self.name = common_name(self.subject)


@functools.lru_cache(maxsize=64)
def cert_of(raw):
    return Cert(raw)


def pem(text):
    return [base64.b64decode("".join(block.split())) for block in re.findall(r"-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----", text, re.S)]


def bundled():
    try:
        return [Cert(raw) for raw in pem(ROOTS_FILE.read_text(encoding="ascii"))]
    except (OSError, ValueError, IndexError):
        return []


ROOTS = bundled()


def digest_info(name, digest, empty):
    return encode(0x30, encode(0x30, make_oid(NAMED[name]) + (b"\x05\x00" if empty else b"")) + encode(0x04, digest))


def rsa_ok(key, name, message, signature):
    if not key or name not in STRONG:
        return False
    modulus, exponent = key
    size = (modulus.bit_length() + 7) // 8
    value = int.from_bytes(signature, "big")
    if len(signature) > size or value >= modulus:
        return False
    block = pow(value, exponent, modulus).to_bytes(size, "big")
    digest = hashlib.new(name, message).digest()
    for empty in (True, False):
        info = digest_info(name, digest, empty)
        if size >= len(info) + 11 and block == b"\x00\x01" + b"\xff" * (size - len(info) - 3) + b"\x00" + info:
            return True
    return False


@functools.lru_cache(maxsize=256)
def signed_by(cert, issuer):
    return issuer.subject == cert.issuer and rsa_ok(issuer.key, SIGNATURES.get(cert.kind), cert.tbs, cert.signature)


def chained(cert, pool, at, roots):
    trusted = {root.raw for root in roots}
    current = cert
    for _ in range(8):
        if not current.start <= at <= current.end:
            return False
        if current.raw in trusted:
            return True
        current = next((other for other in [*roots, *pool] if other.raw != current.raw and (other.raw in trusted or other.ca) and signed_by(current, other)), None)
        if current is None:
            return False
    return False


def bound(values, cert):
    if SIGNING_CERT_V2 in values:
        parts = kids(kids(kids(values[SIGNING_CERT_V2][0][1])[0][1])[0][1])
        name = DIGESTS.get(oid(kids(parts[0][1])[0][1])) if parts[0][0] == 0x30 else "sha256"
        wanted = parts[1][1] if parts[0][0] == 0x30 else parts[0][1]
    elif SIGNING_CERT in values:
        name, wanted = "sha1", kids(kids(kids(values[SIGNING_CERT][0][1])[0][1])[0][1])[0][1]
    else:
        return False
    return bool(name) and hashlib.new(name, cert.raw).digest() == wanted


def inspect(token, head, extra, roots):
    parts = kids(node(token)[1])
    if oid(parts[0][1]) != SIGNED_DATA:
        return {"ok": False, "why": "not signed"}
    signed = kids(node(parts[1][1])[1])
    content = kids(signed[2][1])
    if oid(content[0][1]) != TST_INFO:
        return {"ok": False, "why": "not a timestamp"}
    info = node(content[1][1])[1]
    pool = [cert_of(item[2]) for part in signed[3:] if part[0] == 0xA0 for item in kids(part[1])] + [cert_of(raw) for raw in extra]
    signers = kids(signed[-1][1])
    if signed[-1][0] != 0x31 or len(signers) != 1:
        return {"ok": False, "why": "signer"}
    signer = kids(signers[0][1])
    sid, attrs = signer[1], signer[3]
    if attrs[0] != 0xA0:
        return {"ok": False, "why": "signer"}
    name = DIGESTS.get(oid(kids(signer[2][1])[0][1]))
    kind = oid(kids(signer[4][1])[0][1])
    values = {oid(pieces[0][1]): kids(pieces[1][1]) for pieces in (kids(attribute[1]) for attribute in kids(attrs[1]))}
    if CONTENT_TYPE not in values or oid(values[CONTENT_TYPE][0][1]) != TST_INFO:
        return {"ok": False, "why": "not a timestamp"}
    if name not in STRONG or MESSAGE_DIGEST not in values or values[MESSAGE_DIGEST][0][1] != hashlib.new(name, info).digest():
        return {"ok": False, "why": "changed"}
    if sid[0] == 0x30:
        issuer, serial = kids(sid[1])[:2]
        match = lambda cert: cert.issuer == issuer[2] and cert.serial == integer(serial[1])
    else:
        match = lambda cert: cert.key_id == sid[1]
    cert = next((cert for cert in pool + roots if match(cert)), None)
    if cert is None or not bound(values, cert):
        return {"ok": False, "why": "no certificate"}
    if not rsa_ok(cert.key, SIGNATURES.get(kind, name if kind == RSA else None), encode(0x31, attrs[1]), signer[5][1]):
        return {"ok": False, "why": "signature"}
    if TIME_STAMPING not in cert.uses:
        return {"ok": False, "why": "not a timestamp"}
    tst = kids(node(info)[1])
    imprint = kids(tst[2][1])
    if DIGESTS.get(oid(kids(imprint[0][1])[0][1])) != "sha256" or imprint[1][1] != bytes.fromhex(str(head)):
        return {"ok": False, "why": "other hash"}
    when = moment(tst[4][0], tst[4][1])
    if not chained(cert, pool, when, roots):
        return {"ok": False, "why": "untrusted"}
    nonce = next((integer(item[1]) for item in tst[5:] if item[0] == 0x02), None)
    return {"ok": True, "time": when, "by": cert.name, "nonce": nonce}


def check(token, head, extra=(), roots=None):
    roots = ROOTS if roots is None else roots
    key = hashlib.sha256(b"|".join([token, str(head).encode(), *sorted(extra), *(root.raw for root in roots)])).hexdigest()
    if key not in CHECKED and len(CHECKED) >= KEEP:
        CHECKED.clear()
    if key not in CHECKED:
        try:
            CHECKED[key] = inspect(token, head, list(extra), roots)
        except (ValueError, IndexError, KeyError, TypeError, UnicodeDecodeError):
            CHECKED[key] = {"ok": False, "why": "unreadable"}
    return CHECKED[key]


def compact(token):
    parts = kids(node(token)[1])
    signed = kids(node(parts[1][1])[1])
    certs = [item[2] for part in signed[3:] if part[0] == 0xA0 for item in kids(part[1])]
    kept = b"".join(part[2] for index, part in enumerate(signed) if index < 3 or part[0] not in (0xA0, 0xA1))
    return encode(0x30, parts[0][2] + encode(0xA0, encode(0x30, kept))), certs


def request(head, nonce):
    imprint = encode(0x30, algorithm("sha256") + encode(0x04, bytes.fromhex(head)))
    return encode(0x30, make_int(1) + imprint + make_int(nonce) + b"\x01\x01\xff")


def send(url, body, wait):
    asked = urllib.request.Request(url, data=body, headers={"Content-Type": "application/timestamp-query", "User-Agent": "Manicule"})
    with urllib.request.urlopen(asked, timeout=wait) as answer:
        return answer.read(1 << 20)


def ask(name, url, head, wait=WAIT):
    with LOCK:
        if time.monotonic() - LAST.get(name, -1e9) < SPACING.get(name, 0):
            return None
        LAST[name] = time.monotonic()
    nonce = secrets.randbits(62)
    parts = kids(node(send(url, request(head, nonce), wait))[1])
    if len(parts) < 2 or integer(kids(parts[0][1])[0][1]) not in (0, 1):
        return None
    token = parts[1][2]
    found = check(token, head)
    if not found["ok"] or found["nonce"] != nonce:
        return None
    small, certs = compact(token)
    if not check(small, head, certs)["ok"]:
        return None
    return {"tsa": name, "head": head, "token": small, "certs": certs, "time": found["time"]}


def stamp(head, servers=None, wait=WAIT):
    for name, url in SERVERS if servers is None else servers:
        try:
            found = ask(name, url, head, wait)
        except (OSError, ValueError, IndexError, http.client.HTTPException):
            found = None
        if found:
            return found
    return None


def race(head, servers=None, wait=WAIT):
    chosen = list(SERVERS if servers is None else servers)
    if len(chosen) < 2:
        return stamp(head, chosen, wait)
    answers = queue.Queue()
    for server in chosen:
        threading.Thread(target=lambda server=server: answers.put(stamp(head, [server], wait)), daemon=True).start()
    deadline = time.monotonic() + wait + 1
    for _ in chosen:
        try:
            found = answers.get(timeout=max(0.01, deadline - time.monotonic()))
        except queue.Empty:
            return None
        if found:
            return found
    return None


def each(head, servers=None, wait=WAIT):
    chosen = list(SERVERS if servers is None else servers)
    found = [None] * len(chosen)

    def run(index):
        found[index] = stamp(head, [chosen[index]], wait)

    threads = [threading.Thread(target=run, args=(index,), daemon=True) for index in range(len(chosen))]
    for thread in threads:
        thread.start()
    deadline = time.monotonic() + wait + 1
    for thread in threads:
        thread.join(max(0, deadline - time.monotonic()))
    return [item for item in list(found) if item]
