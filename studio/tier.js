const TIER = { level: 'full', frames: [], last: 0, watching: false };

function tierGuess() {
  const cores = navigator.hardwareConcurrency || 8;
  const memory = navigator.deviceMemory || 8;
  return cores <= 4 || memory <= 4 ? 'lite' : 'full';
}

function tierPick() {
  const pick = localStorage.getItem('studio.tier');
  return pick === 'full' || pick === 'lite' ? pick : 'auto';
}

function tierApply() {
  const pick = tierPick();
  TIER.level = pick === 'auto' ? localStorage.getItem('studio.tier.seen') || tierGuess() : pick;
  document.documentElement.classList.toggle('lite', TIER.level === 'lite');
  return TIER.level;
}

function tierLite() {
  return TIER.level === 'lite';
}

function tierSet(pick) {
  if (pick === 'auto') localStorage.removeItem('studio.tier');
  else localStorage.setItem('studio.tier', pick);
  if (pick === 'auto') localStorage.removeItem('studio.tier.seen');
  tierApply();
  if (pick === 'auto') tierWatch();
}

function tierCycle() {
  const next = { auto: 'full', full: 'lite', lite: 'auto' }[tierPick()];
  tierSet(next);
  if (typeof toast === 'function') toast(`Effects: ${{ auto: 'Auto', full: 'Full', lite: 'Light' }[next]}`);
}

function tierFrame(now) {
  if (!TIER.watching) return;
  if (document.hidden) TIER.last = 0;
  else {
    if (TIER.last) TIER.frames.push(now - TIER.last);
    TIER.last = now;
  }
  if (TIER.frames.length < 240) return requestAnimationFrame(tierFrame);
  TIER.watching = false;
  const sorted = TIER.frames.slice().sort((a, b) => a - b);
  const usual = sorted[Math.floor(sorted.length / 2)];
  const slow = TIER.frames.filter((gap) => gap > usual * 2.2 + 4).length / TIER.frames.length;
  TIER.frames = [];
  if (tierPick() !== 'auto' || TIER.level === 'lite') return;
  if (usual > 28 || slow > 0.3) {
    localStorage.setItem('studio.tier.seen', 'lite');
    tierApply();
  }
}

function tierWatch() {
  if (TIER.watching || tierPick() !== 'auto' || TIER.level === 'lite') return;
  TIER.watching = true;
  TIER.frames = [];
  TIER.last = 0;
  requestAnimationFrame(tierFrame);
}

tierApply();
window.addEventListener('pointerdown', tierWatch, { once: true, passive: true });
window.addEventListener('keydown', tierWatch, { once: true, passive: true });
