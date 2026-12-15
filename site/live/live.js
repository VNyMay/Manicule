const HERE = new URL("./", import.meta.url);
const APP = new URL("../app/", import.meta.url);
const TEXT_PX = ((210 - 2 * 25) * 96) / 25.4;
const PAGE_PX = (210 * 96) / 25.4;
const YES = new Set(["yes", "true", "on", "1", "y"]);
const NO = new Set(["no", "false", "off", "0", "n", "none"]);
const OPTION = /^([A-Za-z][\w-]*)\s*:\s*(.*)$/;
const LENGTH = /^(\d+(?:\.\d+)?)\s*(%|cm|mm|in|pt|px|em)?$/;
const SIZES = { small: "45%", medium: "65%", large: "86%", full: "100%" };
const COLOR = /^(#[0-9a-fA-F]{3,8}|[a-zA-Z]+)$/;
const SHARED = ["width", "caption", "id", "source", "align", "wrap"];
const CHART_KEYS = new Set([
  ...SHARED, "type", "src", "file", "csv", "data", "path", "sheet", "x", "y", "ratio", "xlabel", "ylabel", "xlog", "ylog", "legend", "grid",
  "lines", "markers", "labels", "bins", "xmin", "xmax", "ymin", "ymax", "hline", "vline", "f", "function", "domain", "yerr", "xerr", "trendline", "colors",
]);
const SCIENCE_KEYS = new Set([...SHARED, "src", "smiles", "color", "stereo"]);
const LAYER_KINDS = ["shade", "points", "flows", "point", "route", "line", "area", "circle", "geojson", "highlight", "label"];
const DATA_KINDS = new Set(["shade", "points", "flows"]);
const MAP_KEYS = new Set([
  ...SHARED, ...LAYER_KINDS, "basemap", "focus", "bbox", "center", "span", "zoom", "projection", "rotate", "detail", "level", "mainland", "ocean", "land",
  "borders", "graticule", "scale", "north", "inset", "names", "cities", "capitals", "units", "legend", "numbered", "online", "sharp", "ratio", "alt",
]);
const BASEMAPS = new Set(["world", "none", "osm", "topo", "light"]);
const PAIR = /([A-Za-z][\w-]*)=("[^"]*"|'[^']*'|[^\s"']+)/g;
const LATEX_HINT = /\\[A-Za-z\\{}[\],;:!|]|[\^_]\{/;
const CHEM = /\\ce\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}/g;
const UNICODE = {
  "²": "^2", "³": "^3", "¹": "^1", "⁰": "^0", "⁴": "^4", "⁵": "^5", "⁶": "^6", "⁷": "^7", "⁸": "^8", "⁹": "^9",
  "√": " sqrt ", "×": " xx ", "÷": " -: ", "≤": " <= ", "≥": " >= ", "≠": " != ", "∞": " oo ", "±": " +- ",
  "→": " -> ", "⇒": " => ", "·": " * ", "−": "-", "∑": " sum ", "∫": " int ", "∈": " in ", "∉": " !in ",
  "⊂": " subset ", "∪": " cup ", "∩": " cap ", "≈": " ~~ ", "°": "^@",
};
const RELATIONS = ["\\le", "\\ge", "\\ne", "\\approx", "\\equiv", "\\sim", "\\to", "\\Rightarrow", "\\in", "="];
const ALIGN_AT = /(?<![\\])(=|\\approx|\\neq|\\leq|\\geq|\\lt|\\gt|\\equiv|\\sim|\\to|\\Rightarrow|\\in)(?![A-Za-z])/g;

const KINDS = {
  chart: {
    head: [["type", "bar"], ["caption", "Cups a day."]],
    body: ["| Drink | Cups |", "|---|---|", "| Coffee | 3 |", "| Tea | 5 |", "| Water | 8 |"],
    keys: CHART_KEYS,
    note: "Add a number",
  },
  equation: {
    head: [],
    body: ["x=\\frac{-b\\pm\\sqrt{b^2-4ac}}{2a}"],
    note: "Keep typing",
  },
  molecule: {
    head: [["smiles", "Cn1cnc2c1c(=O)n(C)c(=O)n2C"], ["caption", "Caffeine."]],
    body: [],
    keys: SCIENCE_KEYS,
    note: "Not a molecule yet",
  },
  map: {
    head: [["focus", "Japan, South Korea"], ["caption", "Japan and South Korea."]],
    body: [],
    keys: MAP_KEYS,
    note: "No such place yet",
  },
};
const TYPES = [["bar", "Bar"], ["line", "Line"], ["pie", "Pie"]];
const GRID_ROWS = 5;

const esc = (text) => String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const once = (make) => {
  let job = null;
  return () => {
    if (!job) {
      job = make();
      job.catch(() => (job = null));
    }
    return job;
  };
};

function classic(url, name) {
  if (name && window[name]) return Promise.resolve(window[name]);
  return new Promise((resolve, reject) => {
    const tag = document.createElement("script");
    tag.src = url;
    tag.async = true;
    tag.onload = () => (!name || window[name] ? resolve(name && window[name]) : reject(new Error(name)));
    tag.onerror = () => {
      tag.remove();
      reject(new Error(name));
    };
    document.head.append(tag);
  });
}

function sheet(url) {
  return new Promise((resolve, reject) => {
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = url;
    link.onload = resolve;
    link.onerror = reject;
    document.head.append(link);
  });
}

function options(lines) {
  const pairs = [];
  let base = null;
  for (const line of lines) {
    const t = line.trim();
    if (!t || t === "---" || t.startsWith("%%")) continue;
    const indent = line.length - line.trimStart().length;
    if (base === null) base = indent;
    const m = indent <= base ? OPTION.exec(t) : null;
    if (m) pairs.push([m[1].toLowerCase().replace(/_/g, "-"), m[2].trim()]);
    else if (indent > base && pairs.length) pairs[pairs.length - 1][1] = `${pairs[pairs.length - 1][1]} ${t}`.trim();
  }
  const get = (key) => {
    const hit = pairs.find(([k]) => k === key);
    return hit ? hit[1] : null;
  };
  return {
    pairs,
    get,
    all: (key) => pairs.filter(([k]) => k === key).map(([, v]) => v),
    flag(key, fallback = false) {
      const value = get(key);
      if (value === null) return fallback;
      const v = value.trim().toLowerCase();
      if (YES.has(v) || v === "") return true;
      if (NO.has(v)) return false;
      return fallback;
    },
    number(key, fallback = null) {
      const value = get(key);
      if (value === null) return fallback;
      const n = Number(value);
      return value.trim() !== "" && Number.isFinite(n) ? n : fallback;
    },
  };
}

function splitOptions(lines, known) {
  const cut = lines.findIndex((t) => t.trim() === "---");
  if (cut >= 0) return [lines.slice(0, cut), lines.slice(cut + 1)];
  let base = null;
  let j = 0;
  while (j < lines.length) {
    const text = lines[j];
    if (!text.trim()) {
      j += 1;
      continue;
    }
    const indent = text.length - text.trimStart().length;
    if (base === null) base = indent;
    const m = OPTION.exec(text.trim());
    const key = m ? m[1].toLowerCase().replace(/_/g, "-") : null;
    if (indent > base || (m && known.has(key))) j += 1;
    else break;
  }
  return [lines.slice(0, j), lines.slice(j)];
}

function captionText(opts) {
  const value = opts.get("caption");
  if (value === null) return { state: "absent", text: "" };
  const v = value.trim();
  if (["none", "off", "no"].includes(v.toLowerCase())) return { state: "none", text: "" };
  return v ? { state: "text", text: v } : { state: "empty", text: "" };
}

function cssLength(value, fallback) {
  if (value === null || value === undefined) return fallback;
  const v = SIZES[String(value).trim().toLowerCase()] || String(value).trim();
  const m = LENGTH.exec(v);
  return m ? `${m[1]}${m[2] || "%"}` : fallback;
}

function lengthPx(css, full) {
  const m = LENGTH.exec(css);
  const factor = { "%": full / 100, cm: 96 / 2.54, mm: 96 / 25.4, in: 96, pt: 96 / 72, px: 1, em: 16 };
  return Number(m[1]) * factor[m[2] || "%"];
}

function toFloat(text) {
  let t = String(text).trim().replace(/−/g, "-").replace(/ /g, "");
  if (/^-?\d{1,3}(,\d{3})+(\.\d+)?$/.test(t)) t = t.replace(/,/g, "");
  t = t.replace(/%+$/, "");
  if (!/^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(t) && !/^[-+]?(inf|infinity|nan)$/i.test(t)) return null;
  const v = Number(t);
  return Number.isFinite(v) ? v : null;
}

function parseNumber(text) {
  const m = /^(-?(?:\d+(?:\.\d*)?|\.\d+)?)\s*(?:\*\s*)?(pi|π)?$/.exec(String(text).trim());
  if (!m || (!m[1] && !m[2])) return toFloat(text);
  const factor = m[1] !== "" && m[1] !== "-" ? Number(m[1]) : m[1] === "-" ? -1 : 1;
  return factor * (m[2] ? Math.PI : 1);
}

function plainLabel(text) {
  if (!text || !text.includes("$")) return text;
  return text.replace(/\$([^$]+)\$/g, (_, body) =>
    body
      .replace(/\\(?:text|mathrm|mathbf|mathit)\{([^{}]*)\}/g, "$1")
      .replace(/\\([A-Za-z]+)/g, "$1")
      .replace(/[{}]/g, "")
  );
}

function csvRows(text) {
  const lines = text.split("\n").filter((l) => l.trim());
  let delimiter = ",";
  let best = -1;
  for (const d of [",", ";", "\t"]) {
    const counts = lines.map((l) => l.split(d).length - 1);
    const hits = counts.filter((c) => c > 0).length;
    const steady = counts.every((c) => c === counts[0]) ? 1 : 0;
    const score = hits * 2 + steady;
    if (hits && score > best) {
      best = score;
      delimiter = d;
    }
  }
  const rows = [];
  for (const line of lines) {
    const row = [];
    let cell = "";
    let quoted = false;
    for (let i = 0; i < line.length; i += 1) {
      const c = line[i];
      if (quoted) {
        if (c === '"' && line[i + 1] === '"') {
          cell += '"';
          i += 1;
        } else if (c === '"') quoted = false;
        else cell += c;
      } else if (c === '"' && cell === "") quoted = true;
      else if (c === delimiter) {
        row.push(cell);
        cell = "";
      } else cell += c;
    }
    row.push(cell);
    if (row.some((c) => c.trim())) rows.push(row);
  }
  return rows;
}

function pipeRows(lines) {
  const rows = [];
  for (const line of lines) {
    if (!line.trim()) continue;
    let t = line.trim();
    if (t.startsWith("|")) t = t.slice(1);
    if (t.endsWith("|") && !t.endsWith("\\|")) t = t.slice(0, -1);
    const cells = t.split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));
    const marks = cells.filter(Boolean).map((c) => c.replace(/ /g, ""));
    if (marks.length && marks.every((m) => /^:?-+:?$/.test(m)) && marks.some((m) => m.includes(":") || m.includes("--"))) continue;
    rows.push(cells);
  }
  return rows;
}

function tableRows(lines) {
  return lines.some((t) => t.trim().startsWith("|")) ? pipeRows(lines) : csvRows(lines.join("\n"));
}

function chartSeries(rows, opts, kind) {
  const header = rows[0].map((h) => h.trim());
  const lookup = new Map(header.map((h, i) => [h.toLowerCase(), i]));
  const column = (name) => {
    const key = name.trim().toLowerCase();
    if (lookup.has(key)) return lookup.get(key);
    if (/^\d+$/.test(key) && Number(key) >= 1 && Number(key) <= header.length) return Number(key) - 1;
    return null;
  };
  let xi = column(opts.get("x") || "1");
  if (xi === null) xi = 0;
  const errors = (key) => {
    const value = (opts.get(key) || "").trim();
    if (!value) return [];
    const found = [];
    for (const part of value.split(/\s*,\s*/)) {
      const number = toFloat(part.replace(/%+$/, ""));
      if (part.endsWith("%") && number !== null) found.push(["percent", number]);
      else if (number !== null && !lookup.has(part.toLowerCase())) found.push(["fixed", number]);
      else {
        const idx = column(part);
        if (idx !== null) found.push(["column", idx]);
      }
    }
    return found;
  };
  const yerr = errors("yerr");
  const xerr = errors("xerr");
  const skip = new Set([xi, ...[...yerr, ...xerr].filter(([m]) => m === "column").map(([, i]) => i)]);
  let ys = [];
  if (opts.get("y")) {
    for (const part of opts.get("y").split(/\s*,\s*/)) {
      const [name, ...rest] = part.split("=");
      const idx = column(name);
      if (idx !== null) ys.push([idx, rest.join("=").trim() || header[idx]]);
    }
  }
  if (!ys.length) {
    header.forEach((h, i) => {
      if (skip.has(i)) return;
      const values = rows.slice(1).filter((r) => i < r.length && r[i].trim()).map((r) => toFloat(r[i]));
      if (values.length && values.every((v) => v !== null)) ys.push([i, h]);
    });
  }
  if (kind === "hist" && !ys.length) ys = [[xi, header[xi]]];
  if (!ys.length) return null;
  const body = rows.slice(1);
  const spread = (found, number, values) => {
    if (!found.length) return null;
    const [mode, value] = found[Math.min(number, found.length - 1)];
    let out;
    if (mode === "column") out = body.map((r) => (value < r.length ? toFloat(r[value]) : null));
    else if (mode === "percent") out = values.map((v) => (v !== null ? (Math.abs(v) * value) / 100 : null));
    else out = values.map(() => value);
    return out.map((v) => (v !== null ? Math.abs(v) : null));
  };
  const categoricalKind = ["bar", "hbar", "pie", "donut"].includes(kind);
  const series = ys.map(([idx, label], number) => {
    const yv = body.map((r) => (idx < r.length ? toFloat(r[idx]) : null));
    const labels = body.map((r) => (xi < r.length ? r[xi] : ""));
    const xv = labels.map((t) => toFloat(t));
    const categorical = categoricalKind || xv.some((v) => v === null);
    const entry = { name: label, y: yv, x: categorical ? xv.map(() => null) : xv, xlabels: labels };
    const ey = spread(yerr, number, yv);
    const ex = spread(xerr, number, xv);
    if (ey) entry.yerr = ey;
    if (ex && !categorical) entry.xerr = ex;
    return entry;
  });
  if (categoricalKind) series.forEach((s) => (s.x = s.y.map(() => null)));
  return series;
}

function chartSpec(lines) {
  const [head, rest] = splitOptions(lines, CHART_KEYS);
  const opts = options(head);
  const kind = (opts.get("type") || "line").toLowerCase();
  if (!["line", "scatter", "bar", "hbar", "hist", "pie", "donut", "function"].includes(kind)) return null;
  const wrap = ["left", "right"].includes((opts.get("wrap") || "").toLowerCase());
  const widthCss = cssLength(opts.get("width") || (wrap ? "40%" : "86%"), "86%");
  let ratio = opts.get("ratio");
  if (ratio && ratio.includes(":")) {
    const [a, b] = ratio.split(":").map(toFloat);
    ratio = a && b ? a / b : null;
  } else ratio = ratio ? toFloat(ratio) : null;
  if (ratio !== null && !(ratio > 0)) ratio = null;
  const caption = captionText(opts);
  const spec = {
    type: kind,
    width: Math.round(lengthPx(widthCss, TEXT_PX)),
    ratio,
    xlabel: plainLabel(opts.get("xlabel")),
    ylabel: plainLabel(opts.get("ylabel")),
    xlog: opts.flag("xlog"),
    ylog: opts.flag("ylog"),
    legend: (opts.get("legend") || "").toLowerCase() || null,
    grid: opts.flag("grid", true),
    lines: opts.get("lines") !== null ? opts.flag("lines") : null,
    markers: opts.get("markers") !== null ? opts.flag("markers") : null,
    labels: ["pie", "donut"].includes(kind) ? (opts.get("labels") || "").toLowerCase() || null : opts.flag("labels"),
    bins: Math.trunc(Math.min(Math.max(opts.number("bins", 0), 0), 500)) || null,
    alt: caption.text || "Chart",
    hlines: [],
    vlines: [],
    trend: ["linear", "yes", "on", "true", "line"].includes((opts.get("trendline") || "").trim().toLowerCase()) || null,
    colors: null,
  };
  const paints = (opts.get("colors") || "").trim().split(/[\s,]+/).filter(Boolean).map((p) => (p.toLowerCase() === "auto" ? null : COLOR.test(p) ? p : undefined)).filter((p) => p !== undefined);
  if (paints.length) spec.colors = paints;
  for (const key of ["xmin", "xmax", "ymin", "ymax"]) {
    if (opts.get(key) !== null) {
      const v = parseNumber(opts.get(key));
      if (v === null) return null;
      spec[key] = v;
    }
  }
  for (const [axis, store] of [["hline", "hlines"], ["vline", "vlines"]]) {
    for (const value of opts.all(axis)) {
      const [number, ...label] = value.split("|");
      const position = parseNumber(number);
      if (position !== null) spec[store].push({ v: position, label: label.join("|").trim() });
    }
  }
  if (kind === "function") {
    const formulas = [];
    for (const value of [...opts.all("f"), ...opts.all("function")]) {
      for (const part of value.split(";")) {
        const [expr, ...label] = part.split("|");
        if (expr.trim()) formulas.push({ expr: expr.trim().replace(/^y\s?=/, "").trim(), name: label.join("|").trim() || null });
      }
    }
    const domain = (opts.get("domain") || "-10..10").split(/\s*(?:\.\.|,|\bto\b)\s*/);
    const low = domain.length >= 2 ? parseNumber(domain[0]) : null;
    const high = domain.length >= 2 ? parseNumber(domain[domain.length - 1]) : null;
    if (!formulas.length || low === null || high === null || low >= high) return null;
    spec.functions = formulas;
    spec.domain = [low, high];
    if (spec.xmin === undefined) spec.xmin = low;
    if (spec.xmax === undefined) spec.xmax = high;
  } else {
    const rows = tableRows(rest);
    if (rows.length < 2) return null;
    spec.series = chartSeries(rows, opts, kind);
    if (!spec.series) return null;
    for (const axis of ["x", "y"]) {
      if (["line", "scatter"].includes(kind) && spec[`${axis}log`] && spec.series.some((s) => s[axis].some((v) => v !== null && v <= 0))) return null;
    }
  }
  for (const [lo, hi] of [["xmin", "xmax"], ["ymin", "ymax"]]) {
    if (spec[lo] !== undefined && spec[hi] !== undefined && spec[lo] >= spec[hi]) return null;
  }
  for (const key of Object.keys(spec)) if (spec[key] === null || spec[key] === undefined) delete spec[key];
  return { spec, width: widthCss, caption };
}

function splitFields(text) {
  const parts = [];
  let current = "";
  let quote = "";
  for (const ch of text) {
    if (quote) {
      if (ch === quote) quote = "";
      current += ch;
    } else if (`"'`.includes(ch) && (!current || " =".includes(current[current.length - 1])) && (current.slice(-3) + ch).includes("=")) {
      quote = ch;
      current += ch;
    } else if (ch === "|") {
      parts.push(current);
      current = "";
    } else current += ch;
  }
  parts.push(current);
  return parts.map((p) => p.trim());
}

function parseLayer(kind, value) {
  const parts = splitFields(value);
  let target = parts[0];
  const fields = [];
  const style = {};
  for (const part of parts.slice(1)) {
    for (const [, key, raw] of part.matchAll(PAIR)) style[key.toLowerCase().replace(/_/g, "-")] = raw.replace(/^["']|["']$/g, "");
    const rest = part.replace(PAIR, "").trim();
    if (rest) fields.push(rest);
  }
  if (DATA_KINDS.has(kind)) {
    const pairs = [...target.matchAll(PAIR)];
    if (pairs.length) {
      for (const [, key, raw] of pairs) style[key.toLowerCase()] = raw.replace(/^["']|["']$/g, "");
      target = target.replace(PAIR, "").trim();
    }
  }
  return { target, fields, style };
}

function numberList(text, count) {
  const values = text.trim().split(/[\s,;]+/).filter(Boolean).map(Number);
  return values.length === count && values.every(Number.isFinite) ? values : null;
}

function mapSpec(lines) {
  const [head, rest] = splitOptions(lines, MAP_KEYS);
  const opts = options(head);
  const spec = { accent: "#1f4e79", layers: [] };
  const basemap = (opts.get("basemap") || "world").toLowerCase();
  if (!BASEMAPS.has(basemap)) return null;
  spec.basemap = basemap;
  const focus = opts.get("focus");
  if (focus) spec.focus = focus.split(/\s*[,;+]\s*/).map((n) => n.trim()).filter(Boolean);
  if (opts.get("bbox")) {
    const box = numberList(opts.get("bbox"), 4);
    if (!box) return null;
    spec.bbox = box;
  }
  if (opts.get("center")) spec.center = opts.get("center");
  if (opts.get("span")) {
    const m = /^\s*(\d+(?:\.\d+)?)\s*(km|mi|m)?\s*$/i.exec(opts.get("span"));
    if (!m) return null;
    spec.span = Number(m[1]) * { km: 1, mi: 1.609344, m: 0.001 }[(m[2] || "km").toLowerCase()];
  }
  if (opts.get("zoom")) spec.zoom = opts.number("zoom");
  for (const key of ["projection", "detail", "level", "ocean", "land", "names", "units"]) {
    if (opts.get(key)) spec[key] = key === "ocean" || key === "land" ? opts.get(key).trim() : opts.get(key).trim().toLowerCase();
  }
  if (opts.get("rotate")) {
    const turn = numberList(opts.get("rotate"), 2);
    if (!turn) return null;
    spec.rotate = turn;
  }
  for (const key of ["mainland", "borders", "scale", "north", "inset", "capitals", "numbered", "online"]) {
    if (opts.get(key) !== null) spec[key] = opts.flag(key);
  }
  if (opts.get("graticule") !== null) {
    const text = opts.get("graticule").trim().toLowerCase();
    spec.graticule = /^\d+(\.\d+)?$/.test(text) ? Number(text) : opts.flag("graticule");
  }
  if (opts.get("cities")) spec.cities = Math.trunc(opts.number("cities", 0));
  if ((opts.get("detail") || "").toLowerCase() === "high") {
    spec.sharp = true;
    delete spec.detail;
  }
  if (["no", "none", "off"].includes((opts.get("legend") || "").toLowerCase())) spec.legend = "none";
  const ratio = opts.get("ratio");
  if (ratio) {
    const [a, b] = ratio.split(":");
    const value = b !== undefined ? Number(a) / Number(b) : Number(a);
    if (value > 0 && Number.isFinite(value)) spec.ratio = value;
  }
  const wrap = ["left", "right"].includes((opts.get("wrap") || "").toLowerCase());
  const width = cssLength(opts.get("width") || (wrap ? "40%" : "100%"), "100%");
  spec.width = Math.round(lengthPx(width, TEXT_PX));
  const caption = captionText(opts);
  spec.alt = opts.get("alt") || caption.text || "Map";
  const texts = rest.filter((t) => t.trim());
  const inline = texts.length ? tableRows(rest) : null;
  let usedHere = false;
  for (const [key, value] of opts.pairs) {
    if (!LAYER_KINDS.includes(key)) continue;
    const layer = { kind: key, ...parseLayer(key, value) };
    if (DATA_KINDS.has(key)) {
      if (layer.target.toLowerCase() !== "here" || !inline || usedHere) return null;
      layer.rows = inline;
      usedHere = true;
    } else if (key === "geojson") return null;
    spec.layers.push(layer);
  }
  return { spec, width, caption };
}

function cleanPlain(source) {
  return source
    .replace(/<=/g, "\\leq ")
    .replace(/>=/g, "\\geq ")
    .replace(/!=/g, "\\neq ")
    .replace(/<-/g, "\\leftarrow ")
    .replace(/->/g, "\\to ")
    .replace(/=>/g, "\\Rightarrow ")
    .replace(/</g, "\\lt ")
    .replace(/>/g, "\\gt ");
}

function cleanMath(source) {
  let out = "";
  let last = 0;
  for (const m of source.matchAll(CHEM)) {
    out += cleanPlain(source.slice(last, m.index)) + m[0];
    last = m.index + m[0].length;
  }
  return out + cleanPlain(source.slice(last));
}

function alignMath(lines) {
  const rows = lines.map((text) => {
    let cut = null;
    for (const m of text.matchAll(ALIGN_AT)) {
      const before = text.slice(0, m.index);
      const count = (s) => before.split(s).length - 1;
      if (count("{") - count("}") - count("\\{") + count("\\}") <= 0) {
        cut = m.index;
        break;
      }
    }
    return cut === null || cut === 0 ? `&${text}` : `${text.slice(0, cut)}&${text.slice(cut)}`;
  });
  return `\\begin{aligned}${rows.join(" \\\\[3pt] ")}\\end{aligned}`;
}

function relationAt(tex) {
  let depth = 0;
  for (let i = 0; i < tex.length; i += 1) {
    const c = tex[i];
    if (c === "{") depth += 1;
    else if (c === "}") depth -= 1;
    else if (depth === 0) {
      const hit = RELATIONS.find((r) => tex.startsWith(r, i) && !/[A-Za-z]/.test(tex[i + r.length] || ""));
      if (hit) return i;
    }
  }
  return -1;
}

function fromPlain(ascii, lines) {
  const parsed = lines
    .map((l) => l.trim())
    .filter(Boolean)
    .map((l) => ascii.parse(l.replace(/[²³¹⁰⁴⁵⁶⁷⁸⁹√×÷≤≥≠∞±→⇒·−∑∫∈∉⊂∪∩≈°]/g, (c) => UNICODE[c])));
  if (parsed.length < 2) return parsed[0] || "";
  const rows = parsed.map((line) => {
    const at = relationAt(line);
    return at <= 0 ? `&${line}` : `${line.slice(0, at)}&${line.slice(at)}`;
  });
  return `\\begin{aligned}${rows.join(" \\\\[3pt] ")}\\end{aligned}`;
}

function mathTex(ascii, lines) {
  const raw = lines.filter((l) => l.trim());
  if (!raw.length) return null;
  if (raw.every((l) => !LATEX_HINT.test(l))) return fromPlain(ascii, raw);
  const cleaned = raw.map(cleanMath);
  const joined = cleaned.join("\n");
  if (cleaned.length > 1 && !/\\begin|\\\\|&/.test(joined)) return alignMath(cleaned.map((l) => l.trim()));
  return joined;
}

let ids = 0;

const engines = {
  chart: once(async () => {
    const response = await fetch(new URL("charts.js", HERE));
    if (!response.ok) throw new Error("charts");
    const code = new Function("require", "module", "exports", "process", "console", await response.text());
    return (spec) => {
      let out = "";
      const fs = { readFileSync: () => JSON.stringify([spec]) };
      const proc = { argv: [], stdout: { write: (s) => (out += s) } };
      code((name) => (name === "fs" ? fs : {}), { exports: {} }, {}, proc, console);
      return JSON.parse(out)[0];
    };
  }),
  equation: once(async () => {
    const katexUrl = new URL("vendor/katex/", APP);
    const [katex, AsciiMath] = await Promise.all([
      classic(new URL("katex.min.js", katexUrl).href, "katex"),
      classic(new URL("vendor/asciimath.js", APP).href, "AsciiMath"),
      sheet(new URL("katex.min.css", katexUrl).href),
    ]);
    await classic(new URL("contrib/mhchem.min.js", katexUrl).href).catch(() => {});
    return { katex, ascii: new (AsciiMath.default || AsciiMath)() };
  }),
  molecule: once(async () => {
    const run = await offThread("molecules");
    return { run: (job) => run(job) };
  }),
  map: once(async () => {
    const cache = new Map();
    const run = await offThread("maps");
    return {
      async draw(spec) {
        const { alt, ...shape } = spec;
        const key = JSON.stringify(shape);
        let result = cache.get(key);
        if (!result) {
          result = await run(spec);
          if (!result || result.skipped) return result;
          if (!result.error) {
            cache.set(key, result);
            if (cache.size > 40) cache.delete(cache.keys().next().value);
          }
        }
        return result;
      },
    };
  }),
};

async function offThread(name) {
  try {
    const worker = new Worker(new URL(`runner.js?kind=${name}`, HERE), { type: "module" });
    const waiting = new Map();
    let next = 0;
    worker.onmessage = ({ data }) => {
      const done = waiting.get(data.id);
      waiting.delete(data.id);
      if (done) done(data.result);
    };
    const ask = (input) =>
      new Promise((resolve) => {
        next += 1;
        waiting.set(next, resolve);
        worker.postMessage({ id: next, input });
      });
    const ready = await Promise.race([ask(null), new Promise((resolve) => (worker.onerror = () => resolve(null)))]);
    if (ready && ready.ready) return ask;
    worker.terminate();
  } catch {
    return here(name);
  }
  return here(name);
}

async function here(name) {
  const mod = await import(new URL(`runners/${name}.js`, APP).href);
  return async (input) => (await mod.run([input]))[0];
}

function figure(inner, width, caption, extra = "") {
  const cap = caption.state === "text" ? `<figcaption class="lv-cap"><b>Figure 1:</b> ${esc(caption.text)}</figcaption>` : caption.state === "absent" ? "" : `<figcaption class="lv-cap"><b>Figure 1</b></figcaption>`;
  return `<figure class="lv-figure${extra}" style="width:${width}">${inner}${cap}</figure>`;
}

const draws = {
  chart(render, lines) {
    const built = chartSpec(lines);
    if (!built) return null;
    const result = render(built.spec);
    if (!result || result.error || !result.svg) return null;
    const tag = `lvc${(ids += 1)}`;
    return figure(result.svg.replace(/\bch0\b/g, tag), built.width, built.caption);
  },
  equation({ katex, ascii }, lines) {
    const tex = mathTex(ascii, lines);
    if (!tex || !tex.trim()) return null;
    const source = tex.includes("\\ce{") ? tex.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&") : tex;
    const html = katex.renderToString(source.trim(), { displayMode: true, throwOnError: true, strict: "ignore", output: "html" });
    return `<div class="lv-eq">${html}</div>`;
  },
  async molecule(mod, lines) {
    const [head, rest] = splitOptions(lines, SCIENCE_KEYS);
    const opts = options(head);
    const smiles = (opts.get("smiles") || rest.join("\n").trim()).trim();
    if (!smiles) return null;
    const wrap = ["left", "right"].includes((opts.get("wrap") || "").toLowerCase());
    const width = cssLength(opts.get("width") || (wrap ? "40%" : "45%"), "45%");
    const result = await mod.run({ smiles, color: !NO.has((opts.get("color") || "yes").toLowerCase()), stereo: YES.has((opts.get("stereo") || "no").toLowerCase()) });
    if (result && result.skipped) return undefined;
    if (!result || !result.ok) return null;
    return figure(result.svg.replace(/<\?xml[^>]*\?>/, ""), width, captionText(opts), " lv-science");
  },
  async map(maps, lines) {
    const built = mapSpec(lines);
    if (!built) return null;
    const result = await maps.draw(built.spec);
    if (result && result.skipped) return undefined;
    if (!result || result.error || !result.svg) return null;
    const svg = result.svg.replace(/\sd="(?:null|undefined|NaN)?"/g, "").replace(/<title>[\s\S]*?<\/title>/, `<title>${esc(built.spec.alt)}</title>`);
    return figure(svg, built.width, built.caption, " lv-map");
  },
};

const attr = (text) => esc(text).replace(/"/g, "&quot;");
const PLACEHOLDER = /\\placeholder(?:\[[^\]]*\])?\{[^{}]*\}/g;
const MORPH = "cubic-bezier(0.22, 1.12, 0.36, 1)";
const SETTLE = "cubic-bezier(0.16, 1, 0.3, 1)";

function cellSpans(line, r, ph = false) {
  const t = line.trim();
  const lead = line.slice(0, line.length - line.trimStart().length);
  const parts = t.split(/(?<!\\)\|/);
  let c = 0;
  return (
    lead +
    parts
      .map((part, i) => {
        if (i === 0 || i === parts.length - 1) return esc(part);
        const body = part.trim();
        const pad = part.match(/^\s*/)[0];
        const tail = part.slice(pad.length + body.length);
        const cls = `${toFloat(body) !== null ? "lv-num" : "lv-cellt"}${ph ? " lv-ph" : ""}`;
        const out = body ? `${pad}<span class="${cls}" data-m="c:${r},${c}">${esc(body)}</span>${esc(tail)}` : esc(part);
        c += 1;
        return out;
      })
      .join('<span class="lv-dim">|</span>')
  );
}

function paintSource(kind, text, ex = { keys: new Set(), body: false }) {
  const lines = text.split("\n");
  const muted = (cls, on) => (on ? `${cls} lv-ph` : cls);
  if (kind === "equation") {
    return lines
      .map((l) => {
        const m = /^(\s*)(\$\$)?(.*?)(\$\$)?(\s*)$/.exec(l);
        const open = m[2] ? `<span class="lv-dim" data-m="k:$$">$$</span>` : "";
        const close = m[4] ? '<span class="lv-dim">$$</span>' : "";
        const body = m[3] ? `<span class="${muted("lv-val", ex.body)}" data-m="v:$">${esc(m[3].trim())}</span>` : "";
        const gap = m[3] ? m[3].match(/^\s*/)[0] : "";
        const end = m[3] ? m[3].match(/\s*$/)[0] : "";
        return `${m[1]}${open}${esc(gap)}${body}${esc(end)}${close}${m[5]}`;
      })
      .join("\n");
  }
  let inTable = false;
  let row = 0;
  return lines
    .map((l, i) => {
      if (/^\s*---\s*$/.test(l)) {
        inTable = true;
        return `<span class="lv-dim" data-m="k:---">${esc(l)}</span>`;
      }
      if (/^\s*:::/.test(l)) return `<span class="lv-dim">${esc(l)}</span>`;
      if (inTable || /^\s*\|/.test(l)) {
        if (/^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/.test(l)) return `<span class="lv-dim">${esc(l)}</span>`;
        if (/^\s*\|/.test(l)) {
          const out = cellSpans(l, row, ex.body);
          row += 1;
          return out;
        }
      }
      const m = /^(\s*)([A-Za-z][\w-]*)(\s*:)(\s*)(.*)$/.exec(l);
      if (m && i > 0) {
        const key = m[2].toLowerCase();
        const value = m[5] ? `<span class="${muted(toFloat(m[5]) !== null ? "lv-num" : "lv-val", ex.keys.has(key))}" data-m="v:${attr(key)}">${esc(m[5])}</span>` : "";
        return `${m[1]}<span class="lv-key" data-m="k:${attr(key)}">${esc(m[2])}</span><span class="lv-dim">${esc(m[3])}</span>${m[4]}${value}`;
      }
      return esc(l);
    })
    .join("\n");
}

function example(kind) {
  return { head: KINDS[kind].head.map((pair) => [...pair]), body: [...KINDS[kind].body] };
}

function fresh(kind) {
  return { head: kind === "chart" ? [["type", "bar"]] : [], body: [] };
}

const MAIN = { molecule: "smiles", map: "focus" };

function effective(kind, model) {
  const base = example(kind);
  const keys = new Set();
  const main = Boolean(MAIN[kind] && read(model, MAIN[kind]).trim());
  const head = [];
  for (const [k, v] of base.head) {
    const own = model.head.find(([key]) => key === k);
    if (own && own[1].trim()) head.push([k, own[1]]);
    else if (!(k === "caption" && main)) {
      keys.add(k);
      head.push([k, v]);
    }
  }
  for (const [k, v] of model.head) if (!head.some(([key]) => key === k)) head.push([k, v]);
  const real = model.body.some((l) => l.trim());
  return { model: { head, body: real ? model.body : base.body }, ex: { keys, body: !real } };
}

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function read(model, key) {
  const hit = model.head.find(([k]) => k === key);
  return hit ? hit[1] : "";
}

function write(model, key, value) {
  const at = model.head.findIndex(([k]) => k === key);
  const v = String(value).replace(/\s*\n\s*/g, " ").trim();
  if (!v) {
    if (at >= 0) model.head.splice(at, 1);
  } else if (at >= 0) model.head[at][1] = v;
  else model.head.push([key, v]);
}

export function source(kind, model) {
  if (kind === "equation") return `$$ ${model.body.join(" ").trim()} $$`;
  const lines = [`:::${kind}`, ...model.head.map(([k, v]) => `${k}: ${v}`)];
  if (model.body.some((l) => l.trim())) lines.push("---", ...model.body);
  lines.push(":::");
  return lines.join("\n");
}

function parse(kind, text) {
  if (kind === "equation") {
    const m = /^\s*\$\$([\s\S]*?)\$\$\s*$/.exec(text);
    const expr = m ? m[1] : text.replace(/\$\$/g, "");
    return { head: [], body: expr.split("\n").map((l) => l.trim()).filter(Boolean) };
  }
  let lines = text.split("\n");
  if (lines.length && /^\s*:::/.test(lines[0])) lines = lines.slice(1);
  while (lines.length && !lines[lines.length - 1].trim()) lines.pop();
  if (lines.length && lines[lines.length - 1].trim() === ":::") lines.pop();
  const [head, rest] = splitOptions(lines, KINDS[kind].keys);
  return { head: options(head).pairs, body: rest.filter((l) => l.trim()) };
}

function inner(kind, model) {
  if (kind === "equation") return model.body;
  const lines = model.head.map(([k, v]) => `${k}: ${v}`);
  return model.body.some((l) => l.trim()) ? [...lines, "---", ...model.body] : lines;
}

function cells(model) {
  const rows = model.body.length ? tableRows(model.body).map((r) => r.map((c) => c.trim())) : [];
  const count = Math.max(GRID_ROWS, rows.length) + 1;
  const width = Math.max(2, ...rows.map((r) => r.length));
  return Array.from({ length: count }, (_, r) => Array.from({ length: width }, (_, c) => (rows[r] && rows[r][c] !== undefined ? rows[r][c] : "")));
}

function table(grid) {
  const cell = (t) => t.trim().replace(/\|/g, "\\|");
  const [head, ...rows] = grid;
  const kept = rows.filter((r) => r.some((c) => c.trim()));
  if (!head.some((c) => c.trim()) && !kept.length) return [];
  const row = (r) => `| ${r.map(cell).join(" | ")} |`;
  return [row(head), `|${head.map(() => "---").join("|")}|`, ...kept.map(row)];
}

function mathStart(lines) {
  const text = lines.map((l) => l.trim()).filter(Boolean).join(" ");
  if (!text || LATEX_HINT.test(text) || typeof window.AsciiMath !== "function") return text;
  try {
    return new window.AsciiMath().parse(text);
  } catch {
    return text;
  }
}

const mathlive = once(async () => {
  const lib = await classic(new URL("vendor/mathlive/mathlive.min.js", APP).href, "MathLive");
  const field = lib.MathfieldElement;
  field.fontsDirectory = new URL("vendor/mathlive/fonts", APP).href;
  field.soundsDirectory = null;
  field.keypressSound = null;
  field.plonkSound = null;
  await customElements.whenDefined("math-field");
  return lib;
});

const well = (control, extra = "") => `<span class="lv-well${extra}"><i class="lv-ink" aria-hidden="true"></i>${control}</span>`;
const line = (label, control, m, top = false) => `<div class="lv-row${top ? " lv-top" : ""}"><span class="lv-label" data-m="${m}">${label}</span>${control}</div>`;
const text = (key, value, label, hint, extra = "") => well(`<input class="lv-text${extra}" type="text" data-key="${key}" data-m="v:${key}" value="${attr(value)}" placeholder="${attr(hint)}" spellcheck="false" autocomplete="off" autocorrect="off" autocapitalize="off" aria-label="${label}">`);

export function panel(kind, model = fresh(kind)) {
  const ex = example(kind);
  const hint = (key) => read(ex, key);
  if (kind === "chart") {
    const type = (read(model, "type") || "line").toLowerCase();
    const at = Math.max(0, TYPES.findIndex(([v]) => v === type));
    const seg = TYPES.map(([v, label]) => `<button type="button" role="radio" aria-checked="${type === v}"${type === v ? ' data-m="v:type"' : ""} data-type="${v}">${label}</button>`).join("");
    const real = model.body.some((l) => l.trim());
    const hints = cells(ex);
    const grid = cells(model)
      .map((row, r) =>
        row
          .slice(0, 2)
          .map((value, c) => well(`<input class="lv-cell" type="text" data-cell="${r},${c}" data-m="c:${r},${c}" value="${attr(value)}" placeholder="${real ? "" : attr((hints[r] || [])[c] || "")}"${c && r ? ' inputmode="decimal"' : ""} spellcheck="false" autocomplete="off" aria-label="${r ? `Row ${r} ${c ? "value" : "label"}` : `Column ${c + 1} name`}">`, r ? (c ? " lv-num-well" : "") : " lv-head-well"))
          .join("")
      )
      .join("");
    return (
      line("Type", `<div class="lv-seg" role="radiogroup" aria-label="Chart type" style="--i:${at}"><span class="lv-seg-pill" aria-hidden="true"></span>${seg}</div>`, "k:type") +
      line("Data", `<div class="lv-grid">${grid}</div>`, "k:---", true) +
      line("Caption", text("caption", read(model, "caption"), "Caption", hint("caption")), "k:caption")
    );
  }
  if (kind === "equation") {
    return line("Equation", well(`<math-field class="lv-math" data-key="$" data-m="v:$" placeholder="${attr(ex.body.join(" "))}" aria-label="Equation">${esc(mathStart(model.body))}</math-field>`, " lv-math-well"), "k:$$", true);
  }
  if (kind === "molecule") {
    const on = !NO.has((read(model, "color") || "yes").toLowerCase());
    return (
      line("SMILES", text("smiles", read(model, "smiles"), "SMILES", hint("smiles"), " lv-mono"), "k:smiles") +
      line("Colours", `<button type="button" class="lv-switch" role="switch" aria-checked="${on}" data-switch="color" aria-label="Colours"><i></i></button>`, "k:color") +
      line("Caption", text("caption", read(model, "caption"), "Caption", hint("caption")), "k:caption")
    );
  }
  return line("Where", text("focus", read(model, "focus"), "Where", hint("focus")), "k:focus") + line("Caption", text("caption", read(model, "caption"), "Caption", hint("caption")), "k:caption");
}

function svgBox(el, ctm) {
  const b = el.getBoundingClientRect();
  if (!ctm || !b.width) return null;
  const inv = ctm.inverse();
  const a = new DOMPoint(b.left, b.top).matrixTransform(inv);
  const z = new DOMPoint(b.right, b.bottom).matrixTransform(inv);
  return { x: a.x, y: a.y, w: z.x - a.x, h: z.y - a.y };
}

const bars = (svg) => [...svg.querySelectorAll("rect")].filter((r) => !r.closest("clipPath, defs") && r.getAttribute("fill") && !/^(none|#fff(fff)?|white)$/i.test(r.getAttribute("fill")));

function snapshot(fig) {
  const svg = fig.querySelector("svg");
  const ctm = svg && svg.getScreenCTM ? svg.getScreenCTM() : null;
  const cap = fig.querySelector(".lv-cap");
  return {
    rects: svg ? bars(svg).map((r) => svgBox(r, ctm)) : [],
    texts: svg ? [...svg.querySelectorAll("text")].map((t) => ({ text: t.textContent, x: t.getAttribute("x"), y: t.getAttribute("y"), node: t })) : [],
    lines: svg ? [...svg.querySelectorAll("line")].map((l) => [l.getAttribute("x1"), l.getAttribute("y1")]) : [],
    caption: cap ? cap.textContent : null,
    eq: fig.querySelector(".lv-eq") ? fig.querySelector(".lv-eq").innerHTML : null,
    svg: svg ? svg.outerHTML.length : 0,
  };
}

function alive(old, fig, kind, spring) {
  const svg = fig.querySelector("svg");
  const fade = (el, from = 0, ms = 240) => el.animate([{ opacity: from, translate: "0 3px" }, { opacity: 1, translate: "0 0" }], { duration: ms, easing: SETTLE });
  if (kind === "chart" && svg) {
    const now = bars(svg);
    now.forEach((r, i) => {
      const n = { x: +r.getAttribute("x"), y: +r.getAttribute("y"), w: +r.getAttribute("width"), h: +r.getAttribute("height") };
      const o = old.rects[i];
      r.style.transformBox = "fill-box";
      if (!o) {
        r.style.transformOrigin = "50% 100%";
        r.animate([{ transform: "scale(1, 0)" }, { transform: "none" }], { duration: 700, easing: spring });
        return;
      }
      if (!n.w || !n.h || (Math.abs(o.x - n.x) < 0.3 && Math.abs(o.y - n.y) < 0.3 && Math.abs(o.w - n.w) < 0.3 && Math.abs(o.h - n.h) < 0.3)) return;
      r.style.transformOrigin = "0 0";
      r.animate([{ transform: `translate(${o.x - n.x}px, ${o.y - n.y}px) scale(${o.w / n.w}, ${o.h / n.h})` }, { transform: "none" }], { duration: 700, easing: spring });
    });
    const lines = [...svg.querySelectorAll("line")];
    if (lines.length === old.lines.length) {
      lines.forEach((l, i) => {
        const dx = +old.lines[i][0] - +l.getAttribute("x1");
        const dy = +old.lines[i][1] - +l.getAttribute("y1");
        if (Math.abs(dx) > 0.3 || Math.abs(dy) > 0.3) l.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }], { duration: 600, easing: SETTLE });
      });
    }
    const texts = [...svg.querySelectorAll("text")];
    texts.forEach((t, i) => {
      const o = old.texts[i];
      if (o && o.text === t.textContent && o.x === t.getAttribute("x") && o.y === t.getAttribute("y")) return;
      t.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 260, easing: SETTLE });
      if (o && o.text !== t.textContent && texts.length === old.texts.length) {
        const ghost = o.node.cloneNode(true);
        t.parentNode.append(ghost);
        ghost.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 200, easing: "linear", fill: "forwards" }).onfinish = () => ghost.remove();
      }
    });
  } else if (kind === "equation") {
    const eq = fig.querySelector(".lv-eq");
    if (eq && eq.innerHTML !== old.eq) eq.animate([{ opacity: 0.45, filter: "blur(0.6px)" }, { opacity: 1, filter: "blur(0)" }], { duration: 220, easing: SETTLE });
  } else if (svg && svg.outerHTML.length !== old.svg) {
    svg.animate([{ opacity: 0.5 }, { opacity: 1 }], { duration: 260, easing: SETTLE });
  }
  const cap = fig.querySelector(".lv-cap");
  if (cap && cap.textContent !== old.caption) fade(cap, old.caption === null ? 0 : 0.35);
}

export function start(root) {
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const box = root.querySelector(".lv-box");
  const chips = [...root.querySelectorAll(".lv-chip")];
  const panelEl = root.querySelector(".lv-panel");
  const front = root.querySelector(".lv-front");
  const back = root.querySelector(".lv-back");
  const surface = root.querySelector(".lv-surface");
  const field = root.querySelector(".lv-field");
  const input = root.querySelector(".lv-input");
  const hl = root.querySelector(".lv-hl");
  const code = root.querySelector(".lv-code");
  const reset = root.querySelector(".lv-reset");
  const sheetEl = root.querySelector(".lv-sheet");
  const col = root.querySelector(".lv-col");
  const note = root.querySelector(".lv-note");
  const spring = getComputedStyle(document.documentElement).getPropertyValue("--spring").trim() || SETTLE;
  const models = Object.fromEntries(Object.keys(KINDS).map((k) => [k, fresh(k)]));
  let kind = "chart";
  let seq = 0;
  let queued = false;
  let current = col.querySelector(".lv-fig");
  let area = { w: sheetEl.clientWidth, h: sheetEl.clientHeight };
  let morphing = null;
  const shown = {};

  const paintHl = (text, ex) => {
    hl.innerHTML = `${paintSource(kind, text, ex)}${text.endsWith("\n") ? " " : ""}`;
  };

  const sync = () => {
    const shown = effective(kind, models[kind]);
    const text = source(kind, shown.model);
    if (input.value !== text) input.value = text;
    paintHl(text, shown.ex);
    reset.hidden = same(models[kind], fresh(kind));
  };

  const hints = () => {
    if (kind !== "chart") return;
    const real = models.chart.body.some((l) => l.trim());
    const ex = cells(example("chart"));
    front.querySelectorAll(".lv-cell").forEach((cell) => {
      const [r, c] = cell.dataset.cell.split(",").map(Number);
      cell.placeholder = real ? "" : (ex[r] || [])[c] || "";
    });
  };

  const fill = () => {
    front.innerHTML = panel(kind, models[kind]);
    const mf = front.querySelector("math-field");
    if (mf) {
      mf.setAttribute("math-virtual-keyboard-policy", matchMedia("(pointer: coarse)").matches ? "auto" : "manual");
      mathlive()
        .then(() => {
          if ("menuItems" in mf) mf.menuItems = [];
        })
        .catch(() => {});
    }
  };

  const fit = (el, still) => {
    if (!el || !area.w) return;
    const first = el.firstElementChild;
    const w = Math.max(first ? first.offsetWidth : TEXT_PX, 1);
    const h = Math.max(el.offsetHeight, 1);
    const padX = Math.min(40, area.w * 0.07);
    const padY = Math.min(36, area.h * 0.09);
    const k = Math.max(0.2, Math.min(1.7, (area.w / PAGE_PX) * 2.4, (area.w - padX * 2) / w, (area.h - padY * 2) / h));
    const y = Math.max(padY * 0.5, (area.h - h * k) / 2);
    if (still) el.style.transition = "none";
    el.style.transform = `translate(-50%, ${y.toFixed(1)}px) scale(${k.toFixed(4)})`;
    if (still) {
      getComputedStyle(el).transform;
      el.style.transition = "";
    }
  };

  let bad = false;
  let quiet = 0;
  const settle = (on) => {
    bad = !on;
    clearTimeout(quiet);
    if (on) {
      box.classList.remove("off");
      return;
    }
    quiet = setTimeout(() => {
      if (!bad) return;
      note.textContent = KINDS[kind].note;
      box.classList.add("off");
    }, 900);
  };

  const swap = (html, which, entering) => {
    const next = document.createElement("div");
    next.className = "lv-fig";
    next.innerHTML = html;
    if (!entering && current && current.isConnected && current.dataset.kind === which) {
      const old = calm.matches ? null : snapshot(current);
      current.replaceChildren(...next.childNodes);
      fit(current);
      if (old && current.animate) alive(old, current, which, spring);
      return;
    }
    next.dataset.kind = which;
    col.append(next);
    fit(next, true);
    const old = current;
    current = next;
    if (old && old.isConnected) {
      if (calm.matches || !old.animate) old.remove();
      else old.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 220, easing: "cubic-bezier(0.65, 0, 0.35, 1)", fill: "forwards" }).onfinish = () => old.remove();
    }
    if (!calm.matches && next.animate && old) {
      next.animate([{ opacity: 0, translate: "0 10px" }, { opacity: 1, translate: "0 0" }], { duration: 520, delay: 90, easing: SETTLE, fill: "backwards" });
    }
  };

  const draw = async (entering = false) => {
    const id = (seq += 1);
    const which = kind;
    const lines = inner(which, effective(which, models[which]).model);
    let html = null;
    try {
      const engine = await engines[which]();
      if (id !== seq) return;
      html = await draws[which](engine, lines);
    } catch {
      html = null;
    }
    if (id !== seq || html === undefined) return;
    if (html === null) {
      if (entering && !shown[which]) swap("", which, true);
      settle(false);
      return;
    }
    shown[which] = true;
    swap(html, which, entering || !current || current.dataset.kind !== which);
    settle(true);
    if (which === "equation" && document.fonts && document.fonts.status !== "loaded") document.fonts.ready.then(() => current && fit(current));
  };

  const schedule = () => {
    clearTimeout(quiet);
    box.classList.remove("off");
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      draw(false);
    });
  };

  const finishMorph = () => {
    if (morphing) morphing();
  };

  const select = (next, focus) => {
    if (next === kind) return;
    finishMorph();
    kind = next;
    chips.forEach((c) => {
      const on = c.dataset.kind === next;
      c.setAttribute("aria-selected", on);
      c.tabIndex = on ? 0 : -1;
    });
    box.dataset.kind = next;
    fill();
    sync();
    if (focus) chips.find((c) => c.dataset.kind === next).focus();
    draw(true);
  };

  const warmed = new Set();
  const warm = (which) => {
    if (which === "equation") mathlive().catch(() => {});
    return engines[which]()
      .then((engine) => {
        if (warmed.has(which) || which === kind) return;
        warmed.add(which);
        const job = draws[which](engine, inner(which, effective(which, models[which]).model));
        if (job && job.catch) job.catch(() => {});
      })
      .catch(() => {});
  };

  chips.forEach((chip, i) => {
    chip.addEventListener("click", () => select(chip.dataset.kind, false));
    chip.addEventListener("pointerenter", () => warm(chip.dataset.kind), { passive: true });
    chip.addEventListener("pointerdown", () => warm(chip.dataset.kind), { passive: true });
    chip.addEventListener("focus", () => warm(chip.dataset.kind));
    chip.addEventListener("keydown", (e) => {
      const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      const to = step ? (i + step + chips.length) % chips.length : e.key === "Home" ? 0 : e.key === "End" ? chips.length - 1 : null;
      if (to === null) return;
      e.preventDefault();
      select(chips[to].dataset.kind, true);
    });
  });

  const ink = (w, x, y) => {
    const dot = w.querySelector(".lv-ink");
    if (!dot) return;
    const r = w.getBoundingClientRect();
    const px = x === undefined ? r.width / 2 : x - r.left;
    const py = y === undefined ? r.height / 2 : y - r.top;
    const d = 2 * Math.hypot(Math.max(px, r.width - px), Math.max(py, r.height - py)) + 4;
    dot.style.cssText = `left:${px.toFixed(1)}px;top:${py.toFixed(1)}px;width:${d.toFixed(0)}px;height:${d.toFixed(0)}px;margin:${(-d / 2).toFixed(0)}px 0 0 ${(-d / 2).toFixed(0)}px`;
  };
  let pressed = null;
  front.addEventListener(
    "pointerdown",
    (e) => {
      const w = e.target.closest(".lv-well");
      if (!w) return;
      pressed = w;
      if (!w.matches(":focus-within")) ink(w, e.clientX, e.clientY);
    },
    { passive: true }
  );
  front.addEventListener("focusin", (e) => {
    const w = e.target.closest(".lv-well");
    if (w && w !== pressed) ink(w);
    pressed = null;
  });

  front.addEventListener("input", (e) => {
    const el = e.target.closest("[data-key], [data-cell]");
    if (!el) return;
    const model = models[kind];
    if (el.dataset.cell) {
      const fields = [...front.querySelectorAll(".lv-cell")];
      if (!model.body.some((l) => l.trim()) && el.value) {
        const ex = cells(example("chart"));
        fields.forEach((cell) => {
          const [r, c] = cell.dataset.cell.split(",").map(Number);
          if (cell !== el && !cell.value && ex[r] && ex[r][c]) cell.value = ex[r][c];
        });
      }
      const grid = cells(model);
      fields.forEach((cell) => {
        const [r, c] = cell.dataset.cell.split(",").map(Number);
        grid[r][c] = cell.value;
      });
      model.body = table(grid);
      hints();
    } else if (el.dataset.key === "$") {
      const tex = String(el.value || "").replace(PLACEHOLDER, "").trim();
      model.body = tex ? [tex] : [];
    } else write(model, el.dataset.key, el.value);
    sync();
    schedule();
  });

  front.addEventListener("click", (e) => {
    const model = models[kind];
    const seg = e.target.closest("[data-type]");
    const flip = e.target.closest("[data-switch]");
    if (seg) {
      write(model, "type", seg.dataset.type);
      const group = seg.closest(".lv-seg");
      group.style.setProperty("--i", TYPES.findIndex(([v]) => v === seg.dataset.type));
      group.querySelectorAll("[data-type]").forEach((b) => {
        b.setAttribute("aria-checked", b === seg);
        if (b === seg) b.dataset.m = "v:type";
        else delete b.dataset.m;
      });
    } else if (flip) {
      const on = flip.getAttribute("aria-checked") !== "true";
      flip.setAttribute("aria-checked", on);
      write(model, flip.dataset.switch, on ? "" : "no");
    } else return;
    sync();
    schedule();
  });

  front.addEventListener("keydown", (e) => {
    const cell = e.target.closest(".lv-cell");
    if (!cell || !["Enter", "ArrowDown", "ArrowUp"].includes(e.key)) return;
    const [r, c] = cell.dataset.cell.split(",").map(Number);
    const to = front.querySelector(`[data-cell="${r + (e.key === "ArrowUp" ? -1 : 1)},${c}"]`);
    if (!to) return;
    e.preventDefault();
    to.focus();
    to.select();
  });

  input.addEventListener("input", () => {
    models[kind] = parse(kind, input.value);
    paintHl(input.value, effective(kind, models[kind]).ex);
    reset.hidden = same(models[kind], fresh(kind));
    schedule();
  });

  const spots = (scope, P, pick) => {
    const out = new Map();
    scope.querySelectorAll("[data-m]").forEach((el) => {
      if (out.has(el.dataset.m)) return;
      const info = pick(el, P);
      if (info) out.set(el.dataset.m, info);
    });
    return out;
  };

  const frontSpot = (el, P) => {
    const r = el.getBoundingClientRect();
    if (!r.width) return null;
    const cs = getComputedStyle(el);
    const isField = el.matches("input");
    const isMath = el.matches("math-field");
    const hinted = isField && !el.value && el.placeholder;
    const words = isField ? el.value || el.placeholder : isMath ? "" : el.textContent;
    const align = el.matches("button") ? "center" : cs.textAlign === "right" || cs.textAlign === "end" ? "right" : "left";
    return {
      el,
      words,
      x: r.left - P.left,
      y: r.top - P.top,
      w: r.width,
      h: r.height,
      align,
      padL: isField ? parseFloat(cs.paddingLeft) || 0 : 0,
      padR: isField ? parseFloat(cs.paddingRight) || 0 : 0,
      font: { fontFamily: cs.fontFamily, fontSize: cs.fontSize, fontWeight: cs.fontWeight, color: hinted ? getComputedStyle(root).getPropertyValue("--lv-ph").trim() || cs.color : cs.color, letterSpacing: cs.letterSpacing },
    };
  };

  const backSpot = (el, P) => {
    const rect = el.getClientRects()[0];
    if (!rect || !rect.width) return null;
    const cs = getComputedStyle(el);
    return {
      el,
      words: el.textContent,
      x: rect.left - P.left,
      y: rect.top - P.top,
      w: rect.width,
      h: rect.height,
      align: "left",
      padL: 0,
      padR: 0,
      font: { fontFamily: cs.fontFamily, fontSize: cs.fontSize, fontWeight: cs.fontWeight, color: cs.color, letterSpacing: cs.letterSpacing },
    };
  };

  const ghost = (layer, spot, words) => {
    const g = document.createElement("span");
    g.className = "lv-ghost";
    g.textContent = words;
    Object.assign(g.style, spot.font, { lineHeight: `${spot.h}px`, height: `${spot.h}px` });
    layer.append(g);
    const gw = g.offsetWidth;
    const left = spot.align === "center" ? spot.x + (spot.w - gw) / 2 : spot.align === "right" ? spot.x + spot.w - spot.padR - gw : spot.x + spot.padL;
    g.style.left = `${left.toFixed(1)}px`;
    g.style.top = `${spot.y.toFixed(1)}px`;
    return { g, x: left, y: spot.y + spot.h / 2 };
  };

  const union = (scope, P, B) => {
    let box = null;
    scope.querySelectorAll(".lv-well").forEach((w) => {
      const r = w.getBoundingClientRect();
      if (!r.width) return;
      const b = { l: r.left, t: r.top, r: r.right, b: r.bottom };
      box = box ? { l: Math.min(box.l, b.l), t: Math.min(box.t, b.t), r: Math.max(box.r, b.r), b: Math.max(box.b, b.b) } : b;
    });
    if (!box) return "inset(0px round 14px)";
    return `inset(${Math.max(0, box.t - B.top).toFixed(1)}px ${Math.max(0, B.right - box.r).toFixed(1)}px ${Math.max(0, B.bottom - box.b).toFixed(1)}px ${Math.max(0, box.l - B.left).toFixed(1)}px round 10px)`;
  };

  const settleFaces = (on) => {
    box.classList.toggle("code", on);
    code.setAttribute("aria-pressed", on);
    code.setAttribute("aria-label", on ? "Hide the saved text" : "Show the text Manicule saves");
    front.inert = on;
    back.inert = !on;
    front.setAttribute("aria-hidden", on);
    back.setAttribute("aria-hidden", !on);
  };

  const view = (on) => {
    finishMorph();
    if (on === box.classList.contains("code")) return;
    if (!on) fill();
    sync();
    if (!front.animate || !box.classList.contains("ready")) {
      settleFaces(on);
      return;
    }
    if (calm.matches) {
      box.classList.add("morph");
      const out = on ? front : back;
      const into = on ? back : front;
      const a = out.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 200, easing: "linear", fill: "forwards" });
      const b = into.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 200, easing: "linear", fill: "backwards" });
      const done = () => {
        a.cancel();
        b.cancel();
        box.classList.remove("morph");
        settleFaces(on);
        morphing = null;
      };
      morphing = done;
      b.onfinish = done;
      return;
    }
    const P = panelEl.getBoundingClientRect();
    const B = back.getBoundingClientRect();
    const fronts = spots(front, P, frontSpot);
    const backs = spots(hl, P, backSpot);
    const layer = document.createElement("div");
    layer.className = "lv-ghosts";
    layer.setAttribute("aria-hidden", "true");
    panelEl.append(layer);
    box.classList.add("morph");
    const runs = [];
    const hidden = [];
    const ms = 440;
    const leave = (blur) => [
      { opacity: 1, filter: "blur(0)", offset: 0 },
      { opacity: 0.15, filter: `blur(${blur}px)`, offset: 0.38 },
      { opacity: 0, filter: `blur(${blur + 1}px)`, offset: 0.52 },
      { opacity: 0, offset: 1 },
    ];
    const arrive = (blur) => [
      { opacity: 0, filter: `blur(${blur}px)`, offset: 0 },
      { opacity: 0, offset: 0.46 },
      { opacity: 0.15, filter: `blur(${blur * 0.6}px)`, offset: 0.6 },
      { opacity: 1, filter: "blur(0)", offset: 1 },
    ];
    const hide = (el) => {
      el.classList.add("lv-hide");
      hidden.push(el);
    };
    const from = on ? fronts : backs;
    const to = on ? backs : fronts;
    for (const [m, a] of from) {
      const b = to.get(m);
      if (!b) continue;
      const anchor = (spot) => ({ g: null, x: spot.x + (spot.padL || 12), y: spot.y + spot.h / 2 });
      const ga = a.words ? ghost(layer, a, a.words) : anchor(a);
      const gb = b.words ? ghost(layer, b, b.words) : anchor(b);
      const dx = gb.x - ga.x;
      const dy = gb.y - ga.y;
      const travel = (x, y) => [{ transform: `translate(${x[0]}px, ${y[0]}px)`, offset: 0 }, { transform: `translate(${x[1]}px, ${y[1]}px)`, offset: 1 }];
      if (ga.g) {
        hide(a.el);
        runs.push(ga.g.animate(travel([0, dx], [0, dy]), { duration: ms, easing: MORPH, fill: "forwards" }));
        runs.push(ga.g.animate(leave(on ? 1.5 : 1), { duration: ms, easing: "linear", fill: "forwards" }));
      } else runs.push(a.el.animate(leave(3), { duration: ms, easing: "linear", fill: "forwards" }));
      if (gb.g) {
        hide(b.el);
        runs.push(gb.g.animate(travel([-dx, 0], [-dy, 0]), { duration: ms, easing: MORPH, fill: "forwards" }));
        runs.push(gb.g.animate(arrive(on ? 2.5 : 1.5), { duration: ms, easing: "linear", fill: "forwards" }));
      } else runs.push(b.el.animate(arrive(3), { duration: ms, easing: "linear", fill: "forwards" }));
    }
    const shape = union(front, P, B);
    const whole = "inset(0px 0px 0px 0px round 14px)";
    runs.push(surface.animate([{ clipPath: on ? shape : whole, opacity: on ? 0.6 : 1 }, { clipPath: on ? whole : shape, opacity: on ? 1 : 0 }], { duration: ms, easing: MORPH, fill: "forwards" }));
    if (on) {
      runs.push(front.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 180, easing: "linear", fill: "forwards" }));
      runs.push(field.animate([{ opacity: 0, filter: "blur(2px)" }, { opacity: 0, filter: "blur(2px)", offset: 0.55 }, { opacity: 1, filter: "blur(0)" }], { duration: ms, easing: "linear", fill: "forwards" }));
    } else {
      runs.push(field.animate([{ opacity: 1, filter: "blur(0)" }, { opacity: 0, filter: "blur(2px)" }], { duration: Math.round(ms * 0.3), easing: "linear", fill: "forwards" }));
      runs.push(front.animate([{ opacity: 0 }, { opacity: 0, offset: 0.5 }, { opacity: 1 }], { duration: ms, easing: "linear", fill: "forwards" }));
    }
    const done = () => {
      morphing = null;
      runs.forEach((r) => r.cancel());
      hidden.forEach((el) => el.classList.remove("lv-hide"));
      layer.remove();
      box.classList.remove("morph");
      settleFaces(on);
    };
    morphing = done;
    Promise.all(runs.map((r) => r.finished)).then(done, () => {});
  };
  code.addEventListener("click", () => view(!box.classList.contains("code")));

  reset.addEventListener("click", () => {
    finishMorph();
    models[kind] = fresh(kind);
    fill();
    sync();
    draw(false);
  });

  if ("ResizeObserver" in window) {
    new ResizeObserver((entries) => {
      const r = entries[entries.length - 1].contentRect;
      area = { w: r.width, h: r.height };
      col.querySelectorAll(".lv-fig").forEach((el) => fit(el, true));
    }).observe(sheetEl);
  }

  fill();
  settleFaces(false);
  sync();
  box.classList.add("ready");
  draw(false);

  const fast = !(navigator.connection && (navigator.connection.saveData || /(^|-)(2g|3g)$/.test(navigator.connection.effectiveType || "")));
  if (fast) {
    const idle = window.requestIdleCallback || ((f) => setTimeout(f, 600));
    idle(() => engines.equation().catch(() => {}), { timeout: 2500 });
  }
}
