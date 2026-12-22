const GALLERY = { items: null, busy: false, dropping: null };

function galleryNode() {
  let node = document.getElementById('gallery');
  if (node) return node;
  node = h('section', { id: 'gallery', class: 'on-mat', hidden: true, role: 'dialog', 'aria-modal': 'true', 'aria-label': 'New document' });
  node.addEventListener('keydown', galleryKeys);
  document.body.append(node);
  return node;
}

const GALLERY_WORDS = {
  'science-ia': 'lab experiment practical biology chemistry physics ess sehs investigation research question data',
  'lab-report': 'lab experiment practical science biology chemistry physics method results',
  'maths-ia': 'math mathematics exploration aa ai analysis applications',
  'cs-ia': 'computer science programming code coding software solution project',
  'business-ia': 'business management economics company organisation',
  'digital-society-ia': 'digital society technology inquiry',
  'history-ia': 'history historical investigation sources',
  'extended-essay': 'ee research 4000 words',
  'tok-essay': 'theory of knowledge prescribed title',
  'tok-exhibition': 'theory of knowledge objects prompt',
  'cas-reflection': 'creativity activity service',
  'cas-project': 'creativity activity service',
  'english-essay': 'literature language lang lit paper hl essay',
  'english-io': 'oral io literature language global issue',
  'french-writing': 'language b francais writing',
  'arabic-writing': 'language b writing',
  report: 'business science write-up',
  essay: 'general writing',
  'research-paper': 'academic article journal university thesis abstract study',
  letter: 'formal cover application business mail',
  worksheet: 'quiz test exam questions teacher handout class answer key',
};

const GALLERY_USED = 'studio.templatesUsed';

function galleryUsed() {
  try {
    const list = JSON.parse(localStorage.getItem(GALLERY_USED) || '[]');
    return Array.isArray(list) ? list.filter((id) => typeof id === 'string' && id) : [];
  } catch (error) {
    return [];
  }
}

function galleryRemember(id) {
  if (id) localStorage.setItem(GALLERY_USED, JSON.stringify([id, ...galleryUsed().filter((item) => item !== id)].slice(0, 5)));
}

function galleryTwin(id) {
  return [...document.querySelectorAll('#gallery [data-group="Recent"] .g-card')].find((card) => card.dataset.template === id);
}

function galleryDrop(item, cell) {
  galleryCommit();
  cell.hidden = true;
  const twin = galleryTwin(item.id);
  if (twin) twin.hidden = true;
  GALLERY.dropping = { item, cell, timer: setTimeout(galleryCommit, 7400) };
  toast('Template removed', false, [{ label: 'Undo', run: galleryUndo }]);
}

function galleryUndo() {
  const drop = GALLERY.dropping;
  if (!drop) return;
  clearTimeout(drop.timer);
  GALLERY.dropping = null;
  drop.cell.hidden = false;
  const twin = galleryTwin(drop.item.id);
  if (twin) twin.hidden = false;
}

async function galleryCommit() {
  const drop = GALLERY.dropping;
  if (!drop) return;
  clearTimeout(drop.timer);
  GALLERY.dropping = null;
  const answer = await api('/api/remove_template', { id: drop.item.id }).catch(() => ({ error: 'Could not remove the template' }));
  const twin = galleryTwin(drop.item.id);
  if (answer.error) {
    drop.cell.hidden = false;
    if (twin) twin.hidden = false;
    toast(answer.error.replace(/^\w+: /, ''), true);
    return;
  }
  GALLERY.items = (GALLERY.items || []).filter((item) => item.id !== drop.item.id);
  drop.cell.remove();
  if (twin) twin.remove();
}

function galleryCard(item, plain = false) {
  const paper = item.id
    ? h('span', { class: 'g-paper' }, item.thumb ? h('img', { src: item.thumb, alt: '', draggable: 'false' }) : null)
    : h('span', { class: 'g-paper g-blank', html: icon('plus', 28) });
  const card = h(
    'button',
    {
      type: 'button',
      class: `g-card${item.mine ? ' mine' : ''}`,
      'data-template': item.id,
      'data-words': GALLERY_WORDS[item.id] || '',
      'aria-label': item.note ? `${item.name}, ${item.note}` : item.name,
      onclick: () => createFrom(item),
    },
    paper,
    h('span', { class: 'g-name', text: item.name }),
    h('span', { class: 'g-note', text: item.note || '' }),
  );
  if (!item.mine || plain === true) return card;
  const cell = h('div', { class: 'g-slot' }, card);
  const drop = h('button', { type: 'button', class: 'g-drop round small', title: 'Remove template', 'aria-label': `Remove ${item.name}`, html: icon('trash', 15) });
  drop.addEventListener('click', (event) => {
    event.stopPropagation();
    galleryDrop(item, cell);
  });
  cell.append(drop);
  return cell;
}

function galleryJump(node, sections) {
  const box = h('div', { class: 'g-jump', role: 'group', 'aria-label': 'Go to' });
  const thumb = h('span', { class: 'g-jump-thumb', 'aria-hidden': 'true' });
  const near = new Set();
  let held = 0;
  let now = '';
  const shown = () => sections.filter((section) => !section.hidden);
  const mark = (name) => {
    if (name === now) return;
    now = name;
    box.querySelectorAll('button').forEach((button) => {
      button.classList.toggle('on', button.dataset.to === name);
      if (button.dataset.to !== name) return;
      thumb.style.width = `${button.offsetWidth}px`;
      thumb.style.translate = `${button.offsetLeft}px 0`;
    });
  };
  const follow = () => {
    if (held) return;
    const list = shown();
    const end = node.scrollTop > 4 && node.scrollTop + node.clientHeight >= node.scrollHeight - 4;
    const top = end ? list[list.length - 1] : list.find((section) => near.has(section));
    if (top) mark(top.dataset.group);
  };
  const free = () => {
    clearTimeout(held);
    held = 0;
  };
  const draw = () => {
    const list = shown();
    box.hidden = list.length < 2;
    now = '';
    box.replaceChildren(
      thumb,
      ...list.map((section) => {
        const button = h('button', { type: 'button', 'data-to': section.dataset.group, text: section.querySelector('.g-group').textContent });
        button.addEventListener('click', () => {
          mark(section.dataset.group);
          clearTimeout(held);
          held = setTimeout(free, 900);
          node.scrollTo({ top: section === list[0] ? 0 : section.offsetTop - parseFloat(getComputedStyle(node).scrollPaddingTop), behavior: motionCalm() ? 'auto' : 'smooth' });
        });
        return button;
      }),
    );
    if (box.isConnected) follow();
  };
  const watch = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => (entry.isIntersecting ? near.add(entry.target) : near.delete(entry.target)));
      follow();
    },
    { root: node, rootMargin: '-96px 0px -60% 0px' },
  );
  sections.forEach((section) => watch.observe(section));
  node.onscroll = () => {
    node.classList.toggle('scrolled', node.scrollTop > 4);
    if (node.scrollTop + node.clientHeight >= node.scrollHeight - 4) follow();
  };
  node.onscrollend = () => {
    if (held) free();
  };
  if (GALLERY.watch) GALLERY.watch.disconnect();
  GALLERY.watch = watch;
  draw();
  return { box, draw, ready: () => { now = ''; follow(); requestAnimationFrame(() => box.classList.add('ready')); } };
}

layer(() => Boolean(document.querySelector('#templateSheet:not(.leaving)')), () => conceal(document.querySelector('#templateSheet:not(.leaving)'), true));

function saveAsTemplate() {
  if (!S.name) return;
  const back = h('div', { id: 'templateSheet', class: 'keys-back' });
  const input = h('input', { type: 'text', class: 'fpop-input', placeholder: 'Template name', spellcheck: 'false' });
  input.value = String(S.title || S.name || '').replace(/\.txt$/i, '');
  const go = h('button', { type: 'button', class: 'pill solid', text: 'Save' });
  const save = async () => {
    const name = input.value.trim();
    if (!name) return input.focus();
    if (go.classList.contains('busy')) return;
    go.classList.add('busy');
    await saveNow();
    const page = S.pages && S.pages[0] ? String(S.pages[0].url).split('/').pop() : '';
    const answer = await api('/api/save_template', { name, page }).catch(() => ({ error: 'Could not save the template' }));
    go.classList.remove('busy');
    if (answer.error) {
      toast(answer.error.replace(/^\w+: /, ''), true);
      return;
    }
    GALLERY.items = null;
    conceal(back, true);
    toast('Saved as a template', 'ok');
  };
  go.addEventListener('click', save);
  input.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key === 'Enter') save();
    if (event.key === 'Escape') conceal(back, true);
  });
  const card = h(
    'div',
    { class: 'keys-card tpl-card' },
    h('div', { class: 'keys-head' }, h('span', { text: 'Save as template' }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: () => conceal(back, true) })),
    input,
    h('div', { class: 'news-foot' }, go),
  );
  back.append(card);
  back.addEventListener('mousedown', (event) => {
    if (event.target === back) conceal(back, true);
  });
  document.body.append(back);
  setTimeout(() => {
    input.focus();
    input.select();
  }, 20);
}

async function openGallery(focusGroup = '') {
  const node = galleryNode();
  galleryCommit();
  if (!GALLERY.items) {
    try {
      GALLERY.items = (await api('/api/starters')).items || [];
    } catch (error) {
      GALLERY.items = [];
    }
  }
  const ib = whoIB();
  const order = ib ? ['Mine', 'Core', 'Subjects', 'Languages', 'General'] : ['Mine', 'General', ...WHO_IB_GROUPS];
  const blank = { id: '', name: 'Blank', note: '' };
  const items = GALLERY.items;
  const used = galleryUsed().map((id) => items.find((item) => item.id === id)).filter(Boolean);
  const names = [...new Set([...order, ...items.map((item) => item.group || 'General')])].filter((name) => items.some((item) => (item.group || 'General') === name));
  if (used.length || !names.length) names.unshift('Recent');
  const sections = names.map((name, index) => {
    const list = name === 'Recent' ? used : items.filter((item) => (item.group || 'General') === name);
    if (!index) list.unshift(blank);
    const quiet = !ib && WHO_IB_GROUPS.includes(name);
    return h('div', { class: 'g-section', style: `--g:${index}`, 'data-group': name, ...(quiet ? { 'data-quiet': '1', hidden: true } : {}) }, h('h3', { class: 'g-group', text: name === 'Mine' ? 'My templates' : name }), h('div', { class: 'g-grid' }, list.map((item) => galleryCard(item, name === 'Recent'))));
  });
  const search = h('input', { type: 'search', class: 'g-search recent-search', placeholder: 'Search templates', spellcheck: 'false', 'aria-label': 'Search templates' });
  const cells = sections.flatMap((section) => [...section.querySelector('.g-grid').children]);
  const cards = cells.map((cell) => (cell.matches('.g-card') ? cell : cell.querySelector('.g-card')));
  const cardOf = (cell) => (cell.matches('.g-card') ? cell : cell.querySelector('.g-card'));
  search.addEventListener('input', () => {
    const term = search.value.trim().toLowerCase();
    const hits = new Set();
    sections.forEach((section) => {
      if (term && section.dataset.group === 'Recent') return;
      section.querySelectorAll('.g-card').forEach((card) => {
        const hit = !term || card.textContent.toLowerCase().includes(term) || section.dataset.group.toLowerCase().includes(term) || (card.dataset.words || '').split(' ').some((word) => word.startsWith(term)) || (card.dataset.words || '').includes(` ${term}`);
        if (hit) hits.add(card);
      });
    });
    const none = Boolean(term) && !hits.size;
    if (none) {
      const blank = cards.find((card) => card.dataset.template === '');
      if (blank) hits.add(blank);
    }
    filterList(cells.filter((cell) => cell.isConnected && !(GALLERY.dropping && GALLERY.dropping.cell === cell)), (cell) => hits.has(cardOf(cell)), () => {
      sections.forEach((section) => {
        section.hidden = (!term && section.dataset.quiet === '1' && more.getAttribute('aria-expanded') !== 'true') || ![...section.querySelectorAll('.g-card')].some((card) => hits.has(card));
      });
      empty.hidden = !none;
      more.hidden = Boolean(term) || !tucked.length;
    });
    jump.box.classList.toggle('off', Boolean(term));
  });
  const empty = h('p', { class: 'g-empty', hidden: true, text: 'No matching templates' });
  const tucked = sections.filter((section) => section.dataset.quiet === '1');
  const more = h('button', { type: 'button', class: 'g-more pill quiet small', 'aria-expanded': 'false', hidden: !tucked.length, html: `${icon('plus', 15)}<span>IB Diploma templates</span>` });
  more.addEventListener('click', () => {
    const open = more.getAttribute('aria-expanded') !== 'true';
    more.setAttribute('aria-expanded', String(open));
    more.firstElementChild.outerHTML = icon(open ? 'minus' : 'plus', 15);
    const calm = motionCalm() || document.documentElement.classList.contains('lite');
    if (!calm) more.firstElementChild.animate([{ rotate: open ? '-90deg' : '90deg', opacity: 0.3 }, { rotate: '0deg', opacity: 1 }], { duration: 260, easing: MOTION_EASE });
    tucked.forEach((section) => {
      section.getAnimations().forEach((anim) => anim.cancel());
      if (open) {
        section.hidden = false;
        if (calm) return;
        section.animate([{ height: '0px', opacity: 0, overflow: 'hidden' }, { height: `${section.offsetHeight}px`, opacity: 1, overflow: 'hidden' }], { duration: 380, easing: MOTION_EASE });
        [...section.querySelectorAll('.g-card')].slice(0, 16).forEach((card, index) => card.animate([{ opacity: 0, translate: '0 10px' }, { opacity: 1, translate: '0 0' }], { duration: 300, delay: 60 + index * 22, easing: MOTION_EASE, fill: 'backwards' }));
        return;
      }
      if (calm || section.hidden) {
        section.hidden = true;
        return;
      }
      section.animate([{ height: `${section.offsetHeight}px`, opacity: 1, overflow: 'hidden' }, { height: '0px', opacity: 0, overflow: 'hidden' }], { duration: 260, easing: 'cubic-bezier(0.4, 0, 0.2, 1)' }).onfinish = () => {
        section.hidden = true;
      };
    });
    if (open) requestAnimationFrame(() => more.scrollIntoView({ block: 'start', behavior: 'smooth' }));
    setTimeout(jump.draw, open || calm ? 0 : 280);
  });
  const jump = galleryJump(node, sections);
  search.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      const first = cards.find((card) => !card.hidden && !card.closest('[hidden]'));
      if (first) first.click();
    }
  });
  node.classList.remove('scrolled');
  node.replaceChildren(
    h(
      'div',
      { class: 'g-head' },
      h('h2', { class: 'g-title', text: 'New document' }),
      jump.box,
      search,
      h('button', { type: 'button', class: 'round g-close', title: 'Close (Esc)', 'aria-label': 'Close', html: icon('close', 18), onclick: closeGallery }),
    ),
    h(
      'div',
      { class: 'g-wrap' },
      empty,
      ...sections.filter((section) => !tucked.includes(section)),
      more,
      ...tucked,
    ),
  );
  reveal(node);
  jump.ready();
  document.documentElement.classList.add('gallery-open');
  const target = focusGroup && sections.find((section) => section.dataset.group === focusGroup);
  if (target) {
    requestAnimationFrame(() => {
      target.scrollIntoView({ block: 'start', behavior: 'smooth' });
      target.classList.add('g-flash');
      setTimeout(() => target.classList.remove('g-flash'), 1600);
      const first = target.querySelector('.g-card');
      if (first) first.focus({ preventScroll: true });
    });
    return;
  }
  (cards.find((card) => card.dataset.template === '' && !card.closest('[hidden]')) || cards[0]).focus({ preventScroll: true });
}

function closeGallery() {
  const node = document.getElementById('gallery');
  if (shut(node)) return;
  galleryCommit();
  conceal(node);
  document.documentElement.classList.remove('gallery-open');
  const back = document.getElementById('newEssay');
  if (back && !back.closest('[hidden]')) back.focus({ preventScroll: true });
}

function galleryOpen() {
  return !shut(document.getElementById('gallery'));
}

async function createFrom(item, source = null) {
  if (GALLERY.busy) return;
  GALLERY.busy = true;
  const node = galleryNode();
  const tiles = document.getElementById('startTiles');
  const picked = source ? [source] : [...document.querySelectorAll('#gallery .g-card, #startTiles .home-tile, #recent .home-new')].filter((card) => card.dataset.template === item.id);
  node.classList.add('busy');
  if (tiles) tiles.classList.add('busy');
  picked.forEach((card) => {
    card.classList.add('picked', 'opening');
    card.setAttribute('aria-busy', 'true');
  });
  let made = false;
  try {
    let state = await api('/api/new', item.id ? { template: item.id } : {});
    if (state.error) throw new Error(state.error.replace(/^\w+: /, ''));
    if (!item.id && typeof classicNew === 'function') state = await classicNew(state);
    galleryRemember(item.id);
    conceal(node);
    made = true;
    load(state);
  } catch (error) {
    toast(error.message || 'Could not create the document', true);
  } finally {
    const settle = () => {
      if (made && !galleryOpen()) document.documentElement.classList.remove('gallery-open');
      GALLERY.busy = false;
      node.classList.remove('busy');
      if (tiles) tiles.classList.remove('busy');
      picked.forEach((card) => {
        card.classList.remove('picked', 'opening');
        card.removeAttribute('aria-busy');
      });
    };
    if (typeof homeAfter === 'function') homeAfter(settle);
    else settle();
  }
}

function galleryBelow(cards, from, down) {
  const box = from.getBoundingClientRect();
  const row = cards
    .map((card) => ({ card, box: card.getBoundingClientRect() }))
    .filter((item) => (down ? item.box.top > box.bottom - 4 : item.box.bottom < box.top + 4));
  if (!row.length) return from;
  const edge = down ? Math.min(...row.map((item) => item.box.top)) : Math.max(...row.map((item) => item.box.top));
  const line = row.filter((item) => Math.abs(item.box.top - edge) < 4);
  const middle = box.left + box.width / 2;
  return line.reduce((best, item) => (Math.abs(item.box.left + item.box.width / 2 - middle) < Math.abs(best.box.left + best.box.width / 2 - middle) ? item : best)).card;
}

function galleryKeys(event) {
  const cards = [...event.currentTarget.querySelectorAll('.g-card')].filter((card) => card.getClientRects().length);
  const index = cards.indexOf(document.activeElement);
  if (index < 0) return;
  if (event.key.length === 1 && event.key.trim() && !event.ctrlKey && !event.metaKey && !event.altKey) {
    const search = event.currentTarget.querySelector('.g-search');
    if (!search) return;
    event.preventDefault();
    search.focus({ preventScroll: true });
    search.value += event.key;
    search.dispatchEvent(new Event('input'));
    return;
  }
  let next;
  if (event.key === 'ArrowUp' || event.key === 'ArrowDown') next = galleryBelow(cards, cards[index], event.key === 'ArrowDown');
  else {
    const step = { ArrowLeft: -1, ArrowRight: 1, Home: -index, End: cards.length - 1 - index }[event.key];
    if (step === undefined) return;
    next = cards[Math.max(0, Math.min(cards.length - 1, index + step))];
  }
  event.preventDefault();
  next.focus();
  next.scrollIntoView({ block: 'nearest' });
}

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && galleryOpen()) {
    event.preventDefault();
    event.stopPropagation();
    closeGallery();
  }
}, true);
