const WHO_CHOICES = [
  { id: 'school', icon: 'page', name: 'School', note: 'Essays and reports' },
  { id: 'ib', icon: 'bibliography', name: 'IB Diploma', note: 'EE, TOK and IAs' },
  { id: 'university', icon: 'sources', name: 'University', note: 'Papers and reports' },
  { id: 'teaching', icon: 'checklist', name: 'Teaching', note: 'Worksheets and handouts' },
  { id: 'work', icon: 'file', name: 'Work or personal', note: 'Letters and documents' },
];
const WELCOME_CITY =
  '<svg viewBox="0 0 180 84" preserveAspectRatio="xMidYMid slice"><path fill="#4657b4" d="M0 0h180v84H0z"/><circle cx="142" cy="22" r="10" fill="#fff1a8"/><path fill="#141b52" d="M0 84V50h22V34h20v24h12V22h9v-8h8v8h9v32h14V40h24v22h16V46h20v14h16v24z"/><path fill="#ffe45c" d="M27 40h4v4h-4zm8 8h4v4h-4zm24-18h4v4h-4zm9 10h4v4h-4zm0 14h4v4h-4zm-9 8h4v4h-4zM100 46h4v4h-4zm9 9h4v4h-4zm30-3h4v4h-4zm9 10h4v4h-4zM8 58h4v4H8z"/></svg>';
const WHO_FIRST = { school: ['essay', 'report', 'lab-report'], university: ['research-paper', 'report', 'essay'], teaching: ['worksheet', 'report', 'essay'], work: ['letter', 'report', 'essay'] };
const WHO_ANY = ['essay', 'report', 'letter', 'research-paper'];
const WHO_IB_GROUPS = ['Core', 'Subjects', 'Languages'];

function whoAmI() {
  return localStorage.getItem('studio.who') || '';
}

function whoIB() {
  return whoAmI() === 'ib';
}

function whoRefresh() {
  if (typeof GALLERY !== 'undefined' && document.documentElement.classList.contains('gallery-open')) openGallery();
  const start = document.getElementById('start');
  if (typeof homeTiles === 'function' && start && !start.hidden && document.documentElement.classList.contains('home') && !start.classList.contains('home-all')) homeTiles(start.classList.contains('home-first'));
}

function whoSet(id) {
  localStorage.setItem('studio.who', id);
  whoRefresh();
}

function whoStarters(items) {
  const usable = items.filter((item) => item.group !== 'Mine');
  if (whoIB()) {
    const order = ['Core', 'Subjects', 'General', 'Languages'];
    return [...usable].sort((a, b) => order.indexOf(a.group || 'General') - order.indexOf(b.group || 'General'));
  }
  const first = WHO_FIRST[whoAmI()] || WHO_ANY;
  const rank = (item) => (first.includes(item.id) ? first.indexOf(item.id) : first.length);
  return usable.filter((item) => !WHO_IB_GROUPS.includes(item.group)).sort((a, b) => rank(a) - rank(b));
}

function welcomeClose(then) {
  const back = document.querySelector('#welcomeSheet:not(.leaving)');
  if (!back) return then && then();
  conceal(back, true);
  if (then) setTimeout(then, 120);
}

function welcomeQuiet() {
  localStorage.setItem('studio.toured', '1');
}

function welcomeNext(after) {
  if (document.documentElement.classList.contains('home')) welcomeQuiet();
  else if (after) after();
}

function welcomeSkip() {
  const back = document.getElementById('welcomeSheet');
  if (!back || back.classList.contains('picked')) return;
  localStorage.setItem('studio.who-skipped', '1');
  welcomeQuiet();
  welcomeClose();
}

function welcomePick(card, id) {
  const back = card.closest('#welcomeSheet');
  if (!back || back.classList.contains('picked')) return;
  back.classList.add('picked');
  back.querySelectorAll('.welcome-choice').forEach((item) => {
    const on = item === card;
    item.classList.toggle('on', on);
    item.setAttribute('aria-checked', String(on));
    const mark = item.querySelector('.welcome-choice-go');
    if (mark && !on) mark.remove();
    if (!on || mark) return;
    const tick = h('span', { class: 'welcome-choice-go', html: icon('check', 16) });
    item.append(tick);
    if (!motionCalm()) tick.animate([{ opacity: 0, transform: 'scale(0.6)' }, { opacity: 1, transform: 'none' }], { duration: 200, easing: getComputedStyle(document.documentElement).getPropertyValue('--ease-pop').trim() || 'ease-out' });
  });
  const after = back.after;
  setTimeout(
    () =>
      welcomeClose(() => {
        whoSet(id);
        welcomeNext(after);
      }),
    motionCalm() ? 60 : 220,
  );
}

function welcomeShow() {
  const line = (kind, text) => h('span', { class: `welcome-line ${kind}` }, h('span', { class: 'plain', text }), h('b', { text }));
  const bars = (widths, from) => h('span', { class: 'welcome-bars' }, ...widths.map((width, index) => h('i', { style: `--w:${width}%;--from:${from[index]};--n:${index}` })));
  return h(
    'div',
    { class: 'welcome-show', 'aria-hidden': 'true' },
    h(
      'div',
      { class: 'welcome-page' },
      line('title', 'Cities after dark'),
      bars([100, 100, 62], [0.82, 0.94, 0.7]),
      line('heading', 'Warm streets'),
      bars([100, 100, 100, 44], [0.9, 0.76, 0.96, 0.8]),
      h('span', { class: 'welcome-city', html: WELCOME_CITY }),
      h('span', { class: 'welcome-foot-note' }, h('b', { text: '1' }), h('i')),
      h('span', { class: 'welcome-number', text: '1' }),
    ),
    h('img', { class: 'welcome-hand', src: 'mani/point.svg', alt: '', draggable: 'false' }),
  );
}

function welcomeSheet(after = null) {
  if (document.getElementById('welcomeSheet')) return;
  const mine = whoAmI();
  const choices = WHO_CHOICES.map((item, index) => {
    const on = item.id === mine;
    const card = h(
      'button',
      { type: 'button', class: `welcome-choice list-row${on ? ' on' : ''}`, role: 'radio', 'aria-checked': String(on), 'data-who': item.id, style: `--i:${index}` },
      h('span', { class: 'welcome-choice-main' }, h('b', { text: item.name }), h('span', { text: item.note })),
      on ? h('span', { class: 'welcome-choice-go', html: icon('check', 16) }) : null,
    );
    card.addEventListener('click', () => welcomePick(card, item.id));
    return card;
  });
  const looks = welcomeLooks();
  const skip = h('button', { type: 'button', class: 'welcome-skip pill quiet', text: 'Skip', onclick: welcomeSkip });
  const back = h(
    'div',
    { id: 'welcomeSheet', class: 'keys-back' },
    h(
      'div',
      { class: 'keys-card welcome-card', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Welcome to Manicule' },
      welcomeShow(),
      h(
        'div',
        { class: 'welcome-main' },
        h('div', { class: 'welcome-head' }, h('img', { class: 'welcome-logo', src: 'brand-mark.png', alt: '' }), h('div', {}, h('div', { class: 'welcome-title', text: 'Welcome to Manicule' }), h('div', { class: 'welcome-sub', text: 'Just write. It formats itself.' }))),
        h('div', { class: 'welcome-ask', text: 'I write for' }),
        h('div', { class: 'welcome-choices', role: 'radiogroup', 'aria-label': 'I write for' }, ...choices),
        h('div', { class: 'welcome-foot' }, looks, skip),
      ),
    ),
  );
  back.after = after;
  document.body.append(back);
  (choices.find((card) => card.classList.contains('on')) || choices[0]).focus({ preventScroll: true });
}

function welcomeLooks() {
  const box = h('div', { class: 'welcome-looks', role: 'radiogroup', 'aria-label': 'Colours' });
  const paint = () =>
    box.querySelectorAll('.welcome-look').forEach((item) => {
      const on = item.dataset.pick === UI.theme;
      item.classList.toggle('on', on);
      item.setAttribute('aria-checked', String(on));
      item.tabIndex = on ? 0 : -1;
    });
  THEMES.forEach((theme, index) => {
    const look = h('button', { type: 'button', class: 'welcome-look', role: 'radio', title: theme.name, 'aria-label': theme.name, 'data-pick': theme.id, style: `--mat:${theme.mat};--paper:${theme.paper};--ink:${theme.ink};--i:${index}` }, h('span'));
    look.addEventListener('click', () => {
      UI.theme = theme.id;
      applyAppearance();
      paint();
    });
    box.append(look);
  });
  box.addEventListener('keydown', (event) => {
    const by = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    if (!by) return;
    event.preventDefault();
    event.stopPropagation();
    const all = [...box.children];
    const next = all[(all.indexOf(document.activeElement) + by + all.length) % all.length];
    next.click();
    next.focus();
  });
  paint();
  return box;
}

function welcomeAsk() {
  if (!localStorage.getItem('studio.welcomed') || localStorage.getItem('studio.who-skipped') || whoAmI() || !document.documentElement.classList.contains('home')) return;
  if (document.querySelector('.keys-back:not(.leaving), .theme-pick:not(.leaving), .tour:not(.leaving)')) return;
  welcomeSheet();
}

document.addEventListener(
  'keydown',
  (event) => {
    const back = document.getElementById('welcomeSheet');
    if (!back) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      welcomeSkip();
      return;
    }
    if (document.activeElement && document.activeElement.closest('.welcome-looks')) return;
    const cards = [...back.querySelectorAll('.welcome-choice')];
    const at = cards.indexOf(document.activeElement);
    if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && cards.length) {
      event.preventDefault();
      const next = at < 0 ? 0 : (at + (event.key === 'ArrowDown' ? 1 : -1) + cards.length) % cards.length;
      cards[next].focus();
    }
  },
  true,
);
