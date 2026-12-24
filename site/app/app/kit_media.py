import json
import re
import ssl
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urljoin, urlparse
from urllib.request import Request, urlopen

from lib import lookup

AGENT = "Manicule/1.0"
TIMEOUT = 12
PICTURE_LIMIT = 15_000_000
COMMONS = "https://commons.wikimedia.org/w/api.php"
OPENVERSE = "https://api.openverse.org/v1/images/"
KINDS = {b"\xff\xd8\xff": ".jpg", b"\x89PNG\r\n\x1a\n": ".png", b"GIF8": ".gif", b"RIFF": ".webp"}
FIELDS = "Artist|LicenseShortName|LicenseUrl|ObjectName|AttributionRequired|UsageTerms|Credit"
LICENCES = {"by": "CC BY", "by-sa": "CC BY-SA", "cc0": "CC0", "pdm": "Public Domain Mark", "by-nd": "CC BY-ND", "by-nc": "CC BY-NC", "by-nc-sa": "CC BY-NC-SA", "by-nc-nd": "CC BY-NC-ND"}
OPEN = {"by", "by-sa", "cc0", "pdm"}


class Problem(Exception):
    pass


def offline(error):
    if isinstance(error, HTTPError):
        if error.code == 429:
            return "The picture library is busy. Try again in a minute"
        if error.code in {401, 403}:
            return "The site refused the request"
        if error.code in {404, 410}:
            return "Not found"
        return f"The site answered with error {error.code}"
    reason = getattr(error, "reason", error)
    if isinstance(reason, TimeoutError) or "timed out" in str(reason).lower():
        return "The search took too long. Try again"
    return "You are offline. Search needs the internet; everything else works without it"


def fetch(url, accept="*/*", limit=PICTURE_LIMIT, timeout=TIMEOUT):
    request = Request(url, headers={"User-Agent": AGENT, "Accept": accept})

    def read(context=None):
        with urlopen(request, timeout=timeout, context=context) as response:
            return response.read(limit + 1), response.headers.get_content_type(), response.geturl()

    try:
        try:
            body, kind, final = read()
        except URLError as error:
            context = lookup.system_context() if isinstance(getattr(error, "reason", None), ssl.SSLCertVerificationError) else None
            if context is None:
                raise
            body, kind, final = read(context)
    except (HTTPError, URLError, TimeoutError, OSError) as error:
        raise Problem(offline(error)) from error
    if len(body) > limit:
        raise Problem("That file is too large")
    return body, kind, final


def fetch_json(url):
    body, _, _ = fetch(url, "application/json", 4_000_000)
    try:
        return json.loads(body.decode("utf-8", errors="replace"))
    except ValueError as error:
        raise Problem("The answer could not be read") from error


def plain(text, limit=120):
    text = lookup.tidy(re.sub(r"<br\s*/?>", " ", str(text or ""), flags=re.I))
    return text if len(text) <= limit else text[: limit - 1].rstrip(" ,;") + "\u2026"


def link_safe(url):
    return str(url or "").replace(" ", "%20").replace("(", "%28").replace(")", "%29")


def credit_line(title, creator, licence, licence_url, landing, where):
    name = f'"{title}"' if title else "Picture"
    named = f"[{name}]({link_safe(landing)})" if landing else name
    who = f" by {creator}" if creator and creator.lower() not in {"unknown", "unknown author", "anonymous"} else ""
    terms = f"[{licence}]({link_safe(licence_url)})" if licence and licence_url else licence or ""
    return f"Photo: {named}{who}, {terms}, via {where}".replace(", , ", ", ")


def commons_licence(meta):
    short = plain(meta.get("LicenseShortName", {}).get("value", ""), 60)
    if re.search(r"public domain|^pd\b|cc0", short, re.I):
        return "public domain" if not re.search(r"cc0", short, re.I) else "CC0", meta.get("LicenseUrl", {}).get("value", "")
    return short, meta.get("LicenseUrl", {}).get("value", "")


def commons_item(page):
    info = (page.get("imageinfo") or [{}])[0]
    meta = info.get("extmetadata") or {}
    if info.get("mime") not in {"image/jpeg", "image/png", "image/webp", "image/gif"}:
        return None
    title = plain(meta.get("ObjectName", {}).get("value") or re.sub(r"^File:|\.\w+$", "", page.get("title", "")), 90)
    creator = plain(meta.get("Artist", {}).get("value", ""), 70)
    licence, licence_url = commons_licence(meta)
    landing = info.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{quote(page.get('title', ''))}"
    return {
        "source": "commons",
        "id": page.get("title", ""),
        "title": title,
        "creator": creator,
        "licence": licence,
        "thumb": info.get("thumburl") or info.get("url", ""),
        "width": info.get("width", 0),
        "height": info.get("height", 0),
        "landing": landing,
        "credit": credit_line(title, creator, licence, licence_url, landing, "Wikimedia Commons"),
    }


def search_commons(query, page):
    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": "6",
        "gsrlimit": "30",
        "gsroffset": str(page * 30),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": "330",
        "iiextmetadatafilter": FIELDS,
    }
    data = fetch_json(f"{COMMONS}?{urlencode(params)}")
    pages = sorted((data.get("query") or {}).get("pages") or [], key=lambda item: item.get("index", 0))
    return [item for item in (commons_item(page) for page in pages) if item]


def openverse_item(item):
    licence_key = str(item.get("license") or "").lower()
    if licence_key not in OPEN:
        return None
    licence = LICENCES.get(licence_key, licence_key.upper())
    if licence_key not in {"pdm"} and item.get("license_version"):
        licence += f" {item['license_version']}"
    provider = str(item.get("source") or item.get("provider") or "").replace("_", " ").title()
    where = f"Openverse ({provider})" if provider else "Openverse"
    title = plain(item.get("title") or "", 90)
    creator = plain(item.get("creator") or "", 70)
    landing = item.get("foreign_landing_url") or ""
    return {
        "source": "openverse",
        "id": item.get("url", ""),
        "title": title,
        "creator": creator,
        "licence": licence,
        "thumb": item.get("thumbnail") or item.get("url", ""),
        "width": item.get("width") or 0,
        "height": item.get("height") or 0,
        "landing": landing,
        "credit": credit_line(title, creator, licence, item.get("license_url") or "", landing, where),
    }


def search_openverse(query, page):
    params = {"q": query, "page_size": "30", "page": str(page + 1), "license_type": "commercial,modification"}
    data = fetch_json(f"{OPENVERSE}?{urlencode(params)}")
    return [found for found in (openverse_item(item) for item in data.get("results") or []) if found]


def search(body):
    query = re.sub(r"\s+", " ", str(body.get("query") or "")).strip()[:120]
    if not query:
        return {"items": []}
    page = max(0, min(int(body.get("page") or 0), 20))
    where = search_openverse if body.get("source") == "openverse" else search_commons
    try:
        return {"items": where(query, page)}
    except Problem as error:
        return {"error": str(error)}


def assets(essay_path):
    if essay_path is None:
        raise Problem("Open a document first")
    folder = Path(essay_path).parent / "assets"
    folder.mkdir(exist_ok=True)
    return folder


def save(essay_path, name, data):
    suffix = next((ending for magic, ending in KINDS.items() if data.startswith(magic)), None)
    if suffix is None:
        raise Problem("That is not a picture")
    folder = assets(essay_path)
    stem = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:48].strip("-") or "picture"
    target = folder / f"{stem}{suffix}"
    number = 2
    while target.exists():
        if target.read_bytes() == data:
            return target.relative_to(Path(essay_path).parent).as_posix()
        target = folder / f"{stem}-{number}{suffix}"
        number += 1
    target.write_bytes(data)
    return target.relative_to(Path(essay_path).parent).as_posix()


def commons_original(title):
    params = {"action": "query", "format": "json", "formatversion": "2", "titles": title, "prop": "imageinfo", "iiprop": "url|size|mime", "iiurlwidth": "1920"}
    data = fetch_json(f"{COMMONS}?{urlencode(params)}")
    info = (((data.get("query") or {}).get("pages") or [{}])[0].get("imageinfo") or [{}])[0]
    if info.get("width", 0) <= 2600 and info.get("size", 0) <= 9_000_000:
        return info.get("url") or info.get("thumburl")
    return info.get("thumburl") or info.get("url")


def take_picture(body, essay_path):
    item = body.get("item") or {}
    try:
        if item.get("source") == "commons":
            url = commons_original(str(item.get("id") or ""))
        else:
            url = str(item.get("id") or "")
        if not url or urlparse(url).scheme not in {"http", "https"}:
            raise Problem("That picture has no address")
        data, _, _ = fetch(url, "image/*")
        path = save(essay_path, str(item.get("title") or "picture"), data)
    except Problem as error:
        return {"error": str(error)}
    return {"path": path, "credit": str(item.get("credit") or ""), "title": str(item.get("title") or "")}


def picture_from(url, essay_path, name):
    if not url or urlparse(url).scheme not in {"http", "https"}:
        return ""
    try:
        data, _, _ = fetch(url, "image/*", 8_000_000)
        return save(essay_path, name, data)
    except Problem:
        return ""


def page_card(body, essay_path):
    url = str(body.get("url") or "").strip()
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url if re.match(r"^[\w-]+(\.[\w-]+)+", url) else ""
    if not url:
        return {"error": "Paste a web address"}
    try:
        markup, kind, final = fetch(url, "text/html,application/xhtml+xml", 3_000_000)
    except Problem as error:
        return {"error": str(error)}
    if "html" not in kind and "xml" not in kind:
        return {"error": "That address is not a web page"}
    text = lookup.decode(markup, "")
    page = lookup.Page()
    try:
        page.feed(text)
        page.close()
    except Exception:
        pass
    site = page.first("og:site_name", "application-name") or lookup.host_name(final or url)
    title = lookup.strip_site(page.first("og:title", "twitter:title") or page.title or "", site)
    about = plain(page.first("og:description", "description", "twitter:description"), 220)
    image = page.first("og:image", "og:image:url", "twitter:image")
    saved = picture_from(urljoin(final or url, image), essay_path, title or site) if image else ""
    return {"link": url, "title": plain(title, 160), "site": plain(site, 60), "about": about, "image": saved}


def video_id(url):
    parts = urlparse(url)
    host = parts.netloc.lower().removeprefix("www.").removeprefix("m.")
    if host == "youtu.be":
        return parts.path.strip("/").split("/")[0]
    if host.endswith("youtube.com"):
        match = re.search(r"(?:v=|/shorts/|/embed/|/live/)([\w-]{11})", url)
        return match.group(1) if match else ""
    return ""


def video_card(body, essay_path):
    url = str(body.get("url") or "").strip()
    if not re.match(r"^https?://", url, re.I):
        return {"error": "Paste a video address"}
    host = lookup.host_name(url)
    if host.endswith("youtube.com") or host == "youtu.be":
        endpoint = "https://www.youtube.com/oembed?format=json&url="
    elif host.endswith("vimeo.com"):
        endpoint = "https://vimeo.com/api/oembed.json?url="
    else:
        found = page_card(body, essay_path)
        if found.get("error"):
            return found
        return {"link": url, "title": found.get("title", ""), "channel": found.get("site", ""), "image": found.get("image", ""), "length": ""}
    try:
        data = fetch_json(endpoint + quote(url, safe=""))
    except Problem as error:
        return {"error": str(error)}
    title = plain(data.get("title"), 160)
    image = ""
    ident = video_id(url)
    for candidate in ([f"https://i.ytimg.com/vi/{ident}/maxresdefault.jpg", f"https://i.ytimg.com/vi/{ident}/hqdefault.jpg"] if ident else []) + [data.get("thumbnail_url") or ""]:
        image = picture_from(candidate, essay_path, title or "video")
        if image:
            break
    seconds = data.get("duration")
    length = ""
    if isinstance(seconds, (int, float)) and seconds > 0:
        hours, rest = divmod(int(seconds), 3600)
        length = f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60}:{rest % 60:02d}"
    return {"link": url, "title": title, "channel": plain(data.get("author_name"), 60), "image": image, "length": length}


def link_titles(body, essay_path):
    links = [str(link) for link in (body.get("links") or []) if re.match(r"^https?://", str(link), re.I)][:16]

    def one(link):
        try:
            markup, kind, final = fetch(link, "text/html,application/xhtml+xml", 2_000_000)
        except Problem:
            return link, ""
        page = lookup.Page()
        try:
            page.feed(lookup.decode(markup, ""))
            page.close()
        except Exception:
            pass
        site = page.first("og:site_name", "application-name") or lookup.host_name(final or link)
        return link, plain(lookup.strip_site(page.first("og:title", "twitter:title") or page.title or "", site), 140)

    with ThreadPoolExecutor(max_workers=6) as pool:
        found = dict(pool.map(one, links))
    if links and not any(found.values()):
        return {"error": "No titles could be found. Check the internet connection", "titles": found}
    return {"titles": found}


def book_card(body, essay_path):
    isbn = re.sub(r"[^\dXx]", "", str(body.get("isbn") or ""))
    if len(isbn) not in {10, 13}:
        return {"error": "An ISBN has 10 or 13 digits"}
    try:
        found = lookup.isbn_lookup(isbn)
    except lookup.NotFound as error:
        return {"error": str(error) if "connection" not in str(error).lower() else offline(URLError("offline"))}
    except Exception:
        return {"error": offline(URLError("offline"))}
    people = [part.strip() for part in re.split(r";| and |&", re.sub(r"[{}]", "", str(found.get("author") or ""))) if part.strip()]
    author = ", ".join(" ".join(reversed([bit.strip() for bit in name.split(",", 1)])) if name.count(",") == 1 else name for name in people)
    year = (re.search(r"\d{4}", str(found.get("date") or "")) or [""])[0]
    cover = picture_from(f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg?default=false", essay_path, found.get("title") or "cover")
    return {"title": plain(found.get("title"), 160), "author": plain(author, 120), "publisher": plain(found.get("publisher"), 80), "year": year, "cover": cover}


def icons(body):
    from lib.kits import mediatools

    return {"items": [{"name": name, "svg": svg} for name, svg in mediatools.icon_search(str(body.get("query") or ""), 96)]}


def flags(body):
    from lib.kits import mediatools

    query = str(body.get("query") or "").strip().lower()
    out = []
    for code, (name, region, svg) in mediatools.flag_set().items():
        if not query or query in name.lower() or query == code or query in region.lower():
            out.append({"code": code, "name": name, "svg": svg})
    out.sort(key=lambda item: (not item["name"].lower().startswith(query), item["name"]))
    return {"items": out[:80]}


def handle(action, body, essay_path):
    try:
        if action == "pictures":
            return search(body)
        if action == "picture":
            return take_picture(body, essay_path)
        if action == "page":
            return page_card(body, essay_path)
        if action == "video":
            return video_card(body, essay_path)
        if action == "titles":
            return link_titles(body, essay_path)
        if action == "book":
            return book_card(body, essay_path)
        if action == "icons":
            return icons(body)
        if action == "flags":
            return flags(body)
    except Problem as error:
        return {"error": str(error)}
    return {"error": "Unknown request"}
