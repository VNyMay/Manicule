(function (global) {
  "use strict";

  const MM = 96 / 25.4;
  const PT = 96 / 72;
  const HTML_NS = "http://www.w3.org/1999/xhtml";
  const PAPERS = {
    a3: [297, 420], a4: [210, 297], a5: [148, 210], b5: [176, 250],
    letter: [215.9, 279.4], legal: [215.9, 355.6], ledger: [279.4, 431.8],
  };
  const UNITS = { mm: MM, cm: 10 * MM, q: MM / 4, in: 96, pt: PT, pc: 16, px: 1 };
  const FRONT = new Set(["contents", "list-of-figures", "list-of-tables"]);
  const OFF = new Set(["no", "off", "false"]);
  const FORCED = new Set(["page", "left", "right", "recto", "verso", "always"]);
  const ATOMIC_TAGS = new Set(["IMG", "VIDEO", "CANVAS", "IFRAME", "OBJECT", "EMBED", "INPUT", "SELECT", "TEXTAREA", "BUTTON", "HR", "AUDIO"]);
  const ATOMIC_DISPLAY = new Set([
    "flex", "inline-flex", "grid", "inline-grid", "inline-block", "inline-table", "-webkit-box", "-webkit-inline-box",
    "table-row", "table-header-group", "table-footer-group", "table-caption", "table-column-group", "table-column",
  ]);
  const ROMAN = [[1000, "m"], [900, "cm"], [500, "d"], [400, "cd"], [100, "c"], [90, "xc"], [50, "l"], [40, "xl"], [10, "x"], [9, "ix"], [5, "v"], [4, "iv"], [1, "i"]];
  const BAND_GAP = 6 * PT;
  const TOLERANCE = 0.05;
  const BREAKER = /\s/;
  const AFTER = /[-\u2010\u2013\u2014/]/;
  const EDGES = ["margin", "padding", "border"];
  const NOTE_SEL = "section.fnm, .fnb";
  const SIDES = ["left", "centre", "right"];
  const FENCE = "style, link";
  const HEADS = new Set(["COLGROUP", "THEAD", "CAPTION"]);

  const toRoman = (n) => {
    let out = "";
    for (const [value, letters] of ROMAN) {
      while (n >= value) {
        out += letters;
        n -= value;
      }
    }
    return out;
  };
  const toLetters = (n) => {
    let out = "";
    while (n > 0) {
      const rest = (n - 1) % 26;
      n = Math.floor((n - 1) / 26);
      out = String.fromCharCode(97 + rest) + out;
    }
    return out;
  };
  const STYLES = { arabic: ["D", String], roman: ["r", toRoman], letter: ["a", toLetters] };
  const STYLE_WORDS = {
    numbers: ["D", String],
    roman: ["r", toRoman],
    Roman: ["R", (n) => toRoman(n).toUpperCase()],
    letters: ["a", toLetters],
    Letters: ["A", (n) => toLetters(n).toUpperCase()],
  };

  function length(text) {
    const m = /^(-?[\d.]+)([a-z]*)$/i.exec(String(text || "").trim());
    if (!m) return null;
    const unit = (m[2] || "px").toLowerCase();
    return unit in UNITS ? parseFloat(m[1]) * UNITS[unit] : null;
  }

  let known = null;

  const SLICE = 12;
  const line = new MessageChannel();
  const waiting = [];
  let until = 0;
  line.port1.onmessage = () => waiting.shift()();

  async function breathe() {
    if (performance.now() < until) return;
    await new Promise((resolve) => {
      waiting.push(resolve);
      line.port2.postMessage(0);
    });
    until = performance.now() + SLICE;
  }

  function perSheets(name, make) {
    const sheets = [...document.styleSheets];
    const same = known && known.sheets.length === sheets.length && known.sheets.every((sheet, i) => sheet === sheets[i]);
    if (!same) known = { sheets, made: {} };
    if (!(name in known.made)) known.made[name] = make();
    return known.made[name];
  }

  function readPageRules() {
    const rules = {};
    const named = [];
    const edges = (value) => {
      const parts = value.split(/\s+/).map(length);
      const [t, r = t, b = t, l = r] = parts;
      return { mt: t, mr: r, mb: b, ml: l };
    };
    const visit = (list) => {
      for (const rule of list) {
        if (rule.type === 6) {
          const name = (rule.selectorText || "").replace(/\s+/g, "");
          const text = rule.cssText;
          const body = text.slice(text.indexOf("{") + 1, text.lastIndexOf("}"));
          const entry = rules[name] || (rules[name] = {});
          for (const part of body.split(";")) {
            const at = part.indexOf(":");
            if (at < 0) continue;
            const key = part.slice(0, at).trim().toLowerCase();
            const value = part.slice(at + 1).replace(/!important/i, "").trim();
            if (key === "size") entry.size = value;
            else if (key === "margin") Object.assign(entry, edges(value));
            else if (key === "margin-top") entry.mt = length(value);
            else if (key === "margin-right") entry.mr = length(value);
            else if (key === "margin-bottom") entry.mb = length(value);
            else if (key === "margin-left") entry.ml = length(value);
          }
        } else if (rule.type === 1) {
          const found = /(?:^|[{;\s])page\s*:\s*([\w-]+)/.exec(rule.cssText.slice(rule.cssText.indexOf("{")));
          if (found && found[1] !== "auto") named.push([rule.selectorText, found[1]]);
        } else if (rule.type === 4) {
          const media = rule.media.mediaText || "all";
          if (/print|all/.test(media) || matchMedia(media).matches) visit(rule.cssRules);
        } else if (rule.cssRules && rule.type !== 7) {
          visit(rule.cssRules);
        }
      }
    };
    for (const sheet of document.styleSheets) {
      try {
        visit(sheet.cssRules);
      } catch (error) {
        continue;
      }
    }
    return { rules, named };
  }

  function sizeOf(value, base) {
    if (!value || value === "auto") return base;
    let dims = null;
    let orient = null;
    const lengths = [];
    for (const word of value.toLowerCase().split(/\s+/)) {
      if (PAPERS[word]) dims = PAPERS[word].map((v) => v * MM);
      else if (word === "landscape" || word === "portrait") orient = word;
      else {
        const found = length(word);
        if (found !== null) lengths.push(found);
      }
    }
    if (lengths.length) dims = [lengths[0], lengths[1] ?? lengths[0]];
    dims = dims || base;
    if (orient === "landscape" && dims[0] < dims[1]) dims = [dims[1], dims[0]];
    if (orient === "portrait" && dims[0] > dims[1]) dims = [dims[1], dims[0]];
    return dims;
  }

  function readConfig() {
    const node = document.getElementById("manicule-pages");
    let cfg = {};
    try {
      cfg = node ? JSON.parse(node.textContent) : {};
    } catch (error) {
      cfg = {};
    }
    return cfg;
  }

  function pageFormat(value) {
    const text = String(value || "").trim() || "arabic";
    if (text.includes("{n}")) return [text, ...STYLES.arabic];
    const lower = text.toLowerCase();
    const [style, convert] = STYLES[lower] || STYLES.arabic;
    if ((lower === "roman" || lower === "letter") && text !== lower) {
      return ["{n}", style.toUpperCase(), (n) => convert(n).toUpperCase()];
    }
    return ["{n}", style, convert];
  }

  function numberStart(cfg) {
    const text = String(cfg["page-number-start"] || "1").trim();
    return /^[+-]?\d+$/.test(text) ? Math.max(0, parseInt(text, 10)) : 1;
  }

  function numberSpot(cfg) {
    let value = String(cfg["page-number-position"] || "").trim().toLowerCase().replace("center", "centre");
    if (SIDES.includes(value)) value = `bottom-${value}`;
    if (value === "top" || value === "bottom") value = `${value}-centre`;
    const [zone, side] = /^(top|bottom)-(left|centre|right)$/.test(value) ? value.split("-") : ["bottom", "centre"];
    return [zone === "top" ? "header" : "footer", side];
  }

  function zones(cfg, pattern) {
    const header = String(cfg.header || "").trim();
    const footer = String(cfg.footer || "").trim();
    if (OFF.has(String(cfg["page-numbers"] || "yes").trim().toLowerCase()) || header.includes("{page}") || footer.includes("{page}")) return [header, footer, false];
    const [zone, side] = numberSpot(cfg);
    if (zone === "footer" && side === "centre" && !footer) return [header, footer, true];
    if (zone === "header" ? header : footer) return [header, footer, false];
    const text = SIDES.map((name) => (name === side ? pattern.replaceAll("{n}", "{page}") : "")).join(" | ").trim();
    return zone === "header" ? [text, footer, false] : [header, text, false];
  }

  function pagePlan(total, first, continuous, cover, cfg, rules) {
    let [, style, convert] = pageFormat(cfg["page-number-format"]);
    let begin = continuous ? (cover ? 1 : 0) : first;
    const starts = Object.keys(rules).filter((i) => rules[i].includes("start")).map(Number);
    if (starts.length) begin = Math.min(...starts);
    let value = numberStart(cfg) - (continuous ? 0 : first);
    const plan = [];
    for (let i = 0; i < total; i += 1) {
      const words = rules[i] || [];
      if (words.includes("start") || words.includes("restart")) {
        const digits = words.find((word) => /^\d+$/.test(word));
        value = digits ? parseInt(digits, 10) : 1;
      }
      for (const word of words) if (STYLE_WORDS[word]) [style, convert] = STYLE_WORDS[word];
      if (words.includes("skip")) {
        plan.push(null);
        continue;
      }
      plan.push({
        n: value,
        text: value > 0 ? convert(value) : "",
        style,
        shown: i >= begin && value > 0 && !words.includes("hide"),
      });
      value += 1;
    }
    return plan;
  }

  function planLabels(plan) {
    const labels = [];
    let previous = null;
    plan.forEach((entry, i) => {
      if (entry && entry.n > 0) {
        if (!(previous && previous !== "off" && previous[0] === entry.style && previous[1] === entry.n - 1)) {
          labels.push({ startpage: i, prefix: "", style: entry.style, firstpagenum: entry.n });
        }
        previous = [entry.style, entry.n];
      } else {
        if (previous !== "off") labels.push({ startpage: i, prefix: "", style: "r", firstpagenum: i + 1 });
        previous = "off";
      }
    });
    return labels;
  }

  function pageRuns(list) {
    const seen = [...new Set(list.map((item) => String(item).trim()).filter((item) => item && item !== "00"))];
    if (!seen.length) return list.length ? "00" : "";
    if (!seen.every((item) => /^\d+$/.test(item))) return seen.join(", ");
    const numbers = seen.map(Number).sort((a, b) => a - b);
    const out = [];
    for (let i = 0; i < numbers.length; i += 1) {
      let j = i;
      while (j + 1 < numbers.length && numbers[j + 1] === numbers[j] + 1) j += 1;
      out.push(j - i >= 2 ? `${numbers[i]}\u2013${numbers[j]}` : numbers.slice(i, j + 1).join(", "));
      i = j;
    }
    return out.join(", ");
  }

  const STYLE_TEXT = `
html { -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }
#mp-source { display: none !important; }
.mp-book { display: block; }
.mp-page { position: relative; overflow: hidden; background: #fff; margin: 0 auto; contain: size layout paint; break-after: page; break-inside: avoid; }
.mp-page:last-child { break-after: auto; }
.mp-area { position: absolute; }
.mp-flow { display: flow-root; width: 100%; }
.mp-notes { position: absolute; left: 0; right: 0; bottom: 0; }
.mp-notes .fnote { background: transparent !important; break-after: auto; }
.mp-rule { position: absolute; left: 0; height: 0; border-top-style: solid; border-top-color: rgb(89, 89, 89); }
.mp-furn { position: absolute; top: 0; white-space: nowrap; line-height: normal; font-weight: 400; font-style: normal; letter-spacing: 0; text-transform: none; }
#mp-source[data-mp-fit], #mp-source[data-mp-fit] [data-mp-fit] { display: block !important; }
#mp-source[data-mp-fit="way"] > :not([data-mp-fit]), [data-mp-fit="way"] > :not([data-mp-fit]) { display: none !important; }
.mp-strut { display: inline-block; width: 0; height: 0; }
.mp-mark { position: absolute; left: 50%; top: 50%; white-space: nowrap; line-height: 1; color: rgba(128, 128, 128, 0.12); pointer-events: none; }
.mp-over { position: absolute; left: 0; top: 0; pointer-events: none; }
li.mp-cont-li { display: block; counter-increment: none !important; }
li.mp-cont-li::before, li.mp-cont-li::after { content: none !important; }
`;

  class Layout {
    constructor(state) {
      this.s = state;
      this.pages = [];
      this.chain = [];
      this.cur = null;
      this.pending = false;
      this.deferred = [];
      this.srcOf = new WeakMap();
      this.whole = new WeakSet();
      this.wrappers = new WeakSet();
      this.placed = new WeakSet();
      this.out = new WeakSet();
      this.warnings = [];
      this.measures = 0;
      this.clock = { fits: 0, lines: 0 };
      this.cps = [];
      this.root = null;
      this.anchor = null;
      this.probe = null;
      this.until = 0;
    }

    pathOf(node) {
      const path = [];
      while (node && node !== this.root) {
        const parent = node.parentNode;
        if (!parent) return null;
        path.push(Array.prototype.indexOf.call(parent.childNodes, node));
        node = parent;
      }
      return node === this.root ? path.reverse() : null;
    }

    nodeAt(path) {
      let node = this.root;
      for (const i of path) {
        node = node && node.childNodes[i];
      }
      return node || null;
    }

    mark(kind, target, name, piece = null, first = false, which = null, hard = false) {
      const index = this.pages.length - 1;
      const page = this.cur;
      this.cps[index] = null;
      const path = target ? this.pathOf(target) : [];
      if (!path || path.length !== this.chain.length + (target ? 1 : 0)) return;
      const chain = [];
      for (const entry of this.chain) {
        const own = this.pathOf(entry.src);
        if (!own) return;
        const kids = [...entry.src.children];
        chain.push({ path: own, cont: Boolean(entry.cont), name: entry.name, placed: kids.map((kid, i) => (this.placed.has(kid) ? i : -1)).filter((i) => i >= 0) });
      }
      const deferred = [];
      for (const item of this.deferred) {
        const own = this.pathOf(item.src);
        if (!own) return;
        deferred.push({ path: own, level: item.level });
      }
      const dests = new Map(this.chain.map((entry, i) => [entry.dest, i]));
      const destAt = this.chain.map(() => -1);
      const roles = [];
      const walker = document.createTreeWalker(page.el, NodeFilter.SHOW_ELEMENT);
      let i = 0;
      for (let node = walker.nextNode(); node; node = walker.nextNode(), i += 1) {
        const bits = (this.wrappers.has(node) ? 1 : 0) | (this.whole.has(node) ? 2 : 0) | (this.out.has(node) ? 4 : 0);
        const src = this.srcOf.get(node);
        if (bits || src) {
          const own = src ? this.pathOf(src) : null;
          if (src && !own) return;
          roles.push([i, bits, own]);
        }
        if (dests.has(node)) destAt[dests.get(node)] = i;
      }
      if (destAt.includes(-1)) return;
      const cp = {
        kind, path, name, piece: piece && piece !== target ? piece : null, first, which, hard, chain, deferred, roles, destAt,
        snap: page.el.cloneNode(true), box: page.box, pageName: page.name, used: page.used, forced: page.forced, onlyCarried: page.onlyCarried,
        pending: this.pending, pendingSide: this.pendingSide || null, targetPlaced: Boolean(target && this.placed.has(target)),
      };
      this.cps[index] = cp;
      if (this.probe) this.probe(cp, index);
    }

    restore(cp, prior) {
      this.pages = prior.slice();
      const el = cp.snap.cloneNode(true);
      el.classList.toggle("mp-plain", this.s.plain);
      this.s.book.insertBefore(el, this.anchor);
      const area = el.firstElementChild;
      const flow = area.firstElementChild;
      const notes = flow.nextElementSibling;
      const page = { el, area, flow, notes, box: cp.box, name: cp.pageName, used: cp.used, forced: cp.forced, onlyCarried: cp.onlyCarried, noteKey: "", asked: new Set(), apart: new Set(), reserve: 0 };
      this.pages.push(page);
      this.cur = page;
      const nodes = [];
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_ELEMENT);
      for (let node = walker.nextNode(); node; node = walker.nextNode()) nodes.push(node);
      for (const [i, bits, path] of cp.roles) {
        const node = nodes[i];
        if (bits & 1) this.wrappers.add(node);
        if (bits & 2) this.whole.add(node);
        if (bits & 4) this.out.add(node);
        if (path) this.srcOf.set(node, this.nodeAt(path));
      }
      this.chain = cp.chain.map((entry, i) => {
        const src = this.nodeAt(entry.path);
        this.placed.add(src);
        const kids = src.children;
        for (const k of entry.placed) if (kids[k]) this.placed.add(kids[k]);
        return { src, dest: nodes[cp.destAt[i]], cs: this.style(src), cont: entry.cont, name: entry.name };
      });
      this.deferred = cp.deferred.map((item) => ({ src: this.nodeAt(item.path), level: item.level }));
      this.pending = cp.pending;
      this.pendingSide = cp.pendingSide;
      const target = cp.kind === "begin" || cp.kind === "end" ? null : this.nodeAt(cp.path);
      if (target && cp.targetPlaced) this.placed.add(target);
      return target;
    }

    *resume(cp, prior) {
      if (cp.kind === "begin") {
        this.pages = prior.slice();
        this.makePage("", true);
        this.mark("begin", null, "");
        yield* this.loop(this.root, 0, "");
        this.finish();
        return this.pages;
      }
      const target = this.restore(cp, prior);
      this.cps[this.pages.length - 1] = cp;
      if (cp.kind === "end") {
        this.settle();
        return this.pages;
      }
      const cs = this.style(target);
      if (cp.kind === "el") yield* this.placeElement(target, cs, cp.name);
      else if (cp.kind === "text") {
        this.dest().append(target.cloneNode());
        this.cur.used = true;
      } else if (cp.kind === "lines") this.splitLines(target, cs, cp.name, cp.first ? target : cp.piece);
      else this[cp.which](target, cs, cp.name, cp.first ? target : cp.piece);
      if (cp.kind !== "text") this.tail(target);
      const entries = this.chain.slice();
      for (let level = entries.length - 1; level >= 0; level -= 1) {
        const entry = entries[level];
        yield* this.loop(entry.src, cp.path[level + 1] + 1, entry.name);
        this.close(entry);
        this.tail(entry.src);
      }
      yield* this.loop(this.root, cp.path[0] + 1, "");
      this.finish();
      return this.pages;
    }

    *loop(parent, from, name) {
      const kids = [...parent.childNodes];
      for (let i = from; i < kids.length; i += 1) {
        yield* this.place(kids[i], name);
        if (performance.now() > this.until) yield;
      }
    }

    tail(el) {
      const cs = this.style(el);
      if (FORCED.has(cs.breakAfter)) {
        this.pending = true;
        this.pendingSide = this.side(cs.breakAfter);
      }
    }

    close(entry) {
      this.chain.pop();
      if (!this.hasContent(entry.dest)) {
        entry.dest.remove();
        return;
      }
      this.restoreBottom(entry.dest, entry.src);
      if (!this.fits()) this.warnings.push(`bottom edge overflow: ${entry.src.tagName.toLowerCase()}.${entry.src.className}`);
    }

    finish() {
      this.chain.length = 0;
      if (this.deferred.length) {
        this.breakTo(this.cur.name, false);
        this.mark("end", null, this.cur.name);
      }
      this.settle();
    }

    settle() {
      this.syncNotes();
      const last = this.cur;
      if (this.pages.length > 1 && !this.hasContent(last.flow)) {
        last.el.remove();
        this.pages.pop();
      }
      this.cps.length = this.pages.length;
    }

    style(el) {
      return getComputedStyle(el);
    }

    sideOf(index) {
      return (index % 2 === 0) !== this.s.rtl ? "right" : "left";
    }

    side(value) {
      if (value === "left" || value === "right") return value;
      if (value === "recto") return this.s.rtl ? "left" : "right";
      if (value === "verso") return this.s.rtl ? "right" : "left";
      return null;
    }

    box(name, index) {
      const rules = this.s.rules.rules;
      const side = `:${this.sideOf(index)}`;
      const keys = ["", side, ...(index ? [] : [":first"])];
      if (name) keys.push(name, name + side, ...(index ? [] : [`${name}:first`]));
      const own = {};
      for (const key of keys) {
        for (const [prop, value] of Object.entries(rules[key] || {})) if (value !== null && value !== undefined) own[prop] = value;
      }
      const paper = (this.s.cfg.paper || [210, 297]).map((v) => v * MM);
      const baseSize = sizeOf((rules[""] || {}).size, paper);
      const size = own.size ? sizeOf(own.size, baseSize) : baseSize;
      const fallback = (this.s.cfg.margin ?? 25) * MM;
      const pick = (key) => own[key] ?? fallback;
      return { w: size[0], h: size[1], mt: pick("mt"), mr: pick("mr"), mb: pick("mb"), ml: pick("ml") };
    }

    makePage(name, forced) {
      const k = this.s.k;
      const box = this.box(name, this.pages.length);
      const el = document.createElement("div");
      el.className = this.s.plain ? "mp-page mp-plain" : "mp-page";
      el.dataset.name = name || "";
      el.style.width = `${box.w * k}px`;
      el.style.height = `${box.h * k}px`;
      const area = document.createElement("div");
      area.className = "mp-area";
      area.style.left = `${box.ml * k}px`;
      area.style.top = `${box.mt * k}px`;
      area.style.width = `${(box.w - box.ml - box.mr) * k}px`;
      area.style.height = `${(box.h - box.mt - box.mb) * k}px`;
      const flow = document.createElement("div");
      flow.className = "mp-flow";
      const notes = document.createElement("div");
      notes.className = "mp-notes";
      area.append(flow, notes);
      el.append(area);
      this.s.book.insertBefore(el, this.anchor);
      const page = { el, area, flow, notes, box, name: name || "", used: false, forced, onlyCarried: false, noteKey: "", asked: new Set(), apart: new Set(), reserve: 0 };
      this.pages.push(page);
      this.cps[this.pages.length - 1] = null;
      this.cur = page;
      return page;
    }

    dest() {
      return this.chain.length ? this.chain[this.chain.length - 1].dest : this.cur.flow;
    }

    headOnly(el) {
      if (el.tagName !== "TABLE" || [...el.children].some((child) => !HEADS.has(child.tagName))) return false;
      const src = this.srcOf.get(el);
      return Boolean(src && src.tBodies.length && src.tHead);
    }

    hasContent(el) {
      for (const node of el.childNodes) {
        if (node.nodeType === 3 && node.data.trim()) return true;
        if (node.nodeType === 1) {
          if (this.wrappers.has(node)) {
            if (!this.headOnly(node) && this.hasContent(node)) return true;
          } else if (!this.out.has(node) && !/^(STYLE|SCRIPT|TEMPLATE)$/.test(node.tagName)) {
            return true;
          }
        }
      }
      return false;
    }

    bottom() {
      const flow = this.cur.flow;
      let low = flow.getBoundingClientRect().top;
      for (let node = flow.lastElementChild; node; node = node.previousElementSibling) {
        const rect = node.getBoundingClientRect();
        if (rect.width || rect.height) {
          low = Math.max(low, rect.bottom);
          break;
        }
      }
      for (const float of flow.querySelectorAll("[data-mp-fl]")) low = Math.max(low, float.getBoundingClientRect().bottom);
      return low;
    }

    syncNotes() {
      const page = this.cur;
      const ids = [];
      for (const ref of page.flow.querySelectorAll("sup.fnr[data-n]")) {
        if (!ids.includes(ref.dataset.n)) ids.push(ref.dataset.n);
      }
      const key = ids.join(",");
      if (key === page.noteKey) return;
      page.noteKey = key;
      page.notes.textContent = "";
      page.notes.style.bottom = "0px";
      page.reserve = 0;
      const found = ids.map((id) => this.s.notes.get(id)).filter(Boolean);
      if (!found.length) return;
      const k = this.s.k;
      const rule = document.createElement("div");
      rule.className = "mp-rule";
      rule.style.top = `${-3 * PT * k}px`;
      rule.style.width = "28%";
      rule.style.borderTopWidth = `${0.5 * PT * k}px`;
      const copies = found.map((note) => note.cloneNode(true));
      page.notes.append(rule, ...copies);
      const spare = copies.map((note) => {
        const tall = note.getBoundingClientRect().height;
        this.s.talls.set(note.dataset.n, this.snapped(tall));
        return this.s.talls.get(note.dataset.n) - tall;
      });
      copies.forEach((note, i) => {
        note.style.marginBottom = `${spare[i] * k}px`;
      });
      const bands = new Set(ids.map((id) => this.bandKey(page, id))).size;
      page.notes.style.bottom = `${(bands - 1) * 6 * PT * k}px`;
      page.reserve = page.notes.getBoundingClientRect().height + BAND_GAP * bands;
    }

    bandKey(page, id) {
      const mark = page.flow.querySelector(`sup.fnr[data-n="${id}"]`);
      const unit = mark && (mark.closest("li") || mark.closest("p"));
      let block = unit;
      while (block && !block.parentElement.matches("section, .mp-flow")) block = block.parentElement;
      return block !== unit && (page.apart.has(id) || block.classList.contains("mp-cont")) ? unit : this.s.bands.get(id) ?? id;
    }

    snapped(tall) {
      const start = (parseFloat(this.s.cfg.margin) || 25) * MM;
      return Math.round(start + tall) - Math.round(start);
    }

    noteTall(id) {
      const { notes, talls } = this.s;
      if (!talls.has(id)) {
        const note = notes.get(id).cloneNode(true);
        this.cur.notes.append(note);
        talls.set(id, this.snapped(note.getBoundingClientRect().height));
        note.remove();
      }
      return talls.get(id);
    }

    bandOf(el) {
      const band = el.previousElementSibling;
      if (!band || !band.classList.contains("fnb")) return [];
      const ids = (band.dataset.n || "").split(/\s+/).filter((id) => this.s.notes.has(id));
      ids.forEach((id) => this.cur.asked.add(id));
      return ids;
    }

    notesOf(el) {
      if (el.tagName === "P") return this.bandOf(el);
      if (el.tagName !== "LI") return [];
      const ids = this.marksIn(el, [...this.s.notes.keys()]);
      ids.forEach((id) => this.cur.asked.add(id));
      return ids;
    }

    marksIn(node, band) {
      const seen = new Set([...node.querySelectorAll("sup.fnr[data-n]")].map((mark) => mark.dataset.n));
      return band.filter((id) => seen.has(id));
    }

    owed(head, { band, wanted }) {
      const seen = this.marksIn(head, band);
      const sum = (ids) => ids.reduce((all, id) => all + this.noteTall(id), 0);
      return sum(wanted.filter((id) => !seen.includes(id))) - sum(seen.filter((id) => !wanted.includes(id))) + BAND_GAP * (Number(wanted.length > 0) - Number(seen.length > 0));
    }

    holdsNotes(el, band, last = band[band.length - 1]) {
      const head = el.cloneNode(true);
      const range = document.createRange();
      range.selectNodeContents(head);
      range.setStartAfter(head.querySelector(`sup.fnr[data-n="${last}"]`));
      range.deleteContents();
      this.trim(head, "bottom");
      this.dest().append(head);
      const ok = this.fits(this.owed(head, { band, wanted: band }));
      head.remove();
      return ok;
    }

    setApart(el, band) {
      let held = band.length;
      while (held && !this.holdsNotes(el, band, band[held - 1])) held -= 1;
      band.slice(held).forEach((id) => this.cur.apart.add(id));
    }

    limit() {
      this.syncNotes();
      return this.cur.area.getBoundingClientRect().bottom - this.cur.reserve;
    }

    trim(el, side) {
      for (const prop of EDGES) el.style.setProperty(`${prop}-${side}${prop === "border" ? "-width" : ""}`, "0px", "important");
    }

    fits(owed = 0) {
      const t = performance.now();
      this.measures += 1;
      const limit = this.limit() - owed;
      const ok = this.bottom() <= limit + TOLERANCE;
      this.clock.fits += performance.now() - t;
      return ok;
    }

    lead(parent, flowing = false) {
      for (let node = parent.firstElementChild; node; node = node.nextElementSibling) {
        if (this.out.has(node)) continue;
        const { position, float } = this.style(node);
        if (position !== "absolute" && position !== "fixed" && !(flowing && float !== "none")) return node;
      }
      return null;
    }

    truncateTop() {
      if (this.cur.forced) return;
      let node = this.lead(this.cur.flow, true);
      while (node) {
        node.style.setProperty("margin-top", "0px", "important");
        const cs = this.style(node);
        if (parseFloat(cs.paddingTop) || parseFloat(cs.borderTopWidth) || this.isAtomic(node, cs)) break;
        node = this.lead(node, true);
      }
    }

    loose(parent) {
      return [...parent.children].filter((node) => this.out.has(node));
    }

    commit(src, clone, whole) {
      this.srcOf.set(clone, src);
      if (whole) this.whole.add(clone);
      this.placed.add(src);
      this.cur.used = true;
      this.cur.onlyCarried = false;
    }

    openClone(src) {
      const clone = src.cloneNode(false);
      this.trim(clone, "bottom");
      this.wrappers.add(clone);
      this.srcOf.set(clone, src);
      return clone;
    }

    contClone(entry) {
      const src = entry.src;
      const clone = this.openClone(src);
      clone.removeAttribute("id");
      clone.classList.add("mp-cont");
      this.trim(clone, "top");
      const reset = entry.cs.counterReset;
      const counted = src.tagName === "OL" || (reset && reset !== "none");
      const started = counted ? [...src.children].filter((child) => this.placed.has(child) && (child.tagName === "LI" || this.style(child).counterIncrement !== "none")).length : 0;
      if (src.tagName === "OL") clone.setAttribute("start", String((src.start || 1) + started));
      if (reset && reset !== "none") {
        const parts = reset.trim().split(/\s+/);
        const out = [];
        for (let i = 0; i < parts.length; i += 1) {
          const name = parts[i];
          const value = /^-?\d+$/.test(parts[i + 1] || "") ? parseInt(parts[(i += 1)], 10) : 0;
          out.push(`${name} ${value + started}`);
        }
        clone.style.counterReset = out.join(" ");
      }
      if (src.tagName === "TABLE") {
        const head = [...src.children].find((child) => child.tagName === "THEAD");
        if (head) clone.append(head.cloneNode(true));
      }
      if (src.tagName === "TBODY") {
        const before = [...src.children].filter((child) => this.placed.has(child) && child !== this.carry).length;
        for (let i = before % 2 ? 1 : before ? 2 : 0; i > 0; i -= 1) {
          const pad = document.createElement("tr");
          pad.className = "mp-pad";
          pad.style.display = "none";
          this.wrappers.add(pad);
          clone.append(pad);
        }
      }
      return clone;
    }

    restoreBottom(clone, src) {
      for (const prop of ["margin-bottom", "padding-bottom", "border-bottom-width"]) {
        clone.style.removeProperty(prop);
        const own = src.style.getPropertyValue(prop);
        if (own) clone.style.setProperty(prop, own, src.style.getPropertyPriority(prop));
      }
    }

    breakTo(name, forced, side) {
      const old = this.cur;
      if (old) this.syncNotes();
      for (let i = this.chain.length - 1; i >= 0; i -= 1) {
        const entry = this.chain[i];
        const bare = this.headOnly(entry.dest);
        entry.heads = null;
        if (!bare && this.hasContent(entry.dest)) {
          entry.cont = true;
        } else {
          if (bare && !entry.cont) entry.heads = [...entry.dest.children].map((child) => this.srcOf.get(child)).filter(Boolean);
          entry.loose = this.loose(entry.dest);
          entry.dest.remove();
        }
      }
      let carried = [];
      if (old && !this.hasContent(old.flow) && !old.used) {
        carried = this.loose(old.flow);
        old.el.remove();
        this.pages.splice(this.pages.indexOf(old), 1);
      }
      if (side && this.s.blanks && this.sideOf(this.pages.length) !== side) this.makePage(name, true).blank = true;
      this.makePage(name, forced);
      let parent = this.cur.flow;
      parent.append(...carried);
      for (const entry of this.chain) {
        const clone = entry.cont ? this.contClone(entry) : this.openClone(entry.src);
        parent.append(clone);
        for (const head of entry.heads || []) {
          const copy = head.cloneNode(true);
          clone.append(copy);
          this.srcOf.set(copy, head);
          this.whole.add(copy);
        }
        if (entry.loose) clone.append(...entry.loose);
        entry.loose = entry.heads = null;
        entry.dest = clone;
        parent = clone;
      }
      this.placeDeferred();
    }

    placeDeferred() {
      const waiting = this.deferred.splice(0);
      for (const { src, level } of waiting) {
        const depth = Math.min(level, this.chain.length);
        const host = depth > 0 ? this.chain[depth - 1].dest : this.cur.flow;
        const clone = src.cloneNode(true);
        const after = [...host.children].find((child) => child.tagName === "THEAD");
        host.insertBefore(clone, after ? after.nextSibling : host.firstChild);
        this.commit(src, clone, true);
      }
    }

    carryBack(src) {
      let need = this.isAvoid(this.style(src).breakBefore);
      let level = this.chain.length - 1;
      let host = this.dest();
      let skip = null;
      const climb = () => {
        need = need || this.isAvoid(this.chain[level].cs.breakBefore);
        skip = host;
        level -= 1;
        host = level >= 0 ? this.chain[level].dest : this.cur.flow;
      };
      const groups = [];
      const marks = [];
      for (;;) {
        while (level >= 0 && !this.chain[level].cont && (!this.hasContent(host) || this.headOnly(host))) climb();
        const items = [];
        let prev = skip ? skip.previousSibling : host.lastChild;
        while (prev) {
          if (prev.nodeType !== 1) {
            if (prev.nodeType === 3 && prev.data.trim()) break;
            prev = prev.previousSibling;
            continue;
          }
          if (this.out.has(prev)) {
            items.unshift(prev);
            prev = prev.previousSibling;
            continue;
          }
          if (!this.whole.has(prev)) break;
          const own = this.srcOf.get(prev);
          if (!(need || this.isAvoid(this.style(own).breakAfter))) break;
          items.unshift(prev);
          need = this.isAvoid(this.style(own).breakBefore);
          prev = prev.previousSibling;
        }
        if (!items.length) break;
        const back = items.map((item) => [item, item.nextSibling, item.parentNode]);
        marks.unshift(...back.reverse());
        for (const item of items) item.remove();
        groups.push({ level, sources: items.map((item) => this.srcOf.get(item)), loose: items.map((item) => this.out.has(item)) });
        if (level < 0 || this.chain[level].cont || this.hasContent(host)) break;
      }
      if (!groups.length) return null;
      if (!this.hasContent(this.cur.flow)) {
        for (const [item, next, parent] of marks) parent.insertBefore(item, next);
        return false;
      }
      for (const { sources } of groups) for (const own of sources) this.placed.delete(own);
      return groups;
    }

    moveOn(src, name) {
      const carried = src ? this.carryBack(src) : null;
      if (carried === false) {
        this.cur.onlyCarried = true;
        return;
      }
      this.breakTo(name, false);
      if (!carried) return;
      for (const { level, sources, loose } of carried) {
        const host = level >= 0 ? this.chain[level].dest : this.cur.flow;
        const before = level + 1 < this.chain.length ? this.chain[level + 1].dest : null;
        sources.forEach((own, i) => {
          const clone = own.cloneNode(true);
          host.insertBefore(clone, before);
          if (!loose[i]) {
            this.commit(own, clone, true);
            return;
          }
          this.srcOf.set(clone, own);
          this.out.add(clone);
        });
      }
      this.truncateTop();
      if (carried.some(({ loose }) => loose.includes(false))) this.cur.onlyCarried = true;
    }

    isAvoid(value) {
      return value === "avoid" || value === "avoid-page";
    }

    isAtomic(el, cs) {
      if (ATOMIC_TAGS.has(el.tagName) || el.namespaceURI !== HTML_NS) return true;
      if (ATOMIC_DISPLAY.has(cs.display)) return true;
      if (cs.float !== "none") return true;
      if ((cs.columnCount && cs.columnCount !== "auto") || (cs.columnWidth && cs.columnWidth !== "auto")) return true;
      return false;
    }

    isLineBox(el, cs) {
      if (!/^(block|list-item|flow-root)$/.test(cs.display)) return false;
      let inline = false;
      for (const node of el.childNodes) {
        if (node.nodeType === 3) {
          if (node.data.trim()) inline = true;
          continue;
        }
        if (node.nodeType !== 1) continue;
        if (node.tagName === "BR") continue;
        const own = this.style(node);
        if (own.display === "none") continue;
        if (own.position === "absolute" || own.position === "fixed") continue;
        if (!own.display.startsWith("inline") || own.float !== "none") return false;
        inline = true;
      }
      return inline;
    }

    pageName(el, cs, inherited) {
      const value = cs.page;
      if (value && value !== "auto") return value;
      let found = inherited;
      for (const [selector, name] of this.s.rules.named) {
        try {
          if (el.matches(selector)) found = name;
        } catch (error) {
          continue;
        }
      }
      return found;
    }

    *run(source) {
      this.root = source;
      this.makePage("", true);
      this.mark("begin", null, "");
      yield* this.loop(source, 0, "");
      this.finish();
      return this.pages;
    }

    *place(node, name) {
      if (node.nodeType === 3) return this.placeText(node, name);
      if (node.nodeType !== 1) return;
      const el = node;
      if (this.s.skip.has(el)) return;
      const cs = this.style(el);
      if (cs.display === "none" || /^(STYLE|SCRIPT|TEMPLATE|LINK|META)$/.test(el.tagName)) {
        this.dest().append(el.cloneNode(true));
        return;
      }
      if (cs.position === "absolute" || cs.position === "fixed") {
        const clone = el.cloneNode(true);
        this.dest().append(clone);
        this.srcOf.set(clone, el);
        this.out.add(clone);
        return;
      }
      const own = this.pageName(el, cs, name);
      const side = this.side(cs.breakBefore) || this.pendingSide;
      let broke = false;
      if (own !== this.cur.name) {
        if (this.cur.used || this.hasContent(this.cur.flow)) this.breakTo(own, true, side);
        else this.retype(own);
        broke = true;
      } else if ((FORCED.has(cs.breakBefore) || this.pending) && (this.cur.used || this.hasContent(this.cur.flow))) {
        this.breakTo(own, true, side);
        broke = true;
      }
      this.pending = false;
      this.pendingSide = null;
      if (broke) this.mark("el", el, own, null, false, null, true);
      yield* this.placeElement(el, cs, own);
      this.tail(el);
    }

    retype(name) {
      const old = this.cur;
      const carried = this.loose(old.flow);
      const kept = this.chain.map((entry) => this.loose(entry.dest));
      old.el.remove();
      this.pages.splice(this.pages.indexOf(old), 1);
      this.makePage(name, true);
      let parent = this.cur.flow;
      parent.append(...carried);
      this.chain.forEach((entry, i) => {
        const clone = entry.cont ? this.contClone(entry) : this.openClone(entry.src);
        parent.append(clone);
        clone.append(...kept[i]);
        entry.dest = clone;
        parent = clone;
      });
    }

    placeText(node, name) {
      const clone = node.cloneNode();
      this.dest().append(clone);
      if (!node.data.trim()) return;
      if (this.fits() || !this.cur.used || this.cur.onlyCarried) {
        this.cur.used = true;
        return;
      }
      clone.remove();
      this.breakTo(name, false);
      this.mark("text", node, name);
      this.dest().append(node.cloneNode());
      this.cur.used = true;
    }

    *placeElement(el, cs, name) {
      if (this.s.split.has(el) || (el.tagName === "SECTION" && !this.isAtomic(el, cs) && !this.isAvoid(cs.breakInside) && !this.isLineBox(el, cs))) {
        yield* this.placeChildren(el, cs, name);
        return;
      }
      const clone = el.cloneNode(true);
      if (el.tagName === "TR") this.fillSpans(el, clone);
      this.dest().append(clone);
      if (!this.cur.used) this.truncateTop();
      if (this.fits()) {
        this.commit(el, clone, true);
        return;
      }
      clone.remove();
      const atomic = this.isAtomic(el, cs);
      const avoid = this.isAvoid(cs.breakInside);
      const split = atomic && this.splitter(el, cs);
      if ((atomic || avoid) && this.cur.used && !this.cur.onlyCarried) {
        if (cs.float !== "none") {
          this.deferred.push({ src: el, level: this.chain.length });
          return;
        }
        if (split && !avoid) {
          split.call(this, el, cs, name);
          return;
        }
        this.moveOn(el, name);
        this.mark("el", el, name);
        yield* this.placeElement(el, cs, name);
        return;
      }
      if (split) {
        split.call(this, el, cs, name);
        return;
      }
      if (atomic) {
        this.dest().append(clone);
        this.commit(el, clone, true);
        if (!this.fits()) this.warnings.push(`overflow: ${el.tagName.toLowerCase()}.${el.className}`);
        return;
      }
      const band = el.tagName === "P" ? [] : this.bandOf(el);
      if (band.length && !this.holdsNotes(el, band)) {
        if (this.cur.used && !this.cur.onlyCarried) {
          this.moveOn(el, name);
          this.mark("el", el, name);
          yield* this.placeElement(el, cs, name);
          return;
        }
        this.setApart(el, band);
      }
      if (this.isLineBox(el, cs)) {
        this.splitLines(el, cs, name);
        return;
      }
      yield* this.placeChildren(el, cs, name);
    }

    splitter(el, cs) {
      if (cs.float !== "none" || (cs.page && cs.page !== "auto")) return null;
      if (el.tagName === "TR") return this.splitRow;
      if ((cs.columnCount && cs.columnCount !== "auto") || (cs.columnWidth && cs.columnWidth !== "auto")) return this.splitColumns;
      if (!/^(inline-)?(grid|flex)$/.test(cs.display) || el.children.length < 2) return null;
      if (cs.display.endsWith("grid")) {
        const placed = [...el.children].every((child) => {
          const own = this.style(child);
          return own.gridRowStart === "auto" && own.gridRowEnd === "auto";
        });
        return placed ? this.splitBox : null;
      }
      return /reverse/.test(cs.flexDirection + cs.flexWrap) ? null : this.splitBox;
    }

    stuck(el, piece, first, name) {
      if (this.cur.used && !this.cur.onlyCarried) {
        this.moveOn(first ? el : null, name);
        return false;
      }
      const whole = piece.cloneNode(true);
      this.dest().append(whole);
      this.commit(el, whole, first);
      this.warnings.push(`overflow: ${el.tagName.toLowerCase()}.${el.className}`);
      return true;
    }

    fragments(el, cs, name, step, which, start = el) {
      let piece = start;
      for (let guard = 0; guard < 300; guard += 1) {
        const first = piece === el;
        const clone = piece.cloneNode(true);
        if (el.tagName === "TR") this.fillSpans(el, clone);
        this.dest().append(clone);
        if (!this.cur.used) this.truncateTop();
        if (this.fits()) {
          this.commit(el, clone, first);
          return;
        }
        const rest = step.call(this, clone, piece, cs);
        if (rest === true) {
          this.commit(el, clone, first);
          return;
        }
        if (!rest) {
          clone.remove();
          if (this.stuck(el, piece, first, name)) return;
          this.mark("frags", el, name, piece, first, which);
          continue;
        }
        this.commit(el, clone, false);
        rest.removeAttribute("id");
        this.styleRest(rest);
        piece = rest;
        this.carry = el;
        this.breakTo(name, false);
        this.carry = null;
        this.mark("frags", el, name, piece, false, which);
      }
    }

    splitBox(el, cs, name, start) {
      this.fragments(el, cs, name, (clone, piece) => {
        this.trim(clone, "bottom");
        const limit = this.limit();
        const groups = [];
        for (const kid of clone.children) {
          const r = kid.getBoundingClientRect();
          const last = groups[groups.length - 1];
          if (last && (r.top < last.bottom - 1 || (!r.width && !r.height))) {
            last.kids.push(kid);
            last.bottom = Math.max(last.bottom, r.bottom);
          } else {
            groups.push({ kids: [kid], bottom: r.bottom });
          }
        }
        let k = 0;
        while (k < groups.length && groups[k].bottom <= limit + TOLERANCE) k += 1;
        if (k === groups.length) {
          this.restoreBottom(clone, piece);
          return true;
        }
        if (!k) return null;
        const rest = clone.cloneNode(false);
        for (const group of groups.slice(k)) rest.append(...group.kids);
        while (k > 1 && !this.fits()) {
          k -= 1;
          rest.prepend(...groups[k].kids);
        }
        if (!this.fits()) {
          clone.append(...rest.childNodes);
          return null;
        }
        this.restoreBottom(rest, piece);
        return rest;
      }, "splitBox", start);
    }

    splitColumns(el, cs, name, start) {
      const rtl = cs.direction === "rtl";
      this.fragments(el, cs, name, (clone, piece) => {
        this.trim(clone, "bottom");
        const limit = this.limit();
        const own = this.style(clone);
        let r = clone.getBoundingClientRect();
        const z = this.s.z;
        const inner = own.boxSizing === "border-box" ? 0 : (parseFloat(own.paddingTop) + parseFloat(own.borderTopWidth)) * z;
        clone.style.columnFill = "auto";
        let h = Math.max(limit - r.top - inner, 1) / z;
        clone.style.height = `${h}px`;
        r = clone.getBoundingClientRect();
        if (Math.abs(r.bottom - limit) > 0.3 && r.height - inner > 1) {
          h *= (limit - r.top - inner) / (r.height - inner);
          clone.style.height = `${h}px`;
          r = clone.getBoundingClientRect();
        }
        const edge = rtl ? r.left + (parseFloat(own.paddingLeft) + parseFloat(own.borderLeftWidth)) * z : r.right - (parseFloat(own.paddingRight) + parseFloat(own.borderRightWidth)) * z;
        const found = this.candidates(clone, true);
        const at = found.findIndex((c) => (rtl ? c.rect.right < edge - 0.5 : c.rect.left > edge + 0.5));
        if (at < 0) return true;
        if (!at) {
          clone.style.removeProperty("height");
          clone.style.removeProperty("column-fill");
          return null;
        }
        const rest = this.cut(clone, found[at], true);
        rest.style.removeProperty("height");
        rest.style.removeProperty("column-fill");
        this.restoreBottom(rest, piece);
        return rest;
      }, "splitColumns", start);
    }

    fillSpans(src, clone) {
      const over = this.s.spans.get(src);
      const host = this.dest();
      if (!over || host.tagName !== "TBODY" || clone.querySelector(".mp-fill")) return;
      over.sort((a, b) => a.col - b.col);
      if ([...host.children].some((row) => row.tagName === "TR" && !this.wrappers.has(row))) return;
      const cells = [...clone.cells];
      const refs = over.map(({ col }) => cells[[...src.cells].findIndex((cell) => this.s.cols.get(cell) > col)] || null);
      over.forEach(({ cell, left }, i) => {
        const fill = cell.cloneNode(false);
        fill.removeAttribute("id");
        fill.classList.add("mp-fill");
        fill.rowSpan = left;
        clone.insertBefore(fill, refs[i]);
      });
    }

    cellTry(row, i, at) {
      const test = row.cloneNode(true);
      [...test.cells].forEach((cell, j) => {
        if (j !== i) cell.style.setProperty("line-height", "0", "important");
      });
      if (at) this.cut(test.cells[i], at);
      row.replaceWith(test);
      const ok = this.fits();
      test.replaceWith(row);
      return ok;
    }

    splitRow(el, cs, name, start) {
      const rtl = cs.direction === "rtl";
      this.fragments(el, cs, name, (clone) => {
        const cells = [...clone.cells];
        for (const cell of cells) {
          cell.style.verticalAlign = "top";
          cell.style.setProperty("padding-bottom", "0px", "important");
        }
        const cuts = cells.map((cell, i) => {
          if (!cell.textContent.trim() && !cell.querySelector("img, svg") || this.cellTry(clone, i, null)) return { k: -1 };
          const lines = this.lineStarts(cell, rtl, true);
          let low = 0;
          let high = lines.length - 1;
          while (low < high) {
            const mid = Math.ceil((low + high) / 2);
            if (this.cellTry(clone, i, lines[mid])) low = mid;
            else high = mid - 1;
          }
          const own = this.style(cell);
          let k = low;
          k = this.stayLines(k, lines.length, own, true);
          return { k, lines };
        });
        if (!cuts.some((c) => c.k > 0)) {
          for (const cell of cells) cell.style.removeProperty("vertical-align");
          return null;
        }
        const rest = clone.cloneNode(false);
        cells.forEach((cell, i) => {
          const { k, lines } = cuts[i];
          let part = cell.cloneNode(false);
          if (k > 0) part = this.cut(cell, lines[k], true);
          else if (k === 0) part.append(...cell.childNodes);
          part.style.setProperty("padding-top", "0px", "important");
          part.style.removeProperty("padding-bottom");
          rest.append(part);
        });
        return rest;
      }, "splitRow", start);
    }

    *placeChildren(el, cs, name) {
      const clone = this.openClone(el);
      this.dest().append(clone);
      if (!this.cur.used) this.truncateTop();
      const entry = { src: el, dest: clone, cs, cont: false, name };
      this.chain.push(entry);
      this.placed.add(el);
      yield* this.loop(el, 0, name);
      this.close(entry);
    }

    nodesOf(root) {
      const out = [];
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_ALL);
      for (let node = walker.nextNode(); node; node = walker.nextNode()) out.push(node);
      return out;
    }

    opaque(node) {
      if (node.namespaceURI !== HTML_NS) return true;
      if (node.classList.contains("katex") || node.classList.contains("nw") || ATOMIC_TAGS.has(node.tagName)) return true;
      const display = this.style(node).display;
      return display !== "inline" && display !== "contents";
    }

    rectAt(node, i) {
      const range = this.range || (this.range = document.createRange());
      range.setStart(node, i);
      range.setEnd(node, i + 1);
      return range.getBoundingClientRect();
    }

    descend(node) {
      if (node.namespaceURI !== HTML_NS || node.classList.contains("katex")) return false;
      const cs = this.style(node);
      return /^(block|list-item|flow-root)$/.test(cs.display) && !this.isAtomic(node, cs);
    }

    candidates(clone, deep) {
      const nodes = this.nodesOf(clone);
      const index = new Map(nodes.map((node, i) => [node, i]));
      const out = [];
      let space = true;
      const walk = (parent) => {
        for (const node of parent.childNodes) {
          if (node.nodeType === 3) {
            const data = node.data;
            for (let i = 0; i < data.length; i += 1) {
              const ch = data[i];
              if (BREAKER.test(ch)) {
                space = true;
                continue;
              }
              if (space) {
                const rect = this.rectAt(node, i);
                if (rect.width || rect.height) out.push({ n: index.get(node), o: i, rect, node });
              }
              space = AFTER.test(ch);
            }
          } else if (node.nodeType === 1) {
            if (node.tagName === "BR") {
              space = true;
              continue;
            }
            if (node.classList.contains("mk") || /^(absolute|fixed)$/.test(this.style(node).position)) continue;
            if (deep && this.descend(node)) {
              space = true;
              walk(node);
              space = true;
              continue;
            }
            if (this.opaque(node)) {
              if (space) {
                const rect = node.getBoundingClientRect();
                if (rect.width || rect.height) out.push({ n: index.get(node), o: -1, rect });
              }
              space = false;
              continue;
            }
            walk(node);
          }
        }
      };
      walk(clone);
      return out;
    }

    lineStarts(clone, rtl, deep) {
      const found = this.candidates(clone, deep);
      const points = [];
      found.forEach((a, i) => {
        points.push(a);
        const b = found[i + 1];
        if (a.o < 0 || (b && b.rect.top < a.rect.bottom - 0.5)) return;
        const data = a.node.data;
        const stop = b && b.node === a.node ? b.o : data.length;
        let end = a.o + 1;
        while (end < stop && !BREAKER.test(data[end])) end += 1;
        if (end - a.o < 2 || this.rectAt(a.node, end - 1).top < a.rect.bottom - 0.5) return;
        let prev = a.rect;
        for (let j = a.o + 1; j < end; j += 1) {
          const rect = this.rectAt(a.node, j);
          if (!rect.width && !rect.height) continue;
          if (rect.top >= prev.bottom - 0.5) points.push({ n: a.n, o: j, rect, node: a.node, mid: true });
          prev = rect;
        }
      });
      const starts = [null];
      for (let i = 1; i < points.length; i += 1) {
        const a = points[i - 1].rect;
        const b = points[i].rect;
        const below = b.top >= a.bottom - 0.5;
        const back = rtl ? b.right > a.right + 1 : b.left < a.left - 1;
        if (below || (back && b.top > a.top + 1)) starts.push(points[i]);
      }
      return starts;
    }

    before(node) {
      for (let prev = node.previousSibling; prev; prev = prev.previousSibling) {
        if (prev.nodeType === 1 || (prev.nodeType === 3 && prev.data.trim())) return true;
      }
      return false;
    }

    cut(clone, at, deep) {
      let node = this.nodesOf(clone)[at.n];
      const range = document.createRange();
      if (at.o > 0) {
        range.setStart(node, at.o);
      } else {
        while (node.parentNode !== clone && !this.before(node)) node = node.parentNode;
        range.setStartBefore(node);
      }
      range.setEnd(clone, clone.childNodes.length);
      const split = [];
      for (let up = range.startContainer; up && up !== clone; up = up.parentNode) if (up.nodeType === 1) split.push(up);
      const blocks = deep ? split.map((up) => [up, this.style(up)]).map(([up, cs]) => [up, cs.display.startsWith("inline") ? null : cs.textAlign]) : [];
      const rest = clone.cloneNode(false);
      rest.append(range.extractContents());
      rest.removeAttribute("id");
      const kept = new Set([...clone.querySelectorAll("[id]")].map((item) => item.id));
      for (const item of rest.querySelectorAll("[id]")) if (kept.has(item.id)) item.removeAttribute("id");
      let shell = rest;
      for (let i = blocks.length - 1; i >= 0; i -= 1) {
        shell = shell.firstElementChild;
        if (!shell || blocks[i][1] === null) continue;
        this.styleHead(blocks[i][0], { textAlign: blocks[i][1] });
        this.styleRest(shell);
      }
      return rest;
    }

    hyphen(head, cs) {
      const text = lastText(head);
      if (!text) return;
      if (text.data.endsWith("\u00ad")) text.data = `${text.data.slice(0, -1)}\u2010`;
      else if (cs.hyphens === "auto" && /\p{L}$/u.test(text.data)) text.data += "\u2010";
    }

    styleHead(head, cs) {
      if (cs.textAlign === "justify") head.style.textAlignLast = "justify";
      this.trim(head, "bottom");
    }

    styleRest(rest) {
      rest.classList.add("mp-cont");
      this.trim(rest, "top");
      rest.style.textIndent = "0";
      if (rest.tagName === "LI") rest.classList.add("mp-cont-li");
    }

    stayLines(fit, total, cs, first) {
      const orphans = parseInt(cs.orphans, 10) || 2;
      const widows = parseInt(cs.widows, 10) || 2;
      if (fit < (first ? orphans : Math.max(orphans, widows))) return 0;
      return total - fit < widows ? Math.max(total - widows, Math.min(total, orphans)) : fit;
    }

    trial(piece, at, cs, room) {
      const head = piece.cloneNode(true);
      this.cut(head, at);
      this.styleHead(head, cs);
      this.dest().append(head);
      const ok = this.fits(room ? this.owed(head, room) : 0);
      head.remove();
      return ok;
    }

    most(piece, lines, cs, first, room = null) {
      let low = 0;
      let high = lines.length - 1;
      while (low < high) {
        const mid = Math.ceil((low + high) / 2);
        if (this.trial(piece, lines[mid], cs, room)) low = mid;
        else high = mid - 1;
      }
      return this.stayLines(low, lines.length, cs, first);
    }

    withNotes(piece, lines, cs, band) {
      const most = (wanted) => this.most(piece, lines, cs, true, { band, wanted });
      const marks = (k) => {
        const head = piece.cloneNode(true);
        this.cut(head, lines[k]);
        return this.marksIn(head, band);
      };
      const all = most(band);
      if (all <= 0) return 0;
      const stay = marks(all);
      if (stay.length === band.length) return all;
      const more = most(stay);
      const seen = marks(more);
      return seen.length > stay.length ? most(seen) : more;
    }

    splitLines(el, cs, name, start = el) {
      const rtl = cs.direction === "rtl";
      let piece = start;
      for (let guard = 0; guard < 400; guard += 1) {
        const first = piece === el;
        const clone = piece.cloneNode(true);
        this.dest().append(clone);
        if (!this.cur.used) this.truncateTop();
        if (this.fits()) {
          this.commit(el, clone, first);
          return;
        }
        const t = performance.now();
        const lines = this.lineStarts(clone, rtl);
        this.clock.lines += performance.now() - t;
        clone.remove();
        const band = first && this.cur.used && !this.cur.onlyCarried ? this.notesOf(el) : [];
        const k = band.length ? this.withNotes(piece, lines, cs, band) : this.most(piece, lines, cs, first);
        if (k <= 0) {
          if (this.cur.used && !this.cur.onlyCarried) {
            this.moveOn(first ? el : null, name);
            this.mark("lines", el, name, piece, first);
            continue;
          }
          this.dest().append(clone);
          this.commit(el, clone, first);
          this.warnings.push(`unsplittable overflow: ${el.tagName.toLowerCase()}`);
          return;
        }
        const head = piece.cloneNode(true);
        const rest = this.cut(head, lines[k]);
        if (lines[k].mid) this.hyphen(head, cs);
        this.styleHead(head, cs);
        this.dest().append(head);
        this.commit(el, head, false);
        this.syncNotes();
        this.styleRest(rest);
        piece = rest;
        this.breakTo(name, false);
        this.mark("lines", el, name, piece, false);
      }
    }
  }

  const keyOf = (node) => (/^(?:fig|tbl|pn|ov)-/.test(node.id) && !/^H[1-6]$/.test(node.tagName) ? `.${node.id}` : node.id);

  function idMap(pages, filter) {
    const map = {};
    pages.forEach((page, i) => {
      for (const node of page.flow.querySelectorAll("[id]")) {
        const key = keyOf(node);
        if (!(key in map) && (!filter || filter(node))) map[key] = i + 1;
      }
    });
    return map;
  }

  function lastText(node) {
    const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    let last = null;
    for (let item = walker.nextNode(); item; item = walker.nextNode()) if (item.data.trim()) last = item;
    return last;
  }

  function setNumber(node, value) {
    const text = lastText(node);
    if (!text) {
      if (node.textContent === value) return false;
      node.textContent = value;
      return true;
    }
    const next = text.data.replace(/\S+/, value);
    if (next === text.data) return false;
    text.data = next;
    return true;
  }

  function headingText(node) {
    const copy = node.cloneNode(true);
    for (const drop of copy.querySelectorAll(".num, .probe, .hw, .pn, .mk")) drop.remove();
    return copy.textContent.replace(/\s+/g, " ").trim();
  }

  function numberingRules(map) {
    const rules = {};
    for (const [key, page] of Object.entries(map)) {
      const match = /^\.pn-\d+-([\w-]+)$/.exec(key);
      if (match) (rules[page - 1] = rules[page - 1] || []).push(...match[1].split("-"));
    }
    return rules;
  }

  function bodyStart(pages, front, cover) {
    if (!front) return cover ? 1 : 0;
    const heads = idMap(pages, (node) => /^H[12]$/.test(node.tagName) && !FRONT.has(node.id));
    const values = Object.values(heads);
    return values.length ? Math.min(...values) - 1 : 0;
  }

  function numbering(state, pages) {
    const cfg = state.cfg;
    const map = idMap(pages);
    const rules = numberingRules(map);
    const continuous = String(cfg["page-numbering"] || "body").toLowerCase() === "continuous";
    const cover = !OFF.has(String(cfg.cover || "yes").toLowerCase());
    const front = [...FRONT].some((key) => key in map);
    const plan = pagePlan(pages.length, bodyStart(pages, front, cover), continuous, cover, cfg, rules);
    return { map, plan };
  }

  function fillNumbers(state, pages, roots = [state.source, state.book]) {
    const { map, plan } = numbering(state, pages);
    const labels = plan.map((entry) => (entry ? entry.text : ""));
    const pageOf = (id) => (map[id] === undefined ? "00" : labels[map[id] - 1] || "");
    const own = (id) => (map[`.${id}`] === undefined ? id : `.${id}`);
    const touched = new Set();
    let changed = false;
    const keep = (slot) => {
      if (state.undo && root0 === state.source && !state.undo.has(slot)) state.undo.set(slot, slot.innerHTML);
      return slot;
    };
    let root0 = null;
    for (const root of roots) {
      root0 = root;
      const mark = (slot, did) => {
        if (did && root === state.book) touched.add(slot.closest(".mp-page"));
        changed = changed || (did && root === state.source);
      };
      for (const link of root.querySelectorAll(".toc a[href^='#']")) {
        const slot = link.querySelector(".pg");
        if (slot) mark(slot, setNumber(keep(slot), pageOf(slot.dataset.ref ? own(slot.dataset.ref) : decodeURIComponent(link.getAttribute("href").slice(1)))));
      }
      for (const slot of root.querySelectorAll("[data-ref]")) {
        if (slot.closest(".toc a[href^='#']")) continue;
        mark(slot, setNumber(keep(slot), pageOf(own(slot.dataset.ref))));
      }
      for (const slot of root.querySelectorAll(".ixp[data-refs]")) {
        const value = pageRuns(slot.dataset.refs.split(",").filter(Boolean).map((id) => pageOf(own(id))));
        if (slot.textContent !== value) {
          keep(slot).textContent = value;
          mark(slot, true);
        }
      }
    }
    return { changed, touched };
  }

  async function verify(layout) {
    const bad = [];
    const keep = layout.cur;
    for (const page of layout.pages) {
      layout.cur = page;
      if (!layout.fits()) bad.push(layout.pages.indexOf(page) + 1);
      await breathe();
    }
    layout.cur = keep;
    return bad;
  }

  const SAME_BLOCK = 1.52;
  const UNSEEN = ".mk, .probe, .pn, .katex-mathml, style, script, template";

  function textLines(root, z) {
    const lines = [];
    const range = document.createRange();
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let line = null;
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const parent = node.parentElement;
      if (!node.data.trim() || parent.closest(UNSEEN)) continue;
      const turn = parent.getScreenCTM ? parent.getScreenCTM() : null;
      if (turn && Math.abs(turn.b) > 0.01) continue;
      const size = parseFloat(getComputedStyle(parent).fontSize) * (turn ? turn.a : z);
      for (const word of node.data.matchAll(/\S+\s*/g)) {
        range.setStart(node, word.index);
        range.setEnd(node, word.index + word[0].trimEnd().length);
        const rects = range.getClientRects();
        [...rects].forEach((rect) => {
          if (!rect.width) return;
          if (!line || Math.abs(rect.bottom - line.bottom) > size * 0.6 || rect.left - line.right > size * 3 || rect.left < line.left - 1) {
            line = { left: rect.left, right: rect.right, bottom: rect.bottom, size, chars: 0 };
            lines.push(line);
          }
          line.right = Math.max(line.right, rect.right);
          line.bottom = Math.max(line.bottom, rect.bottom);
          line.chars += word[0].length / rects.length;
        });
      }
    }
    return lines;
  }

  function painted(flow, most) {
    let low = 0;
    const skip = new Set();
    for (const node of flow.querySelectorAll("*")) {
      if (node.parentElement && skip.has(node.parentElement)) {
        skip.add(node);
        continue;
      }
      if (node.matches("svg, .katex, .mk")) skip.add(node);
      const rect = node.getBoundingClientRect();
      if (rect.bottom <= low || rect.height > most || !rect.width) continue;
      if (node.matches(".katex, img, svg, hr")) low = rect.bottom;
      else if (!node.matches(".mk")) {
        const cs = getComputedStyle(node);
        if (parseFloat(cs.borderBottomWidth) || !/^rgba\(.*, 0\)$|^transparent$/.test(cs.backgroundColor)) low = rect.bottom;
      }
    }
    return low;
  }

  const middle = (list) => [...list].sort((a, b) => a - b)[Math.floor(list.length / 2)];

  function firstFigure(layout, flow) {
    let node = layout.lead(flow);
    while (node && node.tagName !== "FIGURE" && !layout.isLineBox(node, layout.style(node)) && node.namespaceURI === HTML_NS) node = layout.lead(node);
    return node && /^(fig|tbl)-/.test(node.id) ? node : null;
  }

  const rooms = new WeakMap();

  function roomUnder(page, state) {
    const tall = page.box.h / PT;
    const top = page.el.getBoundingClientRect().top;
    const lines = textLines(page.flow, state.z);
    const low = Math.max(painted(page.flow, page.box.h * 0.6), ...lines.map((line) => line.bottom));
    const blank = tall - ((parseFloat(state.cfg.margin) || 25) * 72) / 25.4 - (low - top) / PT;
    if (blank < tall * 0.04) return null;
    const steps = [];
    lines.forEach((line, at) => {
      const step = at ? line.bottom - lines[at - 1].bottom : 0;
      if (step > 0.05 && step < line.size * SAME_BLOCK) steps.push(step / PT);
    });
    if (!steps.length) return null;
    const widest = Math.max(...lines.map((line) => line.right - line.left));
    const full = lines.filter((line) => line.right - line.left > widest * 0.9).map((line) => Math.round(line.chars));
    return [blank, Math.floor(blank / middle(steps)) * (full.length ? middle(full) : 80), blank >= tall * 0.12];
  }

  async function holes(layout, state, pages) {
    if (state.bands.size) return [];
    const found = [];
    for (let i = 1; i < pages.length; i += 1) {
      const figure = firstFigure(layout, pages[i].flow);
      if (!figure) continue;
      const before = pages[i - 1];
      if (!rooms.has(before)) {
        await breathe();
        rooms.set(before, roomUnder(before, state));
      }
      if (rooms.get(before)) found.push([figure.id, ...rooms.get(before)]);
    }
    return found;
  }

  function fitParts(parts, measure, room, gap) {
    const clip = (text, space) => {
      if (!text || measure(text) <= space) return text;
      const dots = "\u2026";
      const words = text.split(/\s+/);
      while (words.length > 1) {
        words.pop();
        const shown = words.join(" ").replace(/[,;:.]+$/, "") + dots;
        if (measure(shown) <= space) return shown;
      }
      let shown = text;
      while (shown.length > 1 && measure(shown + dots) > space) shown = shown.slice(0, -1);
      return shown.trimEnd() + dots;
    };
    let [left, centre, right] = parts;
    if (centre) {
      centre = clip(centre, !(left || right) ? room : room * 0.5);
      const side = Math.max((room - measure(centre)) / 2 - gap, 0);
      return [clip(left, side), centre, clip(right, side)];
    }
    const wl = measure(left);
    const wr = measure(right);
    if (wl + wr + gap <= room) return parts;
    const share = (room - gap) / 2;
    if (wl <= share) return [left, "", clip(right, room - gap - wl)];
    if (wr <= share) return [clip(left, room - gap - wr), "", right];
    return [clip(left, share), "", clip(right, share)];
  }

  function partsOf(value) {
    const parts = value.split("|").map((part) => part.trim());
    if (parts.length === 1) return ["", parts[0], ""];
    if (parts.length === 2) return [parts[0], "", parts[1]];
    return parts.slice(0, 3);
  }

  function furniture(state, pages) {
    const cfg = state.cfg;
    const k = state.k;
    const { map, plan } = numbering(state, pages);
    const family = cfg.latex ? "KaTeX_Main, serif" : `"${cfg.font || "Cambria"}", Cambria, Georgia, serif`;
    const canvas = document.createElement("canvas").getContext("2d");
    const measure = (size) => (text) => {
      canvas.font = `${size}pt ${family}`;
      return canvas.measureText(text).width / PT;
    };
    const ascent = {};
    const baseline = (size) => {
      if (ascent[size] !== undefined) return ascent[size];
      const probe = document.createElement("span");
      probe.className = "mp-furn";
      probe.style.font = `${size * PT * k}px ${family}`;
      probe.style.lineHeight = "normal";
      probe.textContent = "Hg";
      const strut = document.createElement("i");
      strut.className = "mp-strut";
      probe.append(strut);
      pages[0].el.append(probe);
      ascent[size] = (strut.getBoundingClientRect().bottom - probe.getBoundingClientRect().top) / state.z;
      probe.remove();
      return ascent[size];
    };
    const margin = (parseFloat(cfg.margin) || 25) * 72 / 25.4;
    const [pattern, , convert] = pageFormat(cfg["page-number-format"]);
    const [header, footer, plain] = zones(cfg, pattern);
    const shownPages = plan.map((entry, i) => (entry && entry.shown ? i : -1)).filter((i) => i >= 0);
    const last = Math.max(1, ...plan.filter(Boolean).map((entry) => entry.n));
    const sections = [...state.source.querySelectorAll("h1[id]")]
      .filter((node) => !FRONT.has(node.id) && map[node.id] !== undefined)
      .map((node) => [map[node.id] - 1, headingText(node)])
      .sort((a, b) => a[0] - b[0]);
    const values = { title: cfg.title || document.title, author: String(cfg.author || "").trim(), date: cfg.date || "", pages: convert(last) };
    const fill = (text) => text.replace(/\{(\w+)\}/g, (whole, key) => (key in values ? values[key] : whole));
    const firstOff = (kind) => OFF.has(String(cfg[`${kind}-on-first`] || "yes").trim().toLowerCase());
    const stamp = (page, text, side, y, size, colour) => {
      if (!text) return;
      const widthPt = page.box.w / PT;
      const width = measure(size)(text);
      const x = side === "left" ? margin : side === "right" ? widthPt - margin - width : (widthPt - width) / 2;
      const node = document.createElement("div");
      node.className = "mp-furn";
      node.style.font = `${size * PT * k}px ${family}`;
      node.style.lineHeight = "normal";
      node.style.color = colour;
      node.style.left = `${x * PT * k}px`;
      node.style.top = `${y * PT * k - baseline(size)}px`;
      node.textContent = text;
      page.el.append(node);
    };
    for (const i of shownPages) {
      const page = pages[i];
      if (page.blank) continue;
      values.page = plan[i].text;
      values.section = (sections.filter(([p]) => p <= i).pop() || [0, ""])[1];
      const heightPt = page.box.h / PT;
      const top = Math.min(40, margin * 0.55);
      const bottom = heightPt - Math.min(34, margin * 0.48);
      const room = page.box.w / PT - 2 * margin;
      for (const [text, kind, y] of [[header, "header", top], [footer, "footer", bottom]]) {
        const skip = i === shownPages[0] && firstOff(kind);
        if (text && !skip) {
          const parts = fitParts(partsOf(text).map(fill), measure(9.5), room, 18);
          parts.forEach((part, j) => stamp(page, part, ["left", "centre", "right"][j], y, 9.5, "rgb(97, 97, 97)"));
        }
      }
      if (plain && !(i === shownPages[0] && firstOff("footer"))) {
        const shown = pattern.replace(/\{(\w+)\}/g, (whole, key) => ({ n: plan[i].text, pages: values.pages })[key] ?? whole);
        stamp(page, shown, "centre", bottom, 10.5, "rgb(69, 69, 69)");
      }
    }
    let marks = {};
    try {
      marks = JSON.parse(cfg["@watermarks"] || "{}");
    } catch (error) {
      marks = {};
    }
    const stamps = Object.entries(marks).filter(([key]) => map[key] !== undefined).map(([key, text]) => [map[key] - 1, text]).sort((a, b) => a[0] - b[0]);
    pages.forEach((page, index) => {
      let text = String(cfg.watermark || "").trim();
      for (const [start, own] of stamps) if (start <= index) text = own;
      if (!text) return;
      const w = page.box.w / PT;
      const h = page.box.h / PT;
      const unit = Math.max(measure(1)(text), 0.1);
      const size = Math.min((0.62 * Math.hypot(w, h)) / unit, 150);
      const node = document.createElement("div");
      node.className = "mp-mark";
      node.style.font = `${size * PT * k}px ${family}`;
      node.style.transform = "translate(-50%, -50%) rotate(-45deg)";
      node.textContent = text;
      page.el.append(node);
    });
    for (const template of state.source.querySelectorAll("template.ovt[data-id]")) {
      const target = map[`.${template.dataset.id}`];
      if (!target) continue;
      const page = pages[target - 1];
      const layer = document.createElement("section");
      layer.className = "cover cv cv-free ov-sheet mp-over";
      layer.style.position = "absolute";
      page.el.append(layer);
      const zoom = parseFloat(getComputedStyle(layer).zoom) || 1;
      layer.style.width = `${(page.box.w * k) / zoom}px`;
      layer.style.height = `${(page.box.h * k) / zoom}px`;
      layer.append(template.content.cloneNode(true));
    }
    return { plan, labels: planLabels(plan) };
  }

  function printStyle(state, pages) {
    const sizes = [];
    const rules = [];
    for (const page of pages) {
      const key = `${(page.box.w / MM).toFixed(2)}mm ${(page.box.h / MM).toFixed(2)}mm`;
      let index = sizes.indexOf(key);
      if (index < 0) {
        index = sizes.push(key) - 1;
        rules.push(`@page mp-${index} { size: ${key}; margin: 0; }`);
      }
      page.el.style.page = `mp-${index}`;
      page.el.dataset.size = String(index);
    }
    rules.push(`@page { margin: 0; size: ${sizes[0] || "auto"}; }`);
    rules.push("@media print { .mp-book { display: block !important; gap: 0 !important; padding: 0 !important; background: none !important; } .mp-page { margin: 0 !important; box-shadow: none !important; } }");
    let node = document.getElementById("mp-print");
    if (!node) {
      node = document.createElement("style");
      node.id = "mp-print";
      document.head.append(node);
    }
    node.textContent = rules.join("\n");
  }

  async function ready() {
    if (document.readyState !== "complete") await new Promise((resolve) => addEventListener("load", resolve, { once: true }));
    if (document.fonts && document.fonts.ready) await document.fonts.ready;
    await Promise.all(
      [...document.images].map((img) => (img.complete ? null : new Promise((resolve) => {
        img.addEventListener("load", resolve, { once: true });
        img.addEventListener("error", resolve, { once: true });
      }))),
    );
    for (const img of document.images) {
      if (img.naturalWidth && !img.style.aspectRatio) img.style.aspectRatio = `auto ${img.naturalWidth} / ${img.naturalHeight}`;
    }
  }

  let looks = new WeakMap();

  function lookOf(node) {
    let look = looks.get(node);
    if (!look) {
      const cs = getComputedStyle(node);
      look = { page: cs.page, before: cs.breakBefore, after: cs.breakAfter, float: cs.float };
      looks.set(node, look);
    }
    return look;
  }

  function forgetLooks(adopted, source) {
    if (!adopted.patched || !source) {
      looks = new WeakMap();
      return;
    }
    for (const region of adopted.regions) {
      let node = source;
      for (const i of region.atNew) {
        node = node && node.childNodes[i];
        if (node) looks.delete(node);
      }
      const kids = node ? [...node.childNodes].filter((kid, i) => i >= region.pNew - 4 && i < region.newEnd + 4) : [];
      for (const kid of kids) looks.delete(kid);
    }
  }

  async function prepare(adopted) {
    const body = document.body;
    let source = document.getElementById("mp-source");
    let book = document.querySelector(".mp-book");
    if (!source) {
      source = document.createElement("div");
      source.id = "mp-source";
      const keep = book && book.parentNode === body ? book : null;
      for (const node of [...body.childNodes]) if (node !== keep) source.append(node);
      if (keep) {
        body.insertBefore(source, keep);
      } else {
        book = document.createElement("div");
        book.className = "mp-book";
        body.append(source, book);
      }
      if (!document.getElementById("mp-style")) {
        const style = document.createElement("style");
        style.id = "mp-style";
        style.textContent = `${STYLE_TEXT}.mp-plain :is(${prettySelectors().join(", ")}) { text-wrap: wrap !important; text-wrap-style: auto !important; }\n`;
        document.head.append(style);
      }
    } else if (!source.isConnected) {
      body.prepend(source);
    }
    forgetLooks(adopted, source);
    const z = parseFloat(getComputedStyle(body).zoom) || 1;
    const notes = new Map();
    const skip = new Set();
    for (const holder of source.querySelectorAll("section.fnm")) {
      skip.add(holder);
      holder.querySelectorAll(".fnote").forEach((note) => {
        note.dataset.n = String(notes.size + 1);
        notes.set(note.dataset.n, note);
      });
    }
    const bands = new Map();
    for (const band of source.querySelectorAll(".fnb")) {
      skip.add(band);
      for (const id of (band.dataset.n || "").split(/\s+/).filter(Boolean)) bands.set(id, band.dataset.b);
    }
    const noteHtml = new Map([...notes].map(([id, note]) => [id, note.outerHTML]));
    const split = new Set();
    const breaks = [];
    const walker = document.createTreeWalker(source, NodeFilter.SHOW_ELEMENT, {
      acceptNode: (node) => (node.namespaceURI !== HTML_NS || node.classList.contains("katex") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT),
    });
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      await breathe();
      const { page, before, after } = lookOf(node);
      if ((page && page !== "auto") || FORCED.has(before) || FORCED.has(after)) {
        let depth = 0;
        for (let up = node.parentElement; up && up !== source; up = up.parentElement) {
          split.add(up);
          depth += 1;
        }
        if (!node.closest(NOTE_SEL)) breaks.push(`${node.tagName}.${node.className}.${depth}.${page}.${before}.${after}`);
      }
    }
    const spans = new Map();
    const cols = new Map();
    for (const group of source.querySelectorAll("tbody")) {
      const rows = [...group.rows];
      const taken = rows.map(() => new Set());
      let reach = -1;
      rows.forEach((row, r) => {
        let col = 0;
        for (const cell of row.cells) {
          while (taken[r].has(col)) col += 1;
          cols.set(cell, col);
          const down = Math.min(cell.rowSpan || rows.length, rows.length - r);
          reach = Math.max(reach, r + down - 1);
          for (let d = 1; d < down; d += 1) {
            for (let c = 0; c < cell.colSpan; c += 1) taken[r + d].add(col + c);
            if (!spans.has(rows[r + d])) spans.set(rows[r + d], []);
            spans.get(rows[r + d]).push({ cell, col, left: down - d });
          }
          col += cell.colSpan;
        }
        if (reach > r) row.style.breakAfter = "avoid";
      });
    }
    const floats = new Set();
    for (const node of source.querySelectorAll("figure, .wrap, [class*='wrap-'], aside, div, table")) {
      if (lookOf(node).float !== "none") {
        floats.add(node);
        node.setAttribute("data-mp-fl", "");
      }
    }
    const rtl = getComputedStyle(document.documentElement).direction === "rtl";
    const cfg = readConfig();
    const rules = perSheets("page", readPageRules);
    const attrs = [...body.attributes].map((attr) => `${attr.name}=${attr.value}`).join(" ");
    const splitKey = [...split].filter((node) => !node.closest(NOTE_SEL)).map((node) => `${node.tagName}.${node.className}`);
    const key = JSON.stringify([cfg, rules, z, rtl, breaks, attrs, splitKey]);
    return { source, book, z, k: 1 / z, rtl, notes, talls: new Map(), noteHtml, bands, skip, floats, split, spans, cols, cfg, rules, key };
  }

  let last = null;
  let why = "";
  const refuse = (reason) => {
    why = reason;
    return null;
  };

  function attrsEqual(a, b) {
    if (a.attributes.length !== b.attributes.length) return false;
    for (const attr of a.attributes) if (b.getAttributeNS(attr.namespaceURI, attr.localName) !== attr.value) return false;
    return true;
  }

  function diff(a, b, atOld = [], atNew = [], out = []) {
    const skipped = (x) => x.nodeType === 1 && x.matches(NOTE_SEL);
    const same = (x, y) => x.isEqualNode(y) || (skipped(x) && skipped(y));
    const deeper = (x, y) => x.nodeType === 1 && y.nodeType === 1 && x.tagName === y.tagName && attrsEqual(x, y);
    const A = a.childNodes;
    const B = b.childNodes;
    let p = 0;
    while (p < A.length && p < B.length && same(A[p], B[p])) p += 1;
    if (p === A.length && p === B.length) return out;
    let s = 0;
    while (s < A.length - p && s < B.length - p && same(A[A.length - 1 - s], B[B.length - 1 - s])) s += 1;
    const oldEnd = A.length - s;
    const newEnd = B.length - s;
    const push = (pOld, endOld, pNew, endNew) => out.push({ atOld, atNew, pOld, oldEnd: endOld, pNew, newEnd: endNew, mid: [...[...A].slice(pOld, endOld), ...[...B].slice(pNew, endNew)] });
    let i = p;
    let j = p;
    while (i < oldEnd && j < newEnd) {
      if (same(A[i], B[j])) {
        i += 1;
        j += 1;
        continue;
      }
      let found = null;
      for (let d = 1; d <= 10 && !found; d += 1) {
        for (let x = 0; x <= d; x += 1) {
          const y = d - x;
          if (i + x < oldEnd && j + y < newEnd && same(A[i + x], B[j + y])) {
            found = [x, y];
            break;
          }
        }
      }
      if (!found && oldEnd - i === newEnd - j) found = [1, 1];
      if (!found) break;
      const [x, y] = found;
      if (x === 1 && y === 1 && deeper(A[i], B[j])) diff(A[i], B[j], [...atOld, i], [...atNew, j], out);
      else push(i, i + x, j, j + y);
      i += x;
      j += y;
    }
    if (i < oldEnd || j < newEnd) push(i, oldEnd, j, newEnd);
    return out;
  }

  function pathFrom(root, node) {
    const path = [];
    while (node && node !== root) {
      path.push(Array.prototype.indexOf.call(node.parentNode.childNodes, node));
      node = node.parentNode;
    }
    return path.reverse();
  }

  function marksOf(pristine) {
    return [...pristine.querySelectorAll(".mk")].map((node) => {
      const mark = { text: node.textContent, path: pathFrom(pristine, node) };
      node.textContent = "";
      return mark;
    });
  }

  function adopt(pristine) {
    const marks = marksOf(pristine);
    const prev = last;
    if (prev && prev.later) {
      prev.pristine = prev.later();
      prev.marks = marksOf(prev.pristine);
      prev.later = null;
    }
    const out = adoptTree(pristine);
    const source = document.getElementById("mp-source");
    const live = [...source.querySelectorAll(".mk")];
    if (live.length !== marks.length) {
      source.replaceChildren(...[...pristine.childNodes].map((node) => document.importNode(node, true)));
      out.patched = false;
    }
    [...source.querySelectorAll(".mk")].forEach((node, i) => {
      if (node.textContent !== marks[i].text) node.textContent = marks[i].text;
    });
    out.marks = marks;
    out.markMap = new Map();
    if (prev && prev.marks && out.regions) {
      const byPath = new Map(out.marks.map((mark) => [mark.path.join("."), mark.text]));
      for (const mark of prev.marks) {
        const moved = oldToNew(mark.path, out.regions);
        const text = moved ? byPath.get(moved.join(".")) : undefined;
        if (text !== undefined && text !== mark.text) out.markMap.set(mark.text, text);
      }
    }
    return out;
  }

  function remark(node, map) {
    if (!node || !map.size) return node;
    const found = [...node.querySelectorAll(".mk")].filter((mark) => map.has(mark.textContent));
    if (!found.length) return node;
    const copy = node.cloneNode(true);
    for (const mark of copy.querySelectorAll(".mk")) if (map.has(mark.textContent)) mark.textContent = map.get(mark.textContent);
    return copy;
  }

  function adoptTree(pristine) {
    const body = document.body;
    let source = document.getElementById("mp-source");
    const book = [...body.children].find((node) => node.classList.contains("mp-book")) || null;
    const fresh = () => [...pristine.childNodes].map((node) => document.importNode(node, true));
    if (!source || source.parentNode !== body) {
      for (const node of [...body.childNodes]) if (node !== book) node.remove();
      source = document.createElement("div");
      source.id = "mp-source";
      source.append(...fresh());
      body.insertBefore(source, book);
      return { regions: null, patched: false };
    }
    for (const node of [...body.childNodes]) if (node !== book && node !== source) node.remove();
    const prev = last;
    if (!prev || prev.source !== source || !prev.pristine) {
      source.replaceChildren(...fresh());
      return { regions: null, patched: false };
    }
    const regions = diff(prev.pristine, pristine);
    const reach = (root, path) => {
      let node = root;
      for (const i of path) node = node && node.childNodes[i];
      return node || null;
    };
    const tables = new Set();
    const ok = regions.every((region) => {
      const holder = reach(source, region.atOld);
      if (!holder || holder.nodeType !== 1 || region.oldEnd > holder.childNodes.length) return false;
      let table = holder !== source ? holder.closest("table") : null;
      while (table && table.parentElement && table.parentElement !== source && table.parentElement.closest("table")) table = table.parentElement.closest("table");
      if (table) tables.add(table);
      return true;
    });
    const oldNotes = [...prev.pristine.querySelectorAll(NOTE_SEL)];
    const newNotes = [...pristine.querySelectorAll(NOTE_SEL)];
    if (!ok || oldNotes.length !== newNotes.length) {
      source.replaceChildren(...fresh());
      return { regions, patched: false };
    }
    try {
      const swaps = [...tables].map((table) => {
        const moved = oldToNew(pathFrom(source, table), regions);
        return [table, moved ? reach(pristine, moved) : null];
      });
      if (swaps.some(([, twin]) => !twin || twin.nodeType !== 1 || twin.tagName !== "TABLE")) throw new Error("table");
      for (let r = regions.length - 1; r >= 0; r -= 1) {
        const region = regions[r];
        const holder = reach(source, region.atOld);
        if ([...tables].some((table) => table.contains(holder))) continue;
        const from = reach(pristine, region.atNew);
        const kids = [...holder.childNodes];
        const after = kids[region.oldEnd] || null;
        for (let i = region.pOld; i < region.oldEnd; i += 1) kids[i].remove();
        for (let i = region.pNew; i < region.newEnd; i += 1) holder.insertBefore(document.importNode(from.childNodes[i], true), after);
      }
      for (const [table, twin] of swaps) table.replaceWith(document.importNode(twin, true));
    } catch (error) {
      source.replaceChildren(...fresh());
      return { regions: null, patched: false };
    }
    const liveNotes = [...source.querySelectorAll(NOTE_SEL)];
    if (liveNotes.length !== newNotes.length) {
      source.replaceChildren(...fresh());
      return { regions, patched: false };
    }
    newNotes.forEach((note, i) => {
      if (!note.isEqualNode(oldNotes[i]) && liveNotes[i].isConnected) liveNotes[i].replaceWith(document.importNode(note, true));
    });
    return { regions, patched: true };
  }

  const WIDE = "table, svg, img, pre, code, a, .katex, [dir]";

  function fitWhole() {
    document.documentElement.style.display = "";
    global.fitted = false;
    if (typeof global.fitPages === "function") global.fitPages();
  }

  function fitNew(adopted) {
    const source = document.getElementById("mp-source");
    if (typeof global.fitPages !== "function" || !source) return;
    const blocks = new Set();
    for (const region of adopted.patched ? adopted.regions : []) {
      let node = source;
      for (const i of region.atNew) node = node && node.childNodes[i];
      if (!node || node.nodeType !== 1) return;
      const own = (el) => el === source || (el.tagName === "SECTION" && el.parentNode === source);
      if (own(node)) for (let i = region.pNew; i < region.newEnd; i += 1) blocks.add(node.childNodes[i]);
      else {
        while (!own(node.parentNode)) node = node.parentNode;
        blocks.add(node);
      }
    }
    const wide = [...blocks].filter((el) => el && el.nodeType === 1 && (el.matches(WIDE) || el.querySelector(WIDE) || /\S{40}/.test(el.textContent)));
    if (adopted.patched && !wide.length) return;
    const marked = [source];
    source.dataset.mpFit = adopted.patched ? "way" : "all";
    for (const block of wide) {
      if (block.parentNode !== source) {
        block.parentNode.dataset.mpFit = "way";
        marked.push(block.parentNode);
      }
      block.dataset.mpFit = "all";
      marked.push(block);
    }
    Object.defineProperty(document, "body", { configurable: true, value: source });
    try {
      global.fitted = false;
      global.fitPages();
    } finally {
      delete document.body;
      for (const node of marked) node.removeAttribute("data-mp-fit");
    }
  }

  function where(path, region, side, margin) {
    const at = side === "old" ? region.atOld : region.atNew;
    for (let l = 0; l < at.length; l += 1) {
      if (l >= path.length) return "above";
      if (path[l] < at[l]) return "before";
      if (path[l] > at[l]) return "after";
    }
    if (path.length === at.length) return "above";
    const i = path[at.length];
    const p = side === "old" ? region.pOld : region.pNew;
    const end = side === "old" ? region.oldEnd : region.newEnd;
    if (i < (margin === undefined ? p : margin)) return "before";
    if (i >= end && i >= p) return "deep";
    return "middle";
  }

  function oldToNew(path, regions) {
    if (!path) return null;
    let out = path;
    for (const region of regions) {
      const spot = where(path, region, "old");
      if (spot === "middle") return null;
      const delta = region.newEnd - region.pNew - (region.oldEnd - region.pOld);
      if (spot === "deep" && delta) {
        if (out === path) out = path.slice();
        out[region.atOld.length] += delta;
      }
    }
    return out;
  }

  function prettySelectors() {
    const found = [];
    const visit = (list) => {
      for (const rule of list) {
        if (rule.type === 1) {
          if (["text-wrap", "text-wrap-style"].some((prop) => /pretty/.test(rule.style.getPropertyValue(prop)))) found.push(rule.selectorText);
        } else if (rule.cssRules && rule.type !== 7) {
          visit(rule.cssRules);
        }
      }
    };
    for (const sheet of document.styleSheets) {
      try {
        visit(sheet.cssRules);
      } catch (error) {
        continue;
      }
    }
    return found;
  }

  const samePath = (a, b) => (a === null && b === null) || (Boolean(a) && Boolean(b) && a.length === b.length && a.every((v, i) => v === b[i]));

  function sameState(old, item) {
    if (old.kind !== item.kind || old.first !== item.first || old.which !== item.which || old.name !== item.name) return false;
    if (old.used !== item.used || old.onlyCarried !== item.onlyCarried || old.forced !== item.forced || old.pageName !== item.pageName) return false;
    if (old.pending !== item.pending || old.pendingSide !== item.pendingSide || old.targetPlaced !== item.targetPlaced) return false;
    if (Boolean(old.piece) !== Boolean(item.piece) || (old.piece && !old.piece.isEqualNode(item.piece))) return false;
    if (old.chain.length !== item.chain.length || old.deferred.length !== item.deferred.length || old.roles.length !== item.roles.length) return false;
    for (let i = 0; i < old.chain.length; i += 1) {
      const a = old.chain[i];
      const b = item.chain[i];
      if (a.cont !== b.cont || a.name !== b.name || !samePath(a.path, b.path)) return false;
    }
    for (let i = 0; i < old.deferred.length; i += 1) {
      if (old.deferred[i].level !== item.deferred[i].level || !samePath(old.deferred[i].path, item.deferred[i].path)) return false;
    }
    for (let i = 0; i < old.roles.length; i += 1) {
      const a = old.roles[i];
      const b = item.roles[i];
      if (a[0] !== b[0] || a[1] !== b[1] || !samePath(a[2], b[2])) return false;
    }
    return old.snap.isEqualNode(item.snap);
  }

  function moveCheckpoint(item, regions, state) {
    if (!item) return null;
    const out = {
      ...item,
      snap: item.snap && remark(item.snap, state.markMap),
      piece: item.piece && remark(item.piece, state.markMap),
      path: oldToNew(item.path, regions),
      chain: item.chain.map((entry) => ({ ...entry, path: oldToNew(entry.path, regions) })),
      deferred: item.deferred.map((entry) => ({ ...entry, path: oldToNew(entry.path, regions) })),
      roles: item.roles.map(([i, bits, path]) => [i, bits, path ? oldToNew(path, regions) : null]),
    };
    if (!out.path || out.chain.some((entry) => !entry.path) || out.deferred.some((entry) => !entry.path) || out.roles.some((role, i) => item.roles[i][2] && !role[2])) return null;
    for (const region of regions) {
      if (region.newEnd - region.pNew === region.oldEnd - region.pOld || !region.counted) continue;
      if (out.chain.some((entry) => samePath(entry.path, region.atNew))) out.stale = true;
    }
    return out;
  }

  async function inSlices(layout, steps) {
    for (;;) {
      layout.until = until;
      const { done, value } = steps.next();
      if (done) return value;
      await breathe();
    }
  }

  async function incremental(state, options, step) {
    const prev = last;
    if (prev && prev.key !== state.key) {
      const a = JSON.parse(prev.key);
      const b = JSON.parse(state.key);
      const at = a.findIndex((part, i) => JSON.stringify(part) !== JSON.stringify(b[i]));
      return refuse(`settings ${["config", "page rules", "zoom", "direction", "breaks", "body", "split"][at] || at}`);
    }
    if (!prev || prev.book !== state.book || !state.book.isConnected || !prev.pages.length) return refuse("state");
    if (prev.pages.some((page) => !page.el.isConnected || page.el.parentNode !== state.book)) return refuse("pages");
    if (!state.regions) return refuse("regions");
    const regions = state.regions;
    const sheets = (nodes) => nodes.flatMap((node) => (node.nodeType !== 1 ? [] : [...(node.matches(FENCE) ? [node] : []), ...node.querySelectorAll(FENCE)])).map((node) => node.outerHTML).join("\n");
    if (regions.some((region) => sheets(region.mid.slice(0, region.oldEnd - region.pOld)) !== sheets(region.mid.slice(region.oldEnd - region.pOld)))) return refuse("style");
    const count = state.source.childNodes.length;
    if (!regions.length) regions.push({ atOld: [], atNew: [], pOld: count, oldEnd: count, pNew: count, newEnd: count, mid: [] });
    const probeLayout = new Layout(state);
    probeLayout.root = state.source;
    for (const region of regions) {
      const holder = region.atNew.length ? probeLayout.nodeAt(region.atNew) : null;
      region.counted = Boolean(holder && holder.nodeType === 1 && (/^(OL|TBODY)$/.test(holder.tagName) || (getComputedStyle(holder).counterReset || "none") !== "none"));
    }
    const changed = new Set();
    for (const id of new Set([...prev.noteHtml.keys(), ...state.noteHtml.keys()])) if (prev.noteHtml.get(id) !== state.noteHtml.get(id)) changed.add(id);
    for (const id of new Set([...prev.bands.keys(), ...state.bands.keys()])) if (prev.bands.get(id) !== state.bands.get(id)) changed.add(id);
    const noted = prev.pages.map((page) => [...page.noteKey.split(","), ...page.asked].some((id) => changed.has(id)));
    const firstNote = noted.includes(true) ? noted.indexOf(true) : Infinity;
    const lastNote = noted.lastIndexOf(true);
    const moved = prev.cps.map((item) => moveCheckpoint(item, regions, state));
    const usable = (item) => item && !item.stale && item.kind !== "begin" && item.kind !== "end" && item.path.length;
    const best = regions.map((region, k) => {
      const margin = Math.max(0, region.pNew - 1);
      const early = (path) => where(path, region, "new", margin) === "before";
      const fine = (path) => !path || ["before", "above"].includes(where(path, region, "new", margin));
      let found = 0;
      for (let i = 1; i < moved.length && (k > 0 || i <= firstNote); i += 1) {
        const item = moved[i];
        if (!usable(item) || !(early(item.path) || (item.hard && item.kind === "el" && fine(item.path)))) continue;
        if (!item.chain.every((entry) => fine(entry.path)) || !item.deferred.every((entry) => early(entry.path)) || !item.roles.every((role) => fine(role[2]))) continue;
        found = i;
      }
      return found;
    });
    for (let k = 1; k < best.length; k += 1) best[k] = Math.max(best[k], best[k - 1]);
    const index = new Map();
    moved.forEach((item, j) => {
      if (!usable(item)) return;
      const key = item.path.join(".");
      if (!index.has(key)) index.set(key, []);
      index.get(key).push(j);
    });
    const sided = state.blanks || Object.keys(state.rules.rules).some((key) => /:(left|right)/.test(key));
    state.plain = true;
    const begin = performance.now();
    const pages = [];
    const cps = [];
    const fresh = new Set();
    let measures = 0;
    const clock = { fits: 0, lines: 0 };
    let layout = null;
    let pos = 0;
    let kept = 0;
    let made = 0;
    let k = 0;
    const windows = [];
    try {
      while (pos < prev.pages.length) {
        const c = Math.max(best[k], pos);
        for (let i = pos; i < c; i += 1) {
          pages.push(prev.pages[i]);
          cps.push(moved[i]);
          kept += 1;
        }
        const cp = c === 0 ? { kind: "begin", snap: null } : moved[c];
        const began = performance.now();
        layout = new Layout(state);
        layout.root = state.source;
        layout.anchor = prev.pages[c].el;
        layout.cps = cps.slice();
        const from = pages.length;
        layout.probe = (item, at) => {
          if (!usable(item)) return;
          let e = 0;
          while (e < regions.length && ["after", "deep"].includes(where(item.path, regions[e], "new"))) e += 1;
          if (e === 0 || (e < regions.length && where(item.path, regions[e], "new") !== "before")) return;
          for (const j of index.get(item.path.join(".")) || []) {
            if (j <= c || j <= lastNote || (sided && (at - j) % 2)) continue;
            if (e < regions.length && j > best[e]) continue;
            if (!sameState(moved[j], item)) continue;
            throw { stop: j, at, e };
          }
        };
        let stopped = null;
        try {
          await inSlices(layout, layout.resume(cp, pages));
        } catch (error) {
          if (!error || error.stop === undefined) throw error;
          stopped = error;
        }
        layout.probe = null;
        measures += layout.measures;
        clock.fits += layout.clock.fits;
        clock.lines += layout.clock.lines;
        const end = stopped ? stopped.at : layout.pages.length;
        windows.push([c + 1, end - from, Math.round(performance.now() - began)]);
        if (stopped) layout.pages[stopped.at].el.remove();
        for (let i = from; i < end; i += 1) {
          pages.push(layout.pages[i]);
          cps.push(layout.cps[i] || null);
          fresh.add(layout.pages[i]);
          made += 1;
        }
        const stop = stopped ? stopped.stop : prev.pages.length;
        for (let i = c; i < stop; i += 1) prev.pages[i].el.remove();
        pos = stop;
        if (!stopped) break;
        k = stopped.e;
        if (k >= regions.length) {
          for (let i = pos; i < prev.pages.length; i += 1) {
            pages.push(prev.pages[i]);
            cps.push(moved[i]);
            kept += 1;
          }
          break;
        }
      }
    } catch (error) {
      state.plain = false;
      throw error;
    }
    if (state.markMap.size) {
      for (const page of pages) {
        if (fresh.has(page)) continue;
        for (const mark of page.flow.querySelectorAll(".mk")) {
          const text = state.markMap.get(mark.textContent);
          if (text !== undefined) mark.textContent = text;
        }
      }
    }
    layout.pages = pages;
    layout.cps = cps;
    layout.cur = pages[pages.length - 1];
    layout.measures = measures;
    layout.clock = clock;
    step("run");
    await breathe();
    const { touched } = fillNumbers(state, pages, [state.book]);
    step("numbers");
    state.plain = false;
    for (const page of fresh) page.el.classList.remove("mp-plain");
    const bad = [];
    let verified = 0;
    for (const [i, page] of pages.entries()) {
      if (!fresh.has(page) && !touched.has(page.el)) continue;
      rooms.delete(page);
      await breathe();
      verified += 1;
      layout.cur = page;
      if (!layout.fits()) bad.push(i + 1);
    }
    layout.cur = pages[pages.length - 1];
    step("verify");
    if (bad.length) return refuse(`overflow ${bad.join(",")}`);
    for (const page of pages) {
      for (const node of [...page.el.children]) if (node !== page.area) node.remove();
    }
    const timing = Object.fromEntries(Object.entries(clock).map(([key, value]) => [key, Math.round(value)]));
    const pass = { ms: Math.round(performance.now() - begin), pages: pages.length, measures, changed: false, relaxed: true, overflow: bad, clock: timing, regions: regions.length, made, kept, verified, windows };
    return { layout, pass };
  }

  async function paginate(options = {}) {
    const started = performance.now();
    const steps = {};
    let tick = started;
    const step = (name) => {
      const now = performance.now();
      steps[name] = Math.round((steps[name] || 0) + now - tick);
      tick = now;
    };
    const adopted = options.pristine && options.swap ? adopt(options.pristine) : { regions: null, patched: false, marks: null, markMap: new Map() };
    await ready();
    await breathe();
    const loaded = performance.now();
    tick = loaded;
    if (options.fit) fitWhole();
    else if (options.pristine && options.swap) fitNew(adopted);
    step("fit");
    await breathe();
    const state = await prepare(adopted);
    state.regions = adopted.regions;
    state.markMap = adopted.markMap;
    state.undo = new Map();
    state.blanks = options.blankPages === true;
    const prepared = performance.now();
    step("prepare");
    const passes = [];
    let layout = null;
    let numbers = null;
    const fast = options.fast !== false;
    let quick = null;
    if (fast && options.pristine && options.incremental !== false && last) {
      why = "";
      try {
        quick = await incremental(state, options, step);
      } catch (error) {
        why = String((error && error.stack) || error).slice(0, 600);
        quick = null;
      }
      if (!quick) last = null;
    }
    if (quick) {
      layout = quick.layout;
      passes.push(quick.pass);
    }
    for (let pass = 0; !quick && pass < (options.maxPasses || 4); pass += 1) {
      const begin = performance.now();
      const relaxed = fast && pass < 2;
      state.plain = relaxed;
      state.book.textContent = "";
      layout = new Layout(state);
      layout.root = state.source;
      step("relax");
      await inSlices(layout, layout.run(state.source));
      step("run");
      const { changed } = fillNumbers(state, layout.pages);
      step("numbers");
      state.plain = false;
      for (const page of layout.pages) page.el.classList.remove("mp-plain");
      const bad = await verify(layout);
      step("verify");
      const clock = Object.fromEntries(Object.entries(layout.clock).map(([key, value]) => [key, Math.round(value)]));
      passes.push({ ms: Math.round(performance.now() - begin), pages: layout.pages.length, measures: layout.measures, changed, relaxed, overflow: bad, clock });
      if (!bad.length && (fast || !changed)) break;
    }
    const pages = layout.pages;
    const outline = [];
    pages.forEach((page, i) => {
      const top0 = page.el.getBoundingClientRect().top;
      for (const node of page.flow.querySelectorAll("h1[id], h2[id], h3[id]")) {
        const top = (node.getBoundingClientRect().top - top0) / state.z / PT;
        outline.push({ level: Number(node.tagName[1]), title: headingText(node), page: i + 1, top: Math.round(top * 10) / 10 });
      }
    });
    step("outline");
    await breathe();
    numbers = furniture(state, pages);
    step("furniture");
    await breathe();
    if (options.print !== false) printStyle(state, pages);
    if (options.keepSource !== true) state.source.remove();
    await Promise.all(
      [...state.book.querySelectorAll("img")].map((img) => (img.complete ? null : new Promise((resolve) => {
        img.addEventListener("load", resolve, { once: true });
        img.addEventListener("error", resolve, { once: true });
      }))),
    );
    step("images");
    const keepable = passes.length === 1 && options.keepSource === true && options.print === false;
    for (const [slot, html] of state.undo) if (slot.innerHTML !== html) slot.innerHTML = html;
    state.undo = null;
    last = keepable && (adopted.marks || options.later) ? { pristine: options.pristine, later: adopted.marks ? null : options.later, marks: adopted.marks, source: state.source, pages, cps: layout.cps, book: state.book, key: state.key, noteHtml: state.noteHtml, bands: state.bands } : null;
    const map = idMap(pages);
    const gaps = options.holes ? await holes(layout, state, pages) : [];
    return {
      pages: pages.length,
      sizes: pages.map((page) => [Math.round((page.box.w / MM) * 10) / 10, Math.round((page.box.h / MM) * 10) / 10]),
      names: pages.map((page) => page.name),
      labels: numbers.plan.map((entry, i) => (entry && entry.n > 0 ? entry.text : toRoman(i + 1))),
      holes: gaps,
      pageLabels: numbers.labels,
      ids: map,
      outline,
      passes,
      steps,
      warnings: layout.warnings,
      fallback: quick ? "" : why,
      patched: adopted.patched,
      prepareMs: Math.round(prepared - loaded),
      layoutMs: Math.round(performance.now() - loaded),
      totalMs: Math.round(performance.now() - started),
    };
  }

  global.ManiculePaginator = { paginate, pagePlan, planLabels, pageRuns };
})(window);
