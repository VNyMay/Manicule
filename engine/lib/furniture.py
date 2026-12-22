OFF = {"no", "off", "false"}
SIDES = ("left", "centre", "right")
SPOTS = {f"{zone}-{side}" for zone in ("top", "bottom") for side in SIDES}


def number_spot(cfg):
    value = str(cfg.get("page-number-position", "") or "").strip().lower().replace("center", "centre")
    if value in SIDES:
        value = f"bottom-{value}"
    if value in {"top", "bottom"}:
        value = f"{value}-centre"
    if value not in SPOTS:
        value = "bottom-centre"
    zone, side = value.split("-")
    return ("header" if zone == "top" else "footer"), side


def number_start(cfg):
    try:
        return max(0, int(str(cfg.get("page-number-start", "") or "1").strip()))
    except ValueError:
        return 1


def zones(cfg, pattern):
    header = str(cfg.get("header", "") or "").strip()
    footer = str(cfg.get("footer", "") or "").strip()
    numbered = str(cfg.get("page-numbers", "yes")).strip().lower() not in OFF
    if not numbered or "{page}" in header or "{page}" in footer:
        return header, footer, False
    zone, side = number_spot(cfg)
    if zone == "footer" and side == "centre" and not footer:
        return header, footer, True
    if (header if zone == "header" else footer):
        return header, footer, False
    parts = ["", "", ""]
    parts[SIDES.index(side)] = pattern.replace("{n}", "{page}")
    text = " | ".join(parts).strip()
    return (text, footer, False) if zone == "header" else (header, text, False)


def first_off(cfg, kind):
    return str(cfg.get(f"{kind}-on-first", "yes")).strip().lower() in OFF
