(() => {
  const STAMP = 'studio.prefs-changed';
  const saved = window.SAVED_PREFS || {};
  const run = localStorage.getItem('run');
  if (window.SAVED_RUN && run !== window.SAVED_RUN) {
    if (run) Object.keys(localStorage).forEach((key) => key.startsWith('studio.') && localStorage.removeItem(key));
    localStorage.setItem('run', window.SAVED_RUN);
  }
  const newer = (Number(saved[STAMP]) || 0) >= (Number(localStorage.getItem(STAMP)) || 0);
  if (newer) Object.keys(saved).forEach((key) => localStorage.setItem(key, saved[key]));
  const set = Storage.prototype.setItem;
  const remove = Storage.prototype.removeItem;
  let timer = 0;
  const send = (leaving = false) => {
    timer = 0;
    const out = {};
    for (let i = 0; i < localStorage.length; i += 1) {
      const key = localStorage.key(i);
      if (key.startsWith('studio.')) out[key] = localStorage.getItem(key);
    }
    const body = JSON.stringify(out);
    const keepalive = leaving === true && new TextEncoder().encode(body).length < 16000;
    fetch('/api/prefs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body, keepalive }).catch(() => null);
  };
  const push = () => {
    clearTimeout(timer);
    timer = setTimeout(send, 250);
  };
  const flush = () => {
    if (!timer) return;
    clearTimeout(timer);
    send(true);
  };
  window.addEventListener('pagehide', flush);
  window.addEventListener('beforeunload', flush);
  const changed = () => {
    set.call(localStorage, STAMP, String(Math.max(Date.now(), (Number(localStorage.getItem(STAMP)) || 0) + 1)));
    push();
  };
  Storage.prototype.setItem = function (key, value) {
    set.call(this, key, value);
    if (this === localStorage && String(key).startsWith('studio.') && key !== STAMP) changed();
  };
  Storage.prototype.removeItem = function (key) {
    remove.call(this, key);
    if (this === localStorage && String(key).startsWith('studio.') && key !== STAMP) changed();
  };
  if (!newer || Object.keys(saved).length === 0) push();
})();
