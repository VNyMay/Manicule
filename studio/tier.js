const TIER = { level: 'full', frames: [], last: 0, watching: false, slow: false, fine: 0, drops: 0, sampled: 0 };

function tierPick() {
  const pick = localStorage.getItem('studio.tier');
  return pick === 'full' || pick === 'lite' ? pick : 'auto';
}

function tierApply() {
  const pick = tierPick();
  TIER.level = pick === 'auto' ? (TIER.slow ? 'lite' : 'full') : pick;
  document.documentElement.classList.toggle('lite', TIER.level === 'lite');
  return TIER.level;
}

function tierLite() {
  return TIER.level === 'lite';
}

function tierSet(pick) {
  if (pick === 'auto') localStorage.removeItem('studio.tier');
  else localStorage.setItem('studio.tier', pick);
  Object.assign(TIER, { slow: false, fine: 0, drops: 0, sampled: 0 });
  tierApply();
  if (pick === 'auto') tierWatch();
}

function tierCycle() {
  const next = { auto: 'full', full: 'lite', lite: 'auto' }[tierPick()];
  tierSet(next);
  if (typeof toast === 'function') toast(`Effects: ${{ auto: 'Auto', full: 'Full', lite: 'Light' }[next]}`);
}

function tierJudge(frames) {
  const sorted = frames.slice().sort((a, b) => a - b);
  const usual = sorted[Math.floor(sorted.length / 2)];
  const slow = frames.filter((gap) => gap > usual * 2.2 + 4).length / frames.length;
  if (tierPick() !== 'auto') return TIER.level;
  const bad = usual > 40 || slow > 0.3;
  if (bad && !TIER.slow) TIER.drops += 1;
  if (bad) TIER.slow = true;
  TIER.fine = TIER.slow && usual < 36 && slow < 0.1 ? TIER.fine + 1 : 0;
  if (TIER.fine >= 2 ** Math.min(3, TIER.drops - 1)) Object.assign(TIER, { slow: false, fine: 0 });
  return tierApply();
}

function tierFrame(now) {
  if (!TIER.watching) return;
  if (document.hidden) TIER.last = 0;
  else {
    if (TIER.last) TIER.frames.push(now - TIER.last);
    TIER.last = now;
  }
  if (TIER.frames.length < 240) return requestAnimationFrame(tierFrame);
  const frames = TIER.frames;
  TIER.watching = false;
  TIER.frames = [];
  TIER.sampled = performance.now();
  tierJudge(frames);
}

function tierWatch() {
  if (TIER.watching || tierPick() !== 'auto' || (TIER.level === 'lite' && !TIER.slow)) return;
  if (TIER.sampled && performance.now() - TIER.sampled < 20000) return;
  TIER.watching = true;
  TIER.frames = [];
  TIER.last = 0;
  requestAnimationFrame(tierFrame);
}

if (localStorage.getItem('studio.tier.seen') !== null) localStorage.removeItem('studio.tier.seen');
tierApply();
window.addEventListener('pointerdown', tierWatch, { passive: true });
window.addEventListener('keydown', tierWatch, { passive: true });
