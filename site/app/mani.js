const MANI_KEY = 'studio.mani';
const MANI_NS = 'http://www.w3.org/2000/svg';
const MANI_GLOVES = [['#fbfaf2', '#d3d9ec'], ['#ffffff', '#dbe0f0'], ['#ffe9a8', '#e8c96a'], ['#ffd1dc', '#e9a4b6'], ['#c9f2dd', '#94d6b5'], ['#dcd3ff', '#b4a6ea']];
const MANI_MARKERS = ['#ffe45c', '#7ee0ff', '#ff9fb3', '#b7f27a'];
const MANI_PERS = [
  { name: 'Quiet', k: 0.75, z: 0.2, amp: 0.7, time: 1.25, beat: 0 },
  { name: 'Friendly', k: 1.05, z: -0.05, amp: 1.15, time: 1, beat: 0 },
  { name: 'Dry wit', k: 0.85, z: 0.12, amp: 0.8, time: 1.12, beat: 0.28 },
];
const MANI_OFTEN = [{ label: 'Rarely', gap: 15 * 60000 }, { label: 'Sometimes', gap: 6 * 60000 }, { label: 'Often', gap: 2.5 * 60000 }];
const MANI_READS = [
  ['cite', 'Missing sources'],
  ['milestone', 'Milestones'],
  ['limit', 'Word limit'],
];
const MANI_SIZE = 70;
const MANI_UNIT = 460;
const MANI_TILT = 15;
const MANI_TIPS = { point: [464, 102], up: [254, 14] };
const MANI_REACT = { thumbs: 'thumbs', snap: 'snap', pump: 'pump', gun: 'gun', salute: 'salute', kiss: 'kiss', ok: 'ok', shrug: 'shrug', two: 'two', peace: 'two', three: 'three', think: 'think', five: 'five', idea: 'up', up: 'up', wave: 'hello', hello: 'hello', bye: 'bye', beckon: 'beckon' };
const MANI_SPARKY = ['snap', 'pump', 'gun', 'kiss', 'up', 'five', 'thumbs'];

const MANI_LINES = {
  cite: [['Source?', 'This could use a source.', 'Bold claim. Who says so?'], ['Cite this?', 'A citation here would help.', 'Readers will ask "says who?"']],
  quote: [['Who said this?', 'Who said this?', 'Nice line. Whose is it?'], ['Whose words?', 'Whose words are these?', 'Somebody said this. Who?']],
  milestone: [['{n} words.', '{n} words. Look at you go!', '{n} words. The document has noticed.'], ['{n}.', '{n} words already!', '{n} words. Not bad at all.']],
  near: [['{n} left.', '{n} words left. Nearly there!', '{n} words to the limit.']],
  over: [['{n} over.', '{n} words over the limit.', '{n} over the limit.']],
};

const MANI_QUOTE = /["\u201C\u00AB]([^"\u201C\u201D\u00AB\u00BB]{16,}?)["\u201D\u00BB]|\u2018([^\u2018]{16,}?)\u2019(?=[\s.,;:!?)]|$)/g;
const MANI_SOURCED = /\uFFFC|\[@|\([^()]*\b(\d{4}|n\.d\.)[^()]*\)|\[\d+\]/;
const MANI_CLAIM = /\b(\d+(\.\d+)?\s?%|\d{2,}|studies|research|researchers|evidence|according to|it is estimated|scientists|experts|data show|statistics|proves?|survey)\b/i;

const MANI = {
  layer: null, hand: null, flip: null, under: null, fx: null, card: null, hl: null, shadow: null, layers: {},
  H: null, t: 0, raf: 0, last: 0, tweens: [], fxs: [], shown: false, busyCount: 0, art: null, loading: null,
  chain: Promise.resolve(), gen: 0, jobGen: 0, holds: new Set(), wobbleEnd: null, waiters: [], lineBags: {}, actBags: {}, lastShow: 0, typed: 0, pauseTimer: 0, miles: {}, dismissed: new Set(), idleTimer: 0, zzz: null, sleepTimer: 0,
};

function maniPrefs() {
  const raw = localStorage.getItem(MANI_KEY) || '';
  if (MANI.prefsRaw === raw && MANI.prefs) return MANI.prefs;
  MANI.prefsRaw = raw;
  MANI.prefs = maniParse(raw);
  return MANI.prefs;
}

function maniParse(raw) {
  let saved = {};
  try {
    saved = JSON.parse(raw || '{}') || {};
  } catch (error) {
    saved = {};
  }
  const reads = Object.fromEntries(MANI_READS.map(([key]) => [key, saved.reads && key in saved.reads ? Boolean(saved.reads[key]) : true]));
  return { on: saved.on !== false, glove: saved.glove | 0, marker: saved.marker | 0, pers: Number.isInteger(saved.pers) ? saved.pers : 1, often: Number.isInteger(saved.often) ? saved.often : 1, reads };
}

function maniSave(change) {
  const next = { ...maniPrefs(), ...change };
  localStorage.setItem(MANI_KEY, JSON.stringify(next));
  maniRecolor();
  document.dispatchEvent(new CustomEvent('maniprefs', { detail: next }));
  if (!next.on && MANI.shown && !MANI.busyCount) Mani.hide();
  return next;
}

function maniReduced() {
  return matchMedia('(prefers-reduced-motion: reduce)').matches || (typeof motionCalm === 'function' && motionCalm());
}

function maniProf() {
  return MANI_PERS[Math.min(2, Math.max(0, maniPrefs().pers))];
}

function maniSpring(k, z) {
  return { x: 0, v: 0, t: 0, k0: k, z0: z };
}

function maniStepS(s, dt, kf = 1, zf = 0) {
  const w = Math.sqrt(s.k0 * kf);
  const z = Math.min(1.2, Math.max(0.15, s.z0 + zf));
  const x0 = s.x - s.t;
  const v0 = s.v;
  let x1;
  let v1;
  if (z < 0.999) {
    const wd = w * Math.sqrt(1 - z * z);
    const e = Math.exp(-z * w * dt);
    const c2 = (v0 + z * w * x0) / wd;
    const cos = Math.cos(wd * dt);
    const sin = Math.sin(wd * dt);
    x1 = e * (x0 * cos + c2 * sin);
    v1 = e * (-z * w * (x0 * cos + c2 * sin) + wd * (-x0 * sin + c2 * cos));
  } else if (z <= 1.001) {
    const e = Math.exp(-w * dt);
    const b = v0 + w * x0;
    x1 = (x0 + b * dt) * e;
    v1 = (v0 - w * b * dt) * e;
  } else {
    const root = Math.sqrt(z * z - 1);
    const r1 = -w * (z - root);
    const r2 = -w * (z + root);
    const b = (v0 - r1 * x0) / (r2 - r1);
    const a = x0 - b;
    x1 = a * Math.exp(r1 * dt) + b * Math.exp(r2 * dt);
    v1 = a * r1 * Math.exp(r1 * dt) + b * r2 * Math.exp(r2 * dt);
  }
  s.x = s.t + x1;
  s.v = v1;
}

function maniClamp(v, a = 0, b = 1) {
  return Math.min(b, Math.max(a, v));
}

function maniEase(t) {
  return t * t * t * (t * (t * 6 - 15) + 10);
}

function maniEl(name, attrs, parent) {
  const node = document.createElementNS(MANI_NS, name);
  for (const key in attrs) node.setAttribute(key, attrs[key]);
  if (parent) parent.append(node);
  return node;
}

function maniLoad() {
  if (MANI.art) return Promise.resolve(MANI.art);
  if (window.MANI_ART) {
    MANI.art = window.MANI_ART;
    return Promise.resolve(MANI.art);
  }
  if (!MANI.loading) {
    MANI.loading = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = 'mani/poses.js';
      script.onload = () => {
        MANI.art = window.MANI_ART || null;
        if (MANI.art) resolve(MANI.art);
        else reject(new Error('no art'));
      };
      script.onerror = () => {
        MANI.loading = null;
        reject(new Error('no art'));
      };
      document.head.append(script);
    });
  }
  return MANI.loading;
}

function maniKind(fill) {
  const match = /#([0-9a-f]{6})/i.exec(fill || '');
  if (!match) return null;
  const n = parseInt(match[1], 16);
  const r = n >> 16;
  const g = (n >> 8) & 255;
  const b = n & 255;
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  if (r > 215 && g > 195 && b < 150) return 'mark';
  if (max > 235 && max - min < 28) return 'glove';
  if (b > r && max > 170 && max - min < 70 && r > 150) return 'shade';
  return null;
}

function maniPoseSvg(name, size = MANI_SIZE) {
  const art = MANI.art[name];
  const svg = maniEl('svg', { class: 'mani-pose', viewBox: `0 0 ${art.w} ${art.h}`, 'aria-hidden': 'true' });
  const scale = size / MANI_UNIT;
  svg.setAttribute('width', (art.w * scale).toFixed(1));
  svg.setAttribute('height', (art.h * scale).toFixed(1));
  svg.style.left = `${(-art.cx * scale).toFixed(1)}px`;
  svg.style.top = `${(-art.cy * scale).toFixed(1)}px`;
  svg.innerHTML = art.body;
  svg.maniParts = [...svg.querySelectorAll('path')].map((path) => ({ el: path, kind: maniKind(path.getAttribute('fill')) })).filter((part) => part.kind);
  svg.maniScale = scale;
  return svg;
}

function maniPaint(svg, prefs = maniPrefs()) {
  const [glove, shade] = MANI_GLOVES[prefs.glove] || MANI_GLOVES[0];
  const marker = MANI_MARKERS[prefs.marker] || MANI_MARKERS[0];
  for (const part of svg.maniParts || []) part.el.setAttribute('fill', part.kind === 'glove' ? glove : part.kind === 'shade' ? shade : marker);
}

function maniRecolor() {
  const prefs = maniPrefs();
  Object.values(MANI.layers).forEach((svg) => maniPaint(svg, prefs));
  if (MANI.layer) MANI.layer.style.setProperty('--mani-hl', MANI_MARKERS[prefs.marker] || MANI_MARKERS[0]);
}

function maniBuild() {
  if (MANI.layer) return;
  const layer = document.createElement('div');
  layer.id = 'mani-layer';
  layer.setAttribute('aria-live', 'polite');
  const under = maniEl('svg', { class: 'mani-under' });
  const fx = maniEl('svg', { class: 'mani-fx' });
  const hand = document.createElement('div');
  hand.className = 'mani-hand';
  const flip = document.createElement('div');
  flip.className = 'mani-flip';
  hand.append(flip);
  const card = document.createElement('div');
  card.className = 'mani-card';
  card.hidden = true;
  layer.append(under, hand, fx, card);
  document.body.append(layer);
  MANI.shadow = maniEl('ellipse', { class: 'mani-shadow' }, under);
  MANI.hl = maniEl('path', { class: 'mani-hl' }, under);
  Object.assign(MANI, { layer, under, fx, hand, flip, card });
  MANI.zz = [1, 2, 3].map(() => {
    const z = document.createElement('i');
    z.className = 'mani-z';
    z.textContent = 'z';
    layer.append(z);
    return z;
  });
  for (const name of Object.keys(MANI.art)) {
    const svg = maniPoseSvg(name);
    svg.style.display = 'none';
    flip.append(svg);
    MANI.layers[name] = svg;
  }
  MANI.H = { x: maniSpring(160, 0.72), y: maniSpring(160, 0.72), r: maniSpring(170, 0.6), sq: maniSpring(380, 0.3), sc: maniSpring(220, 0.65), pose: 'point', side: 1, cardS: maniSpring(260, 0.62) };
  MANI.H.sq.x = MANI.H.sq.t = 1;
  MANI.H.sc.x = MANI.H.sc.t = 1;
  maniRecolor();
}

async function maniReady() {
  await maniLoad();
  maniBuild();
  return MANI;
}

function maniPose(name) {
  const H = MANI.H;
  if (!MANI.layers[name] || name === H.pose) return;
  MANI.turn = null;
  H.pose = name;
  if (!maniReduced()) H.sq.v -= 0.8 * maniProf().amp;
  maniKick();
}

function maniTurn(pose, side) {
  const H = MANI.H;
  if (!MANI.layers[pose]) return;
  const now = MANI.turn || H;
  if (now.pose === pose && now.side === side) return;
  if (maniReduced()) {
    MANI.turn = null;
    H.pose = pose;
    H.side = side;
  } else MANI.turn = { t0: MANI.t, pose, side };
  maniKick();
}

function maniTurned() {
  const turn = MANI.turn;
  const k = (MANI.t - turn.t0) / 0.24;
  if (k >= 0.5) Object.assign(MANI.H, { pose: turn.pose, side: turn.side });
  if (k >= 1) MANI.turn = null;
}

function maniSquash(a) {
  if (!maniReduced()) MANI.H.sq.v -= Math.min(a, 9) * 0.25 * maniProf().amp;
  maniKick();
}

function maniPlace(x, y, r, snap) {
  const H = MANI.H;
  H.x.t = x;
  H.y.t = y;
  if (r !== undefined) H.r.t = r;
  if (snap) {
    H.x.x = x;
    H.y.x = y;
    H.x.v = H.y.v = 0;
    if (r !== undefined) {
      H.r.x = r;
      H.r.v = 0;
    }
  }
}

function maniTip(pose = 'point') {
  const svg = MANI.layers[pose];
  const art = MANI.art[pose];
  const tip = MANI_TIPS[pose];
  return [(tip[0] - art.cx) * svg.maniScale, (tip[1] - art.cy) * svg.maniScale];
}

function maniStale() {
  return MANI.jobGen < MANI.gen;
}

function maniWait(ms) {
  if (maniStale()) return Promise.resolve();
  return new Promise((resolve) => {
    const hold = { resolve, timer: 0 };
    hold.timer = setTimeout(() => {
      MANI.holds.delete(hold);
      resolve();
    }, ms);
    MANI.holds.add(hold);
  });
}

function maniCut() {
  MANI.gen += 1;
  for (const hold of MANI.holds) {
    clearTimeout(hold.timer);
    hold.resolve();
  }
  MANI.holds.clear();
  MANI.tweens.forEach((tween) => tween.resolve());
  MANI.tweens = [];
  if (MANI.wobbleEnd) MANI.wobbleEnd();
}

function maniMove(x, y, { dur = 0.7, arc = 30, rot, pose, quick } = {}) {
  const H = MANI.H;
  if (maniStale()) return Promise.resolve();
  if (pose) maniPose(pose);
  const P = maniProf();
  const time = maniReduced() ? 0.12 : quick ? maniClamp(dur * P.time, 0.35, 0.5) : dur * P.time;
  return new Promise((resolve) => {
    MANI.tweens = MANI.tweens.filter((tween) => {
      tween.resolve();
      return false;
    });
    MANI.tweens.push({ from: [H.x.t, H.y.t], to: [x, y], r0: H.r.t, r1: rot === undefined ? H.r.t : maniClamp(rot, -MANI_TILT, MANI_TILT), t0: MANI.t, dur: time, arc: maniReduced() ? 0 : arc * P.amp, resolve });
    maniKick();
  });
}

function maniTween(tween) {
  const k = maniClamp((MANI.t - tween.t0) / Math.max(0.001, tween.dur));
  const e = maniEase(k);
  const pull = maniReduced() ? 0 : Math.pow(Math.sin(Math.PI * maniClamp(k / 0.35)), 2) * (k < 0.35 ? 1 : 0) * 0.08 * maniProf().amp;
  const m = e - pull;
  maniPlace(tween.from[0] + (tween.to[0] - tween.from[0]) * m, tween.from[1] + (tween.to[1] - tween.from[1]) * m - Math.sin(Math.PI * e) * tween.arc, tween.r0 + (tween.r1 - tween.r0) * e);
  return k >= 1;
}

function maniFx(kind, x, y, extra = {}) {
  MANI.fxs.push({ kind, x, y, t0: MANI.t, rot: Math.random() * 60, n: 6, size: 1, ...extra });
  maniKick();
}

function maniKick() {
  if (MANI.raf || !MANI.layer) return;
  MANI.last = performance.now();
  MANI.raf = requestAnimationFrame(maniFrame);
}

function maniFrame(now) {
  const dt = Math.min(0.05, (now - MANI.last) / 1000);
  MANI.last = now;
  const H = MANI.H;
  const P = maniProf();
  MANI.t += dt;
  MANI.tweens = MANI.tweens.filter((tween) => {
    const done = maniTween(tween);
    if (done) tween.resolve();
    return !done;
  });
  if (MANI.wobble) MANI.wobble(MANI.t);
  if (MANI.turn) maniTurned();
  maniStepS(H.x, dt, P.k, P.z);
  maniStepS(H.y, dt, P.k, P.z);
  maniStepS(H.r, dt, P.k, P.z);
  maniStepS(H.sq, dt, 1, P.z * 0.5);
  maniStepS(H.sc, dt, P.k, P.z);
  maniStepS(H.cardS, dt);
  maniRender();
  const moving = MANI.tweens.length || MANI.fxs.length || MANI.wobble || MANI.turn || MANI.zzz || (MANI.hlState && MANI.hlState.k < 1) ||
    [H.x, H.y, H.r, H.sq, H.sc, H.cardS].some((s) => Math.abs(s.t - s.x) > 0.02 || Math.abs(s.v) > 0.05);
  if (!moving) {
    for (const s of [H.x, H.y, H.r, H.sq, H.sc]) {
      s.x = s.t;
      s.v = 0;
    }
    maniRender();
  }
  MANI.raf = moving ? requestAnimationFrame(maniFrame) : 0;
}

function maniRender() {
  const H = MANI.H;
  const reduced = maniReduced();
  const sy = reduced ? 1 : maniClamp(H.sq.x, 0.93, 1.07);
  const sx = (1 / Math.sqrt(sy)) * (MANI.turn && !reduced ? Math.max(0.1, Math.abs(Math.cos((Math.PI * (MANI.t - MANI.turn.t0)) / 0.24))) : 1);
  const tilt = maniClamp(H.r.x, -MANI_TILT, MANI_TILT);
  const size = Math.max(0.001, H.sc.x);
  MANI.hand.style.transform = `translate(${H.x.x.toFixed(2)}px,${H.y.x.toFixed(2)}px) rotate(${tilt.toFixed(2)}deg) scale(${(sx * size).toFixed(4)},${(sy * size).toFixed(4)})`;
  MANI.flip.style.transform = H.side < 0 ? 'scaleX(-1)' : '';
  for (const [name, svg] of Object.entries(MANI.layers)) svg.style.display = name === H.pose ? '' : 'none';
  const lift = maniClamp(Math.abs(H.y.t - H.y.x) / 160);
  const svg = MANI.layers[H.pose];
  const art = MANI.art[H.pose];
  const below = svg ? (art.h - art.cy) * svg.maniScale : 40;
  const wide = svg ? art.w * svg.maniScale : 100;
  MANI.shadow.setAttribute('cx', H.x.x.toFixed(1));
  MANI.shadow.setAttribute('cy', (H.y.t + below + 6).toFixed(1));
  MANI.shadow.setAttribute('rx', (wide * 0.32 * (1 - lift * 0.5) * size).toFixed(1));
  MANI.shadow.setAttribute('ry', (5 * (1 - lift * 0.4) * size).toFixed(1));
  MANI.shadow.style.opacity = MANI.shown ? (0.55 * (1 - lift * 0.6)).toFixed(3) : '0';
  const hl = MANI.hlState;
  if (hl) {
    const n = 14;
    const top = [];
    const bottom = [];
    const x1 = hl.x0 + (hl.x1 - hl.x0) * hl.k;
    for (let i = 0; i <= n; i += 1) {
      const x = hl.x0 + (Math.max(hl.x0 + 1, x1) - hl.x0) * (i / n);
      top.push(`${x.toFixed(1)},${(hl.y + Math.sin(i * 1.7) * 1.2).toFixed(1)}`);
      bottom.push(`${x.toFixed(1)},${(hl.y + hl.h + Math.sin(i * 2.3 + 1) * 1.2).toFixed(1)}`);
    }
    MANI.hl.setAttribute('d', `M${top.join('L')}L${bottom.reverse().join('L')}Z`);
    MANI.hl.style.opacity = (0.55 * hl.a).toFixed(3);
  } else MANI.hl.setAttribute('d', '');
  const v = maniClamp(H.cardS.x, 0, 1.2);
  MANI.card.style.opacity = maniClamp(H.cardS.x * 1.6).toFixed(3);
  MANI.card.style.transform = `translateY(${((1 - v) * 8).toFixed(2)}px) scale(${(0.92 + 0.08 * v).toFixed(4)})`;
  if (H.cardS.t === 0 && H.cardS.x < 0.02 && !MANI.card.hidden) MANI.card.hidden = true;
  MANI.zz.forEach((z, i) => {
    if (!MANI.zzz) {
      z.style.opacity = '0';
      return;
    }
    const q = ((MANI.t - MANI.zzz.t0) * 0.6 + i * 0.33) % 1;
    z.style.left = `${MANI.zzz.x + i * 10 + Math.sin(q * 6) * 4}px`;
    z.style.top = `${MANI.zzz.y - q * 50}px`;
    z.style.opacity = Math.sin(q * Math.PI).toFixed(3);
    z.style.fontSize = `${13 + i * 4}px`;
  });
  maniFxRender();
}

function maniFxRender() {
  const t = MANI.t;
  MANI.fxs = MANI.fxs.filter((f) => t - f.t0 < 0.9);
  MANI.fx.replaceChildren();
  for (const f of MANI.fxs) {
    const a = (t - f.t0) / 0.9;
    if (f.kind === 'spark') {
      for (let i = 0; i < f.n; i += 1) {
        const ang = ((f.rot + (i * 360) / f.n) * Math.PI) / 180;
        const d = (18 + maniEase(maniClamp(a * 1.6)) * 40) * f.size;
        const len = 12 * f.size * (1 - a);
        const x = f.x + Math.cos(ang) * d;
        const y = f.y + Math.sin(ang) * d;
        maniEl('path', { d: `M${x},${y} l${Math.cos(ang + 0.35) * len},${Math.sin(ang + 0.35) * len} l${Math.cos(ang - 0.35) * len * 0.6},${Math.sin(ang - 0.35) * len * 0.6}Z`, class: 'mani-spark', opacity: (1 - a).toFixed(3) }, MANI.fx);
      }
    } else if (f.kind === 'arcs') {
      for (let i = 0; i < 2; i += 1) {
        const r = 20 + i * 13 + a * 10;
        maniEl('path', { d: `M${f.x + r * 0.2},${f.y - r} A${r},${r} 0 0 1 ${f.x + r},${f.y - r * 0.15}`, class: 'mani-arc', opacity: ((1 - a) * 0.9).toFixed(3) }, MANI.fx);
      }
    } else if (f.kind === 'puff') {
      for (let i = 0; i < 7; i += 1) {
        const ang = (i / 7) * Math.PI * 2;
        const d = 14 + a * 26;
        maniEl('circle', { cx: f.x + Math.cos(ang) * d, cy: f.y + 20 + Math.sin(ang) * d * 0.7, r: 11 * (1 - a) + 3, class: 'mani-puff', opacity: (1 - a).toFixed(3) }, MANI.fx);
      }
    } else if (f.kind === 'ripple') {
      maniEl('ellipse', { cx: f.x, cy: f.y, rx: 5 + a * 28, ry: (5 + a * 28) * 0.3, class: 'mani-ripple', opacity: ((1 - a) * 0.6).toFixed(3) }, MANI.fx);
    }
  }
}

function maniRect(target) {
  if (!target) return null;
  if (typeof target === 'string') target = document.querySelector(target);
  if (!target) return null;
  if (target instanceof Element) {
    const box = target.getBoundingClientRect();
    return box.width || box.height ? { left: box.left, top: box.top, right: box.right, bottom: box.bottom, width: box.width, height: box.height } : null;
  }
  if ('left' in target && 'top' in target) {
    const right = target.right ?? target.left + (target.width || 0);
    const bottom = target.bottom ?? target.top + (target.height || 0);
    return { left: target.left, top: target.top, right, bottom, width: right - target.left, height: bottom - target.top };
  }
  return null;
}

function maniHits(a, b, pad = 0) {
  return a && b && a.left < b.right + pad && a.right > b.left - pad && a.top < b.bottom + pad && a.bottom > b.top - pad;
}

function maniAvoid(el = null) {
  const out = [];
  const caret = maniCaretLine();
  if (caret) out.push(caret);
  document.querySelectorAll('.learn-card.on, .learn-offer-card, [data-mani-avoid], .fmenu, .menu:not(.leaving), .fpop, .xp-sheet, #palette, .src-box').forEach((node) => {
    if (el && node.contains(el)) return;
    if (!node.getClientRects().length || getComputedStyle(node).visibility === 'hidden') return;
    const box = node.getBoundingClientRect();
    if (box.width && box.height) out.push({ left: box.left, top: box.top, right: box.right, bottom: box.bottom, width: box.width, height: box.height });
  });
  return out;
}

function maniMargin(line, column) {
  const [tx, ty] = maniTip('point');
  const W = innerWidth;
  const Hh = innerHeight;
  const art = MANI.art.point;
  const s = MANI.layers.point.maniScale;
  const y = (line.top + line.bottom) / 2 - ty;
  const left = { x: column.left - 14 - tx, y, side: 1, aim: 'side', T: line, margin: true };
  if (left.x - art.cx * s > 8 && y - art.cy * s > 8 && y + (art.h - art.cy) * s < Hh - 8) return left;
  const right = { x: column.right + 14 + tx, y, side: -1, aim: 'side', T: line, margin: true };
  if (right.x + art.cx * s < W - 8 && y - art.cy * s > 8 && y + (art.h - art.cy) * s < Hh - 8) return right;
  return null;
}

function maniVisible(rect) {
  if (!rect) return null;
  const left = Math.max(0, rect.left);
  const top = Math.max(0, rect.top);
  const right = Math.min(innerWidth, rect.right);
  const bottom = Math.min(innerHeight, rect.bottom);
  if (right - left < 4 || bottom - top < 4) return rect;
  if (rect.height > innerHeight * 0.5 || rect.width > innerWidth * 0.6) {
    const middle = Math.min(bottom - 40, top + Math.min(220, (bottom - top) / 3));
    return { left, top: middle - 20, right, bottom: middle + 20, width: right - left, height: 40, big: true };
  }
  return { left, top, right, bottom, width: right - left, height: bottom - top };
}

const MANI_BUSY = 'button, a[href], input, select, textarea, summary, label, [role="button"], [role="menuitem"], [role="option"], [role="tab"], [role="slider"], .ProseMirror > *, .learn-card, .mani-card';

function maniBoxAt(pose, x, y, side) {
  const art = MANI.art[pose];
  const s = MANI.layers[pose].maniScale;
  const left = side < 0 ? x - (art.w - art.cx) * s : x - art.cx * s;
  return { left, right: left + art.w * s, top: y - art.cy * s, bottom: y + (art.h - art.cy) * s };
}

function maniOnText(node, x, y) {
  const range = document.createRange();
  for (const kid of node.childNodes) {
    if (kid.nodeType !== 3 || !kid.textContent.trim()) continue;
    range.selectNodeContents(kid);
    for (const r of range.getClientRects()) if (x > r.left - 4 && x < r.right + 4 && y > r.top - 4 && y < r.bottom + 4) return true;
  }
  return false;
}

function maniBusyAt(box) {
  let busy = 0;
  for (let i = 0; i < 4; i += 1) {
    for (let j = 0; j < 3; j += 1) {
      const x = box.left + 3 + ((box.right - box.left - 6) * i) / 3;
      const y = box.top + 3 + ((box.bottom - box.top - 6) * j) / 2;
      const node = document.elementsFromPoint(x, y).find((el) => !el.closest('#mani-layer'));
      if (!node || node === document.documentElement || node === document.body) continue;
      if (node.closest(MANI_BUSY) || maniOnText(node, x, y)) busy += 1;
    }
  }
  return busy;
}

function maniLane(tip, T, el) {
  const aim = [maniClamp(tip[0], T.left + 2, T.right - 2), maniClamp(tip[1], T.top + 2, T.bottom - 2)];
  for (let k = 0; k < 6; k += 1) {
    const x = tip[0] + ((aim[0] - tip[0]) * k) / 6;
    const y = tip[1] + ((aim[1] - tip[1]) * k) / 6;
    const node = document.elementsFromPoint(x, y).find((n) => !n.closest('#mani-layer'));
    if (!node || (el && (el === node || el.contains(node) || node.contains(el)))) continue;
    if (node.closest(MANI_BUSY)) return false;
  }
  return true;
}

function maniSpot(target, placement) {
  if (target && target.margin) return target.margin;
  const T = maniVisible(maniRect(target));
  if (T && T.big && !placement) placement = 'left';
  const W = innerWidth;
  const Hh = innerHeight;
  if (!T) return { x: W - 120, y: Hh - 110, side: 1, T: null };
  const [tx, ty] = maniTip('point');
  const [ux, uy] = maniTip('up');
  const opens = target instanceof Element && target.closest('.fpick, .drop, .ffold, select, [aria-haspopup], [aria-expanded]');
  const high = T.top < 120 && !opens;
  const wanted = opens ? (placement === 'right' ? 'right' : 'left') : placement;
  const sides = ['left', 'right', 'below', 'above'];
  const first = sides.includes(wanted) ? wanted : high ? 'below' : 'left';
  const rest = (high ? ['below', 'left', 'right', 'above'] : ['left', 'right', 'below', 'above']).filter((side) => side !== first);
  const el = target instanceof Element ? target : null;
  const avoid = [T, ...maniAvoid(el)];
  const inset = Math.min(16, T.width / 4);
  const lanes = [T.left + inset, T.left + T.width / 2, T.right - inset];
  const tilt = (12 * Math.PI) / 180;
  const at = (where, gap) => {
    if (where === 'right') return [{ x: T.right + gap + tx, y: T.top + T.height / 2 - ty, side: -1, aim: 'side' }];
    if (where === 'left') return [{ x: T.left - gap - tx, y: T.top + T.height / 2 - ty, side: 1, aim: 'side' }];
    if (where === 'below') {
      return lanes.map((lane, index) => {
        const side = index === 2 ? -1 : 1;
        return { x: lane - ux * side, y: T.bottom + gap - 4 - uy, side, aim: 'up' };
      });
    }
    return [1, -1].map((side) => {
      const ox = tx * side;
      const a = tilt * side;
      const rx = ox * Math.cos(a) - ty * Math.sin(a);
      const ry = ox * Math.sin(a) + ty * Math.cos(a);
      const tipX = side > 0 ? T.left + Math.min(24, T.width / 3) : T.right - Math.min(24, T.width / 3);
      return { x: tipX - rx, y: T.top - gap + 4 - ry, side, aim: 'down', rot: 12 * side, tip: [tipX, T.top - gap + 4] };
    });
  };
  const near = [10, 30, 50, 70, 90, 110, 130];
  const tries = [];
  for (const gap of near) tries.push(...at(first, gap));
  for (const gap of near) for (const where of rest) tries.push(...at(where, gap));
  for (const gap of [170, 220, 280]) for (const where of [first, ...rest]) tries.push(...at(where, gap));
  let best = null;
  for (const spot of tries) {
    const up = spot.aim === 'up';
    const box = maniBoxAt(up ? 'up' : 'point', spot.x, spot.y, spot.side);
    const inside = box.left > 4 && box.right < W - 4 && box.top > 4 && box.bottom < Hh - 4;
    if (!inside || avoid.some((rect) => maniHits(box, rect, 2))) continue;
    const tip = spot.tip || (up ? [spot.x + ux * spot.side, spot.y + uy] : [spot.x + tx * spot.side, spot.y + ty]);
    const covered = maniBusyAt(box);
    const busy = covered * 10 + (covered || maniLane(tip, T, el) ? 0 : 1);
    if (!busy) return { ...spot, T };
    if (!best || busy < best.busy) best = { ...spot, busy };
  }
  if (best) return { ...best, T };
  const fallback = tries[0];
  return { x: maniClamp(fallback.x, 60, W - 60), y: maniClamp(fallback.y, 60, Hh - 60), side: fallback.side, aim: fallback.aim, T };
}

function maniStand(T, where, gap = 10) {
  const [tx, ty] = maniTip('point');
  const [ux, uy] = maniTip('up');
  const middle = T.top + Math.min(T.height / 2, 60);
  let spot = null;
  if (where === 'left') spot = { x: T.left - gap - tx, y: middle - ty, side: 1, pose: 'point', rot: 0 };
  else if (where === 'right') spot = { x: T.right + gap + tx, y: middle - ty, side: -1, pose: 'point', rot: 0 };
  else if (where === 'below') spot = { x: T.left + Math.min(T.width / 2, 90) - ux, y: T.bottom + gap - uy, side: 1, pose: 'up', rot: 0 };
  else {
    const turn = (12 * Math.PI) / 180;
    spot = { x: T.left + T.width / 2 - 6 - (tx * Math.cos(turn) - ty * Math.sin(turn)), y: T.top - gap - (tx * Math.sin(turn) + ty * Math.cos(turn)), side: 1, pose: 'point', rot: 12 };
    if (T.width > 90) spot.y -= Math.max(0, maniBoxAt(spot.pose, spot.x, spot.y, spot.side).bottom + 6 - T.top);
  }
  const box = maniBoxAt(spot.pose, spot.x, spot.y, spot.side);
  const spare = spot.rot ? 6 : 0;
  spot.box = { left: box.left - spare, right: box.right + spare, top: box.top - spare, bottom: where === 'above' ? Math.min(box.bottom + spare, T.top - 2) : box.bottom + spare };
  return spot;
}

function maniHandBox() {
  const H = MANI.H;
  if (!MANI.layers[H.pose]) return { left: H.x.t - 40, right: H.x.t + 40, top: H.y.t - 40, bottom: H.y.t + 40 };
  return maniBoxAt(H.pose, H.x.t, H.y.t, H.side);
}

function maniUi() {
  return parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--ui')) || 1;
}

function maniCardPlace(T) {
  const card = MANI.card;
  const W = innerWidth;
  const Hh = innerHeight;
  const ui = maniUi();
  const w = card.offsetWidth * ui;
  const ht = card.offsetHeight * ui;
  const hand = maniHandBox();
  const avoid = [hand, ...(T ? [T] : []), ...(MANI.column ? [MANI.column] : []), ...maniAvoid()];
  const high = T && T.bottom < Hh * 0.3;
  const outer = MANI.column ? (MANI.H.side < 0 ? 1 : -1) : 0;
  const floor = high ? T.bottom + 10 : 8;
  const tries = high
    ? [
        [hand.left - w - 6, hand.top],
        [hand.right + 6, hand.top],
        [hand.left - w * 0.6, hand.bottom + 8],
      ]
    : outer
      ? [
          [outer < 0 ? hand.left - w - 6 : hand.right + 6, hand.top],
          [outer < 0 ? hand.right - w : hand.left, hand.bottom + 8],
          [outer < 0 ? hand.right - w : hand.left, hand.top - ht - 8],
        ]
      : [
          [hand.right + 6, hand.top - ht * 0.4],
          [hand.left - w - 6, hand.top - ht * 0.4],
          [hand.left - w * 0.25, hand.top - ht - 8],
          [hand.left - w * 0.25, hand.bottom + 8],
        ];
  for (const [x, y] of tries) {
    const box = { left: x, top: y, right: x + w, bottom: y + ht };
    if (x > 8 && y > floor && x + w < W - 8 && y + ht < Hh - 8 && !avoid.some((rect) => maniHits(box, rect, 2))) {
      card.style.left = `${x / ui}px`;
      card.style.top = `${y / ui}px`;
      return;
    }
  }
  card.style.left = `${maniClamp(tries[0][0], 8, W - w - 8) / ui}px`;
  card.style.top = `${maniClamp(tries[0][1], floor, Hh - ht - 8) / ui}px`;
}

function maniLine(kind, vars = {}) {
  const pers = Math.min(2, Math.max(0, maniPrefs().pers));
  const sets = MANI_LINES[kind] || [['']];
  const key = `${kind}:${pers}`;
  if (!MANI.lineBags[key] || !MANI.lineBags[key].length) MANI.lineBags[key] = sets.map((set) => set[pers]).sort(() => Math.random() - 0.5);
  let line = MANI.lineBags[key].shift();
  for (const [name, value] of Object.entries(vars)) line = line.split(`{${name}}`).join(String(value));
  return line;
}

function maniBag(group, list) {
  if (!MANI.actBags[group] || !MANI.actBags[group].length) MANI.actBags[group] = [...list].sort(() => Math.random() - 0.5);
  return MANI.actBags[group].shift();
}

function maniShowCard(text, actions = [], T = null) {
  const card = MANI.card;
  card.replaceChildren();
  const line = document.createElement('div');
  line.className = 'mani-text';
  line.textContent = text;
  card.append(line);
  return new Promise((resolve) => {
    if (actions.length) {
      const row = document.createElement('div');
      row.className = 'mani-acts';
      actions.forEach((action, index) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = `mani-btn${action.primary || (index === 0 && actions.length > 1 && !action.quiet) ? ' primary' : ''}${action.chip ? ' chip' : ''}`;
        button.textContent = action.label;
        button.addEventListener('click', (event) => {
          event.stopPropagation();
          button.classList.add('press');
          resolve(action);
        });
        row.append(button);
      });
      card.append(row);
    }
    card.hidden = false;
    MANI.H.cardS.x = 0;
    MANI.H.cardS.v = 0;
    MANI.H.cardS.t = 1;
    requestAnimationFrame(() => maniCardPlace(T));
    maniKick();
    MANI.cardResolve = resolve;
  });
}

function maniHideCard() {
  if (!MANI.H) return;
  MANI.H.cardS.t = 0;
  MANI.cardResolve = null;
  maniKick();
}

async function maniEnter(spot, quick = false) {
  const H = MANI.H;
  const W = innerWidth;
  const Hh = innerHeight;
  MANI.layer.classList.add('on');
  MANI.shown = true;
  MANI.lastShow = Date.now();
  H.side = spot.side || 1;
  const reduced = maniReduced();
  if (quick && !reduced) {
    const kind = maniBag('quick', ['pop', 'drop', 'rise']);
    maniPose(spot.aim === 'up' ? 'up' : 'point');
    if (kind === 'pop') {
      maniPlace(spot.x, spot.y, spot.rot || 0, true);
      H.sc.x = 0.05;
      H.sc.t = 1;
      H.sc.v = 0;
      maniKick();
      maniFx('spark', spot.x, spot.y - 30, { n: 6 });
      return;
    }
    maniPlace(spot.x, kind === 'drop' ? spot.y - 90 : spot.y + 90, spot.rot || 0, true);
    H.sc.x = 0.4;
    H.sc.t = 1;
    maniKick();
    return;
  }
  const kind = reduced ? 'pop' : maniBag('enter', ['peek', 'slide', 'drop', 'pop', 'hello']);
  if (kind === 'peek') {
    maniPose('peek');
    maniPlace(spot.x, Hh + 120, 0, true);
    await maniMove(spot.x, spot.y + 24, { dur: 0.8, arc: 0 });
    maniPose('hello');
    maniSquash(5);
    maniFx('arcs', spot.x + 50, spot.y - 50);
    await maniMove(spot.x, spot.y, { dur: 0.35, arc: 6 });
  } else if (kind === 'slide') {
    maniPose('point');
    maniPlace(spot.side < 0 ? W + 140 : -140, spot.y + 30, 0, true);
    await maniMove(spot.x, spot.y, { dur: 0.75, arc: 50 });
    maniSquash(4);
  } else if (kind === 'drop') {
    maniPose('relaxed');
    maniPlace(spot.x, -140, 0, true);
    await maniMove(spot.x, spot.y, { dur: 0.55, arc: 0 });
    maniSquash(9);
    maniPose('five');
    maniFx('spark', spot.x, spot.y + 60);
  } else if (kind === 'hello') {
    maniPose('hello');
    maniPlace(spot.x + 160 * (spot.side < 0 ? 1 : -1), spot.y + 40, 10, true);
    await maniMove(spot.x, spot.y, { dur: 0.6, arc: 36, rot: 0 });
    maniFx('arcs', spot.x + 50, spot.y - 50);
    await maniWobble(0.8, (t) => Math.sin(t * 11) * 10 * maniProf().amp);
  } else {
    maniPose('five');
    maniPlace(spot.x, spot.y, 0, true);
    H.sc.x = 0.05;
    H.sc.t = 1;
    H.sc.v = 0;
    maniKick();
    await maniWait(240);
    maniFx('spark', spot.x, spot.y - 40, { n: 7, size: 1.2 });
  }
}

function maniWobble(seconds, fn) {
  if (maniStale()) return Promise.resolve();
  return new Promise((resolve) => {
    const start = MANI.t;
    const base = MANI.H.r.t;
    const end = () => {
      MANI.wobble = null;
      MANI.wobbleEnd = null;
      MANI.H.r.t = base;
      resolve();
    };
    MANI.wobbleEnd = end;
    MANI.wobble = (t) => {
      const k = t - start;
      MANI.H.r.t = maniClamp(base + fn(k), -MANI_TILT, MANI_TILT);
      if (k >= seconds * maniProf().time) end();
    };
    maniKick();
  });
}

async function maniExit() {
  MANI.column = null;
  if (!MANI.shown) return;
  const H = MANI.H;
  maniHideCard();
  MANI.hlState = null;
  MANI.zzz = null;
  clearTimeout(MANI.idleTimer);
  const quick = MANI.exitQuick;
  MANI.exitQuick = false;
  const kind = maniReduced() ? 'poof' : quick ? maniBag('exitQuick', ['slide', 'poof']) : maniBag('exit', ['bye', 'salute', 'dive', 'slide', 'poof']);
  const x = H.x.t;
  const y = H.y.t;
  if (kind === 'bye') {
    maniPose('bye');
    maniFx('arcs', x + 50, y - 50);
    await maniWobble(0.9, (t) => Math.sin(t * 11) * 10);
    await maniMove(innerWidth + 180, y - 50, { dur: 0.7, arc: 40, rot: 10 });
  } else if (kind === 'salute') {
    maniPose('salute');
    maniSquash(5);
    await maniWait(500);
    await maniMove(x, -180, { dur: 0.7, arc: 0 });
  } else if (kind === 'dive') {
    maniPose('point');
    await maniMove(x, y - 18, { dur: 0.25, arc: 0, rot: -8 });
    await maniMove(x + 40, innerHeight + 200, { dur: 0.7, arc: 50, rot: 12 });
  } else if (kind === 'slide') {
    maniPose('relaxed');
    await maniMove(H.side < 0 ? innerWidth + 200 : -200, y + 20, { dur: 0.7, arc: 20, rot: -8 });
  } else {
    maniPose('snap');
    maniSquash(5);
    await maniWait(220);
    maniFx('puff', x, y);
    maniFx('spark', x, y, { n: 8, size: 1.3 });
    H.sc.t = 0.01;
    await maniWait(380);
  }
  MANI.shown = false;
  MANI.layer.classList.remove('on');
  H.sc.x = H.sc.t = 1;
  H.r.x = H.r.t = 0;
  maniPlace(-400, -400, 0, true);
  maniKick();
}

async function maniGoTo(target, placement, quick = false) {
  maniMarkEnd();
  if (target instanceof Element && !placement && target.closest('.ProseMirror, #pages, .flow-doc')) placement = 'left';
  if (target instanceof Element) {
    const box = target.getBoundingClientRect();
    if (box.width && (box.bottom < 40 || box.top > innerHeight - 40)) {
      target.scrollIntoView({ block: 'center', behavior: maniReduced() ? 'auto' : 'smooth' });
      await maniWait(maniReduced() ? 60 : 480);
    }
    let last = '';
    for (let i = 0; i < 10; i += 1) {
      const r = target.getBoundingClientRect();
      const now = [r.left, r.top, r.width, r.height].map(Math.round).join();
      if (now === last) break;
      last = now;
      await maniWait(30);
    }
  }
  const spot = maniSpot(target, placement);
  if (!MANI.shown) await maniEnter(spot, quick);
  MANI.H.side = spot.side;
  const pose = spot.aim === 'up' ? 'up' : 'point';
  await maniMove(spot.x, spot.y, quick ? { dur: 0.42, arc: 18, pose, rot: spot.rot || 0, quick } : { dur: 0.6, arc: 26, pose, rot: spot.rot || 0 });
  maniSquash(3);
  if (spot.T && !spot.margin) maniFx('ripple', spot.T.left + Math.min(spot.T.width, 120) * 0.5, spot.T.bottom + 4);
  return spot;
}

async function maniTap(rect) {
  maniSquash(3);
  maniFx('ripple', rect.left, rect.bottom + 4);
  const sweep = maniHighlight(rect, 0.75);
  await Promise.all([sweep, maniWobble(0.75, (t) => Math.sin(t * 16) * 3)]);
}

function maniInView() {
  const H = MANI.H;
  const avoid = maniAvoid();
  const steps = [[0, 0], [0, -30], [0, 30], [-40, 0], [40, 0], [-40, -30], [40, -30], [-40, 30], [40, 30], [0, -60], [0, 60], [-80, 0], [80, 0]];
  for (const [dx, dy] of steps) {
    const box = maniBoxAt(H.pose, H.x.t + dx, H.y.t + dy, H.side);
    const inside = box.left > 6 && box.right < innerWidth - 6 && box.top > 6 && box.bottom < innerHeight - 6;
    if (inside && !avoid.some((rect) => maniHits(box, rect, 2)) && !maniBusyAt(box)) {
      if (dx || dy) maniPlace(H.x.t + dx, H.y.t + dy);
      maniKick();
      return;
    }
  }
  const box = maniHandBox();
  const dx = box.left < 6 ? 6 - box.left : box.right > innerWidth - 6 ? innerWidth - 6 - box.right : 0;
  const dy = box.top < 6 ? 6 - box.top : box.bottom > innerHeight - 6 ? innerHeight - 6 - box.bottom : 0;
  if (dx || dy) maniPlace(H.x.t + dx, H.y.t + dy);
  maniKick();
}

async function maniReactNow(kind) {
  maniMarkEnd();
  const pose = MANI_REACT[kind] || (MANI.layers[kind] ? kind : 'thumbs');
  const H = MANI.H;
  const P = maniProf();
  const x = H.x.t;
  const y = H.y.t;
  if (P.beat && !maniReduced()) await maniWait(P.beat * 1000);
  H.sq.t = 1.04;
  await maniWait(maniReduced() ? 0 : 140);
  H.sq.t = 1;
  maniPose(pose);
  maniSquash(6);
  maniInView();
  if (MANI_SPARKY.includes(pose)) maniFx('spark', x + 48 * (H.side || 1), y - 64);
  if (pose === 'hello' || pose === 'bye') maniFx('arcs', x + 50, y - 50);
  if (pose === 'gun') {
    await maniWait(400);
    H.r.v -= 70 * (H.side || 1);
    maniFx('spark', x + 76 * (H.side || 1), y - 28, { n: 4 });
  }
  const sway = { pump: (t) => Math.sin(t * Math.PI * 3) * 10, think: (t) => Math.sin(t * 4) * 7, three: (t) => Math.sin(t * 5) * 5, two: (t) => Math.sin(t * 5) * 5, hello: (t) => Math.sin(t * 11) * 10, bye: (t) => Math.sin(t * 11) * 10, beckon: (t) => Math.sin(t * 10) * 9 }[pose];
  if (sway && !maniReduced()) await maniWobble(1.1, (t) => sway(t) * P.amp);
  else await maniWait(maniReduced() ? 500 : 1000);
}

function maniIdleLoop() {
  clearTimeout(MANI.idleTimer);
  if (maniReduced()) return;
  MANI.idleTimer = setTimeout(async () => {
    if (!MANI.shown || MANI.H.cardS.t === 0 || MANI.tweens.length) return maniIdleLoop();
    const H = MANI.H;
    const pose = H.pose;
    const x = H.x.t;
    const y = H.y.t;
    const kind = maniBag('idle', ['drum', 'sway', 'think', 'stretch', 'hop', 'knock', 'beckon']);
    if (kind === 'drum') {
      maniPose('drum');
      for (let i = 0; i < 4; i += 1) {
        await maniWait(200);
        H.r.v += 60;
        maniSquash(2);
        maniFx('ripple', x + 26, y + 24);
      }
    } else if (kind === 'sway') {
      maniPose('relaxed');
      await maniWobble(1.6, (t) => Math.sin(t * 2.4) * 6);
    } else if (kind === 'think') {
      maniPose('think');
      await maniWobble(1.4, (t) => Math.sin(t * 4) * 6);
    } else if (kind === 'stretch') {
      maniPose('stretch');
      H.sq.t = 1.05;
      await maniWait(700);
      H.sq.t = 1;
    } else if (kind === 'hop') {
      maniPose('hold');
      await maniMove(x, y - 10, { dur: 0.35, arc: 0 });
      await maniMove(x, y, { dur: 0.3, arc: 0 });
      maniSquash(3);
    } else if (kind === 'knock') {
      maniPose('knock');
      for (let i = 0; i < 2; i += 1) {
        H.r.v -= 50;
        maniSquash(3);
        maniFx('ripple', x + 24, y + 30);
        await maniWait(260);
      }
    } else {
      maniPose('beckon');
      await maniWobble(1.1, (t) => Math.sin(t * 10) * 9);
    }
    if (MANI.shown && MANI.H.cardS.t !== 0) maniPose(pose);
    maniIdleLoop();
  }, 3600 + Math.random() * 2600);
}

function maniKeep() {
  if (!MANI.hideTimer) return;
  clearTimeout(MANI.hideTimer);
  MANI.hideTimer = 0;
  const done = MANI.hideDone;
  MANI.hideDone = null;
  if (done) done();
}

function maniRun(job) {
  maniKeep();
  const gen = MANI.gen;
  const next = MANI.chain.then(async () => {
    MANI.jobGen = gen;
    MANI.busyCount += 1;
    try {
      await maniReady();
      return await job();
    } finally {
      MANI.busyCount -= 1;
    }
  });
  MANI.chain = next.catch(() => null);
  return next;
}

function maniHighlight(rect, seconds = 0.8) {
  MANI.hlState = { x0: rect.left - 2, x1: rect.right + 2, y: rect.top + rect.height * 0.45, h: rect.height * 0.5, k: 0, a: 1 };
  const start = MANI.t;
  return new Promise((resolve) => {
    const hl = MANI.hlState;
    const tick = () => {
      if (MANI.hlState !== hl) return resolve();
      hl.k = maniEase(maniClamp((MANI.t - start) / (seconds * maniProf().time)));
      if (hl.k >= 1) return resolve();
      requestAnimationFrame(tick);
    };
    maniKick();
    tick();
  });
}

function maniWord(target) {
  return typeof target === 'string' ? document.querySelector(target) : target;
}

const Mani = {
  get enabled() {
    return maniPrefs().on;
  },
  set enabled(value) {
    maniSave({ on: Boolean(value) });
  },
  get busy() {
    return MANI.busyCount > 0 || Boolean(MANI.cardResolve);
  },
  get shown() {
    return MANI.shown;
  },
  guide(options = {}) {
    const { target, text = '', pose, placement, next = 'Next', until, done, skip } = options;
    return maniRun(async () => {
      const element = maniWord(target);
      const spot = await maniGoTo(element || target, placement);
      if (pose) maniReactNow(pose);
      const actions = [{ label: next, primary: true, value: 'next' }];
      if (skip) actions.push({ label: skip === true ? 'Skip' : skip, quiet: true, value: 'skip' });
      const finish = [];
      let stop = () => {};
      finish.push(maniShowCard(text, actions, spot.T).then((action) => action.value));
      if (element instanceof Element) {
        finish.push(new Promise((resolve) => {
          const press = () => resolve('done');
          element.addEventListener('click', press, { once: true, capture: true });
          const old = stop;
          stop = () => {
            old();
            element.removeEventListener('click', press, { capture: true });
          };
        }));
      }
      if (typeof until === 'function') {
        finish.push(new Promise((resolve) => {
          let timer = 0;
          const look = () => {
            let ok = false;
            try {
              ok = until();
            } catch (error) {
              ok = false;
            }
            if (ok) resolve('done');
            else timer = setTimeout(look, 200);
          };
          timer = setTimeout(look, 200);
          const old = stop;
          stop = () => {
            old();
            clearTimeout(timer);
          };
        }));
      }
      if (done && typeof done.then === 'function') finish.push(done.then(() => 'done'));
      maniIdleLoop();
      const how = await Promise.race(finish);
      stop();
      maniHideCard();
      if (how === 'done') maniFx('spark', MANI.H.x.t, MANI.H.y.t - 60, { n: 5 });
      return how;
    });
  },
  say(text, options = {}) {
    const { pose, ms, actions = [], target, placement } = options;
    return maniRun(async () => {
      const spot = await maniGoTo(target || maniCaretLine() || null, placement || 'right');
      if (pose) maniReactNow(pose);
      const wait = ms || Math.min(9000, 3600 + text.length * 60);
      let timer = 0;
      const timeout = new Promise((resolve) => {
        timer = setTimeout(() => resolve({ label: '', value: 'timeout' }), wait + (actions.length ? 4000 : 0));
      });
      const shown = maniShowCard(text, actions, spot.T);
      if (actions.length) maniIdleLoop();
      const picked = await Promise.race([shown, timeout]);
      clearTimeout(timer);
      maniHideCard();
      if (picked && typeof picked.run === 'function') {
        try {
          await picked.run();
        } catch (error) {
          return picked.label;
        }
      }
      return picked ? picked.label || picked.value : '';
    });
  },
  point(target, placement) {
    let pose = '';
    if (target && typeof target === 'object' && !(target instanceof Element) && 'target' in target) {
      pose = target.pose || '';
      placement = target.placement || placement;
      target = target.target;
    }
    maniCut();
    const gen = MANI.gen;
    return maniRun(async () => {
      if (gen !== MANI.gen) return;
      const element = maniWord(target);
      if (!maniRect(element || target)) return;
      const spot = await maniGoTo(element || target, placement, true);
      if (pose && !['point', 'up'].includes(pose) && MANI.layers[pose] && gen === MANI.gen) {
        await maniReactNow(pose);
        maniPose(spot.aim === 'up' ? 'up' : 'point');
      }
    });
  },
  async lead(spot, follow = false) {
    if (!maniPrefs().on) return false;
    MANI.leading = spot;
    await maniReady();
    maniKeep();
    maniMarkEnd();
    if (MANI.busyCount) {
      maniCut();
      await MANI.chain;
    }
    if (MANI.leading !== spot) return false;
    MANI.jobGen = MANI.gen;
    clearTimeout(MANI.idleTimer);
    const H = MANI.H;
    if (!MANI.shown) {
      MANI.layer.classList.add('on');
      MANI.shown = true;
      MANI.lastShow = Date.now();
      MANI.turn = null;
      H.side = spot.side;
      H.pose = spot.pose;
      const away = maniReduced() ? 0 : 54;
      maniPlace(spot.x - (spot.pose === 'point' ? away * spot.side : 0), spot.y + (spot.pose === 'up' ? away : 0), spot.rot, true);
      H.sc.x = maniReduced() ? 1 : 0.4;
      H.sc.t = 1;
    }
    if (follow && !MANI.tweens.length) {
      maniPlace(spot.x, spot.y, spot.rot, true);
      if (MANI.raf) return true;
      maniRender();
      return true;
    }
    if (follow) {
      MANI.tweens.forEach((tween) => {
        tween.to = [spot.x, spot.y];
      });
      return true;
    }
    maniTurn(spot.pose, spot.side);
    const far = Math.hypot(spot.x - H.x.t, spot.y - H.y.t);
    if (far < 1 && Math.abs(spot.rot - H.r.t) < 1) return true;
    await maniMove(spot.x, spot.y, { dur: maniClamp(0.34 + far / 2200, 0.34, 0.8), arc: Math.min(38, far * 0.09), rot: spot.rot });
    return MANI.leading === spot;
  },
  cheer(pose = 'thumbs') {
    if (!MANI.shown || !MANI.layers[pose]) return;
    MANI.leading = null;
    maniTurn(pose, MANI.H.side);
    maniSquash(6);
    if (!maniReduced()) maniFx('spark', MANI.H.x.t + 40 * MANI.H.side, MANI.H.y.t - 44, { n: 5 });
  },
  tap(times = 1) {
    if (!MANI.shown || maniReduced()) return;
    const H = MANI.H;
    const poke = (left) => {
      if (!MANI.shown || MANI.turn || MANI.tweens.length) return;
      if (H.pose === 'up') H.y.v -= 130;
      else H.x.v += 130 * H.side;
      maniSquash(3);
      if (left > 1) setTimeout(() => poke(left - 1), 420);
    };
    poke(times);
  },
  react(kind = 'thumbs') {
    return maniRun(async () => {
      if (!MANI.shown) {
        const spot = maniSpot(maniCaretLine() || null, 'right');
        await maniEnter(spot);
        await maniReactNow(kind);
        await maniWait(500);
        await maniExit();
        return;
      }
      await maniReactNow(kind);
    });
  },
  hide(now = false) {
    if (MANI.cardResolve) MANI.cardResolve({ label: '', value: 'hide' });
    maniMarkEnd();
    maniKeep();
    return new Promise((resolve) => {
      MANI.hideDone = resolve;
      MANI.hideTimer = setTimeout(() => {
        MANI.hideTimer = 0;
        MANI.hideDone = null;
        MANI.exitQuick = now;
        maniRun(maniExit).then(resolve, resolve);
      }, !now && (MANI.shown || MANI.busyCount) ? 800 : 0);
    });
  },
  highlight(target) {
    return maniRun(async () => {
      const rect = maniRect(target);
      if (!rect) return;
      await maniGoTo(rect);
      await maniTap(rect);
    });
  },
  mark(options = {}) {
    if (!maniPrefs().on || MANI.shown || MANI.busyCount) return Promise.resolve(false);
    if ((typeof LEARN !== 'undefined' && LEARN.run) || (typeof TOUR !== 'undefined' && TOUR.root)) return Promise.resolve(false);
    return maniRun(async () => {
      const line = maniRect(options.line);
      const column = maniRect(options.column);
      const spot = line && column ? maniMargin(line, column) : null;
      if (!spot || MANI.shown) return false;
      const H = MANI.H;
      MANI.layer.classList.add('on');
      MANI.shown = true;
      MANI.marking = true;
      H.side = spot.side;
      maniPose('point');
      if (maniReduced()) {
        maniPlace(spot.x, spot.y, 0, true);
        maniKick();
      } else {
        maniPlace(spot.x - 40 * spot.side, spot.y, 0, true);
        H.sc.x = 0.55;
        H.sc.t = 1;
        maniKick();
        await maniMove(spot.x, spot.y, { dur: 0.5, arc: 0 });
        maniSquash(3);
      }
      maniMarkWatch(options.ms || 0);
      maniMarkIdle(spot);
      return true;
    });
  },
  prefs: maniPrefs,
  save: maniSave,
};

function maniMarkIdle(spot) {
  clearTimeout(MANI.idleTimer);
  if (maniReduced() || !MANI.marking) return;
  MANI.idleTimer = setTimeout(async () => {
    if (!MANI.marking) return;
    await maniMove(spot.x + 5 * spot.side, spot.y, { dur: 0.24, arc: 0 });
    if (!MANI.marking) return;
    await maniMove(spot.x, spot.y, { dur: 0.34, arc: 0 });
    maniMarkIdle(spot);
  }, 1800);
}

function maniMarkGone(event) {
  if (!MANI.marking) return;
  if (event.type === 'keydown' && (event.key === 'Shift' || event.key === 'Control' || event.key === 'Alt' || event.key === 'Meta')) return;
  if (event.type === 'pointerdown' && event.target.closest && event.target.closest('#mani-layer')) return;
  Mani.hide(true);
}

function maniMarkWatch(ms) {
  MANI.markOff = () => {
    document.removeEventListener('keydown', maniMarkGone, true);
    document.removeEventListener('beforeinput', maniMarkGone, true);
    document.removeEventListener('pointerdown', maniMarkGone, true);
    document.removeEventListener('wheel', maniMarkGone, true);
    const scroll = document.getElementById('scroll');
    if (scroll) scroll.removeEventListener('scroll', maniMarkGone);
    clearTimeout(MANI.markTimer);
  };
  document.addEventListener('keydown', maniMarkGone, true);
  document.addEventListener('beforeinput', maniMarkGone, true);
  document.addEventListener('pointerdown', maniMarkGone, true);
  document.addEventListener('wheel', maniMarkGone, { capture: true, passive: true });
  const scroll = document.getElementById('scroll');
  if (scroll) scroll.addEventListener('scroll', maniMarkGone, { passive: true });
  if (ms) MANI.markTimer = setTimeout(() => MANI.marking && Mani.hide(true), ms);
}

function maniMarkEnd() {
  if (!MANI.marking) return;
  MANI.marking = false;
  clearTimeout(MANI.idleTimer);
  if (MANI.markOff) MANI.markOff();
  MANI.markOff = null;
}
window.Mani = Mani;

function maniEditor() {
  return typeof FLOW !== 'undefined' && FLOW.editor && FLOW.editor.view ? FLOW.editor : null;
}

function maniCaretLine() {
  const editor = maniEditor();
  if (!editor || typeof modeNow === 'function' && modeNow() !== 'write' || document.documentElement.classList.contains('home')) return null;
  try {
    const { from } = editor.state.selection;
    const at = editor.view.coordsAtPos(from);
    const dom = editor.view.dom.getBoundingClientRect();
    if (at.bottom < 0 || at.top > innerHeight) return null;
    return { left: dom.left, right: dom.right, top: at.top - 2, bottom: at.bottom + 2, width: dom.width, height: at.bottom - at.top + 4 };
  } catch (error) {
    return null;
  }
}

function maniBlock(editor) {
  const { $from } = editor.state.selection;
  for (let depth = $from.depth; depth > 0; depth -= 1) {
    const node = $from.node(depth);
    if (node.isTextblock) return { node, pos: $from.before(depth) };
  }
  return null;
}

function maniText(node, pos) {
  let text = '';
  const map = [];
  node.descendants((child, offset) => {
    if (child.isText) {
      for (let i = 0; i < child.text.length; i += 1) {
        text += child.text[i];
        map.push(pos + 1 + offset + i);
      }
      return false;
    }
    if (child.isAtom || child.isLeaf) {
      text += '\uFFFC';
      map.push(null);
      return false;
    }
    return true;
  });
  return { text, map };
}

function maniSpan(view, map, start, end) {
  const from = map[start];
  const last = map[end - 1];
  if (from == null || last == null) return null;
  try {
    const a = view.coordsAtPos(from);
    const b = view.coordsAtPos(last + 1);
    if (Math.abs(a.top - b.top) > 4) return { left: a.left, right: a.left + 60, top: a.top, bottom: a.bottom, width: 60, height: a.bottom - a.top };
    return { left: a.left, right: b.right, top: a.top, bottom: a.bottom, width: b.right - a.left, height: a.bottom - a.top };
  } catch (error) {
    return null;
  }
}

function maniSentences(text) {
  const out = [];
  const re = /[^.!?\uFFFC]+[.!?]+["')\]]*|[^.!?]+$/g;
  let match;
  while ((match = re.exec(text))) if (match[0].trim()) out.push({ start: match.index, text: match[0] });
  return out;
}

function maniCited() {
  const source = typeof S !== 'undefined' ? S.source || '' : '';
  return /\[@[\w:.-]+/.test(source);
}

function maniFind(editor, reads) {
  const block = maniBlock(editor);
  if (!block) return null;
  const found = maniFindIn(block, reads);
  if (found) found.pos = block.pos;
  return found;
}

function maniLooseQuote(text, fresh) {
  for (const match of text.matchAll(MANI_QUOTE)) {
    const said = match[1] || match[2];
    if (said.trim().split(/\s+/).length < 6) continue;
    const end = match.index + match[0].length;
    const tail = text.slice(end);
    const stop = /[.!?]$/.test(said.trim()) ? 0 : tail.search(/[.!?](\s|\uFFFC|$)/);
    const after = stop < 0 ? tail : tail.slice(0, stop + 1);
    const next = tail.slice(after.length).match(/^\s*(\uFFFC|\([^()]*\)|\[[^\]]*\])/);
    const lead = text.slice(0, match.index).split(/[.!?]\s+/).pop();
    if (MANI_SOURCED.test(lead) || MANI_SOURCED.test(after) || (next && MANI_SOURCED.test(next[0]))) continue;
    if (fresh(match.index)) return { start: match.index, end };
  }
  return null;
}

function maniFindIn(block, reads) {
  const { text, map } = maniText(block.node, block.pos);
  if (text.replace(/\uFFFC/g, '').trim().split(/\s+/).length < 6) return null;
  const key = (kind, start) => `${kind}:${start}:${text.slice(start, start + 24)}`;
  const fresh = (id) => !MANI.dismissed.has(id);
  if (reads.cite) {
    const quote = maniLooseQuote(text, (start) => fresh(key('quote', start)));
    if (quote) return { kind: 'quote', id: key('quote', quote.start), ...quote, map, text };
  }
  if (reads.cite && maniCited()) {
    for (const sentence of maniSentences(text)) {
      if (sentence.text.includes('\uFFFC') || /\[@|\(\w+,? \d{4}/.test(sentence.text)) continue;
      const match = MANI_CLAIM.exec(sentence.text);
      if (match && fresh(key('cite', sentence.start))) return { kind: 'cite', id: key('cite', sentence.start), start: sentence.start + match.index, end: sentence.start + match.index + match[0].length, map, text };
    }
  }
  return null;
}

function maniOkay() {
  const root = document.documentElement;
  if (!maniPrefs().on || document.hidden || root.classList.contains('home') || root.classList.contains('phone')) return false;
  if (typeof modeNow === 'function' && modeNow() !== 'write') return false;
  if (typeof focusOn === 'function' && focusOn()) return false;
  if (typeof TOUR !== 'undefined' && TOUR.root) return false;
  if (typeof LEARN !== 'undefined' && LEARN.run) return false;
  if ([...document.querySelectorAll('.xp-sheet, .tour-note, #panel .set-wrap, .help-view, .keys-back')].some((node) => node.offsetParent || node.getClientRects().length)) return false;
  if (Mani.busy || MANI.shown) return false;
  return Boolean(maniEditor());
}

function maniPlaceFor(view, found, rect) {
  let column = null;
  try {
    const dom = view.nodeDOM(found.pos);
    if (dom && dom.getBoundingClientRect) column = dom.getBoundingClientRect();
  } catch (error) {
    column = null;
  }
  if (!column || !MANI.art) return rect;
  const margin = maniMargin(rect, column);
  if (margin) margin.column = column;
  return margin ? { ...rect, margin } : rect;
}

async function maniOffer(found) {
  MANI.offering = true;
  try {
    await maniOfferNow(found);
  } finally {
    MANI.offering = false;
    MANI.away = false;
    if (MANI.layer) MANI.layer.classList.remove('away');
  }
}

async function maniOfferNow(found) {
  const editor = maniEditor();
  const view = editor.view;
  const rect = maniSpan(view, found.map, found.start, found.end);
  if (!rect) return;
  await maniReady();
  const aim = maniPlaceFor(view, found, rect);
  MANI.dismissed.add(found.id);
  MANI.lastShow = Date.now();
  const mark = async () => {
    const spot = await maniGoTo(aim);
    MANI.column = spot.margin ? spot.column : null;
    await maniTap(rect);
    return spot;
  };
  await maniRun(async () => {
    const spot = await mark();
    if (MANI.away) return maniExit();
    maniPose('think');
    const actions = [{ label: 'Got it', primary: true, value: 'ok' }];
    if (typeof openSourcesPanel === 'function') actions.push({ label: 'Open Sources', value: 'sources' });
    const picked = await Promise.race([maniShowCard(maniLine(found.kind), actions, spot.T), maniWait(9000).then(() => ({ value: 'timeout' }))]);
    MANI.hlState = null;
    maniHideCard();
    if (picked.value === 'sources' && !document.querySelector('.src-back, #panel:not([hidden]) .srcs-page')) openSourcesPanel();
    if (picked.value === 'ok') await maniReactNow('ok');
    await maniExit();
  });
}

function maniOffPage() {
  const root = document.documentElement;
  return root.classList.contains('home') || (typeof modeNow === 'function' && modeNow() !== 'write');
}

function maniFollowPage() {
  if (!MANI.offering || MANI.away || !maniOffPage()) return;
  MANI.away = true;
  if (MANI.layer) MANI.layer.classList.add('away');
  MANI.hlState = null;
  if (MANI.cardResolve) MANI.cardResolve({ value: 'timeout' });
}

new MutationObserver(maniFollowPage).observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-mode'] });

function maniMilestone() {
  const prefs = maniPrefs();
  if (typeof S === 'undefined' || !S.path || !Number.isFinite(S.words)) return null;
  const words = S.words;
  const seen = MANI.miles[S.path];
  const marks = [100, 250, 500, 750, 1000, 1500, 2000, 2500, 3000, 4000, 5000, 6000, 8000, 10000];
  const top = marks.filter((n) => n <= words).pop() || 0;
  if (seen === undefined) {
    MANI.miles[S.path] = { top, near: false, over: false };
    return null;
  }
  const limit = parseFloat(typeof headerValue === 'function' ? headerValue('word-limit') : '') || 0;
  if (prefs.reads.limit && limit > 0) {
    if (words > limit && !seen.over) {
      seen.over = true;
      return { kind: 'over', n: words - limit, pose: 'think' };
    }
    if (words >= limit * 0.92 && words <= limit && !seen.near) {
      seen.near = true;
      return { kind: 'near', n: limit - words, pose: 'three' };
    }
  }
  if (prefs.reads.milestone && top > seen.top) {
    seen.top = top;
    return { kind: 'milestone', n: top.toLocaleString(), pose: maniBag('cheer', ['thumbs', 'pump', 'five', 'kiss', 'gun', 'ok']) };
  }
  return null;
}

function maniPause() {
  clearTimeout(MANI.pauseTimer);
  MANI.pauseTimer = 0;
  if (!maniOkay()) return;
  if (Date.now() - MANI.typed < 2400) return maniSchedule();
  const prefs = maniPrefs();
  const gap = (MANI_OFTEN[prefs.often] || MANI_OFTEN[1]).gap;
  const since = Date.now() - MANI.lastShow;
  const mile = maniMilestone();
  if (mile && since > 60000) {
    MANI.lastShow = Date.now();
    maniRun(async () => {
      const spot = maniSpot(maniCaretLine() || null, 'right');
      await maniEnter(spot);
      await maniReactNow(mile.pose);
      await Promise.race([maniShowCard(maniLine(mile.kind, { n: mile.n }), [], null), maniWait(3800)]);
      maniHideCard();
      await maniWait(300);
      await maniExit();
    });
    return;
  }
  if (since < gap) return;
  const found = maniFind(maniEditor(), prefs.reads);
  if (found) maniOffer(found);
}

function maniSchedule() {
  clearTimeout(MANI.pauseTimer);
  MANI.pauseTimer = setTimeout(maniPause, 2600);
}

function maniTyped(event) {
  if (!event.target || !event.target.closest || !event.target.closest('.ProseMirror')) return;
  MANI.typed = Date.now();
  if (event.type === 'keydown' && event.key.length > 1 && !['Enter', 'Backspace', 'Delete'].includes(event.key)) return;
  if (MANI.shown) return;
  if (!maniPrefs().on) return;
  maniSchedule();
}

document.addEventListener('keydown', maniTyped, true);
document.addEventListener('input', maniTyped, true);
addEventListener('resize', () => {
  if (MANI.shown && MANI.card && !MANI.card.hidden) maniCardPlace(null);
});

function maniLook() {
  const look = document.createElement('div');
  look.className = 'mani-look';
  look.setAttribute('role', 'img');
  look.setAttribute('aria-label', 'Mani');
  const stage = document.createElement('div');
  stage.className = 'mani-look-hand';
  const line = document.createElement('div');
  line.className = 'mani-look-line';
  look.append(stage, line);
  const poses = ['hello', 'thumbs', 'snap', 'point', 'pump', 'ok', 'five'];
  let index = 0;
  let timer = 0;
  const draw = () => {
    if (!MANI.art) return;
    const prefs = maniPrefs();
    const svg = maniPoseSvg(poses[index % poses.length], 62);
    maniPaint(svg, prefs);
    const anchor = document.createElement('div');
    anchor.className = 'mani-look-anchor';
    anchor.append(svg);
    stage.replaceChildren(anchor);
    stage.classList.remove('pop');
    void stage.offsetWidth;
    stage.classList.add('pop');
    look.style.setProperty('--mani-hl', MANI_MARKERS[prefs.marker] || MANI_MARKERS[0]);
    line.textContent = [['Hi.', 'Hi there!', 'Oh. You again.'][prefs.pers], ['Source?', 'This could use a source.', 'Bold claim. Who says so?'][prefs.pers], ['500 words.', '500 words. Look at you go!', '500 words. The document has noticed.'][prefs.pers]][index % 3];
    look.classList.toggle('off', !prefs.on);
  };
  const loop = () => {
    clearTimeout(timer);
    if (!look.isConnected) return;
    index += 1;
    draw();
    timer = setTimeout(loop, maniReduced() ? 4000 : 1900);
  };
  look.paint = draw;
  look.ready = () => {
    maniLoad().then(() => {
      draw();
      timer = setTimeout(loop, 1900);
    }).catch(() => {});
  };
  document.addEventListener('maniprefs', () => look.isConnected && draw());
  return look;
}

function maniGlovePics(prefs) {
  const names = ['Paper', 'White', 'Yellow', 'Pink', 'Green', 'Purple'];
  const pics = setPics('Glove', MANI_GLOVES.map((_, index) => ({ value: String(index), label: names[index], kind: 'glove', art: '' })), String(prefs.glove), (value) => maniSave({ glove: Number(value) }), 3);
  Promise.resolve(maniLoad())
    .then(() => {
      pics.querySelectorAll('.set-pic').forEach((pic) => {
        const hand = maniPoseSvg('wave', 62);
        if (!hand) return;
        maniPaint(hand, { ...maniPrefs(), glove: Number(pic.dataset.value) });
        pic.firstChild.replaceChildren(hand);
      });
    })
    .catch(() => {});
  return pics;
}

function maniMarkers(prefs) {
  const box = h('div', { class: 'mani-sw', role: 'radiogroup', 'aria-label': 'Highlighter' });
  MANI_MARKERS.forEach((colour, index) => {
    const fill = Array.isArray(colour) ? colour[0] : colour;
    const button = h('button', { type: 'button', class: `mani-dot${index === prefs.marker ? ' on' : ''}`, role: 'radio', 'aria-checked': String(index === prefs.marker), 'aria-label': `Highlighter ${index + 1}`, style: `--c:${fill}` });
    button.addEventListener('click', () => {
      box.querySelectorAll('.mani-dot').forEach((dot) => {
        dot.classList.toggle('on', dot === button);
        dot.setAttribute('aria-checked', String(dot === button));
      });
      maniSave({ marker: index });
    });
    box.append(button);
  });
  return box;
}

function maniReadChips(prefs) {
  const reads = h('div', { class: 'mani-reads' });
  MANI_READS.forEach(([key, label]) => {
    const chip = h('button', { type: 'button', class: `mani-read${prefs.reads[key] ? ' on' : ''}`, 'aria-pressed': String(prefs.reads[key]), text: label });
    chip.addEventListener('click', () => {
      const now = maniPrefs();
      const value = !now.reads[key];
      chip.classList.toggle('on', value);
      chip.setAttribute('aria-pressed', String(value));
      maniSave({ reads: { ...now.reads, [key]: value } });
    });
    reads.append(chip);
  });
  return reads;
}

function settingsMani() {
  const prefs = maniPrefs();
  const rest = h('div', { class: 'set-rest' });
  const show = setSwitch(prefs.on, (on) => {
    maniSave({ on });
    foldTo(rest, on);
  }, 'Show Mani');
  show.classList.add('set-mani-on');
  rest.append(
    settingRow('How often Mani speaks', segmented(MANI_OFTEN.map((item, index) => ({ value: index, label: item.label })), prefs.often, (value) => maniSave({ often: value })), true),
    settingRow('Glove', maniGlovePics(prefs), true),
    setMore('mani', [
      settingRow('Personality', segmented(MANI_PERS.map((item, index) => ({ value: index, label: item.name })), prefs.pers, (value) => maniSave({ pers: value })), true),
      settingRow('Looks out for', maniReadChips(prefs), true),
      settingRow('Highlighter', h('div', { class: 'field' }, maniMarkers(prefs))),
    ]),
  );
  rest.hidden = !prefs.on;
  return { label: 'Mani', icon: 'hand', kids: [settingRow('Show Mani', show), rest] };
}

if (typeof SET_LOOKS !== 'undefined') SET_LOOKS.mani = maniLook;
if (typeof ICON_SET !== 'undefined' && !ICON_SET.hand) {
  ICON_SET.hand = '<path d="M7 11V6.5a1.5 1.5 0 0 1 3 0V11"/><path d="M10 10.5V5a1.5 1.5 0 0 1 3 0v5.5"/><path d="M13 10.5V6.5a1.5 1.5 0 0 1 3 0V13"/><path d="M7 11l-1.6-1.4a1.5 1.5 0 0 0-2.2 2l3.4 4.6A6 6 0 0 0 11.4 19H13a5 5 0 0 0 5-5v-1"/>';
}
