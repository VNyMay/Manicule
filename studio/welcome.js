const WHO_CHOICES = [
  { id: 'school', icon: 'page', name: 'School', note: 'Essays and reports' },
  { id: 'ib', icon: 'bibliography', name: 'IB Diploma', note: 'EE, TOK and IAs' },
  { id: 'university', icon: 'sources', name: 'University', note: 'Papers and reports' },
  { id: 'teaching', icon: 'checklist', name: 'Teaching', note: 'Worksheets and handouts' },
  { id: 'work', icon: 'file', name: 'Work or personal', note: 'Letters and documents' },
];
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
  setTimeout(() => welcomeClose(() => whoSet(id)), motionCalm() ? 60 : 220);
}

function welcomeSheet() {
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
  const colours = h('button', { type: 'button', class: 'welcome-link pill quiet small', text: 'Choose colours' });
  colours.addEventListener('click', () =>
    welcomeClose(() => {
      localStorage.removeItem('studio.themed');
      pickTheme();
    }),
  );
  const back = h(
    'div',
    { id: 'welcomeSheet', class: 'keys-back' },
    h(
      'div',
      { class: 'keys-card welcome-card' },
      h('div', { class: 'welcome-head' }, h('img', { class: 'welcome-logo', src: 'brand-mark.png', alt: '' }), h('div', {}, h('div', { class: 'welcome-title', text: 'Welcome to Manicule' }), h('div', { class: 'welcome-sub', text: 'Just write. It formats itself.' }))),
      h('div', { class: 'welcome-ask', text: 'I write for' }),
      h('div', { class: 'welcome-choices', role: 'radiogroup', 'aria-label': 'I write for' }, ...choices),
      h('div', { class: 'welcome-foot' }, colours),
    ),
  );
  document.body.append(back);
  (choices.find((card) => card.classList.contains('on')) || choices[0]).focus({ preventScroll: true });
}

function welcomeAsk() {
  if (!localStorage.getItem('studio.welcomed') || whoAmI() || !document.documentElement.classList.contains('home')) return;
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
      welcomeClose();
      return;
    }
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
