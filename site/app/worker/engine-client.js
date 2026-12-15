const YIELD = '<script>if(window.mermaid){const draw=mermaid.render.bind(mermaid);mermaid.render=async(...a)=>{await new Promise((r)=>setTimeout(r,0));return draw(...a);};}</script>';

export class EngineClient {
  constructor({ base = new URL('./dist/', import.meta.url).href, runners = {}, snapshot = true, timeout = 90000 } = {}) {
    this.base = base;
    this.timeout = timeout;
    this.runners = { dom: (input) => this.dom(input), ...runners };
    this.calls = new Map();
    this.next = 1;
    this.seq = 0;
    this.worker = new Worker(new URL('./engine-worker.js', import.meta.url), { type: 'module' });
    this.worker.onmessage = ({ data }) => this.receive(data);
    this.worker.onerror = (event) => this.fail(event.message || 'the engine worker stopped');
    this.ready = this.call('init', { base, runners: Object.keys(runners), snapshot });
  }

  call(type, fields = {}, transfer = []) {
    const id = this.next;
    this.next += 1;
    const limit = type === 'init' ? Math.max(this.timeout, 240000) : this.timeout;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        if (!this.calls.has(id)) return;
        this.calls.delete(id);
        reject(new Error(`the engine did not answer (${type})`));
      }, limit);
      const done = (callback) => (value) => {
        clearTimeout(timer);
        callback(value);
      };
      this.calls.set(id, { resolve: done(resolve), reject: done(reject) });
      this.worker.postMessage({ type, id, ...fields }, transfer);
    });
  }

  receive(message) {
    if (message.type === 'job') {
      this.job(message);
      return;
    }
    const call = this.calls.get(message.id);
    if (!call) return;
    this.calls.delete(message.id);
    if (message.type === 'failed') call.reject(new Error(message.error));
    else call.resolve(message);
  }

  fail(error) {
    for (const call of this.calls.values()) call.reject(new Error(error));
    this.calls.clear();
  }

  async job({ job, kind, input }) {
    try {
      const runner = this.runners[kind];
      if (!runner) throw new Error(`no page runner for '${kind}'`);
      const output = await runner(input);
      this.worker.postMessage({ type: 'answer', job, ok: true, output });
    } catch (error) {
      this.worker.postMessage({ type: 'answer', job, ok: false, error: String((error && error.message) || error) });
    }
  }

  compile(path, source = null, studio = false) {
    return this.call('compile', { path, source, studio });
  }

  preview(path, source, studio = true) {
    this.seq += 1;
    return this.call('compile', { path, source, studio, seq: this.seq });
  }

  files(files, remove = []) {
    const transfer = files.map((file) => file.data).filter((data) => data instanceof ArrayBuffer);
    return this.call('files', { files, remove }, transfer);
  }

  archive(url, dir) {
    return this.call('archive', { url: new URL(url, location.href).href, dir });
  }

  read(path) {
    return this.call('read', { path }).then((message) => message.data);
  }

  bytes(path) {
    return this.call('read', { path, binary: true }).then((message) => new Uint8Array(message.data));
  }

  page(path) {
    return this.call('read', { path, rewrite: true }).then((message) => ({ html: message.data, urls: message.urls }));
  }

  packages(names) {
    return this.call('packages', { names });
  }

  python(code) {
    return this.call('python', { code }).then((message) => message.data);
  }

  dom({ html, wait }) {
    const page = html.replace(/(<script src=['"][^'"]*mermaid[^'"]*['"]><\/script>)/, `$1${YIELD}`);
    return new Promise((resolve, reject) => {
      const frame = document.createElement('iframe');
      frame.setAttribute('aria-hidden', 'true');
      frame.tabIndex = -1;
      frame.style.cssText = 'position:absolute;left:-10000px;top:0;width:800px;height:600px;border:0';
      const begin = performance.now();
      const finish = (callback, value) => {
        frame.remove();
        callback(value);
      };
      frame.onload = () => {
        const check = () => {
          const doc = frame.contentDocument;
          if (!doc) finish(reject, new Error('the drawing frame closed'));
          else if (!wait || doc.title === 'done') finish(resolve, doc.documentElement.outerHTML);
          else if (performance.now() - begin > this.timeout) finish(reject, new Error('drawing timed out'));
          else setTimeout(check, 10);
        };
        check();
      };
      frame.srcdoc = page;
      document.body.append(frame);
    });
  }

  terminate() {
    this.worker.terminate();
    this.fail('the engine worker was stopped');
  }
}
