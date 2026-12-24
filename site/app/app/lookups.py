import http.client  # noqa: F401
import json
import sys
import types
import urllib.request  # noqa: F401
from pathlib import Path
from urllib.error import HTTPError, URLError

import bridge

try:
    import ssl
except ImportError:
    ssl = types.ModuleType("ssl")
    ssl.SSLCertVerificationError = type("SSLCertVerificationError", (OSError,), {})
    ssl.PROTOCOL_TLS_CLIENT = 16
    sys.modules["ssl"] = ssl

import capture  # noqa: E402
import kit_media  # noqa: E402
from lib import lookup  # noqa: E402

CLOSED = "That site does not share its details"
CLOSED_PICTURE = "That site does not share its pictures. Save it, then insert it from your files"
BOOKS = {}
TURN = {"found": {}}


class NeedWeb(BaseException):
    pass


class Done:
    def __init__(self, value=None, error=None, line=None):
        self.value, self.error, self.line = value, error, line

    def result(self):
        if self.line is not None:
            raise NeedWeb(self.line.wanted)
        if self.error is not None:
            raise self.error
        return self.value


class Line:
    def __init__(self, *_, **__):
        self.wanted = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def submit(self, run, *args):
        try:
            return Done(run(*args))
        except NeedWeb as need:
            self.wanted += need.args[0]
            return Done(line=self)
        except Exception as error:
            return Done(error=error)

    def map(self, run, items):
        return [job.result() for job in [self.submit(run, item) for item in items]]


def web(url, accept):
    found = TURN["found"].get(url)
    if found is None:
        raise NeedWeb([[url, accept]])
    return found, Path(found["file"]).read_bytes() if found.get("file") else b""


def lookup_fetch(url, accept="*/*", timeout=0):
    found, body = web(url, accept)
    status = found["status"]
    if status in {404, 410}:
        raise lookup.NotFound("Not found")
    if status in {401, 403, 429}:
        raise lookup.NotFound("The site refused the lookup")
    if status >= 400:
        raise lookup.NotFound(f"The site answered with error {status}")
    if not status:
        raise lookup.NotFound("Timed out" if found.get("late") else CLOSED if "html" in accept and not found.get("offline") else "No connection")
    return body[: lookup.LIMIT], found["final"], found["charset"], found["type"]


def media_fetch(url, accept="*/*", limit=kit_media.PICTURE_LIMIT, timeout=0):
    found, body = web(url, accept)
    status = found["status"]
    if status >= 400:
        raise kit_media.Problem(kit_media.offline(HTTPError(url, status, "", {}, None)))
    if not status:
        shut = "" if found.get("late") or found.get("offline") else CLOSED if "html" in accept else CLOSED_PICTURE if "image" in accept else ""
        raise kit_media.Problem(shut or kit_media.offline(TimeoutError() if found.get("late") else URLError("offline")))
    if len(body) > limit:
        raise kit_media.Problem("That file is too large")
    return body, found["type"], found["final"]


def page_fetch(url):
    try:
        body, _, charset, kind = lookup_fetch(url, "text/html,application/xhtml+xml")
    except lookup.NotFound as error:
        raise ValueError(str(error)) from error
    if "html" not in kind and "xml" not in kind:
        raise ValueError("That link is not a web page")
    return lookup.decode(body, charset)


lookup.fetch, kit_media.fetch, capture.fetch_page = lookup_fetch, media_fetch, page_fetch
lookup.ThreadPoolExecutor = kit_media.ThreadPoolExecutor = Line


def made_by(name, body, essay):
    if name == "reference":
        return lookup.preview(body.get("fields") or {}, body.get("style") or "apa")
    if name == "source_paste":
        return capture.source_from_paste(str(body.get("text", ""))[:4000], {})
    if name == "source_view":
        return capture.source_view(essay, body.get("fields") or {}, bool(body.get("refresh")))
    made = kit_media.handle(name.split("/")[-1], body, essay)
    if name.endswith("/titles") and made.get("error") and any(not found["status"] and not found.get("late") and not found.get("offline") for found in TURN["found"].values()):
        made["error"] = CLOSED
    return made


def answer(turn, name, body, essay, got):
    TURN["found"] = BOOKS.setdefault(turn, {})
    TURN["found"].update(got)
    essay = Path(essay) if essay else None
    try:
        made = {"made": made_by(name, body, essay)}
    except NeedWeb as need:
        return json.dumps({"web": need.args[0]})
    except bridge.NeedPackages as need:
        return json.dumps({"packages": list(need.args[0])})
    except ValueError as error:
        made = {"made": {"error": str(error)}}
    BOOKS.pop(turn, None)
    if name == "source_view" and essay is not None:
        file = capture.view_file(essay, *capture.view_target(body.get("fields") or {}))
        if file is not None and file.is_file():
            made["file"] = str(file)
    return json.dumps(made)
