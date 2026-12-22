import { E, clamp, mix, seg, spring } from "./ease.js";
import { FIGURES, makeFigure } from "./figs/figs.js";

const root = document.documentElement;
const $ = (id) => document.getElementById(id);
const all = (q, from = document) => [...from.querySelectorAll(q)];
const el = (tag, cls = "", html = "") => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (html) e.innerHTML = html;
  return e;
};
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const V = { w: innerWidth, h: innerHeight, small: innerWidth <= 900 };
const tau = Math.PI * 2;

if (still) root.classList.add("stay");

const ART = {
  hold: [386.8, 443.8, 22, 430],
  pump: [368.5, 408.5, 175, 262],
  snap: [345.2, 411.2, 150, 292],
  thumbs: [333.8, 452.8, 165, 262],
  up: [309.8, 453.8, 155, 252],
  point: [472.5, 278.2, 464, 102],
};

class Hand {
  constructor(host, poses) {
    this.box = el("div", "hand");
    this.img = {};
    for (const name of poses) {
      const i = el("img");
      i.src = `img/home/mani-${name}.svg`;
      i.alt = "";
      i.width = ART[name][0];
      i.height = ART[name][1];
      i.decoding = "async";
      this.img[name] = i;
      this.box.append(i);
    }
    host.append(this.box);
  }

  put(pose, x, y, s, { rot = 0, flip = 1, sx = 1, sy = 1, at } = {}) {
    if (this.pose !== pose) {
      if (this.pose) this.img[this.pose].classList.remove("on");
      this.img[pose].classList.add("on");
      this.pose = pose;
    }
    const [ax, ay] = at || ART[pose].slice(2);
    this.box.style.display = "block";
    this.box.style.transform = `translate(${x}px,${y}px) rotate(${rot}deg) scale(${s * flip * sx},${s * sy}) translate(${-ax}px,${-ay}px)`;
  }

  hide() {
    this.box.style.display = "none";
  }
}

class Rays {
  constructor(host, n = 9) {
    this.r = Array.from({ length: n }, () => host.appendChild(el("i", "ray")));
    this.show(0, 0, 0, 1);
  }

  show(x, y, k, s, a0 = -3.05, a1 = -0.1) {
    const n = this.r.length;
    this.r.forEach((r, i) => {
      const on = k > 0 && k < 1;
      r.style.display = on ? "block" : "none";
      if (!on) return;
      const a = mix(a0, a1, i / (n - 1));
      const d = mix(60, 300 * (0.88 + 0.24 * ((i * 7) % 5) / 4), E.out(clamp(k * 1.15))) * s;
      const len = mix(0.3, 1.1, E.out(clamp(k * 3))) * (1 - E.cubi(clamp((k - 0.35) / 0.65)));
      r.style.transform = `translate(${x + Math.cos(a) * d}px,${y + Math.sin(a) * d}px) rotate(${a}rad) scale(${len * s * 1.2},${s * (1.1 - k * 0.6)})`;
    });
  }
}

const letters = (node) => {
  const text = node.textContent;
  node.textContent = "";
  return [...text].map((c, i) => {
    const s = el("span", "l");
    s.style.setProperty("--i", i);
    s.textContent = c === " " ? "\u00a0" : c;
    node.append(s);
    return s;
  });
};

const jobs = new Set();
let raf = 0;
let last = 0;
let ys = scrollY;
let until = 0;

const wake = (ms = 700) => {
  until = Math.max(until, performance.now() + ms);
  if (!raf) {
    last = performance.now();
    raf = requestAnimationFrame(frame);
  }
};

const play = (seconds, fn) =>
  new Promise((done) => {
    if (still) {
      fn(seconds);
      done();
      return;
    }
    let t = 0;
    const job = (dt) => {
      t = Math.min(seconds, t + dt);
      fn(t);
      if (t >= seconds) {
        jobs.delete(job);
        done();
      }
    };
    jobs.add(job);
    wake();
  });


const once = (node, amount, fn) => {
  const seen = new IntersectionObserver((list) => {
    if (!list.some((e) => e.isIntersecting)) return;
    seen.disconnect();
    fn();
  }, { threshold: amount });
  seen.observe(node);
};

const near = (node, fn) => {
  const seen = new IntersectionObserver((list) => {
    if (!list.some((e) => e.isIntersecting)) return;
    seen.disconnect();
    fn();
  }, { rootMargin: "160% 0px" });
  seen.observe(node);
};

const slider = (host, pick) => {
  const pill = el("i", "slide");
  host.prepend(pill);
  const to = () => {
    const b = pick();
    if (!b || !b.offsetWidth) return;
    pill.style.width = `${b.offsetWidth}px`;
    pill.style.height = `${b.offsetHeight}px`;
    pill.style.transform = `translate(${b.offsetLeft}px,${b.offsetTop}px)`;
    if (!still) requestAnimationFrame(() => pill.classList.add("go"));
  };
  new ResizeObserver(() => {
    pill.classList.remove("go");
    to();
  }).observe(host);
  return to;
};

class Title {
  constructor(line, text, host, caret) {
    Object.assign(this, { line, host, caret });
    this.mark = line.querySelector(".h-mark");
    if (!text) {
      text = el("span", "h-text");
      text.textContent = line.lastChild.textContent;
      line.lastChild.replaceWith(text);
    }
    this.l = letters(text);
    this.hand = new Hand(host, ["hold", "point"]);
    this.t = still ? 9 : 0;
    this.aim = null;
    this.now = null;
    this.draw(this.t);
  }

  measure() {
    const h = this.host.getBoundingClientRect();
    const r = this.line.getBoundingClientRect();
    this.r = { x: r.left - h.left, y: r.top - h.top, w: r.width, h: r.height, f: parseFloat(getComputedStyle(this.line).fontSize) };
  }

  draw(t) {
    this.t = t;
    this.measure();
    const { x, y, w, h, f } = this.r;
    this.l.forEach((e, i) => {
      const q = t - 0.2 - i * 0.062;
      const s = spring(q, 4.2, 0.55);
      e.style.opacity = q >= 0 ? 1 : 0;
      e.style.transform = `translateY(${(1 - s) * 0.22}em) scale(${mix(0.72, 1, s)})`;
    });
    if (this.caret) {
      const n = clamp(Math.floor((t - 0.2) / 0.062) + 1, 0, this.l.length);
      const last = this.l[n - 1];
      this.caret.style.left = n === this.l.length ? "" : `${last ? last.offsetLeft + last.offsetWidth : 0}px`;
    }
    const g = E.cio(seg(t, 1.12, 1.72));
    this.mark.style.transform = `scaleX(${g})`;
    const s0 = V.small ? f * 0.0021 : f * 0.00165;
    const my = y + h - f * 0.04;
    const mx = x - f * 0.04 + w * g;
    if (t < 0.85) {
      this.hand.hide();
      return;
    }
    if (t < 1.93) {
      const en = spring(t - 0.85, 2.5, 0.74);
      const off = E.cubi(seg(t, 1.82, 1.93));
      this.hand.put("hold", mix(mx + f * 0.8, mx, en), mix(my + f * 2.4, my, en) - Math.sin(clamp((t - 1.72) / 0.16) * Math.PI) * f * 0.12, s0, { rot: mix(30, 0, en) + Math.sin(g * 24) * 2, sx: 1 - 0.93 * off });
      return;
    }
    const q = t - 1.93;
    const k = E.out(clamp(q / 0.42));
    const tw = spring(q, 3.4, 0.55);
    const nod = Math.sin(clamp((q - 0.75) / 0.32) * Math.PI) + 0.5 * Math.sin(clamp((q - 1.2) / 0.3) * Math.PI);
    const rest = V.small ? { x: x + w * 0.86, y: y - f * 0.05 - nod * f * 0.12, rot: 82, flip: 1, s: s0 * 0.86 } : { x: x + w + f * 0.24 - nod * f * 0.07, y: y + f * 0.6, rot: 3, flip: -1, s: s0 * 0.8 };
    if (q > 1.6 && this.aim) {
      this.now = this.now || { ...rest };
      return;
    }
    if (this.now) return;
    this.hand.put("point", mix(mx + f * 0.1, rest.x, k), mix(my - f * 0.4, rest.y, k), rest.s, { rot: rest.rot + (1 - tw) * 18, flip: rest.flip, sx: 0.07 + 0.93 * tw });
    this.rest = rest;
  }

  follow(dt) {
    if (!this.now) return false;
    const to = this.aim || this.rest;
    let busy = Boolean(this.aim);
    for (const k of ["x", "y", "rot", "s", "flip"]) {
      const v = `v${k}`;
      const d = to[k] - this.now[k];
      this.now[v] = (this.now[v] || 0) + (d * 260 - (this.now[v] || 0) * 24) * dt;
      this.now[k] += this.now[v] * dt;
      if (Math.abs(d) > 0.002 * (k === "s" || k === "flip" ? 1 : 200) || Math.abs(this.now[v]) > 1) busy = true;
    }
    const tap = this.aim ? Math.sin(performance.now() / 190) * 4 : 0;
    const side = this.now.flip < 0 ? -1 : 1;
    this.hand.put("point", this.now.x - tap * side, this.now.y, this.now.s, { rot: this.now.rot, flip: side, sx: Math.max(0.06, Math.abs(this.now.flip)) });
    if (!busy) this.now = null;
    return busy;
  }
}

const box = (e, x, y, w, h) => {
  e.style.width = `${w}px`;
  e.style.height = `${h}px`;
  e.style.transform = `translate(${x}px,${y}px)`;
};

function openScene(sec) {
  const night = $("night");
  const hero = $("hero");
  const fill = $("fill");
  const field = $("field");
  const sent = $("sent");
  const say = $("say");
  const [plain, num, head, rule] = ["sPlain", "sNum", "sHead", "sRule"].map($);
  all("[data-l]", say).forEach(letters);
  const title = new Title($("hLine"), $("hText"), $("openHands"), $("hCaret"));
  const hand = new Hand($("openHands"), ["hold", "pump", "snap", "thumbs"]);
  const rays = new Rays($("openHands"));
  let m = null;
  let u = 0;
  let intro = still;

  const measure = () => {
    sent.style.transform = "";
    const f = parseFloat(getComputedStyle(sent).fontSize);
    const v = { x: sent.offsetLeft, y: sent.offsetTop + plain.offsetTop, w: plain.offsetWidth };
    m = { f, x: v.x, y: sent.offsetTop, h: sent.offsetHeight, r: { x: v.x - f * 0.11, y: v.y + f * 0.13, w: v.w + f * 0.22, h: f * 1.02 } };
    hero.style.transform = "";
    const c = $("hCaret").getBoundingClientRect();
    const p = night.getBoundingClientRect();
    m.c = { x: c.left - p.left, y: c.top - p.top, w: c.width, h: c.height };
  };

  const cta = $("ctaMain");
  const point = (b) => {
    if (still || V.small || title.t < 3.2) return;
    const p = $("openHands").getBoundingClientRect();
    const r = b.getBoundingClientRect();
    title.now = title.now || { ...title.rest };
    const left = b === cta;
    title.aim = { x: (left ? r.left - 18 : r.right + 18) - p.left, y: r.top - p.top + r.height / 2, rot: 0, s: title.rest.s * 0.72, flip: left ? 1 : -1 };
    wake();
  };
  for (const b of [cta, $("ctaAlt")]) {
    b.addEventListener("pointerenter", (e) => e.pointerType === "mouse" && b.getBoundingClientRect() && point(b));
    b.addEventListener("pointerleave", () => (title.aim = null));
  }

  return {
    measure,
    rest: 0,
    run(s, dt) {
      if (!m) measure();
      const { w: W, h: H } = V;
      if (!intro) {
        if (title.t < 3.6 && s < 0.06) title.draw(title.t + dt);
        else intro = true;
        if (intro && title.t < 3.6) title.draw(9);
      }
      const chasing = title.follow(dt);
      const k = seg(s, 0.05, 0.74);
      const open = k > 0;
      night.style.display = k >= 1 ? "none" : "block";
      title.hand.box.style.visibility = k > 0.02 ? "hidden" : "";
      $("hCaret").style.visibility = open ? "hidden" : "";
      fill.style.display = open ? "block" : "none";
      if (open && k < 1) {
        const kx = E.cubi(k);
        const ky = E.cubo(clamp(k * 1.7));
        const l = mix(m.c.x, 0, kx);
        const t = mix(m.c.y, 0, ky);
        box(fill, l, t, mix(m.c.x + m.c.w, W, kx) - l, mix(m.c.y + m.c.h, H, ky) - t);
        hero.style.transform = `translateX(${-kx * W * 0.7}px) scale(${1 + k * 0.08})`;
      }
      if (!open) hero.style.transform = "";
      if (k < 1) hand.hide();
      say.classList.toggle("go", s > 0.66);
      const out = E.cubi(seg(s, 1.22, 1.62));
      say.style.transform = `translateY(${-out * H * 1.1}px)`;
      say.style.visibility = out >= 1 || k <= 0.5 ? "hidden" : "";
      const g = E.cio(seg(s, 1.3, 1.98));
      const { r, f } = m;
      const hit = s > 2.5;
      u = clamp(u + (hit ? dt : -dt * 3), 0, 1.7);
      const flat = u > 0 ? 1 - E.out(clamp(u / 0.16)) : 1;
      box(field, mix(0, r.x, g), mix(0, r.y, g) + ((1 - flat) * r.h) / 2, mix(W, r.w, g), Math.max(0, mix(H, r.h, g) * flat));
      field.style.borderRadius = `${0.07 * f * g}px ${0.12 * f * g}px ${0.08 * f * g}px ${0.14 * f * g}px`;
      sent.style.visibility = g > 0 || s > 1.2 ? "" : "hidden";
      sent.style.transform = `translateY(${(1 - E.cubo(seg(s, 1.2, 1.86))) * H * 0.75}px)`;
      const z = f / 122;
      const on = u > 0;
      const grow = spring(u, 3, 0.62);
      const digit = spring(u - 0.1, 4, 0.5);
      plain.style.visibility = on ? "hidden" : "";
      head.style.visibility = on ? "visible" : "";
      num.style.visibility = u > 0.1 ? "visible" : "";
      head.style.transform = `translate(${-1.98 * f * (1 - grow)}px,${2.07 * f * (1 - grow)}px) scale(${mix(0.667, 1, grow)})`;
      num.style.transform = `scale(${mix(0.2, 1, digit)}) rotate(${(1 - digit) * -40}deg)`;
      rule.style.transform = `scaleX(${E.out(seg(u, 0.14, 0.75))})`;
      if (s > 1.24 && k >= 1) {
        const hs = z * 1.25;
        const en = E.cubo(seg(s, 1.24, 1.42));
        const tx = mix(W, r.x + r.w - 4 * z, g);
        const ty = mix(H, r.y + r.h - 10 * z, g);
        const hx = V.small ? W * 0.68 : m.x + 11.4 * f;
        const hy = V.small ? m.y + m.h + 330 * z : m.y - 1.7 * f;
        const gone = E.cubi(seg(s, 2.98, 3.3));
        const away = V.small ? gone * H * 0.7 : 0;
        const side = V.small ? 0 : gone * W * 0.5;
        if (s < 2.24) {
          const up = E.soft(seg(s, 2.02, 2.16));
          const tw = E.cubi(seg(s, 2.14, 2.24));
          hand.put("hold", tx + up * 60 * z, ty + (1 - en) * 420 * z - Math.sin(up * Math.PI) * 40 * z + up * 40 * z, hs, { rot: mix(16, 0, g) + up * 6, sx: 1 - tw * 0.93 });
        } else if (u <= 0) {
          const tw = E.cubo(seg(s, 2.24, 2.34));
          const an = E.soft(seg(s, 2.34, 2.5));
          hand.put("pump", hx - an * 14 * z, hy + 6 * an * z, hs * 0.98, { rot: 11 * an, flip: -1, sx: (0.07 + 0.93 * tw) * (1 + 0.07 * an), sy: 1 - 0.09 * an });
        } else if (u < 0.86) {
          const kick = spring(u, 5, 0.32);
          const wr = Math.abs(Math.cos(seg(u, 0.74, 0.86) * Math.PI * 0.5));
          hand.put("snap", hx - (14 - kick * 10) * z + side, hy + 6 * z + away, hs * mix(0.86, 1, spring(u, 6.5, 0.34)), { rot: 11 - kick * 15, flip: -1, sx: (1.07 - 0.07 * kick) * (0.1 + 0.9 * wr), sy: 0.91 + 0.09 * kick });
        } else {
          const b = spring(u - 0.86, 4, 0.42);
          hand.put("thumbs", hx + 26 * z + side, hy + (V.small ? 40 : -20) * z + away, hs, { at: [165, 318], rot: -4 + 8 * b, flip: -1, sx: 0.1 + 0.9 * E.cubo(seg(u, 0.86, 0.96)), sy: 0.92 + 0.08 * b });
        }
        if (gone >= 1) hand.hide();
      } else hand.hide();
      rays.show(m.x + 4.4 * f, m.y - 3.9 * f, hit ? u / 0.42 : 0, z * 0.62);
      sec.dataset.tone = k < 0.96 ? "dark" : mix(0, r.y, g) < 40 && g < 0.5 ? "yellow" : "light";
      return !intro || chasing || (hit ? u < 1.7 : u > 0);
    },
  };
}

function liveSection() {
  const live = $("live");
  all(".reveal", live).forEach((r) => r.classList.add("pending"));
  const seen = new IntersectionObserver((list) => {
    for (const e of list) {
      if (!e.isIntersecting) continue;
      e.target.classList.remove("pending");
      e.target.classList.add("in");
      seen.unobserve(e.target);
    }
  }, { threshold: 0.12 });
  all(".reveal", live).forEach((r) => seen.observe(r));
  near(live, () => import("./live/live.js").then((m) => m.start(live)).catch(() => {}));
}

function figsScene(sec) {
  const host = $("panels");
  const tag = $("figTag");
  const word = tag.firstElementChild;
  const jump = $("jump");
  const step = 0.66;
  let at = -1;
  let top = 2;
  const P = FIGURES.map((f, i) => {
    const panel = el("div", "panel", `<div class="stage"></div>${f.id === "cairo" ? '<a class="osm" href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>' : ""}`);
    panel.style.background = f.bg;
    host.append(panel);
    const b = el("button", "", f.name);
    b.type = "button";
    b.addEventListener("click", () => {
      const y = sec.offsetTop + (i + 0.4) * step * V.h;
      if (still) go(i);
      else scrollTo({ top: y, behavior: "smooth" });
    });
    jump.append(b);
    b.setAttribute("aria-pressed", String(!i));
    return { ...f, panel, stage: panel.firstElementChild, b, t: 0, play: null };
  });
  const slide = slider(jump, () => P[Math.max(0, at)].b);
  let loading = false;
  const load = async () => {
    if (loading) return;
    loading = true;
    for (const p of P) {
      try {
        const run = await makeFigure(p.id, p.stage);
        run(still ? 0.96 : 0, 1, V.small);
        p.play = run;
        wake();
      } catch {
        p.play = null;
      }
      await new Promise((r) => setTimeout(r, 30));
    }
  };
  near(sec, load);

  const go = (i, down = true) => {
    const was = P[at];
    const now = P[i];
    at = i;
    now.t = 0;
    top += 1;
    now.panel.style.zIndex = top;
    now.panel.classList.add("on");
    P.forEach((p, j) => p.b.setAttribute("aria-pressed", String(j === i)));
    slide();
    if (now.play) now.play(still ? 0.96 : 0, 1, V.small);
    const settle = () => P.forEach((p, j) => j !== at && p.panel.classList.remove("on"));
    if (was && !still) {
      now.panel.animate([{ clipPath: down ? "inset(100% 0 0 0)" : "inset(0 0 100% 0)" }, { clipPath: "inset(0 0 0 0)" }], { duration: 380, easing: "cubic-bezier(.22,1,.36,1)" }).finished.then(settle, () => {});
    } else settle();
    const w0 = tag.offsetWidth;
    word.textContent = now.name;
    tag.classList.toggle("ar", now.id === "arabic");
    if (was && !still) {
      const w1 = tag.offsetWidth;
      tag.animate([{ width: `${w0}px` }, { width: `${w1}px` }], { duration: 620, easing: getComputedStyle(root).getPropertyValue("--spring") });
      word.animate([{ transform: `translateY(${down ? 110 : -110}%)` }, { transform: "none" }], { duration: 620, easing: getComputedStyle(root).getPropertyValue("--spring") });
    }
    wake(3200);
  };

  const measure = () => {
    for (const p of P) {
      const [cx, cy, w] = p.at;
      const s = V.w / V.h > 1.2 ? Math.min(V.w / 1920, V.h / 1080) * 1.02 : V.w / w;
      const oy = V.w / V.h > 1.2 ? 0.5 : 0.42;
      const ox = V.w / V.h > 1.2 ? 960 : cx;
      p.stage.style.transform = `translate(${V.w / 2 - ox * s}px,${V.h * oy - (V.w / V.h > 1.2 ? 540 : cy) * s}px) scale(${s})`;
    }
  };

  return {
    measure,
    rest: 0,
    run(s, dt) {
      const i = still ? Math.max(0, at) : clamp(Math.floor(s / step), 0, P.length - 1);
      if (i !== at) go(i, i > at);
      const p = P[at];
      if (still || !p.play) return !p.play;
      p.t += dt * 0.74;
      const u = p.t < 0.8 ? p.t : 0.8 + 0.18 * (1 - Math.exp(-(p.t - 0.8) / 0.18));
      if (p.t < 2.4) p.play(u, 1, V.small && V.h > V.w);
      return p.t < 2.4;
    },
  };
}

function boringSection() {
  const list = $("rows");
  const heads = ["Introduction", "Method", "Results", "Discussion"];
  const extra = "Participants";
  const hand = new Hand($("boringHands"), ["pump", "thumbs"]);
  const addRow = $("addRow");
  const addCite = $("addCite");
  const cite = $("cite");
  const refs = $("refs");
  const fresh = refs.querySelector(".new");
  let has = false;
  let cited = false;
  let used = false;
  let clapped = false;

  const row = (n, text) => {
    const li = el("li", "row", `<b class="num"><span>${n}</span></b><span>${text}</span>`);
    li.n = n;
    return li;
  };
  list.replaceChildren(...heads.map((h, i) => row(i + 1, h)));
  const spare = row(2, extra);
  list.style.minHeight = "9.4em";

  const flip = (nodes, change, ms = 620) => {
    const y0 = nodes.map((n) => n.offsetTop);
    change();
    nodes.forEach((n, i) => {
      const d = y0[i] - n.offsetTop;
      if (d && !still) n.animate([{ transform: `translateY(${d}px)` }, { transform: "none" }], { duration: ms, easing: "cubic-bezier(.22,1,.36,1)" });
    });
  };
  const roll = (li, n, wait) => {
    if (li.n === n) return;
    const up = n > li.n;
    const s = li.querySelector(".num span");
    const old = li.n;
    li.n = n;
    li.classList.add("lit");
    setTimeout(() => li.classList.remove("lit"), 1700 + wait);
    if (still) {
      s.textContent = n;
      return;
    }
    s.innerHTML = up ? `${old}<br>${n}` : `${n}<br>${old}`;
    const a = up ? "0" : "-50%";
    const b = up ? "-50%" : "0";
    s.animate([{ transform: `translateY(${a})` }, { transform: `translateY(${b})` }], { duration: 520, delay: wait, easing: "cubic-bezier(.3,1.3,.5,1)", fill: "both" }).finished.then((q) => {
      q.cancel();
      s.textContent = li.n;
    });
  };
  const clap = () => {
    if (clapped || !has || !cited || still) return;
    clapped = true;
    const sec = $("boring").getBoundingClientRect();
    const t = $("boring").querySelector(".t").getBoundingClientRect();
    const z = V.small ? 0.36 : clamp(V.w / 1920, 0.5, 1) * 0.86;
    const x = V.small ? V.w - 74 : V.w - 250 * z - 40;
    const y = t.bottom - sec.top - 130 * z;
    play(0.9, (q) => {
      const b = spring(q, 2.6, 0.5);
      const o = q - 0.2;
      hand.put(o < 0 ? "pump" : "thumbs", mix(x + 460, x, b), y, z, { rot: mix(30, 5, b), sx: o < 0 ? 1 : 1.12 - 0.12 * spring(o, 4, 0.42), sy: o < 0 ? 1 : 0.84 + 0.16 * spring(o, 4, 0.42) });
    });
  };
  const section = () => {
    has = !has;
    const rows = all(".row", list).filter((r) => r !== spare);
    flip(rows, () => (has ? rows[0].after(spare) : spare.remove()));
    if (has && !still) {
      const w = spare.lastElementChild;
      w.textContent = extra;
      const l = letters(w);
      l.forEach((c, i) => c.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 1, delay: 200 + i * 34, fill: "backwards" }));
      spare.animate([{ clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0 0 0)" }], { duration: 480, easing: "cubic-bezier(.22,1,.36,1)" });
      spare.classList.add("lit");
      setTimeout(() => spare.classList.remove("lit"), 1700);
    }
    rows.forEach((r, i) => i && roll(r, i + (has ? 2 : 1), i * 80));
    addRow.firstElementChild.textContent = has ? "Take it out" : "Add a section";
    if (has) setTimeout(clap, 900);
  };
  const ref = () => {
    cited = !cited;
    const rest = all("li", refs).filter((l) => l !== fresh);
    if (!cited) {
      cite.hidden = true;
      flip(rest, () => (fresh.hidden = true));
      addCite.firstElementChild.textContent = "Cite Walker";
      return;
    }
    cite.hidden = false;
    addCite.firstElementChild.textContent = "Take it out";
    if (still) {
      fresh.hidden = false;
      return;
    }
    const m = cite.firstElementChild;
    m.animate([{ clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0 0 0)" }], { duration: 420, easing: "steps(14)" });
    setTimeout(() => {
      if (!cited) return;
      const a = m.getBoundingClientRect();
      flip(rest, () => (fresh.hidden = false), 560);
      const f = fresh.firstElementChild;
      const b = f.getBoundingClientRect();
      f.animate([{ transform: `translate(${a.left - b.left}px,${a.top - b.top}px)`, clipPath: `inset(0 ${Math.max(0, 100 - (a.width / b.width) * 100)}% 0 0)`, offset: 0 }, { transform: `translate(${(a.left - b.left) * 0.3}px,${(a.top - b.top) * 0.25}px)`, offset: 0.6 }, { transform: "none", clipPath: "inset(0 0 0 0)", offset: 1 }], { duration: 720, easing: "cubic-bezier(.45,0,.15,1)" });
    }, 460);
    setTimeout(clap, 1250);
  };
  addRow.addEventListener("click", () => {
    used = true;
    section();
  });
  addCite.addEventListener("click", () => {
    used = true;
    ref();
  });
  cite.hidden = true;
  fresh.hidden = true;
  refs.style.minHeight = "5.1em";
  once($("outline"), 0.6, () => setTimeout(() => !used && !has && section(), 350));
  once($("cites"), 0.6, () => setTimeout(() => !cited && ref(), 1500));
}

function proofSection() {
  const out = $("rpText");
  const range = $("rpRange");
  const bars = $("rpBars");
  const button = $("rpPlay");
  const time = $("rpTime");
  const script = [
    ["+", "Sleep is wasted time", 95],
    [".", 900],
    ["-", 11, 46],
    ["+", "not lost time.", 105],
    [".", 1500],
    ["+", " It is when the brain rests", 80],
    [".", 700],
    ["-", 11, 42],
    ["+", "day gets filed away.", 100],
    [".", 700],
  ];
  const steps = [{ t: 0, s: "" }];
  let t = 500;
  let text = "";
  for (const [kind, a, b] of script) {
    if (kind === ".") t += a;
    else if (kind === "+") {
      [...a].forEach((c, i) => {
        text += c;
        t += b * (0.7 + 0.6 * ((i * 0.618) % 1)) + (c === " " ? 60 : 0);
        steps.push({ t, s: text, k: 1 });
      });
    } else {
      for (let i = 0; i < a; i += 1) {
        text = text.slice(0, -1);
        t += b;
        steps.push({ t, s: text, k: -1 });
      }
    }
  }
  const total = t + 400;
  const N = V.small ? 44 : 84;
  const bins = Array.from({ length: N }, () => [0, 0]);
  for (const q of steps) if (q.k) bins[Math.min(N - 1, Math.floor((q.t / total) * N))][q.k > 0 ? 0 : 1] += 1;
  const peak = Math.max(...bins.map((b) => b[0] + b[1]));
  const bar = bins.map((b) => {
    const i = el("i", b[1] > b[0] ? "cut" : "");
    i.style.setProperty("--h", ((b[0] + b[1]) / peak).toFixed(2));
    bars.append(i);
    return i;
  });
  out.innerHTML = '<span></span><i class="caret"></i>';
  const words = out.firstElementChild;
  let at = 0;
  let playing = false;
  let job = null;
  const show = (ms) => {
    at = clamp(ms, 0, total);
    let i = 0;
    while (i + 1 < steps.length && steps[i + 1].t <= at) i += 1;
    if (words.textContent !== steps[i].s) words.textContent = steps[i].s;
    const p = at / total;
    bar.forEach((b, j) => b.classList.toggle("on", (j + 0.5) / N <= p));
    range.value = Math.round(p * 1000);
    const min = 2 + Math.floor(p * 23);
    time.textContent = `16:${String(min).padStart(2, "0")}`;
    range.setAttribute("aria-valuetext", time.textContent);
  };
  const stop = () => {
    playing = false;
    if (job) jobs.delete(job);
    job = null;
    button.classList.remove("on");
    button.setAttribute("aria-label", "Play");
  };
  const start = () => {
    if (at >= total) at = 0;
    playing = true;
    button.classList.add("on");
    button.setAttribute("aria-label", "Pause");
    job = (dt) => {
      show(at + dt * 1000 * 1.25);
      if (at >= total) stop();
    };
    jobs.add(job);
    wake();
  };
  button.addEventListener("click", () => (playing ? stop() : start()));
  range.addEventListener("input", () => {
    stop();
    show((range.value / 1000) * total);
  });
  const track = range.parentElement;
  const lift = (x) => bar.forEach((b, j) => b.style.setProperty("--lift", x === null ? 0 : (0.7 * Math.exp(-(((j + 0.5) / N - x) ** 2) / 0.0022)).toFixed(3)));
  if (!still) {
    track.addEventListener("pointermove", (e) => {
      const r = track.getBoundingClientRect();
      if (e.pointerType === "mouse") lift((e.clientX - r.left) / r.width);
    });
    track.addEventListener("pointerleave", () => lift(null));
  }
  show(still ? total : 0);
  if (!still) once($("replay"), 0.55, () => !playing && at === 0 && start());
}

function thinkScene(sec) {
  const board = $("board");
  const dot = $("dot");
  const head = $("thA");
  const note = $("thB");
  const DX = 195.43;
  const DY = 517.01;
  all("[data-l]", note).forEach(letters);
  const hand = new Hand($("thinkHands"), ["pump", "up"]);
  let u = 0;
  if (still) {
    note.classList.add("go");
    return { rest: 0, run: () => false };
  }
  return {
    rest: 0,
    run(s, dt) {
      const { w: W, h: H } = V;
      const tall = W / H < 1;
      const fit = tall ? W / 900 : Math.max(W / 1707, H / 960);
      const k = E.cio(seg(s, 0.05, 0.9));
      const zin = E.cio(seg(s, 1.05, 1.86));
      const z = Math.exp(mix(Math.log(fit * mix(0.86, 1, k)), Math.log(fit * (tall ? 8.4 : 6.93)), zin));
      const fx = mix(mix(747, tall ? 700 : 853.5, k), DX, zin);
      const fy = mix(mix(440, 480, k), DY, zin);
      const sy = mix(mix(H * 0.72, H * 0.52, k), H * 0.5, zin);
      board.style.transform = `translate(${W / 2}px,${sy}px) perspective(1700px) rotateX(${mix(56, 0, k)}deg) rotate(${mix(-24, 0, k)}deg) scale(${z}) translate(${-fx}px,${-fy}px)`;
      const off = E.cubi(seg(s, 0.3, 0.72));
      head.style.transform = `translateY(${-off * H * 0.8}px)`;
      const e = E.cubi(seg(s, 1.72, 2.06));
      const r = mix(3.95 * z, Math.hypot(W, H) * 0.56, e);
      dot.style.display = zin > 0.6 ? "block" : "none";
      dot.style.transform = `translate(${W / 2 + (DX - fx) * z}px,${sy + (DY - fy) * z}px) scale(${(2 * r) / 100})`;
      dot.style.background = `rgb(${mix(176, 255, clamp(e * 20))},${mix(96, 168, clamp(e * 20))},${mix(0, 31, clamp(e * 20))})`;
      const on = s > 2;
      note.classList.toggle("go", on);
      u = clamp(u + (on ? dt : -dt * 3), 0, 1.6);
      if (u > 0.3) {
        const q = u - 0.3;
        const o = q - 0.2;
        const b = spring(q, 2.7, 0.48);
        const a = spring(o, 3.8, 0.42);
        const hs = tall ? W / 700 : Math.min(W / 1920, H / 1080) * 1.6;
        const tap = Math.sin(clamp((q - 0.7) / 0.3) * Math.PI);
        hand.put(o < 0 ? "pump" : "up", tall ? W * 0.66 : W * 0.79, mix(H * 1.5, tall ? H * 0.78 : H * 0.6, b) - tap * 34 * hs, hs, { at: o < 0 ? [175, 172] : [155, 252], rot: mix(34, -10, b) - tap * 5, sx: o < 0 ? 1 : 1.12 - 0.12 * a, sy: o < 0 ? 1 : 0.84 + 0.16 * a });
      } else hand.hide();
      sec.dataset.tone = e > 0.75 ? "yellow" : "dark";
      return on ? u < 1.6 : u > 0;
    },
  };
}

function wallScene(sec) {
  const wc = $("wc");
  const pin = sec.querySelector(".pin");
  const tag = $("wallTag");
  const car = $("wcar");
  const vows = $("vows");
  const C = V.small ? 7 : 13;
  const R = V.small ? 6 : 5;
  const pages = [];
  for (let r = 0; r < R; r += 1) {
    for (let c = 0; c < C; c += 1) {
      const p = el("i");
      wc.append(p);
      const n = Math.sin((r * 31 + c) * 127.1 + 311.7) * 43758.5453;
      pages.push({ p, k: (c * 7 + r * 5 + ((c * r) % 3)) % 24, x: (c - (C - 1) / 2) * 352, y: (r - (R - 1) / 2) * 486, h: n - Math.floor(n) });
    }
  }
  near(sec, () => pages.forEach((q) => (q.p.style.backgroundImage = `url(figs/pages/${String(q.k).padStart(2, "0")}.webp)`)));
  const l = all("li", vows).flatMap((li) => [...li.childNodes].flatMap((n) => {
    const s = n.nodeType === 3 ? el("span") : n;
    if (n.nodeType === 3) {
      s.textContent = n.textContent;
      n.replaceWith(s);
    }
    return letters(s);
  }));
  let m = null;
  const measure = () => {
    const p = pin.getBoundingClientRect();
    m = l.map((e) => {
      const r = e.getBoundingClientRect();
      return [r.left - p.left, r.right - p.left, r.top - p.top, r.height];
    });
  };
  return {
    measure,
    rest: 3.5,
    run(s) {
      if (!m) measure();
      const { w: W, h: H } = V;
      const back = E.cio(seg(s, -0.7, 1.15));
      const cs = V.small ? 0.62 : 1;
      const col = seg(s, 1.55, 2.3);
      wc.style.display = col >= 1 ? "none" : "";
      if (col < 1) {
        pin.style.perspective = "1500px";
        wc.style.transform = `scale(${cs}) translateZ(${mix(500, -1500, back) + 260 * s}px) rotateX(${mix(2, 14, back)}deg) rotateY(${mix(14, -26, back) + 9 * s}deg) rotate(${mix(0, -5, back)}deg)`;
        for (const q of pages) {
          const d = Math.hypot(q.x, q.y) / 2600;
          const k = E.cubi(clamp((col - d * 0.35 - q.h * 0.12) / 0.5));
          const f = 1 - k;
          q.p.style.transform = `translate3d(${q.x * f}px,${q.y * f}px,${(q.h - 0.5) * 160 * (1 - back) + Math.sin(s * 2 + q.h * tau) * 14 + k * 400}px) scale(${mix(1, 0.05, k)},${mix(1, 0.6, k)})`;
          q.p.style.visibility = k >= 1 ? "hidden" : "";
        }
      }
      const dark = E.soft(seg(s, 1.8, 2.3));
      pin.style.background = `rgb(${mix(20, 7, dark)},${mix(27, 10, dark)},${mix(82, 28, dark)})`;
      const out = E.cubi(seg(s, 1.42, 1.66));
      const into = spring(clamp((s + 0.35) / 0.9), 1.6, 0.7);
      tag.style.transform = `translateY(${out * 60}vh) translateX(${(1 - clamp(into)) * -60}vw)`;
      const N = l.length;
      const n = Math.round(seg(s, 2.42, 3.42) * N);
      l.forEach((e, i) => e.classList.toggle("on", i < n));
      const on = s > 2.12;
      car.style.display = on ? "block" : "none";
      if (on) {
        const a = E.out(seg(s, 2.12, 2.24));
        const mv = E.cio(seg(s, 2.24, 2.42));
        const q = n ? m[n - 1] : [m[0][0] - 8, m[0][0] - 8, m[0][2], m[0][3]];
        const f = m[0][3];
        const cw = Math.max(4, f * 0.045);
        const ch = f * 0.86;
        const x = mix(W / 2, q[1] + f * 0.05, mv);
        const y = mix(H / 2 - ch / 2, q[2] + f * 0.1, mv);
        car.style.width = `${cw}px`;
        car.style.height = `${ch * a}px`;
        car.style.transform = `translate(${x}px,${y + (ch * (1 - a)) / 2}px)`;
        car.style.animationPlayState = n > 0 && n < N ? "paused" : "";
      }
      return false;
    },
  };
}

function installSection() {
  const tabs = all('[role="tab"]', $("osTabs"));
  const slide = slider($("osTabs"), () => tabs.find((t) => t.getAttribute("aria-selected") === "true"));
  let now = 0;
  const pick = (id, focus) => {
    const next = tabs.findIndex((t) => t.id === `t-${id}`);
    const side = Math.sign(next - now);
    now = next;
    for (const t of tabs) {
      const on = t.id === `t-${id}`;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
      const p = $(t.getAttribute("aria-controls"));
      const fresh = on && p.hidden;
      p.hidden = !on;
      if (fresh && !still) {
        p.animate([{ transform: `translateX(${side * 70}px) rotate(${side * 0.8}deg)`, opacity: 0 }, { transform: "none", opacity: 1 }], { duration: 620, easing: "cubic-bezier(.16,1,.3,1)" });
        [...p.children].flatMap((c) => [...c.children]).forEach((c, i) => c.animate([{ transform: `translate(${side * 40}px,14px)`, opacity: 0 }, { transform: "none", opacity: 1 }], { duration: 640, delay: 70 + i * 55, easing: "cubic-bezier(.16,1,.3,1)", fill: "backwards" }));
      }
      if (on && focus) t.focus();
    }
    slide();
  };
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => pick(t.id.slice(2)));
    t.addEventListener("keydown", (e) => {
      const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (d) pick(tabs[(i + d + tabs.length) % tabs.length].id.slice(2), true);
    });
  });
  all("[data-os]").forEach((a) => a.addEventListener("click", () => pick(a.dataset.os)));
  const ua = navigator.userAgent;
  const touch = navigator.maxTouchPoints > 1;
  const os = /Android|iPhone|iPad|iPod/.test(ua) || (/Mac/.test(ua) && touch) ? "browser" : /Mac/.test(ua) ? "mac" : /Linux|CrOS/.test(ua) ? "linux" : "windows";
  pick(os);
  if (os !== "windows") {
    const main = $("ctaMain");
    const alt = $("ctaAlt");
    main.href = "app/";
    main.innerHTML = "<span>Open Manicule</span>";
    alt.querySelector("span").textContent = os === "browser" ? "Get it on a computer" : `Install on ${os === "mac" ? "Mac" : "Linux"}`;
    alt.href = "#install";
    if (os === "browser") alt.addEventListener("click", () => pick("windows"));
  }
  all(".copy").forEach((b) => b.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(b.dataset.copy);
      b.innerHTML = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="m4 10.5 4.2 4.2L16 6"/></svg><span>Copied</span>';
      b.classList.add("ok");
      setTimeout(() => {
        b.textContent = "Copy";
        b.classList.remove("ok");
      }, 1800);
    } catch {
      getSelection().selectAllChildren(b.previousElementSibling);
    }
  }));
}

function filmBox() {
  const d = $("film");
  const v = $("filmVideo");
  const spot = () => {
    const a = $("watch").getBoundingClientRect();
    const b = d.getBoundingClientRect();
    return `translate(${a.left + a.width / 2 - b.left - b.width / 2}px,${a.top + a.height / 2 - b.top - b.height / 2}px) scale(.08)`;
  };
  const shut = () => {
    if (!d.open || d.classList.contains("shut")) return;
    if (still) {
      d.close();
      return;
    }
    v.pause();
    d.classList.add("shut");
    d.animate([{ transform: "none", opacity: 1 }, { transform: spot(), opacity: 0 }], { duration: 260, easing: "cubic-bezier(.6,0,.9,.5)", fill: "forwards" }).finished.then((a) => {
      d.close();
      d.classList.remove("shut");
      a.cancel();
    });
  };
  $("watch").addEventListener("click", () => {
    if (!v.src) v.src = V.small ? "media/film-lite.mp4" : "media/film-hq.mp4";
    d.showModal();
    if (!still) d.animate([{ transform: spot(), opacity: 0 }, { opacity: 1, offset: 0.3 }, { transform: "none", opacity: 1 }], { duration: 620, easing: "cubic-bezier(.2,1.1,.3,1)" });
    v.play().catch(() => {});
  });
  $("filmX").addEventListener("click", shut);
  d.addEventListener("click", (e) => e.target === d && shut());
  d.addEventListener("cancel", (e) => {
    if (still) return;
    e.preventDefault();
    shut();
  });
  d.addEventListener("close", () => v.pause());
  v.addEventListener("playing", () => d.open || v.pause());
}

function fresh() {
  const build = document.documentElement.dataset.build;
  if (!build) return;
  let checked = 0;
  let next = "";
  const tried = () => {
    try {
      const [name, at] = (sessionStorage.getItem("fresh") || "").split(":");
      return name === next && Date.now() - Number(at) < 120000;
    } catch {
      return true;
    }
  };
  const turn = async () => {
    if (!next || $("film").open || tried()) return;
    sessionStorage.setItem("fresh", `${next}:${Date.now()}`);
    await fetch(location.pathname, { cache: "reload" }).catch(() => {});
    location.reload();
  };
  const look = async () => {
    if (Date.now() - checked < 30000) return;
    checked = Date.now();
    try {
      const reply = await fetch(`build.json?${checked}`, { cache: "no-store" });
      const now = reply.ok ? (await reply.json()).build : "";
      if (!now || now === build) return;
      next = now;
      turn();
    } catch {}
  };
  look();
  document.addEventListener("visibilitychange", () => document.visibilityState === "visible" && look());
  addEventListener("pageshow", (e) => e.persisted && look());
  $("film").addEventListener("close", turn);
}

function questions() {
  const list = all(".q");
  const runs = new Map();
  const fold = (d, open) => {
    if (d.open === open && !d.classList.contains("shut")) return;
    const from = d.offsetHeight;
    if (runs.has(d)) runs.get(d).cancel();
    const head = d.querySelector("summary");
    const body = d.querySelector(".a");
    d.open = true;
    d.classList.toggle("shut", !open);
    const line = d.offsetHeight - d.clientHeight;
    const to = head.offsetHeight + line + (open ? body.offsetHeight : 0);
    d.style.overflow = "clip";
    const run = d.animate([{ height: `${from}px` }, { height: `${to}px` }], { duration: open ? 520 : 380, easing: "cubic-bezier(.22,1,.36,1)" });
    if (open) body.animate([{ transform: "translateY(-22px)", opacity: 0 }, { transform: "none", opacity: 1 }], { duration: 560, delay: 60, easing: "cubic-bezier(.16,1,.3,1)", fill: "backwards" });
    else body.animate([{ opacity: 1 }, { transform: "translateY(-14px)", opacity: 0 }], { duration: 240, easing: "ease-out", fill: "forwards" }).finished.then((a) => run.finished.then(() => a.cancel(), () => a.cancel()));
    runs.set(d, run);
    run.finished.then(() => {
      runs.delete(d);
      d.style.overflow = "";
      if (!open) d.open = false;
      d.classList.remove("shut");
    }, () => {});
  };
  list.forEach((d) => d.querySelector("summary").addEventListener("click", (e) => {
    if (still) return;
    e.preventDefault();
    const open = !d.open || d.classList.contains("shut");
    list.forEach((o) => o !== d && o.open && fold(o, false));
    fold(d, open);
  }));
}

function entrances() {
  if (still) return;
  const words = (node, n = 0) => {
    for (const c of [...node.childNodes]) {
      if (c.nodeType === 1) n = words(c, n);
      else {
        const bits = c.textContent.split(/(\s+)/).filter(Boolean).map((t) => {
          if (!t.trim()) return t;
          const w = el("span", "wd-t");
          w.textContent = t;
          w.style.setProperty("--i", n);
          n += 1;
          return w;
        });
        c.replaceWith(...bits);
      }
    }
    return n;
  };
  all(".boring .t, .proof .t, .install .t, .faq .t").forEach((t) => {
    words(t);
    t.classList.add("off");
    once(t, 0.4, () => t.classList.remove("off"));
  });
  const rise = (list, step = 0.09) => list.forEach((e, i) => {
    e.classList.add("pend");
    e.style.setProperty("--rd", `${(i * step).toFixed(2)}s`);
    once(e, 0.12, () => {
      e.classList.remove("pend");
      e.classList.add("in");
    });
  });
  rise(all(".cards .card"), 0.14);
  rise([$("replay"), $("osTabs"), document.querySelector(".os-panels")], 0);
  rise(all(".q"), 0.07);
  rise(all(".end .btn"), 0.1);
}

function endSection() {
  const t = new Title($("endLine"), null, $("endHands"), null);
  if (still) return;
  once($("endLine"), 0.7, () => play(3.6, (q) => t.draw(q)));
  t.draw(0);
  ends.push(() => t.t >= 3.6 && t.draw(9));
}

const ends = [];
const SCENES = { open: openScene, figs: figsScene, think: thinkScene, wall: wallScene };
const scenes = all("[data-scene]").map((sec) => ({ sec, ...SCENES[sec.dataset.scene](sec) }));
const toned = all("[data-tone]").filter((e) => e.tagName === "SECTION");
const nav = $("nav");
const links = all("#nav nav a");
const PART = { live: "#live", figures: "#live", install: "#install", faq: "#faq" };
let part = "";
let navY = scrollY;

const layout = () => {
  V.w = root.clientWidth;
  V.h = $("top").querySelector(".pin").offsetHeight;
  V.small = V.w <= 900;
  for (const c of scenes) {
    c.top = c.sec.offsetTop;
    c.len = c.sec.offsetHeight;
    if (c.measure) c.measure();
  }
  ends.forEach((f) => f());
  wake();
};

const navTone = () => {
  const line = scrollY + 34;
  const s = toned.findLast((e) => e.offsetTop <= line) || toned[0];
  const tone = s.id === "install" ? "yellow" : s.dataset.tone;
  if (nav.dataset.tone !== tone) nav.dataset.tone = tone;
  const mid = scrollY + V.h * 0.5;
  const spot = (toned.findLast((e) => e.offsetTop <= mid) || toned[0]).id;
  const here = PART[spot] || "";
  if (here !== part) {
    part = here;
    links.forEach((a) => (a.hash === here ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current")));
  }
};

function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000);
  last = now;
  const y = scrollY;
  ys += (y - ys) * (1 - Math.exp(-dt * 16));
  if (Math.abs(y - ys) < 0.3 || Math.abs(y - ys) > V.h * 4) ys = y;
  let busy = ys !== y;
  for (const c of scenes) {
    const s = (ys - c.top) / V.h;
    const on = ys + V.h * 1.2 > c.top && ys < c.top + c.len + V.h * 0.2;
    if (!on && !c.was) continue;
    c.was = on;
    if (c.run(still ? c.rest : Math.min(s, c.len / V.h - 1), dt)) busy = true;
  }
  for (const j of [...jobs]) j(dt);
  navTone();
  raf = busy || jobs.size || now < until ? requestAnimationFrame(frame) : 0;
}

addEventListener("scroll", () => {
  const y = scrollY;
  if (Math.abs(y - navY) > 6) {
    nav.classList.toggle("up", y > navY && y > 80);
    nav.classList.toggle("solid", y > 80);
    navY = y;
  }
  wake();
}, { passive: true });
addEventListener("resize", layout);
document.addEventListener("visibilitychange", () => !document.hidden && wake());

liveSection();
boringSection();
proofSection();
installSection();
filmBox();
questions();
fresh();
entrances();
endSection();
document.fonts.ready.then(layout);
layout();
