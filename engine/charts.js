// Renders chart specs (JSON on stdin) to SVG strings (JSON on stdout).
const fs = require('fs');

const INK = '#141414';
const MUTE = '#5d5d58';
const GRID = '#e3e3dc';
const PALETTE = ['#1f4e79', '#c0392b', '#2e7d32', '#d98200', '#6a3d9a', '#141414', '#0e8a8a', '#8c564b'];
const DASH = ['', '7 3.5', '2 3', '9 3 2 3', '', '7 3.5', '2 3', '9 3 2 3'];
const FS = 12;

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const tw = (s, size = FS) => String(s).length * size * 0.54;
const r2 = (n) => Math.round(n * 100) / 100;
const clip = (s, px) => (tw(s) <= px ? String(s) : `${String(s).slice(0, Math.max(1, Math.floor(px / (FS * 0.54)) - 1)).trimEnd()}…`);

const SUPER = { '-': '⁻', 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹' };
const minus = (text) => text.replace(/-/g, '−');

function power(v, digits) {
  const [m, e] = v.toExponential(digits).split('e');
  const exponent = String(parseInt(e, 10)).replace(/[-\d]/g, (c) => SUPER[c]);
  const mantissa = parseFloat(m);
  return minus(mantissa === 1 ? `10${exponent}` : mantissa === -1 ? `-10${exponent}` : `${m.replace(/\.?0+$/, '')} × 10${exponent}`);
}

function places(v) {
  if (!Number.isFinite(v) || Number.isInteger(v)) return 0;
  const text = String(parseFloat(Math.abs(v).toPrecision(10)));
  if (text.includes('e')) return Math.min(12, -Math.floor(Math.log10(Math.abs(v))) + 3);
  return (text.split('.')[1] || '').length;
}

function fmt(v, digits) {
  if (!Number.isFinite(v)) return '';
  if (v === 0) return digits ? (0).toFixed(digits) : '0';
  const a = Math.abs(v);
  if (a >= 1e15 || (a < 1e-4 && (digits === undefined || digits > 6))) return power(v, digits === undefined ? 3 : Math.min(3, digits));
  const shown = digits === undefined ? places(v) : digits;
  const grouped = a >= 10000;
  return minus(v.toLocaleString('en-US', { minimumFractionDigits: shown, maximumFractionDigits: shown, useGrouping: grouped }));
}

function axisFmt(ticks) {
  const finite = ticks.filter(Number.isFinite);
  const logged = finite.length > 1 && finite.every((t) => t > 0) && finite.every((t, i) => i === 0 || Math.abs(Math.log10(t / finite[i - 1]) - 1) < 1e-9);
  if (logged && (finite[finite.length - 1] >= 1e5 || finite[0] < 1e-3)) return (t) => power(t, 0);
  const digits = Math.min(8, Math.max(0, ...finite.map(places)));
  const huge = finite.some((t) => Math.abs(t) >= 1e15);
  return (t) => (huge ? power(t, 2) : fmt(t, digits));
}

function labelFmt(values, axis) {
  const finite = values.filter(Number.isFinite);
  const step = axis && axis.ticks && axis.ticks.length > 1 ? Math.abs(axis.ticks[1] - axis.ticks[0]) : 0;
  const axisDigits = step ? places(parseFloat(step.toPrecision(6))) : 2;
  const digits = Math.min(Math.max(0, ...finite.map(places)), axisDigits + 1);
  return (v) => fmt(v, digits);
}

function niceStep(range, target) {
  const raw = range / Math.max(target, 1);
  const pow = Math.pow(10, Math.floor(Math.log10(raw)));
  const f = raw / pow;
  return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * pow;
}

function linearScale(lo, hi, size, fixedLo, fixedHi, target, flip, whole) {
  if (lo === hi) { lo -= 1; hi += 1; }
  const step = whole ? Math.max(1, niceStep(hi - lo, target)) : niceStep(hi - lo, target);
  const min = fixedLo !== undefined ? fixedLo : Math.floor(lo / step + 1e-9) * step;
  const max = fixedHi !== undefined ? fixedHi : Math.ceil(hi / step - 1e-9) * step;
  const ticks = [];
  for (let t = Math.ceil(min / step - 1e-9) * step; t <= max + step * 1e-6; t += step) ticks.push(parseFloat(t.toPrecision(12)));
  const map = (v) => (flip ? size - ((v - min) / (max - min)) * size : ((v - min) / (max - min)) * size);
  return { min, max, ticks, map };
}

function logScale(lo, hi, size, fixedLo, fixedHi, flip) {
  const min = fixedLo !== undefined ? fixedLo : Math.pow(10, Math.floor(Math.log10(lo)));
  const max = fixedHi !== undefined ? fixedHi : Math.pow(10, Math.ceil(Math.log10(hi)));
  const ticks = [];
  for (let e = Math.ceil(Math.log10(min) - 1e-9); e <= Math.floor(Math.log10(max) + 1e-9); e += 1) ticks.push(Math.pow(10, e));
  const span = Math.log10(max) - Math.log10(min);
  const map = (v) => {
    const f = (Math.log10(v) - Math.log10(min)) / span;
    return flip ? size - f * size : f * size;
  };
  return { min, max, ticks, map };
}

// ---- safe expression evaluator for function plots ------------------------------------
const FUNCS = {
  sin: Math.sin, cos: Math.cos, tan: Math.tan, asin: Math.asin, acos: Math.acos, atan: Math.atan,
  sinh: Math.sinh, cosh: Math.cosh, tanh: Math.tanh, exp: Math.exp, ln: Math.log, log: Math.log10,
  log2: Math.log2, sqrt: Math.sqrt, abs: Math.abs, floor: Math.floor, ceil: Math.ceil, round: Math.round, sign: Math.sign,
};
const CONSTS = { pi: Math.PI, e: Math.E, tau: 2 * Math.PI };

function compile(source) {
  const tokens = source.replace(/\s+/g, '').replace(/π/g, 'pi').match(/\d*\.?\d+(?:[eE][-+]?\d+)?|[a-zA-Z_]\w*|[-+*/^()]/g) || [];
  if (tokens.join('') !== source.replace(/\s+/g, '').replace(/π/g, 'pi')) throw new Error(`cannot read the formula "${source}"`);
  let pos = 0;
  const peek = () => tokens[pos];
  const next = () => tokens[pos++];
  const isStart = (t) => t !== undefined && (/^[\d.]/.test(t) || /^[a-zA-Z_]/.test(t) || t === '(');

  function expr() {
    let left = term();
    while (peek() === '+' || peek() === '-') {
      const op = next();
      const right = term();
      const l = left;
      left = op === '+' ? (x) => l(x) + right(x) : (x) => l(x) - right(x);
    }
    return left;
  }
  function term() {
    let left = unary();
    while (peek() === '*' || peek() === '/' || isStart(peek())) {
      const op = peek() === '*' || peek() === '/' ? next() : '*';
      const right = unary();
      const l = left;
      left = op === '*' ? (x) => l(x) * right(x) : (x) => l(x) / right(x);
    }
    return left;
  }
  function unary() {
    if (peek() === '-') { next(); const u = unary(); return (x) => -u(x); }
    if (peek() === '+') { next(); return unary(); }
    return power();
  }
  function power() {
    const base = atom();
    if (peek() === '^') { next(); const exp = unary(); return (x) => Math.pow(base(x), exp(x)); }
    return base;
  }
  function atom() {
    const t = next();
    if (t === undefined) throw new Error(`formula "${source}" ends too early`);
    if (/^[\d.]/.test(t)) { const n = parseFloat(t); return () => n; }
    if (t === '(') { const e = expr(); if (next() !== ')') throw new Error(`missing ) in "${source}"`); return e; }
    if (t === 'x') return (x) => x;
    if (t in CONSTS) return () => CONSTS[t];
    if (t in FUNCS) {
      const f = FUNCS[t];
      if (peek() !== '(') throw new Error(`write ${t}(...) with brackets in "${source}"`);
      next();
      const arg = expr();
      if (next() !== ')') throw new Error(`missing ) in "${source}"`);
      return (x) => f(arg(x));
    }
    throw new Error(`unknown name "${t}" in "${source}" (use x, pi, e and ${Object.keys(FUNCS).join(', ')})`);
  }
  const result = expr();
  if (pos < tokens.length) throw new Error(`cannot read "${source}" near "${tokens[pos]}"`);
  return result;
}

// ---- drawing helpers ----------------------------------------------------------------
function marker(kind, x, y, color, size = 3.6) {
  const s = size;
  if (kind === 1) return `<rect x="${r2(x - s)}" y="${r2(y - s)}" width="${2 * s}" height="${2 * s}" fill="${color}"/>`;
  if (kind === 2) return `<path d="M${r2(x)} ${r2(y - s * 1.2)}L${r2(x + s * 1.1)} ${r2(y + s)}L${r2(x - s * 1.1)} ${r2(y + s)}Z" fill="${color}"/>`;
  if (kind === 3) return `<path d="M${r2(x)} ${r2(y - s * 1.3)}L${r2(x + s * 1.3)} ${r2(y)}L${r2(x)} ${r2(y + s * 1.3)}L${r2(x - s * 1.3)} ${r2(y)}Z" fill="${color}"/>`;
  return `<circle cx="${r2(x)}" cy="${r2(y)}" r="${s}" fill="${color}"/>`;
}

function dashOffset(dash, length) {
  const parts = dash.split(/\s+/).map(Number);
  const period = parts.reduce((a, b) => a + b, 0);
  return r2((((parts[0] - length) / 2) % period + period) % period);
}

function inkOn(color) {
  const hex = /^#([0-9a-f]{6})$/i.exec(color);
  if (!hex) return '#fff';
  const n = parseInt(hex[1], 16);
  const lin = (c) => { const v = c / 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const lum = 0.2126 * lin(n >> 16) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255);
  return 1.05 / (lum + 0.05) >= (lum + 0.05) / 0.057 ? '#fff' : INK;
}

function legend(items, width, y0, kinds) {
  const rows = [[]];
  let used = 0;
  const lead = kinds === 'bar' ? 19 : 28;
  const widths = items.map((it) => lead + 2 + tw(it.name) + 18);
  items.forEach((it, i) => {
    if (used + widths[i] > width && rows[rows.length - 1].length) { rows.push([]); used = 0; }
    rows[rows.length - 1].push(i);
    used += widths[i];
  });
  let out = '';
  rows.forEach((row, r) => {
    const total = row.reduce((s, i) => s + widths[i], 0) - 18;
    let x = (width - total) / 2;
    const y = y0 + r * 20 + 10;
    row.forEach((i) => {
      const it = items[i];
      if (kinds === 'bar') out += `<rect x="${r2(x)}" y="${y - 6}" width="12" height="12" fill="${it.color}"/>`;
      else {
        if (it.line) out += `<line x1="${r2(x)}" y1="${y}" x2="${r2(x + 22)}" y2="${y}" stroke="${it.color}" stroke-width="2" ${it.dash ? `stroke-dasharray="${it.dash}" stroke-dashoffset="${dashOffset(it.dash, 22)}"` : ''}/>`;
        if (it.mark !== undefined) out += marker(it.mark, x + 11, y, it.color, 3.4);
      }
      out += `<text x="${r2(x + lead)}" y="${y + 4}" fill="${INK}">${esc(it.name)}</text>`;
      x += widths[i];
    });
  });
  return { svg: out, height: rows.length * 20 + 6 };
}

function axes(ctx, xs, ys, spec) {
  const { left, top, pw, ph } = ctx;
  const yshow = ctx.ylabels || axisFmt(ys.ticks);
  const xshow = ctx.xlabels || axisFmt(xs.ticks);
  let out = '';
  const gridOn = spec.grid !== false;
  ys.ticks.forEach((t) => {
    const y = r2(top + ys.map(t));
    if (gridOn) out += `<line x1="${left}" y1="${y}" x2="${left + pw}" y2="${y}" stroke="${GRID}" stroke-width="0.8"/>`;
    out += `<line x1="${left - 4}" y1="${y}" x2="${left}" y2="${y}" stroke="${INK}" stroke-width="1"/>`;
    out += `<text x="${left - 8}" y="${y + 4}" text-anchor="end" fill="${INK}">${yshow(t)}</text>`;
  });
  xs.ticks.forEach((t) => {
    const x = r2(left + xs.map(t));
    if (gridOn && spec.xgrid !== false) out += `<line x1="${x}" y1="${top}" x2="${x}" y2="${top + ph}" stroke="${GRID}" stroke-width="0.8"/>`;
    out += `<line x1="${x}" y1="${top + ph}" x2="${x}" y2="${top + ph + 4}" stroke="${INK}" stroke-width="1"/>`;
    out += `<text x="${x}" y="${top + ph + 18}" text-anchor="middle" fill="${INK}">${xshow(t)}</text>`;
  });
  out += `<line x1="${left}" y1="${top}" x2="${left}" y2="${top + ph}" stroke="${INK}" stroke-width="1.2"/>`;
  out += `<line x1="${left}" y1="${top + ph}" x2="${left + pw}" y2="${top + ph}" stroke="${INK}" stroke-width="1.2"/>`;
  return out;
}

function guides(ctx, xs, ys, spec) {
  const { left, top, pw, ph } = ctx;
  let out = '';
  (spec.hlines || []).forEach((g) => {
    if (g.v < ys.min || g.v > ys.max) return;
    const y = r2(top + ys.map(g.v));
    out += `<line x1="${left}" y1="${y}" x2="${left + pw}" y2="${y}" stroke="${MUTE}" stroke-width="1.2" stroke-dasharray="5 4"/>`;
    if (g.label) out += `<text x="${left + pw - 4}" y="${y - 5}" text-anchor="end" fill="${MUTE}" font-style="italic">${esc(g.label)}</text>`;
  });
  (spec.vlines || []).forEach((g) => {
    if (g.v < xs.min || g.v > xs.max) return;
    const x = r2(left + xs.map(g.v));
    out += `<line x1="${x}" y1="${top}" x2="${x}" y2="${top + ph}" stroke="${MUTE}" stroke-width="1.2" stroke-dasharray="5 4"/>`;
    if (g.label) out += `<text x="${x + 5}" y="${top + 12}" fill="${MUTE}" font-style="italic">${esc(g.label)}</text>`;
  });
  return out;
}

function frame(spec, index) {
  const W = spec.width;
  const H = Math.round(W / (spec.ratio || 1.6));
  return { W, H, id: `ch${index}` };
}

function barColor(spec, style, k, i) {
  const colors = spec.colors || [];
  return spec.series.length === 1 && colors.length > 1 ? colors[i] || style[k].color : style[k].color;
}

function wrapSvg(W, H, body, title) {
  return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" style="width:100%;height:auto;display:block;font-size:${FS}px;font-family:inherit"><title>${esc(title || 'Chart')}</title>${body}</svg>`;
}

function seriesStyle(series, colors = []) {
  return series.map((s, i) => ({ name: s.name, color: s.color || colors[i] || PALETTE[i % PALETTE.length], dash: DASH[i % DASH.length], mark: i % 4 }));
}

function sig(v) {
  return String(parseFloat(v.toPrecision(3)));
}

function trend(s, color) {
  const pairs = s.x.map((x, k) => [x, s.y[k]]).filter(([x, y]) => Number.isFinite(x) && Number.isFinite(y));
  if (pairs.length < 2) return null;
  const n = pairs.length;
  const mx = pairs.reduce((a, [x]) => a + x, 0) / n;
  const my = pairs.reduce((a, [, y]) => a + y, 0) / n;
  let sxx = 0, sxy = 0, syy = 0;
  pairs.forEach(([x, y]) => { sxx += (x - mx) ** 2; sxy += (x - mx) * (y - my); syy += (y - my) ** 2; });
  if (!sxx) return null;
  const m = sxy / sxx;
  return { m, c: my - m * mx, r2: syy ? (sxy * sxy) / (sxx * syy) : 1, color, name: s.name };
}

function errorBars(s, pts, ok, xs, ys, left, top, color) {
  const cap = 3.2;
  let out = '';
  pts.forEach((p, k) => {
    if (!ok(p, k)) return;
    const ey = s.yerr && s.yerr[k], ex = s.xerr && s.xerr[k];
    if (Number.isFinite(ey) && ey > 0) {
      const a = top + ys.map(s.y[k] - ey), b = top + ys.map(s.y[k] + ey);
      if (Number.isFinite(a) && Number.isFinite(b)) out += `<path d="M${r2(p[0])} ${r2(a)}V${r2(b)}M${r2(p[0] - cap)} ${r2(a)}h${cap * 2}M${r2(p[0] - cap)} ${r2(b)}h${cap * 2}" stroke="${color}" stroke-width="1" fill="none"/>`;
    }
    if (Number.isFinite(ex) && ex > 0) {
      const a = left + xs.map(s.x[k] - ex), b = left + xs.map(s.x[k] + ex);
      if (Number.isFinite(a) && Number.isFinite(b)) out += `<path d="M${r2(a)} ${r2(p[1])}H${r2(b)}M${r2(a)} ${r2(p[1] - cap)}v${cap * 2}M${r2(b)} ${r2(p[1] - cap)}v${cap * 2}" stroke="${color}" stroke-width="1" fill="none"/>`;
    }
  });
  return out;
}

// ---- chart types --------------------------------------------------------------------
function xyChart(spec, index) {
  const { W, H, id } = frame(spec, index);
  const kind = spec.type;
  let series = spec.series;
  let categories = null;

  if (spec.functions) {
    const [a, b] = spec.domain;
    series = spec.functions.map((f) => {
      const fn = compile(f.expr);
      const x = [], y = [];
      for (let i = 0; i <= 600; i += 1) {
        const v = a + ((b - a) * i) / 600;
        x.push(v);
        y.push(fn(v));
      }
      return { name: f.name || `y = ${f.expr}`, x, y };
    });
  } else if (series.some((s) => s.x.some((v) => v === null))) {
    categories = series[0].xlabels;
    series.forEach((s) => { s.x = s.x.map((_, i) => i); });
  }

  const style = seriesStyle(series, spec.colors);
  const all = (k) => series.flatMap((s) => s[k]).filter((v) => Number.isFinite(v));
  let xlo = Math.min(...all('x')), xhi = Math.max(...all('x'));
  let ylo = Math.min(...all('y')), yhi = Math.max(...all('y'));
  series.forEach((s) => {
    s.y.forEach((v, k) => {
      const e = s.yerr && s.yerr[k];
      if (Number.isFinite(v) && Number.isFinite(e)) { ylo = Math.min(ylo, v - e); yhi = Math.max(yhi, v + e); }
    });
    s.x.forEach((v, k) => {
      const e = s.xerr && s.xerr[k];
      if (Number.isFinite(v) && Number.isFinite(e)) { xlo = Math.min(xlo, v - e); xhi = Math.max(xhi, v + e); }
    });
  });

  if (spec.functions) {
    const ys = all('y').sort((p, q) => p - q);
    const q = (f) => ys[Math.min(ys.length - 1, Math.max(0, Math.floor(f * ys.length)))];
    if (yhi - ylo > 12 * (q(0.9) - q(0.1) || 1)) {
      const pad = (q(0.98) - q(0.02)) * 0.12;
      ylo = q(0.02) - pad;
      yhi = q(0.98) + pad;
    }
  }
  let padded = false;
  if (categories) { xlo = -0.5; xhi = categories.length - 0.5; }
  else if ((kind === 'scatter' || (kind === 'line' && (spec.markers || series.some((s) => s.xerr && s.xerr.some(Number.isFinite)) || series[0].x.length <= 30))) && spec.markers !== false && !spec.functions && !spec.xlog && xhi > xlo) {
    const pad = (xhi - xlo) * 0.04;
    xlo -= pad;
    xhi += pad;
    padded = true;
  }

  const named = style.filter((s) => s.name);
  const showLegend = spec.legend !== 'none' && named.length > 0 && (series.length > 1 || spec.legend === 'show');
  const leg = showLegend
    ? legend(named.map((s) => ({ ...s, line: kind !== 'scatter' || spec.lines, mark: (spec.markers === false) ? undefined : (kind === 'scatter' || spec.markers || (kind === 'line' && series[0].x.length <= 30)) ? s.mark : undefined })), W - 20, 0, 'line')
    : { svg: '', height: 0 };

  const top = 10;
  const bottom = 24 + (spec.xlabel ? 20 : 0) + (showLegend ? leg.height + 8 : 0);
  const ph = H - top - bottom;
  const ys = spec.ylog ? logScale(Math.max(ylo, 1e-12), yhi, ph, spec.ymin, spec.ymax, true)
    : linearScale(ylo, yhi, ph, spec.ymin, spec.ymax, Math.max(3, Math.floor(ph / 42)), true);
  const ylabels = axisFmt(ys.ticks);
  const left = 14 + (spec.ylabel ? 18 : 0) + Math.max(...ys.ticks.map((t) => tw(ylabels(t)))) + 12;
  const pw = W - left - 14;
  const xs = spec.xlog ? logScale(Math.max(xlo, 1e-12), xhi, pw, spec.xmin, spec.xmax, false)
    : categories ? { min: xlo, max: xhi, ticks: categories.map((_, i) => i), map: (v) => ((v - xlo) / (xhi - xlo)) * pw }
      : linearScale(xlo, xhi, pw, spec.xmin !== undefined ? spec.xmin : padded ? xlo : undefined, spec.xmax !== undefined ? spec.xmax : padded ? xhi : undefined, Math.max(3, Math.floor(pw / 70)), false, series.every((s) => s.x.every((v) => v === null || v === undefined || Number.isInteger(v))));
  const ctx = { left, top, pw, ph, ylabels, xlabels: categories ? (t) => esc(categories[t]) : null };

  const bleed = 7;
  let out = `<defs><clipPath id="${id}"><rect x="${left}" y="${top - 2}" width="${pw}" height="${ph + 4}"/></clipPath><clipPath id="${id}m"><rect x="${left - bleed}" y="${top - bleed}" width="${pw + bleed * 2}" height="${ph + bleed * 2}"/></clipPath></defs>`;
  let dots = '';
  out += axes(ctx, xs, ys, spec) + guides(ctx, xs, ys, spec);
  out += `<g clip-path="url(#${id})">`;
  series.forEach((s, i) => {
    const st = style[i];
    const pts = s.x.map((x, k) => [left + xs.map(x), top + ys.map(s.y[k])]);
    const ok = (p, k) => Number.isFinite(p[0]) && Number.isFinite(p[1]) && Number.isFinite(s.y[k]);
    const drawLine = kind === 'line' || spec.functions || spec.lines;
    if (drawLine) {
      let d = '', pen = false, last = null;
      pts.forEach((p, k) => {
        if (!ok(p, k) || (last && Math.abs(p[1] - last[1]) > ph * 1.5)) { pen = false; last = ok(p, k) ? p : null; if (!ok(p, k)) return; }
        d += `${pen ? 'L' : 'M'}${r2(p[0])} ${r2(p[1])}`;
        pen = true;
        last = p;
      });
      out += `<path d="${d}" fill="none" stroke="${st.color}" stroke-width="${spec.functions ? 2 : 1.8}" ${st.dash ? `stroke-dasharray="${st.dash}"` : ''} stroke-linejoin="round"/>`;
    }
    dots += errorBars(s, pts, ok, xs, ys, left, top, st.color);
    const markers = spec.markers === false ? false : spec.markers || kind === 'scatter' || (kind === 'line' && !spec.functions && pts.length <= 30);
    if (markers) pts.forEach((p, k) => { if (ok(p, k)) dots += marker(st.mark, p[0], p[1], st.color, spec.markersize || 3.4); });
  });
  const fits = spec.trend && !spec.functions && !categories ? series.map((s, i) => trend(s, style[i].color)).filter(Boolean) : [];
  fits.forEach((f) => {
    const a = [left + xs.map(xs.min), top + ys.map(f.m * xs.min + f.c)];
    const b = [left + xs.map(xs.max), top + ys.map(f.m * xs.max + f.c)];
    if ([...a, ...b].every(Number.isFinite)) out += `<line x1="${r2(a[0])}" y1="${r2(a[1])}" x2="${r2(b[0])}" y2="${r2(b[1])}" stroke="${f.color}" stroke-width="1.3" stroke-dasharray="6 3"/>`;
  });
  out += `</g><g clip-path="url(#${id}m)">${dots}</g>`;
  fits.forEach((f, j) => {
    const text = `${fits.length > 1 && f.name ? `${esc(f.name)}: ` : ''}y = ${sig(f.m)}x ${f.c < 0 ? '−' : '+'} ${sig(Math.abs(f.c))}, R² = ${f.r2.toFixed(3)}`;
    out += `<text x="${left + 8}" y="${top + 14 + j * 15}" fill="${f.color}" font-size="${FS - 1}" stroke="#fff" stroke-width="3" paint-order="stroke">${text}</text>`;
  });
  if (spec.xlabel) out += `<text x="${left + pw / 2}" y="${top + ph + 40}" text-anchor="middle" fill="${INK}" font-size="${FS + 0.5}">${esc(spec.xlabel)}</text>`;
  if (spec.ylabel) out += `<text transform="translate(${12} ${top + ph / 2}) rotate(-90)" text-anchor="middle" fill="${INK}" font-size="${FS + 0.5}">${esc(spec.ylabel)}</text>`;
  if (showLegend) out += `<g transform="translate(10 ${H - leg.height - 2})">${leg.svg}</g>`;
  return wrapSvg(W, H, out, spec.alt);
}

function barChart(spec, index) {
  const { W, H, id } = frame(spec, index);
  const horizontal = spec.type === 'hbar';
  let series = spec.series;
  let cats = spec.categories || series[0].xlabels;

  if (spec.type === 'hist') {
    const values = series[0].y.filter(Number.isFinite);
    const lo = Math.min(...values), hi = Math.max(...values);
    const bins = spec.bins || Math.max(5, Math.ceil(Math.sqrt(values.length)));
    const step = (hi - lo) / bins || 1;
    const counts = new Array(bins).fill(0);
    values.forEach((v) => { counts[Math.min(bins - 1, Math.floor((v - lo) / step))] += 1; });
    const short = (v) => String(parseFloat(v.toPrecision(3)));
    cats = counts.map((_, i) => `${short(lo + i * step)}–${short(lo + (i + 1) * step)}`);
    series = [{ name: series[0].name, y: counts }];
    spec = { ...spec, ylabel: spec.ylabel || 'Frequency', legend: 'none', gap: 0.04 };
  }

  const style = seriesStyle(series, spec.colors);
  const n = cats.length, m = series.length;
  const reach = (s, sign) => s.y.map((v, i) => v + sign * ((s.yerr && Number.isFinite(s.yerr[i]) && s.yerr[i]) || 0)).filter(Number.isFinite);
  const ymax = Math.max(0, ...series.flatMap((s) => reach(s, 1)));
  const ymin = Math.min(0, ...series.flatMap((s) => reach(s, -1)));
  const named = style.filter((s) => s.name);
  const showLegend = spec.legend !== 'none' && named.length > 0 && m > 1;
  const leg = showLegend ? legend(named.map((s) => ({ ...s })), W - 20, 0, 'bar') : { svg: '', height: 0 };

  const longest = Math.max(...cats.map((c) => tw(c)));
  const rotate = !horizontal && longest > (W / n) * 0.9;
  const labelBand = horizontal ? 0 : rotate ? Math.min(90, Math.min(130, longest) * 0.75 + 6) : 0;
  const left = horizontal ? 14 + (spec.ylabel ? 18 : 0) + Math.min(170, longest) + 10 : 14 + (spec.ylabel ? 18 : 0) + Math.max(tw(fmt(ymax)), tw(fmt(ymin))) + 12;
  const top = 12;
  const bottom = 26 + labelBand + (spec.xlabel ? 20 : 0) + (showLegend ? leg.height + 8 : 0);
  const pw = W - left - 16, ph = H - top - bottom;
  const room = spec.labels && ymin < 0 ? (horizontal ? Math.max(...series.flatMap((s) => s.y.filter((v) => v < 0).map((v) => tw(fmt(v))))) + 10 : FS + 8) : 0;
  const labelRoom = room ? ((ymax - ymin) * room) / Math.max(1, (horizontal ? pw : ph) - room) : 0;
  const valueAxis = spec.ylog
    ? logScale(Math.max(Math.min(...series.flatMap((s) => s.y.filter((v) => v > 0))), 1e-12), ymax, horizontal ? pw : ph, spec.ymin, spec.ymax, !horizontal)
    : linearScale(ymin - labelRoom, ymax, horizontal ? pw : ph, spec.ymin, spec.ymax, Math.max(3, Math.floor((horizontal ? pw : ph) / 60)), !horizontal);
  const band = (horizontal ? ph : pw) / n;
  const gap = spec.gap !== undefined ? spec.gap : 0.28;
  const barW = (band * (1 - gap)) / m;
  const zero = valueAxis.map(valueAxis.min <= 0 && valueAxis.max >= 0 ? 0 : valueAxis.min);
  const tickShow = axisFmt(valueAxis.ticks);
  const show = labelFmt(series.flatMap((s) => s.y), valueAxis);

  let out = `<defs><clipPath id="${id}"><rect x="${left}" y="${top - 2}" width="${pw}" height="${ph + 4}"/></clipPath></defs>`;
  const ctx = { left, top, pw, ph };
  if (!horizontal) {
    out += axes({ ...ctx, xlabels: () => '' }, { ticks: [], map: () => 0 }, valueAxis, spec);
    cats.forEach((c, i) => {
      const cx = left + band * (i + 0.5);
      out += `<line x1="${r2(cx)}" y1="${top + ph}" x2="${r2(cx)}" y2="${top + ph + 4}" stroke="${INK}"/>`;
      const label = esc(rotate ? clip(c, 130) : c);
      out += rotate
        ? `<text transform="translate(${r2(cx + 4)} ${top + ph + 12}) rotate(-40)" text-anchor="end" fill="${INK}">${label}</text>`
        : `<text x="${r2(cx)}" y="${top + ph + 18}" text-anchor="middle" fill="${INK}">${label}</text>`;
    });
  } else {
    valueAxis.ticks.forEach((t) => {
      const x = r2(left + valueAxis.map(t));
      out += `<line x1="${x}" y1="${top}" x2="${x}" y2="${top + ph}" stroke="${GRID}" stroke-width="0.8"/>`;
      out += `<line x1="${x}" y1="${top + ph}" x2="${x}" y2="${top + ph + 4}" stroke="${INK}"/>`;
      out += `<text x="${x}" y="${top + ph + 18}" text-anchor="middle" fill="${INK}">${tickShow(t)}</text>`;
    });
    out += `<line x1="${left}" y1="${top}" x2="${left}" y2="${top + ph}" stroke="${INK}" stroke-width="1.2"/>`;
    out += `<line x1="${left}" y1="${top + ph}" x2="${left + pw}" y2="${top + ph}" stroke="${INK}" stroke-width="1.2"/>`;
    cats.forEach((c, i) => {
      const cy = top + band * (i + 0.5);
      out += `<text x="${left - 8}" y="${r2(cy + 4)}" text-anchor="end" fill="${INK}">${esc(clip(c, 170))}</text>`;
    });
  }

  out += '<g>';
  series.forEach((s, k) => {
    s.y.forEach((v, i) => {
      if (!Number.isFinite(v)) return;
      const start = (horizontal ? top : left) + band * i + (band * gap) / 2 + barW * k;
      const pos = valueAxis.map(v);
      if (!horizontal) {
        const y0 = Math.min(top + pos, top + zero), h = Math.abs(pos - zero);
        out += `<rect x="${r2(start)}" y="${r2(y0)}" width="${r2(barW)}" height="${r2(h)}" fill="${barColor(spec, style, k, i)}"/>`;
        const e = s.yerr && s.yerr[i];
        if (Number.isFinite(e) && e > 0) {
          const cx = start + barW / 2, a = top + valueAxis.map(v - e), b = top + valueAxis.map(v + e), cap = Math.min(5, barW / 4);
          if (Number.isFinite(a) && Number.isFinite(b)) out += `<path d="M${r2(cx)} ${r2(a)}V${r2(b)}M${r2(cx - cap)} ${r2(a)}h${r2(cap * 2)}M${r2(cx - cap)} ${r2(b)}h${r2(cap * 2)}" stroke="${INK}" stroke-width="1.1" fill="none"/>`;
        }
        if (spec.labels) out += `<text x="${r2(start + barW / 2)}" y="${r2(v < 0 ? y0 + h + (FS - 1) * 0.75 + 4 : y0 - 4)}" text-anchor="middle" fill="${INK}" font-size="${FS - 1}">${show(v)}</text>`;
      } else {
        const x0 = Math.min(left + pos, left + zero), w = Math.abs(pos - zero);
        out += `<rect x="${r2(x0)}" y="${r2(start)}" width="${r2(w)}" height="${r2(barW)}" fill="${barColor(spec, style, k, i)}"/>`;
        const e = s.yerr && s.yerr[i];
        if (Number.isFinite(e) && e > 0) {
          const cy = start + barW / 2, a = left + valueAxis.map(v - e), b = left + valueAxis.map(v + e), cap = Math.min(5, barW / 4);
          if (Number.isFinite(a) && Number.isFinite(b)) out += `<path d="M${r2(a)} ${r2(cy)}H${r2(b)}M${r2(a)} ${r2(cy - cap)}v${r2(cap * 2)}M${r2(b)} ${r2(cy - cap)}v${r2(cap * 2)}" stroke="${INK}" stroke-width="1.1" fill="none"/>`;
        }
        if (spec.labels) out += `<text x="${r2(v < 0 ? x0 - 4 : x0 + w + 4)}" y="${r2(start + barW / 2 + 4)}"${v < 0 ? ' text-anchor="end"' : ''} fill="${INK}" font-size="${FS - 1}">${show(v)}</text>`;
      }
    });
  });
  out += '</g>';
  out += horizontal
    ? `<line x1="${r2(left + zero)}" y1="${top}" x2="${r2(left + zero)}" y2="${top + ph}" stroke="${INK}" stroke-width="1.2"/>`
    : `<line x1="${left}" y1="${r2(top + zero)}" x2="${left + pw}" y2="${r2(top + zero)}" stroke="${INK}" stroke-width="1.2"/>`;
  out += guides(ctx, { min: 0, max: 1, map: () => 0 }, valueAxis, spec);
  if (spec.xlabel) out += `<text x="${left + pw / 2}" y="${top + ph + 40 + labelBand}" text-anchor="middle" fill="${INK}" font-size="${FS + 0.5}">${esc(spec.xlabel)}</text>`;
  if (spec.ylabel) out += `<text transform="translate(12 ${top + ph / 2}) rotate(-90)" text-anchor="middle" fill="${INK}" font-size="${FS + 0.5}">${esc(spec.ylabel)}</text>`;
  if (showLegend) out += `<g transform="translate(10 ${H - leg.height - 2})">${leg.svg}</g>`;
  return wrapSvg(W, H, out, spec.alt);
}

function pieChart(spec, index) {
  const W = spec.width;
  const H = Math.round(W / (spec.ratio || 1.9));
  const s = spec.series[0];
  const cats = spec.categories || s.xlabels;
  const total = s.y.reduce((a, b) => a + (Number.isFinite(b) ? b : 0), 0);
  const R = H / 2 - 14, cy = H / 2;
  const keyWidth = 19 + Math.max(0, ...cats.map((c) => tw(c)));
  const cx = Math.max(R + 14, (W - (2 * R + 26 + keyWidth)) / 2 + R);
  const shades = cats.map((_, i) => (spec.colors || [])[i] || PALETTE[i % PALETTE.length]);
  let angle = -Math.PI / 2;
  let out = '';
  s.y.forEach((v, i) => {
    const frac = v / total, a1 = angle + frac * Math.PI * 2;
    const large = a1 - angle > Math.PI ? 1 : 0;
    const p = (a, r) => `${r2(cx + r * Math.cos(a))} ${r2(cy + r * Math.sin(a))}`;
    const inner = spec.donut ? R * 0.52 : 0;
    const d = frac > 0.9999
      ? `M${p(angle, R)}A${R} ${R} 0 1 1 ${p(angle + Math.PI, R)}A${R} ${R} 0 1 1 ${p(angle, R)}Z`
      : inner
        ? `M${p(angle, R)}A${R} ${R} 0 ${large} 1 ${p(a1, R)}L${p(a1, inner)}A${inner} ${inner} 0 ${large} 0 ${p(angle, inner)}Z`
        : `M${cx} ${cy}L${p(angle, R)}A${R} ${R} 0 ${large} 1 ${p(a1, R)}Z`;
    out += `<path d="${d}" fill="${shades[i]}" stroke="#fff" stroke-width="2"/>`;
    if (frac > 0.04) {
      const mid = (angle + a1) / 2, r = spec.donut ? R * 0.76 : R * 0.64;
      const text = spec.labels === 'value' ? fmt(v) : `${Math.round(frac * 1000) / 10}%`;
      out += `<text x="${r2(cx + r * Math.cos(mid))}" y="${r2(cy + r * Math.sin(mid) + 4)}" text-anchor="middle" fill="${inkOn(shades[i])}" font-weight="700" font-size="${FS}">${text}</text>`;
    }
    angle = a1;
  });
  const lx = cx + R + 26;
  cats.forEach((c, i) => {
    const y = cy - (cats.length * 22) / 2 + i * 22 + 11;
    out += `<rect x="${r2(lx)}" y="${r2(y - 6)}" width="12" height="12" fill="${shades[i]}"/><text x="${r2(lx + 19)}" y="${r2(y + 4.5)}" fill="${INK}">${esc(clip(c, W - lx - 25))}</text>`;
  });
  return wrapSvg(W, H, out, spec.alt);
}

function render(spec, index) {
  try {
    if (spec.type === 'pie' || spec.type === 'donut') return { svg: pieChart({ ...spec, donut: spec.type === 'donut' }, index) };
    if (['bar', 'hbar', 'hist'].includes(spec.type)) return { svg: barChart(spec, index) };
    return { svg: xyChart(spec, index) };
  } catch (error) {
    return { error: error.message };
  }
}

const specs = JSON.parse(fs.readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(specs.map(render)));
