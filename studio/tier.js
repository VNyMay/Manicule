const TIER = { level: 'full', cap: 'full', frames: [], last: 0, watching: false, strikes: 0, down: 0, fine: 0, drops: 0, sampled: 0, quiet: 0, timer: 0, shown: '', soft: null };

const TIER_ORDER = ['lite', 'medium', 'full'];
const TIER_NAMES = { full: 'heavy', medium: 'medium', lite: 'light' };
const TIER_IDS = { heavy: 'full', medium: 'medium', light: 'lite', auto: 'auto' };
const TIER_WINDOW = 240;
const TIER_SETTLE = 6000;
const TIER_HUSH = 1600;
const TIER_REST = 20000;
const TIER_CALM = window.matchMedia('(prefers-reduced-motion: reduce)');
const TIER_BIG = ['home', 'mode-in', 'view-in', 'bar-in', 'think-mode', 'proof-open', 'shape-open', 'gallery-open', 'booting', 'lite', 'medium', 'glow'];

function tierPick() {
  const pick = localStorage.getItem('studio.tier');
  return TIER_ORDER.includes(pick) ? pick : 'auto';
}

function tierRank(level) {
  return TIER_ORDER.indexOf(level);
}

function tierSoftware() {
  if (TIER.soft !== null) return TIER.soft;
  TIER.soft = false;
  try {
    const gl = document.createElement('canvas').getContext('webgl', { failIfMajorPerformanceCaveat: true });
    if (!gl) TIER.soft = true;
    else {
      const info = gl.getExtension('WEBGL_debug_renderer_info');
      const name = info ? String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)) : '';
      TIER.soft = /swiftshader|llvmpipe|softpipe|basic render|software/i.test(name);
      const lose = gl.getExtension('WEBGL_lose_context');
      if (lose) lose.loseContext();
    }
  } catch (error) {
    TIER.soft = false;
  }
  return TIER.soft;
}

function tierCap() {
  const cores = navigator.hardwareConcurrency || 8;
  const memory = navigator.deviceMemory || 8;
  if (cores > 2 || memory > 2) return 'full';
  return tierSoftware() ? 'lite' : 'medium';
}

function tierGlowAllowed() {
  return TIER.level !== 'lite' && TIER.cap === 'full' && !TIER_CALM.matches;
}

function tierGlow() {
  return tierGlowAllowed() && localStorage.getItem('studio.glow') !== 'off';
}

function tierApply() {
  const pick = tierPick();
  TIER.cap = tierCap();
  const top = pick === 'auto' ? TIER.cap : TIER_ORDER[Math.min(tierRank(pick), tierRank(TIER.cap))];
  const level = pick === 'auto' ? TIER_ORDER[Math.max(0, tierRank(top) - TIER.down)] : top;
  const root = document.documentElement;
  if (level !== TIER.level) TIER.quiet = performance.now() + TIER_HUSH;
  TIER.level = level;
  root.classList.toggle('lite', level === 'lite');
  root.classList.toggle('medium', level === 'medium');
  root.classList.toggle('glow', tierGlow());
  root.dataset.motion = TIER_NAMES[level];
  tierTell();
  return level;
}

function tierLite() {
  return TIER.level === 'lite';
}

function tierRich() {
  return TIER.level === 'full';
}

function tierPace(heavy, medium) {
  return TIER.level === 'full' ? heavy : medium;
}

function motionEase(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(`--ease-${name}`).trim() || 'cubic-bezier(0.22, 1, 0.36, 1)';
}

function motionLevels() {
  return { level: TIER_NAMES[TIER.level], max: TIER_NAMES[TIER.cap], auto: tierPick() === 'auto', glow: tierGlow(), glowAllowed: tierGlowAllowed(), reduced: TIER_CALM.matches };
}

function tierTell(force = false) {
  const now = motionLevels();
  const key = JSON.stringify(now);
  if (!force && key === TIER.shown) return;
  TIER.shown = key;
  if (document.readyState === 'loading' && !force) return;
  document.dispatchEvent(new CustomEvent('motionlevel', { detail: now }));
}

function tierSet(pick) {
  if (pick === 'auto') localStorage.removeItem('studio.tier');
  else localStorage.setItem('studio.tier', pick);
  Object.assign(TIER, { strikes: 0, down: 0, fine: 0, drops: 0, sampled: 0 });
  tierApply();
  if (pick === 'auto') tierWatch();
}

function motionLevelSet(level) {
  const pick = TIER_IDS[level];
  if (!pick) return false;
  TIER.cap = tierCap();
  if (pick !== 'auto' && tierRank(pick) > tierRank(TIER.cap)) return false;
  const told = TIER.shown;
  tierSet(pick);
  if (TIER.shown === told) tierTell(true);
  return true;
}

function motionGlowSet(on) {
  if (on && !tierGlowAllowed()) return false;
  const told = TIER.shown;
  localStorage.setItem('studio.glow', on ? 'on' : 'off');
  tierApply();
  if (TIER.shown === told) tierTell(true);
  return true;
}

function tierCycle() {
  const levels = ['auto', 'heavy', 'medium', 'light'];
  const now = motionLevels();
  const here = now.auto ? 'auto' : now.level;
  const open = levels.filter((level) => level === 'auto' || tierRank(TIER_IDS[level]) <= tierRank(TIER.cap));
  const next = open[(open.indexOf(here) + 1) % open.length];
  motionLevelSet(next);
  if (typeof toast === 'function') toast(`Motion: ${{ auto: 'Auto', heavy: 'Heavy', medium: 'Medium', light: 'Light' }[next]}`);
}

function tierJudge(frames) {
  const sorted = frames.slice().sort((a, b) => a - b);
  const usual = sorted[Math.floor(sorted.length / 2)];
  const slow = frames.filter((gap) => gap > usual * 2.2 + 4).length / frames.length;
  if (tierPick() !== 'auto') return TIER.level;
  const bad = usual > 40 || slow > 0.3;
  const good = usual < 36 && slow < 0.1;
  TIER.strikes = bad ? TIER.strikes + 1 : 0;
  if (TIER.strikes >= 2 && tierRank(TIER.level) > 0) Object.assign(TIER, { down: TIER.down + 1, drops: TIER.drops + 1, strikes: 0, fine: 0 });
  else TIER.fine = TIER.down && good ? TIER.fine + 1 : 0;
  if (TIER.down && TIER.fine >= 2 ** Math.min(3, TIER.drops - 1)) Object.assign(TIER, { down: TIER.down - 1, fine: 0 });
  return tierApply();
}

function tierFrame(now) {
  if (!TIER.watching) return;
  if (document.hidden || now < TIER.quiet || now < TIER_SETTLE) TIER.last = 0;
  else {
    if (TIER.last) TIER.frames.push(now - TIER.last);
    TIER.last = now;
  }
  if (TIER.frames.length < TIER_WINDOW) return requestAnimationFrame(tierFrame);
  const frames = TIER.frames;
  TIER.watching = false;
  TIER.frames = [];
  TIER.sampled = performance.now();
  tierJudge(frames);
  if (TIER.strikes || TIER.down) tierLater(TIER.strikes ? 0 : 4000);
}

function tierLater(wait) {
  clearTimeout(TIER.timer);
  TIER.timer = setTimeout(() => {
    TIER.sampled = 0;
    tierWatch();
  }, Math.max(0, wait));
}

function tierWatch() {
  if (TIER.watching || tierPick() !== 'auto' || (TIER.cap === 'lite' && !TIER.down)) return;
  if (TIER.sampled && performance.now() - TIER.sampled < TIER_REST) return;
  TIER.watching = true;
  TIER.frames = [];
  TIER.last = 0;
  requestAnimationFrame(tierFrame);
}

function tierHush() {
  TIER.quiet = Math.max(TIER.quiet, performance.now() + TIER_HUSH);
  TIER.last = 0;
}

if (localStorage.getItem('studio.tier.seen') !== null) localStorage.removeItem('studio.tier.seen');
tierApply();
window.addEventListener('pointerdown', tierWatch, { passive: true });
window.addEventListener('keydown', tierWatch, { passive: true });
window.addEventListener('resize', tierHush, { passive: true });
document.addEventListener('visibilitychange', tierHush);
document.addEventListener('DOMContentLoaded', () => tierTell(true), { once: true });
new MutationObserver((records) => {
  const root = document.documentElement;
  if (records.some((record) => TIER_BIG.some((name) => root.classList.contains(name) !== String(record.oldValue || '').split(/\s+/).includes(name)))) tierHush();
}).observe(document.documentElement, { attributes: true, attributeFilter: ['class'], attributeOldValue: true });
TIER_CALM.addEventListener('change', () => tierApply());
window.addEventListener('storage', (event) => (event.key === 'studio.tier' || event.key === 'studio.glow') && tierApply());
