import base64
import hashlib
import json
import math
import secrets
import sys
import tempfile
import time
import urllib.error
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent

sys.path.insert(0, str(STUDIO))

import anchor  # noqa: E402
import ebfile  # noqa: E402
import record  # noqa: E402
import tsa  # noqa: E402
from tsa import encode, integer, kids, make_int, make_oid, node  # noqa: E402

START = 1_800_000_000.0
SECRET = "The tide pool is a small ocean that the moon empties twice a day."


class Clock:
    def __init__(self, start=START):
        self.now = start

    def __call__(self):
        return self.now


def probable(number):
    for small in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if number % small == 0:
            return number == small
    odd, power = number - 1, 0
    while odd % 2 == 0:
        odd, power = odd // 2, power + 1
    for _ in range(24):
        value = pow(secrets.randbelow(number - 3) + 2, odd, number)
        if value in (1, number - 1):
            continue
        for _ in range(power - 1):
            value = pow(value, 2, number)
            if value == number - 1:
                break
        else:
            return False
    return True


def prime(bits):
    while True:
        value = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if probable(value):
            return value


class Key:
    def __init__(self, bits=1024):
        while True:
            first, second = prime(bits // 2), prime(bits // 2)
            phi = (first - 1) * (second - 1)
            if first != second and math.gcd(65537, phi) == 1:
                break
        self.n, self.e, self.d = first * second, 65537, pow(65537, -1, phi)

    def sign(self, message):
        info = tsa.digest_info("sha256", hashlib.sha256(message).digest(), True)
        size = (self.n.bit_length() + 7) // 8
        block = b"\x00\x01" + b"\xff" * (size - len(info) - 3) + b"\x00" + info
        return pow(int.from_bytes(block, "big"), self.d, self.n).to_bytes(size, "big")


def name(text):
    return encode(0x30, encode(0x31, encode(0x30, make_oid(tsa.COMMON_NAME) + encode(0x0C, text.encode("utf-8")))))


def when(ms):
    return encode(0x18, (time.strftime("%Y%m%d%H%M%S", time.gmtime(ms // 1000)) + "." + str(ms % 1000).zfill(3) + "Z").encode("ascii"))


def certificate(subject, issuer, key, signer, serial, ca):
    spki = encode(0x30, encode(0x30, make_oid(tsa.RSA) + b"\x05\x00") + encode(0x03, b"\x00" + encode(0x30, make_int(key.n) + make_int(key.e))))
    if ca:
        extension = encode(0x30, make_oid(tsa.LIMITS) + b"\x01\x01\xff" + encode(0x04, encode(0x30, b"\x01\x01\xff")))
    else:
        extension = encode(0x30, make_oid(tsa.KEY_USES) + b"\x01\x01\xff" + encode(0x04, encode(0x30, make_oid(tsa.TIME_STAMPING))))
    kind = encode(0x30, make_oid("1.2.840.113549.1.1.11") + b"\x05\x00")
    body = encode(0xA0, make_int(2)) + make_int(serial) + kind + name(issuer) + encode(0x30, when(0) + when(4_102_444_800_000)) + name(subject) + spki
    tbs = encode(0x30, body + encode(0xA3, encode(0x30, extension)))
    return encode(0x30, tbs + kind + encode(0x03, b"\x00" + signer.sign(tbs)))


class FakeTsa:
    def __init__(self, label="Test"):
        self.root_key, self.key = Key(), Key()
        self.root = certificate(f"{label} Root", f"{label} Root", self.root_key, self.root_key, 1, True)
        self.cert = certificate(f"{label} Stamper", f"{label} Root", self.key, self.root_key, 2, False)
        self.label = label
        self.time = anchor.clock
        self.down = False
        self.seen = []
        self.serial = 0

    def __call__(self, url, body, wait):
        self.seen.append(body)
        if self.down:
            raise urllib.error.URLError("offline")
        parts = kids(node(body)[1])
        return encode(0x30, encode(0x30, make_int(0)) + self.token(parts[1][2], integer(parts[2][1])))

    def token(self, imprint, nonce):
        self.serial += 1
        info = encode(0x30, make_int(1) + make_oid("1.2.3.4") + imprint + make_int(self.serial) + when(self.time()) + make_int(nonce))
        attrs = (
            encode(0x30, make_oid(tsa.CONTENT_TYPE) + encode(0x31, make_oid(tsa.TST_INFO)))
            + encode(0x30, make_oid(tsa.MESSAGE_DIGEST) + encode(0x31, encode(0x04, hashlib.sha256(info).digest())))
            + encode(0x30, make_oid(tsa.SIGNING_CERT_V2) + encode(0x31, encode(0x30, encode(0x30, encode(0x30, encode(0x04, hashlib.sha256(self.cert).digest()))))))
        )
        sid = encode(0x30, name(f"{self.label} Root") + make_int(2))
        signer = encode(0x30, make_int(1) + sid + tsa.algorithm("sha256") + encode(0xA0, attrs) + encode(0x30, make_oid(tsa.RSA) + b"\x05\x00") + encode(0x04, self.key.sign(encode(0x31, attrs))))
        content = encode(0x30, make_oid(tsa.TST_INFO) + encode(0xA0, encode(0x04, info)))
        signed = encode(0x30, make_int(3) + encode(0x31, tsa.algorithm("sha256")) + content + encode(0xA0, self.cert + self.root) + encode(0x31, signer))
        return encode(0x30, make_oid(tsa.SIGNED_DATA) + encode(0xA0, signed))


FAKE = FakeTsa()


def write(essay, clock, seconds, kind, words, delta=0, detail=None, stamp=True):
    clock.now += seconds
    entry = record.append(essay, {"kind": kind, "words": words, "delta": delta, "detail": detail})
    if stamp:
        anchor.nudge(essay, kind)
        anchor.tick()
    return entry


def session(essay, clock, words, minutes, step=20, per=15):
    write(essay, clock, 0, "open", words)
    for _ in range(int(minutes * 60 / step)):
        words += per
        write(essay, clock, step, "type", words, per * 6)
    write(essay, clock, 20, "close", words)
    return words


def honest(folder, clock):
    essay = folder / "Tides.txt"
    essay.write_text(SECRET, encoding="utf-8")
    words = session(essay, clock, 0, 40)
    clock.now += 86400
    session(essay, clock, words, 35)
    return essay


def items(essay):
    return record.events(record.read(record.path_for(essay)))


def judged(essay):
    return anchor.report(essay)


def rehash(events):
    prev = ""
    for event in events:
        event["prev"] = prev
        event["hash"] = record.digest(event)
        prev = event["hash"]
    return "".join(record.canonical(event) + "\n" for event in events)


def test_honest_record_is_time_verified(folder, clock):
    failures = []
    essay = honest(folder, clock)
    found = judged(essay)
    if found["status"] != "verified" or found["flags"] or found["words"] < 0.99 or found["time"] < 0.99 or found["stamps"] < 9:
        failures.append(f"an honest two day record should verify in full: {found}")
    summary = record.summary(essay)
    if any(isinstance(item.get("detail"), dict) and "stamp" in item["detail"] for item in summary["milestones"]) or len(summary["sessions"]) != 2:
        failures.append(f"timestamps must not show up as milestones or sessions: {summary['milestones'][:2]} {len(summary['sessions'])}")
    out = folder / "Tides.manicule"
    seal = ebfile.pack(essay, out)
    checked = ebfile.verify(out)
    if not checked["ok"] or checked["stamps"]["status"] != "verified" or not seal["stamps"]:
        failures.append(f"the shared file should verify with its timestamps: {checked['reasons']} {checked.get('stamps')}")
    log = zipfile.ZipFile(out).read("record.jsonl").decode("utf-8")
    last_two = record.events(log)[-2:]
    if not record.stamped(last_two[0]) or not last_two[1]["detail"].get("sealed"):
        failures.append("sharing should take a timestamp right before the seal, and the seal stays last")
    if seal["stamps"][0]["head"] != seal["head"]:
        failures.append("the seal timestamp must cover the sealed record")
    return failures


def test_scripted_history_is_flagged(folder, clock):
    failures = []
    essay = folder / "Fake.txt"
    essay.write_text(SECRET, encoding="utf-8")
    words = 0
    for day in range(3):
        clock.now = START + day * 86400
        write(essay, clock, 0, "open", words, stamp=False)
        for _ in range(60):
            words += 12
            write(essay, clock, 25, "type", words, 70, stamp=False)
        write(essay, clock, 20, "close", words, stamp=False)
    clock.now += 86400
    anchor.now(essay)
    found = judged(essay)
    if found["status"] == "verified" or "late" not in found["flags"] or found["words"] != 0:
        failures.append(f"a history made up and stamped once at the end must not verify: {found}")
    other = folder / "Fast.txt"
    other.write_text(SECRET, encoding="utf-8")
    truth = Clock(START + 10 * 86400)
    FAKE.time = lambda: int(truth() * 1000)
    clock.now = START
    words = 0
    write(other, clock, 0, "open", 0)
    for _ in range(4):
        for _ in range(30):
            words += 12
            write(other, clock, 25, "type", words, 70, stamp=False)
        truth.now += 2
        write(other, clock, 25, "milestone", words, 0, "part")
    found = judged(other)
    if found["status"] == "verified" or "clock" not in found["flags"] or "jump" not in found["flags"]:
        failures.append(f"a scripted history stamped in seconds must show a clock mismatch and fast jumps: {found}")
    return failures


def test_backdated_events_are_flagged(folder, clock):
    failures = []
    essay = folder / "Late.txt"
    essay.write_text(SECRET, encoding="utf-8")
    truth = Clock(clock.now)
    FAKE.time = lambda: int(truth() * 1000)
    words = 0
    write(essay, clock, 0, "open", 0)
    for _ in range(60):
        words += 10
        clock.now += 20
        truth.now += 20
        write(essay, clock, 0, "type", words, 60)
    clock.now -= 2 * 86400
    for _ in range(30):
        words += 10
        clock.now += 20
        truth.now += 20
        write(essay, clock, 0, "type", words, 60)
    truth.now += 1
    write(essay, clock, 1, "close", words)
    found = judged(essay)
    if found["status"] == "verified" or "clock" not in found["flags"]:
        failures.append(f"events dated two days before their timestamps must be flagged: {found}")
    return failures


def test_burst_between_stamps_is_flagged(folder, clock):
    failures = []
    essay = folder / "Burst.txt"
    essay.write_text(SECRET, encoding="utf-8")
    words = session(essay, clock, 0, 15)
    write(essay, clock, 60, "open", words)
    write(essay, clock, 30, "type", words + 2000, 12000)
    write(essay, clock, 240, "close", words + 2000)
    found = judged(essay)
    if found["status"] == "verified" or "jump" not in found["flags"] or found["jumps"][0]["words"] != 2000:
        failures.append(f"2,000 words typed in five minutes must be flagged: {found}")
    calm = folder / "Calm.txt"
    calm.write_text(SECRET, encoding="utf-8")
    words = session(calm, clock, 0, 15)
    write(calm, clock, 60, "open", words)
    write(calm, clock, 30, "paste", words + 2000, 12000, {"chars": 12000})
    write(calm, clock, 240, "close", words + 2000)
    if "jump" in judged(calm)["flags"]:
        failures.append("a declared paste is shown as a paste, not as a fast jump")
    return failures


def test_tampered_tokens_fail(folder, clock):
    failures = []
    essay = honest(folder, clock)
    events = items(essay)
    spots = [index for index, event in enumerate(events) if record.stamped(event)]
    target = record.path_for(essay)
    original = target.read_text(encoding="utf-8")

    def judge(change):
        copy = json.loads(json.dumps(events))
        change(copy)
        target.write_text(rehash(copy), encoding="utf-8")
        return judged(essay)

    def flip(copy):
        stamp = copy[spots[2]]["detail"]["stamp"]
        token = bytearray(base64.b64decode(stamp["token"]))
        token[-5] ^= 1
        stamp["token"] = base64.b64encode(bytes(token)).decode("ascii")

    def move(copy):
        copy[spots[2]]["detail"]["stamp"]["head"] = copy[spots[2] - 3]["hash"]

    def retime(copy):
        stamp = copy[spots[2]]["detail"]["stamp"]
        token = base64.b64decode(stamp["token"])
        text = time.strftime("%Y%m%d", time.gmtime(START)).encode("ascii")
        stamp["token"] = base64.b64encode(token.replace(text, b"20200101", 1)).decode("ascii")

    for label, change in (("a flipped signature byte", flip), ("a token moved to another entry", move), ("a rewritten time", retime)):
        found = judge(change)
        if found["status"] != "failed" or not found["bad"]:
            failures.append(f"{label} must fail: {found}")
    target.write_text(original, encoding="utf-8")
    rogue = FakeTsa("Rogue")
    kept = tsa.send
    tsa.send = rogue
    try:
        write(essay, clock, 30, "open", 10, stamp=False)
        if anchor.anchor(essay) is not None or record.stamped(items(essay)[-1]):
            failures.append("a token from an authority that is not bundled must never be stored")
    finally:
        tsa.send = kept
        anchor.STATE["offline"] = 0
    head = items(essay)[-1]["hash"]
    small, certs = tsa.compact(rogue.token(encode(0x30, tsa.algorithm("sha256") + encode(0x04, bytes.fromhex(head))), 7))
    record.append(essay, {"kind": "milestone", "words": 10, "detail": {"stamp": anchor.pack({"tsa": "Rogue", "head": head, "token": small, "certs": certs})}})
    if judged(essay)["status"] != "failed":
        failures.append("a timestamp from an authority that is not bundled must fail")
    target.write_text(original, encoding="utf-8")
    out = folder / "Tides.manicule"
    ebfile.pack(essay, out)
    bent = folder / "Bent.manicule"
    with zipfile.ZipFile(out) as source, zipfile.ZipFile(bent, "w") as copy:
        for info in source.infolist():
            data = source.read(info.filename)
            if info.filename == "seal.json":
                seal = json.loads(data)
                token = bytearray(base64.b64decode(seal["stamps"][0]["token"]))
                token[-5] ^= 1
                seal["stamps"][0]["token"] = base64.b64encode(bytes(token)).decode("ascii")
                data = json.dumps(seal).encode("utf-8")
            copy.writestr(info, data)
    checked = ebfile.verify(bent)
    if checked["ok"] or "A date confirmed online does not match" not in checked["reasons"]:
        failures.append(f"a broken seal timestamp must fail verification: {checked['reasons']}")
    return failures


def test_offline_queue_stamps_later(folder, clock):
    failures = []
    essay = folder / "Plane.txt"
    essay.write_text(SECRET, encoding="utf-8")
    FAKE.down = True
    words = 0
    write(essay, clock, 0, "open", 0)
    for _ in range(40):
        words += 10
        write(essay, clock, 20, "type", words, 60)
    typed = items(essay)
    if any(record.stamped(event) for event in typed) or len(typed) != 41:
        failures.append(f"offline writing must keep every event and add no stamps: {len(typed)}")
    pending = anchor.WANT.get(str(essay))
    if not pending or pending["fails"] < 2:
        failures.append(f"a failed stamp should wait and retry: {pending}")
    anchor.anchor(essay)
    asked = len(FAKE.seen)
    started = time.monotonic()
    if anchor.now(essay) or len(FAKE.seen) != asked or time.monotonic() - started > 0.5:
        failures.append("while offline, sharing must not wait on the network again")
    FAKE.down = False
    clock.now += 400
    anchor.tick()
    now = items(essay)
    if len(now) != 42 or not record.stamped(now[-1]) or now[-1]["detail"]["stamp"]["head"] != now[-2]["hash"]:
        failures.append("back online, the queue should stamp the newest entry, covering everything typed offline")
    if not record.check(record.read(record.path_for(essay)))["ok"]:
        failures.append("the record must stay whole")
    if str(essay) in anchor.WANT:
        failures.append("nothing should stay queued once stamped")
    return failures


def test_only_the_hash_leaves(folder, clock):
    failures = []
    FAKE.seen.clear()
    essay = honest(folder, clock)
    hashes = {bytes.fromhex(event["hash"]) for event in items(essay)}
    for body in FAKE.seen:
        parts = kids(node(body)[1])
        imprint = kids(parts[1][1])
        if len(body) > 80 or imprint[1][1] not in hashes or SECRET.encode("utf-8")[:12] in body:
            failures.append(f"a request must carry only a chain hash: {body.hex()[:80]}")
            break
    if not FAKE.seen:
        failures.append("no request was made")
    return failures


def test_old_files_still_open(folder, clock):
    failures = []
    anchor.ENABLED = False
    try:
        essay = folder / "Old.txt"
        essay.write_text(SECRET, encoding="utf-8")
        session(essay, clock, 0, 10)
        out = folder / "Old.manicule"
        ebfile.pack(essay, out)
    finally:
        anchor.ENABLED = True
    old = folder / "Older.manicule"
    with zipfile.ZipFile(out) as source, zipfile.ZipFile(old, "w") as copy:
        for info in source.infolist():
            data = source.read(info.filename)
            if info.filename == "seal.json":
                seal = json.loads(data)
                seal.pop("stamps", None)
                data = json.dumps(seal).encode("utf-8")
            copy.writestr(info, data)
    checked = ebfile.verify(old)
    if not checked["ok"] or checked["stamps"]["status"] != "none":
        failures.append(f"an old file should still verify, marked as having no timestamps: {checked}")
    opened = ebfile.unpack(old, folder / "opened")
    if not opened.is_file() or judged(opened)["status"] != "none" or not record.summary(opened)["ok"]:
        failures.append("an old file should still open and show no timestamps")
    return failures


def test_live_round_trip(folder, clock):
    failures = []
    for server in tsa.SERVERS:
        head = hashlib.sha256(secrets.token_bytes(32)).hexdigest()
        started = time.monotonic()
        try:
            found = tsa.ask(*server, head)
        except OSError as error:
            failures.append(f"{server[0]}: {error}")
            continue
        if not found or not tsa.check(found["token"], head, found["certs"])["ok"]:
            failures.append(f"{server[0]} gave no valid token")
            continue
        drift = found["time"] - int(time.time() * 1000)
        print(f"     {server[0]}: {tsa.check(found['token'], head, found['certs'])['by']}, {len(found['token'])} byte token, {round(time.monotonic() - started, 2)} s, clock drift {drift} ms")
        if abs(drift) > 120000:
            failures.append(f"{server[0]} time is far from this computer's clock: {drift} ms")
    record.CLOCK = time.time
    essay = folder / "Live.txt"
    essay.write_text(SECRET, encoding="utf-8")
    record.append(essay, {"kind": "open", "words": 0})
    anchor.anchor(essay)
    record.append(essay, {"kind": "type", "words": 14, "delta": 70})
    out = folder / "Live.manicule"
    seal = ebfile.pack(essay, out)
    checked = ebfile.verify(out)
    print(f"     shared file: {checked['stamps']['stamps']} in the record, {len(seal['stamps'])} on the seal, status {checked['stamps']['status']}, flags {checked['stamps']['flags']}")
    if not checked["ok"] or not seal["stamps"] or checked["stamps"]["bad"]:
        failures.append(f"a real shared file should verify with real timestamps: {checked['reasons']} {checked['stamps']}")
    return failures


def test_starting_text_is_not_new_writing(folder, clock):
    failures = []
    essay = folder / "Imported.txt"
    essay.write_text(SECRET, encoding="utf-8")
    write(essay, clock, 0, "open", 887)
    found = judged(essay)
    if found["flags"] or found["status"] in ("unverified", "partial", "failed") or found["grown"]:
        failures.append(f"a document opened with text and nothing written must raise nothing: {found}")
    words = session(essay, clock, 887, 30)
    found = judged(essay)
    if found["status"] != "verified" or "late" in found["flags"] or found["words"] < 0.99 or found["grown"] != words - 887:
        failures.append(f"text that was there at the first open is not new writing: {found}")
    summary = record.summary(essay)
    if summary["earlier"] != 887:
        failures.append(f"the summary should say how much text was there at the start: {summary['earlier']}")
    return failures


def test_record_summary_counts_only_real_sessions(folder, clock):
    failures = []
    essay = folder / "Diary.txt"
    essay.write_text(SECRET, encoding="utf-8")
    words = session(essay, clock, 0, 20)
    clock.now += 3600
    write(essay, clock, 0, "open", words)
    write(essay, clock, 30, "close", words)
    clock.now += 3600
    ebfile.pack(essay, folder / "Diary.manicule")
    found = record.summary(essay)
    if len(found["sessions"]) != 1 or found["minutes"] > 21:
        failures.append(f"opening to read and sharing later must not add sessions: {found['sessions']} {found['minutes']}")
    if [bool(item["detail"].get("sealed")) for item in found["milestones"] if isinstance(item["detail"], dict)] != [True]:
        failures.append(f"the share should stay a milestone: {found['milestones']}")
    return failures


def test_record_summary_counts_outside_text(folder, clock):
    failures = []
    essay = folder / "Outside.txt"
    first = "One two three four five."
    essay.write_text(first, encoding="utf-8")
    record.append(essay, {"kind": "open", "words": 5, "detail": {"text": first}})
    clock.now += 20
    record.append(essay, {"kind": "type", "words": 7, "delta": 12, "detail": {"ops": [[24, 0, " six seven.", 0, 0]], "sum": record.crc(record.units(first + " six seven."))}})
    record.append(essay, {"kind": "close", "words": 7})
    clock.now += 3600
    later = first + " six seven." + " Eight nine ten eleven twelve thirteen."
    record.append(essay, {"kind": "open", "words": 13, "detail": {"text": later}})
    found = record.summary(essay)
    if found["earlier"] != 5 or found["changed"] != 6 or found["outside"] < 30 or found["typed"] != 12:
        failures.append(f"text changed outside the app must be counted as not typed here: {found['earlier']} {found['changed']} {found['outside']} {found['typed']}")
    return failures


def test_steady_clock_offset_is_not_flagged(folder, clock):
    failures = []
    FAKE.time = lambda: int((clock() + 2 * 3600) * 1000)
    essay = honest(folder, clock)
    found = judged(essay)
    if found["status"] != "verified" or "clock" in found["flags"] or abs(found["offset"] - 2 * 3600 * 1000) > 60000:
        failures.append(f"a computer clock that is steadily two hours off is not a mismatch: {found}")
    return failures


def test_writing_after_a_pause_is_stamped_at_once(folder, clock):
    failures = []
    essay = folder / "Pause.txt"
    essay.write_text(SECRET, encoding="utf-8")
    words = session(essay, clock, 0, 12)
    write(essay, clock, 0, "open", words)
    for _ in range(3):
        for _ in range(20):
            words += 15
            write(essay, clock, 20, "type", words, 90)
        clock.now += 4 * 60
        anchor.tick()
        clock.now += 40 * 60
        anchor.tick()
    write(essay, clock, 20, "close", words)
    found = judged(essay)
    if found["status"] != "verified" or found["words"] < 0.95:
        failures.append(f"writing that resumes after a long pause should be timed from its first edit: {found}")
    return failures


def test_stamping_survives_errors(folder, clock):
    failures = []
    essay = folder / "Rough.txt"
    essay.write_text(SECRET, encoding="utf-8")
    kept = tsa.send

    def broken(url, body, wait):
        raise KeyError("odd answer")

    tsa.send = broken
    try:
        write(essay, clock, 0, "open", 0)
    except Exception as error:
        failures.append(f"an odd error must not escape the stamping loop: {error!r}")
    finally:
        tsa.send = kept
    pending = anchor.WANT.get(str(essay))
    if not pending or pending["fails"] < 1:
        failures.append(f"the failed stamp should wait and retry: {pending}")
    anchor.STATE["offline"] = 0
    clock.now += 400
    anchor.tick()
    if not record.stamped(items(essay)[-1]):
        failures.append("after an odd error the next tick should stamp again")
    calls = []
    real_loop, real_auto = anchor.loop, anchor.AUTO
    anchor.loop = lambda: (calls.append(1), time.sleep(0.3))
    anchor.AUTO = True
    anchor.STATE["thread"] = None
    try:
        import threading

        crowd = [threading.Thread(target=anchor.nudge, args=(essay, "type")) for _ in range(24)]
        for thread in crowd:
            thread.start()
        for thread in crowd:
            thread.join()
        time.sleep(0.1)
    finally:
        anchor.loop, anchor.AUTO = real_loop, real_auto
        anchor.STATE["thread"] = None
    if len(calls) != 1:
        failures.append(f"only one stamping thread may ever start: {len(calls)}")
    return failures


def test_rename_keeps_the_queue(folder, clock):
    failures = []
    essay = folder / "Untitled document.txt"
    essay.write_text(SECRET, encoding="utf-8")
    FAKE.down = True
    write(essay, clock, 0, "open", 0)
    write(essay, clock, 20, "type", 12, 70)
    write(essay, clock, 20, "close", 12)
    FAKE.down = False
    anchor.STATE["offline"] = 0
    target = folder / "Tides.txt"
    essay.rename(target)
    record.path_for(essay).rename(record.path_for(target))
    anchor.move(essay, target)
    clock.now += 400
    anchor.tick()
    last = items(target)[-1]
    if not record.stamped(last) or last["detail"]["stamp"]["head"] != items(target)[-2]["hash"]:
        failures.append("a stamp waiting for a renamed document should land in the renamed record")
    if str(essay) in anchor.WANT or str(target) in anchor.WANT:
        failures.append(f"nothing should stay queued: {list(anchor.WANT)}")
    return failures


def test_share_never_freezes_on_the_network(folder, clock):
    failures = []
    essay = folder / "Slow.txt"
    essay.write_text(SECRET, encoding="utf-8")
    session(essay, clock, 0, 10)
    kept = tsa.send

    def stuck(url, body, wait):
        time.sleep(12)
        raise urllib.error.URLError("slow")

    tsa.send = stuck
    started = time.monotonic()
    try:
        out = folder / "Slow.manicule"
        seal = ebfile.pack(essay, out)
    finally:
        tsa.send = kept
    took = time.monotonic() - started
    if took > 2 * (anchor.SHARE_WAIT + 1) + 1:
        failures.append(f"sharing waited {took:.1f} s on a stuck network")
    if seal["stamps"] or not ebfile.verify(out)["ok"]:
        failures.append("an offline share should still seal and verify, with no timestamps")
    return failures


def test_seal_is_last_even_when_an_event_lands_after_it(folder, clock):
    failures = []
    essay = folder / "Busy.txt"
    essay.write_text(SECRET, encoding="utf-8")
    session(essay, clock, 0, 5)
    real = record.append

    def crowded(essay_path, event, *args, **kwargs):
        made = real(essay_path, event, *args, **kwargs)
        if event.get("kind") == "milestone" and isinstance(event.get("detail"), dict) and event["detail"].get("sealed"):
            real(essay_path, {"kind": "type", "words": 99, "delta": 3})
        return made

    record.append = crowded
    try:
        out = folder / "Busy.manicule"
        ebfile.pack(essay, out)
    finally:
        record.append = real
    checked = ebfile.verify(out)
    if not checked["ok"]:
        failures.append(f"an event written right after the seal must not break the shared file: {checked['reasons']}")
    return failures


def test_quitting_offline_does_not_hang(folder, clock):
    failures = []
    FAKE.down = True
    for name in ("A", "B", "C", "D"):
        essay = folder / f"{name}.txt"
        essay.write_text(SECRET, encoding="utf-8")
        record.append(essay, {"kind": "open", "words": 0})
        anchor.WANT[str(essay)] = {"first": 0, "fails": 0, "after": 0, "urgent": 1, "last": 0}
    asked = len(FAKE.seen)
    anchor.drain()
    if len(FAKE.seen) - asked > 1:
        failures.append(f"once offline, quitting must not try every queued document: {len(FAKE.seen) - asked} requests")
    return failures


def test_check_cache_stays_small(folder, clock):
    failures = []
    for number in range(tsa.KEEP * 2):
        tsa.check(b"\x30\x00", hashlib.sha256(str(number).encode()).hexdigest())
    if len(tsa.CHECKED) > tsa.KEEP:
        failures.append(f"the token check cache must stay bounded: {len(tsa.CHECKED)}")
    return failures


def test_every_launch_path_turns_stamps_on(folder, clock):
    import os
    import serve

    problems = []
    kept = (os.environ.pop("MANICULE_STAMPS", None), anchor.ENABLED, anchor.WANTED)
    try:
        for env, expected in ((None, True), ("off", False)):
            if env:
                os.environ["MANICULE_STAMPS"] = env
            anchor.ENABLED = not expected
            server, _ = serve.create(watching=False)
            server.server_close()
            if anchor.ENABLED is not expected:
                problems.append(f"create() left ENABLED={anchor.ENABLED} with MANICULE_STAMPS={env}")
            os.environ.pop("MANICULE_STAMPS", None)
    finally:
        if kept[0] is not None:
            os.environ["MANICULE_STAMPS"] = kept[0]
        anchor.ENABLED, anchor.WANTED = kept[1], kept[2]
    return problems


TESTS = [
    test_every_launch_path_turns_stamps_on,
    test_honest_record_is_time_verified,
    test_scripted_history_is_flagged,
    test_backdated_events_are_flagged,
    test_burst_between_stamps_is_flagged,
    test_tampered_tokens_fail,
    test_offline_queue_stamps_later,
    test_only_the_hash_leaves,
    test_old_files_still_open,
    test_starting_text_is_not_new_writing,
    test_record_summary_counts_only_real_sessions,
    test_record_summary_counts_outside_text,
    test_steady_clock_offset_is_not_flagged,
    test_writing_after_a_pause_is_stamped_at_once,
    test_stamping_survives_errors,
    test_rename_keeps_the_queue,
    test_share_never_freezes_on_the_network,
    test_seal_is_last_even_when_an_event_lands_after_it,
    test_quitting_offline_does_not_hang,
    test_check_cache_stays_small,
]


def main():
    live = "--live" in sys.argv
    chosen = [test_live_round_trip] if live else TESTS
    kept = (tsa.send, tsa.SERVERS, tsa.ROOTS, anchor.AUTO, anchor.ENABLED)
    failures, passed = [], 0
    try:
        anchor.AUTO, anchor.ENABLED = False, True
        if not live:
            tsa.send, tsa.SERVERS, tsa.ROOTS = FAKE, (("Test", "http://tsa.invalid"),), [tsa.Cert(FAKE.root)]
        for test in chosen:
            anchor.WANT.clear()
            anchor.STATE["offline"] = 0
            tsa.CHECKED.clear()
            FAKE.time, FAKE.down = anchor.clock, False
            tsa.LAST.clear()
            with tempfile.TemporaryDirectory() as temp:
                record.CLOCK = Clock()
                found = test(Path(temp), record.CLOCK)
            if found:
                failures += [f"{test.__name__}: {line}" for line in found]
                print(f"FAIL {test.__name__}")
            else:
                passed += 1
                print(f"ok   {test.__name__}")
    finally:
        record.CLOCK = record.time.time
        tsa.send, tsa.SERVERS, tsa.ROOTS, anchor.AUTO, anchor.ENABLED = kept
    print(f"{passed}/{len(chosen)} passed")
    if failures:
        print("\n".join(failures))
        sys.exit(1)
    print("OK: timestamps verify, fakes and tampering are caught, offline work is stamped later, old files still open")


if __name__ == "__main__":
    main()
