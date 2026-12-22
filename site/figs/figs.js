import { E, clamp, mix, seg, spring } from "../ease.js";

const NS = "http://www.w3.org/2000/svg";
const INK = "#141b52";
const YEL = "#ffe14d";

export const FIGURES = [
  { id: "drink", name: "Charts", bg: "#e2382e", span: 1, at: [1150, 540, 1640] },
  { id: "ptable", name: "Chemistry", bg: "#5b3fd0", span: 1, at: [960, 520, 1720] },
  { id: "cairo", name: "Maps", bg: "#8ccbe8", span: 1, at: [960, 560, 1100] },
  { id: "polar", name: "Maths", bg: "#ff8a00", span: 1, at: [1010, 540, 1240] },
  { id: "scale", name: "Music", bg: "#0f6fd6", span: 1, at: [960, 480, 1500] },
  { id: "code", name: "Code", bg: "#141b52", span: 0.75, at: [960, 560, 1500] },
  { id: "arabic", name: "العربية", bg: "#0f9a94", span: 0.75, at: [1160, 540, 1160] },
  { id: "parl", name: "Politics", bg: "#1f8a5b", span: 0.5, at: [1130, 520, 1540] },
];

const VIEW = { drink: 1500, ptable: 1640, polar: 1130, scale: 1760, code: 1500, arabic: 1040, parl: 1420 };

const place = (e, x, y, s = 1) => {
  e.style.transform = `translate(${x}px,${y}px) scale(${s})`;
};

const push = (u, L, a = 0.05) => (1 + (a * u) / L) * mix(0.94, 1, E.out(clamp(u / 0.3)));

class Fig {
  constructor(name) {
    this.name = name;
    this.w = VIEW[name];
  }

  async load(host) {
    const text = (await (await fetch(new URL(`${this.name}.svg`, import.meta.url))).text())
      .replace(/\bid="([^"]+)"/g, `id="${this.name}_$1"`)
      .replace(/(xlink:href|href)="#([^"]+)"/g, `$1="#${this.name}_$2"`);
    const d = document.createElement("div");
    d.className = "fig";
    d.innerHTML = text;
    const s = d.querySelector("svg");
    const [, , w, h] = s.getAttribute("viewBox").split(" ").map(Number);
    this.h = (this.w * h) / w;
    s.setAttribute("width", this.w);
    s.setAttribute("height", this.h);
    s.setAttribute("aria-hidden", "true");
    host.append(d);
    this.d = d;
    this.s = s;
    this.g = [];
    this.e = [];
    for (const g of s.querySelectorAll("g[data-i]")) {
      const i = Number(g.dataset.i);
      this.g[i] = g;
      this.e[i] = g.firstElementChild;
      g.style.transformBox = "fill-box";
      g.style.transformOrigin = "50% 50%";
    }
  }

  each(a, b, fn) {
    for (let i = a; i <= b; i += 1) if (this.g[i]) fn(this.g[i], i, this.e[i]);
  }

  dash(i) {
    this.e[i].setAttribute("pathLength", "1");
    this.e[i].style.strokeDasharray = "1 1";
  }

  draw(i, k) {
    this.e[i].style.strokeDashoffset = 1 - k;
    this.g[i].style.opacity = k > 0.002 ? 1 : 0;
  }
}

const ACTS = {
  drink: {
    play(f, u) {
      const z = 1 + 0.04 * u;
      place(f.d, 960 - 558 * z, 540 - 512 * z, z);
      [571, 572, 573].forEach((i, j) => {
        const k = mix(0.02, 1, spring(u - 0.05 - j * 0.09, 2.6, 0.46));
        f.g[i].style.transformOrigin = "50% 100%";
        f.g[i].style.transform = `scaleX(${1 + (1 - clamp(k)) * 0.1}) scaleY(${Math.max(0.01, k)})`;
      });
    },
  },
  ptable: {
    ready(f) {
      const cells = [];
      let cur = null;
      f.each(47, 1523, (g, i, e) => {
        if (e.tagName === "path") {
          const b = g.getBBox();
          if (b.width > 20 && b.width < 30 && e.getAttribute("fill") !== "none") {
            cur = { p: [b.x + b.width / 2, b.y + b.height / 2], g: [] };
            cells.push(cur);
          } else if (b.width >= 30 || b.width < 12) cur = null;
        }
        if (cur) cur.g.push(g);
      });
      const far = (c) => Math.hypot(c.p[0] - 270, c.p[1] - 222);
      for (const c of cells) {
        c.G = document.createElementNS(NS, "g");
        c.g[0].before(c.G);
        c.G.append(...c.g);
        c.G.style.transformBox = "fill-box";
        c.G.style.transformOrigin = "50% 50%";
      }
      f.cells = cells;
      f.fe = cells.reduce((a, c) => (far(c) < far(a) ? c : a));
      for (const c of cells) c.d = Math.hypot(c.p[0] - f.fe.p[0], c.p[1] - f.fe.p[1]);
      f.fe.G.parentNode.append(f.fe.G);
      const held = new Set(cells.flatMap((c) => c.g));
      f.rest = f.g.filter((g, i) => i >= 14 && !held.has(g));
    },
    play(f, u, L) {
      const z = push(u, L);
      place(f.d, 960 - (f.w / 2) * z, 516 - (f.h / 2) * z, z);
      f.rest.forEach((g) => (g.style.opacity = u > 0.3 ? 1 : 0));
      for (const c of f.cells) {
        const q = u - c.d / 980;
        const k = spring(q, 3.4, 0.5);
        if (c === f.fe) {
          const l = E.cio(seg(u, 0.5, 0.76));
          c.G.style.transform = `translate(${l * (304 - c.p[0])}px,${l * (238 - c.p[1])}px) rotate(${-5 * l}deg) scale(${mix(spring(u + 0.03, 3.4, 0.5), 6.1, l)})`;
          continue;
        }
        c.G.style.opacity = q > 0 ? 1 : 0;
        c.G.style.transform = `translateY(${(1 - E.out(clamp(q / 0.3))) * -40}px) rotate(${(1 - k) * 24}deg) scale(${Math.max(0, k)})`;
      }
    },
  },
  polar: {
    ready(f) {
      for (const i of [84, 85]) {
        f.dash(i);
        f.e[i].setAttribute("stroke-linecap", "butt");
      }
      f.pen = document.createElementNS(NS, "circle");
      for (const [k, v] of [["r", 4.2], ["fill", YEL], ["stroke", INK], ["stroke-width", 1.6]]) f.pen.setAttribute(k, v);
      f.s.append(f.pen);
      const e = f.e[85];
      const m = f.s.getScreenCTM().inverse().multiply(e.getScreenCTM());
      const n = e.getTotalLength();
      f.trail = Array.from({ length: 181 }, (_, i) => {
        const p = e.getPointAtLength((n * i) / 180);
        const q = new DOMPoint(p.x, p.y).matrixTransform(m);
        return [q.x, q.y];
      });
    },
    play(f, u, L) {
      const z = push(u, L, 0.09);
      place(f.d, 1010 - (f.w / 2) * z, 540 - (f.h / 2) * z, z);
      const k1 = E.cio(seg(u, 0.02, 0.62));
      const k2 = E.cio(seg(u, 0.16, 0.95));
      f.draw(84, k1);
      f.draw(85, k2);
      const g = E.out(clamp(u / 0.35));
      f.each(10, 83, (c) => {
        c.style.transformBox = "view-box";
        c.style.transformOrigin = "297px 240px";
        c.style.transform = `scale(${mix(0.55, 1, g)}) rotate(${(1 - g) * -30}deg)`;
      });
      const at = k2 * 180;
      const a = f.trail[Math.floor(at)];
      const b = f.trail[Math.min(180, Math.floor(at) + 1)];
      f.pen.setAttribute("cx", mix(a[0], b[0], at % 1));
      f.pen.setAttribute("cy", mix(a[1], b[1], at % 1));
      f.pen.style.opacity = k2 > 0.01 ? 1 : 0;
    },
  },
  scale: {
    play(f, u, L, tight) {
      const z = push(u, L, 0.03) * 1.55;
      const pan = tight ? mix(230, 1690 - f.w * 1.6, E.soft(clamp((u - 0.08) / 0.95))) : mix(110, 1860 - f.w * 1.6, E.soft(clamp((u - 0.08) / 0.95)));
      place(f.d, pan, 440 - (f.h / 2) * z, z);
      f.each(236, 240, (g, i) => {
        g.style.transformOrigin = "0 50%";
        g.style.transform = `scale(${E.out(clamp((u - (i - 236) * 0.02) / 0.34))},1.25)`;
      });
      [241, 242, 243].forEach((i, j) => {
        const k = spring(u - 0.02 - j * 0.03, 3.4, 0.5);
        f.g[i].style.transform = `scale(${k}) rotate(${(1 - k) * -40}deg)`;
      });
      [262, 263].forEach((i) => (f.g[i].style.opacity = u > 0.3 ? 1 : 0));
      [[244, 245], [246, 247], [248, 249, 250], [251, 252], [253, 254], [255, 256], [257, 258, 259], [260, 261]].forEach((notes, j) => {
        const w = u - 0.04 - j * 0.125;
        const lit = E.cubo(clamp(1 - w / 0.26));
        notes.forEach((i, m) => {
          f.g[i].style.opacity = w > 0 ? 1 : 0;
          f.e[i].setAttribute("fill", w < 0.24 ? YEL : "#fff");
          f.g[i].style.transform = m === 0 ? `translateY(${(1 - E.out(clamp(w / 0.16))) * -46}px) scale(${1 + 0.9 * lit * clamp(w * 40)})` : `translateY(${(1 - spring(w, 4, 0.42)) * 10}px)`;
        });
      });
    },
  },
  code: {
    ready(f) {
      f.t = [];
      f.each(85, 697, (g, i, e) => {
        if (e.tagName !== "use") return;
        const b = g.getBBox();
        if (b.y < 362 && b.x > 98) f.t.push(i);
      });
    },
    play(f, u, L) {
      const z = push(u, L, 0.05) * 1.24;
      place(f.d, 170, mix(70, -160, E.soft(clamp((u - 0.15) / 0.6))), z);
      [77, 78, 79, 80].forEach((i, j) => {
        f.g[i].style.transformOrigin = "0 50%";
        f.g[i].style.transform = `scaleX(${E.out(clamp((u - [0.12, 0.3, 0.33, 0.36][j]) / 0.16))})`;
      });
      const n = Math.floor(f.t.length * clamp((u - 0.03) / (L - 0.1)));
      f.t.forEach((i, j) => (f.g[i].style.opacity = j < n ? 1 : 0));
    },
  },
  arabic: {
    ready(f) {
      f.marks = [138, 139, 140, 141, 142, 143, 144];
      const inv = f.s.getScreenCTM().inverse();
      const ends = f.marks.map((i) => {
        const e = f.e[i];
        const m = inv.multiply(e.getScreenCTM());
        const n = e.getTotalLength();
        f.dash(i);
        return [0, n].map((at) => {
          const p = e.getPointAtLength(at);
          const q = new DOMPoint(p.x, p.y).matrixTransform(m);
          return [q.x, q.y];
        });
      });
      f.lets = [];
      f.each(145, 244, (g, i) => {
        const b = g.getBBox();
        if (!b.width) return;
        const p = [b.x + b.width / 2, b.y + b.height / 2];
        const w = ends.findIndex(([a, c]) => {
          const n = (c[0] - a[0]) ** 2 + (c[1] - a[1]) ** 2;
          const u = clamp(((p[0] - a[0]) * (c[0] - a[0]) + (p[1] - a[1]) * (c[1] - a[1])) / n);
          return Math.hypot(p[0] - mix(a[0], c[0], u), p[1] - mix(a[1], c[1], u)) < 7;
        });
        const [a, c] = ends[Math.max(0, w)];
        f.lets.push({ i, p, w, u: w < 0 ? 0 : Math.hypot(p[0] - a[0], p[1] - a[1]) / Math.hypot(c[0] - a[0], c[1] - a[1]) });
      });
    },
    play(f, u, L) {
      const z = push(u, L);
      place(f.d, 1160 - (f.w / 2) * z, 540 - (f.h / 2) * z, z);
      const order = [142, 144, 141, 138, 139, 140, 143];
      const done = f.marks.map((i) => {
        const o = order.indexOf(i);
        const k = E.cio(seg(u, 0.2 + o * 0.065, 0.42 + o * 0.065));
        f.g[i].style.opacity = k > 0.01 ? 1 : 0;
        f.e[i].style.strokeDasharray = `${k} 2`;
        return k;
      });
      for (const l of f.lets) {
        const d = ((426 - l.p[0]) / 256) * 0.16 + ((l.p[1] - 210) / 256) * 0.12;
        f.g[l.i].style.opacity = u > d ? 1 : 0;
        f.g[l.i].style.transform = `scale(${spring(u - d, 3.8, 0.55)})`;
        f.e[l.i].setAttribute("fill", l.w >= 0 && done[l.w] > 0.02 && done[l.w] >= l.u - 0.02 ? INK : "#fff");
      }
    },
  },
  parl: {
    ready(f) {
      f.dots = [];
      f.each(432, 919, (g, i, e) => {
        if (e.tagName !== "path") return;
        const b = g.getBBox();
        const p = [b.x + b.width / 2, b.y + b.height / 2];
        f.dots.push({ g, p, a: Math.atan2(670 - p[1], p[0] - 297.9), r: Math.hypot(p[0] - 297.9, p[1] - 670) });
      });
    },
    play(f, u, L) {
      const z = push(u, L, 0.08);
      place(f.d, 1130 - (f.w / 2) * z, 470 - (f.h / 2) * z, z);
      for (const d of f.dots) {
        const q = u - (Math.PI - d.a) * 0.09 - (d.r - 60) * 0.0004;
        const k = E.out(clamp(q / 0.36));
        d.g.style.opacity = q > 0 ? 1 : 0;
        d.g.style.transform = `translate(${(297.9 - d.p[0]) * (1 - k)}px,${(670 - d.p[1]) * (1 - k)}px) scale(${mix(0.3, 1, k)})`;
      }
      f.each(920, 922, (g) => {
        g.style.opacity = u > 0.12 ? 1 : 0;
        g.style.transform = `scale(${spring(u - 0.12, 3.6, 0.5)})`;
      });
    },
  },
};

const PINS = [[1682, 1379], [1550, 1024], [830, 1310]];

async function mapFigure(host) {
  host.insertAdjacentHTML("beforeend", `<div class="map"><img src="figs/cairo${innerWidth > 900 ? "" : "-s"}.webp" alt="" decoding="async"></div>${PINS.map((_, i) => `<b class="map-pin">${i + 1}</b>`).join("")}`);
  const map = host.querySelector(".map");
  const pins = [...host.querySelectorAll(".map-pin")];
  await map.querySelector("img").decode().catch(() => {});
  return (u, L) => {
    const k = E.cubo(clamp(u / 0.9));
    const fx = mix(1460, 1500, u / L);
    const fy = mix(1560, 1230, k);
    const css = `translate(960px,600px) perspective(1500px) rotateX(${mix(62, 47, k)}deg) rotate(${mix(-26, -12, u / L)}deg) scale(${mix(1.5, 1.02, k)}) translate(${-fx}px,${-fy}px)`;
    map.style.transform = css;
    const m = new DOMMatrix(css);
    PINS.forEach((p, i) => {
      const q = new DOMPoint(...p).matrixTransform(m);
      const d = 1 / q.w;
      const w = u - 0.14 - i * 0.16;
      const h = w < 0 ? 1 : 1 - E.cubi(clamp(w / 0.17));
      const b = w > 0.17 ? Math.exp(-(w - 0.17) * 11) * Math.cos((w - 0.17) * 34) : 0;
      pins[i].style.opacity = w > 0 ? 1 : 0;
      pins[i].style.transform = `translate(${q.x * d}px,${q.y * d - 60 * d - h * 900}px) scale(${1.12 * d * (1 + 0.16 * b)},${1.12 * d * (1 - 0.24 * b)})`;
    });
  };
}

export async function makeFigure(id, host) {
  if (id === "cairo") return mapFigure(host);
  const f = new Fig(id);
  await f.load(host);
  const act = ACTS[id];
  if (act.ready) act.ready(f);
  return (u, L, tight) => act.play(f, u, L, tight);
}
