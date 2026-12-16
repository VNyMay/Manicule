export const CLOUD_KEYS = { onedrive: '', gdrive: '', dropbox: '' };
export const CLOUD_NAMES = { onedrive: 'OneDrive', gdrive: 'Google Drive', dropbox: 'Dropbox' };
export const CLOUD_AT = '/Cloud';

const PREFIX = 'manicule-cloud';
const FRESH = 15000;
const SMALL = 4 * 1024 * 1024;
const FOLDER = 'application/vnd.google-apps.folder';

const AUTH = {
  onedrive: {
    url: 'https://login.microsoftonline.com/common/oauth2/v2.0/authorize',
    token: 'https://login.microsoftonline.com/common/oauth2/v2.0/token',
    scope: 'offline_access Files.ReadWrite User.Read',
    code: true,
  },
  dropbox: {
    url: 'https://www.dropbox.com/oauth2/authorize',
    token: 'https://api.dropboxapi.com/oauth2/token',
    code: true,
    extra: { token_access_type: 'offline' },
  },
  gdrive: {
    url: 'https://accounts.google.com/o/oauth2/v2/auth',
    scope: 'https://www.googleapis.com/auth/drive',
    code: false,
  },
};

export class CloudGone extends Error {
  constructor(kind) {
    super(`Reconnect ${CLOUD_NAMES[kind]}`);
    this.name = 'CloudGone';
    this.kind = kind;
  }
}

export class CloudClash extends Error {
  constructor(path) {
    super(`Changed somewhere else: ${path}`);
    this.name = 'CloudClash';
  }
}

export class CloudDown extends Error {
  constructor(kind, status = 0) {
    super(`Could not reach ${CLOUD_NAMES[kind]}`);
    this.name = 'CloudDown';
    this.status = status;
  }
}

const clean = (path) => {
  const out = [];
  for (const part of String(path).replaceAll('\\', '/').split('/')) {
    if (!part || part === '.') continue;
    if (part === '..') out.pop();
    else out.push(part);
  }
  return `/${out.join('/')}`;
};
const parentOf = (path) => {
  const at = clean(path).lastIndexOf('/');
  return at <= 0 ? '/' : clean(path).slice(0, at);
};
const nameOf = (path) => clean(path).slice(clean(path).lastIndexOf('/') + 1);
const joined = (...items) => clean(items.join('/'));
const inside = (base, path) => (base === '/' ? path !== '/' : path.startsWith(`${base}/`));
const keyOf = (path) => clean(path).toLowerCase();
const encodePath = (path) => clean(path).split('/').map((part) => encodeURIComponent(part)).join('/');
const headerJson = (value) => JSON.stringify(value).replace(/[\u007f-￿]/g, (char) => `\\u${char.charCodeAt(0).toString(16).padStart(4, '0')}`);
const toBytes = (data) => (data instanceof Uint8Array ? data : typeof data === 'string' ? new TextEncoder().encode(data) : new Uint8Array(data));
const base64url = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');

function memoryKv() {
  const map = new Map();
  return { get: (key) => (map.has(key) ? map.get(key) : null), set: (key, value) => map.set(key, value), drop: (key) => map.delete(key) };
}

export function browserKv() {
  const local = globalThis.localStorage;
  if (!local) return memoryKv();
  return {
    get: (key) => {
      try {
        const raw = local.getItem(`${PREFIX}:${key}`);
        return raw === null ? null : JSON.parse(raw);
      } catch (error) {
        return null;
      }
    },
    set: (key, value) => {
      try {
        local.setItem(`${PREFIX}:${key}`, JSON.stringify(value));
      } catch (error) {}
    },
    drop: (key) => {
      try {
        local.removeItem(`${PREFIX}:${key}`);
      } catch (error) {}
    },
  };
}

export function createAuth(options = {}) {
  const kv = options.kv || browserKv();
  const keys = { ...CLOUD_KEYS, ...(options.keys || {}) };
  const fetcher = options.fetch || ((...args) => globalThis.fetch(...args));
  const clock = options.clock || (() => Date.now());
  const back = options.redirect || (() => `${globalThis.location.origin}${globalThis.location.pathname}`);
  const random = options.random || ((size) => base64url(globalThis.crypto.getRandomValues(new Uint8Array(size))));
  const refreshing = new Map();

  const kinds = () => Object.keys(AUTH).filter((kind) => keys[kind]);
  const saved = (kind) => kv.get(`token:${kind}`);
  const connected = () => Object.keys(AUTH).filter((kind) => saved(kind));

  async function challenge(verifier) {
    const digest = await globalThis.crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier));
    return base64url(new Uint8Array(digest));
  }

  async function start(kind, { quiet = false, from = '' } = {}) {
    const auth = AUTH[kind];
    if (!auth || !keys[kind]) throw new Error('Not available here');
    const state = `mc.${kind}.${random(12)}`;
    const verifier = random(48);
    kv.set('pending', { kind, state, verifier, from, quiet, at: clock() });
    const query = new URLSearchParams({ client_id: keys[kind], redirect_uri: back(), state });
    if (auth.code) {
      query.set('response_type', 'code');
      query.set('code_challenge', await challenge(verifier));
      query.set('code_challenge_method', 'S256');
    } else {
      query.set('response_type', 'token');
      query.set('include_granted_scopes', 'true');
    }
    if (auth.scope) query.set('scope', auth.scope);
    for (const [name, value] of Object.entries(auth.extra || {})) query.set(name, value);
    const hint = saved(kind)?.hint;
    if (quiet) query.set('prompt', 'none');
    else if (kind !== 'dropbox') query.set('prompt', 'select_account');
    if (hint && kind !== 'dropbox') query.set('login_hint', hint);
    return `${auth.url}?${query}`;
  }

  async function exchange(kind, form) {
    const auth = AUTH[kind];
    const body = new URLSearchParams({ client_id: keys[kind], ...form });
    const response = await fetcher(auth.token, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: body.toString() });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.access_token) {
      const error = new CloudGone(kind);
      error.detail = data.error || response.status;
      throw error;
    }
    return data;
  }

  function keep(kind, data, old = {}) {
    const token = {
      access: data.access_token,
      expires: clock() + Math.max(60, Number(data.expires_in) || 3600) * 1000 - 60000,
      refresh: data.refresh_token || old.refresh || null,
      hint: old.hint || null,
      name: old.name || null,
      at: old.at || clock(),
    };
    kv.set(`token:${kind}`, token);
    return token;
  }

  async function finish(href) {
    const pending = kv.get('pending');
    if (!pending) return null;
    const url = new URL(href);
    const values = new URLSearchParams(url.search);
    for (const [name, value] of new URLSearchParams(url.hash.replace(/^#/, ''))) values.set(name, value);
    const state = values.get('state');
    if (!state || state !== pending.state) return null;
    kv.drop('pending');
    const kind = pending.kind;
    const result = { kind, from: pending.from, quiet: pending.quiet, ok: false };
    if (values.get('error')) {
      result.error = values.get('error');
      if (pending.quiet) kv.set(`renew:${kind}`, clock());
      return result;
    }
    try {
      const old = saved(kind) || {};
      if (AUTH[kind].code) {
        const code = values.get('code');
        if (!code) return result;
        keep(kind, await exchange(kind, { grant_type: 'authorization_code', code, redirect_uri: back(), code_verifier: pending.verifier }), old);
      } else {
        if (!values.get('access_token')) return result;
        keep(kind, { access_token: values.get('access_token'), expires_in: values.get('expires_in') }, old);
      }
      kv.drop(`renew:${kind}`);
      result.ok = true;
    } catch (error) {
      result.error = String(error.detail || error.message);
    }
    return result;
  }

  async function refresh(kind) {
    const token = saved(kind);
    if (!token) throw new CloudGone(kind);
    if (!token.refresh) {
      kv.set(`token:${kind}`, { ...token, expires: 0 });
      throw new CloudGone(kind);
    }
    if (!refreshing.has(kind)) {
      const run = exchange(kind, { grant_type: 'refresh_token', refresh_token: token.refresh, ...(AUTH[kind].scope ? { scope: AUTH[kind].scope } : {}) })
        .then((data) => keep(kind, data, token))
        .catch((error) => {
          if (error instanceof CloudGone) kv.set(`token:${kind}`, { ...token, expires: 0, refresh: null });
          throw error;
        })
        .finally(() => refreshing.delete(kind));
      refreshing.set(kind, run);
    }
    return refreshing.get(kind);
  }

  async function access(kind) {
    const token = saved(kind);
    if (!token) throw new CloudGone(kind);
    if (token.access && token.expires > clock()) return token.access;
    return (await refresh(kind)).access;
  }

  function expire(kind) {
    const token = saved(kind);
    if (token) kv.set(`token:${kind}`, { ...token, expires: 0 });
  }

  function usable(kind) {
    const token = saved(kind);
    return Boolean(token && ((token.access && token.expires > clock()) || token.refresh));
  }

  function needsRenew(kind) {
    const token = saved(kind);
    if (!token || usable(kind)) return false;
    const tried = kv.get(`renew:${kind}`);
    return !tried || clock() - tried > 10 * 60 * 1000;
  }

  function label(kind, name, hint) {
    const token = saved(kind);
    if (token) kv.set(`token:${kind}`, { ...token, name: name || token.name, hint: hint || token.hint });
  }

  function forget(kind) {
    kv.drop(`token:${kind}`);
    kv.drop(`renew:${kind}`);
  }

  async function call(kind, url, init = {}, again = true) {
    const token = await access(kind);
    let response;
    try {
      response = await fetcher(url, { ...init, headers: { ...(init.headers || {}), Authorization: `Bearer ${token}` } });
    } catch (error) {
      throw new CloudDown(kind);
    }
    if (response.status === 401 && again) {
      expire(kind);
      return call(kind, url, init, false);
    }
    if (response.status === 401) throw new CloudGone(kind);
    if (response.status === 429 || response.status >= 500) throw new CloudDown(kind, response.status);
    return response;
  }

  return { kinds, connected, saved, start, finish, access, usable, needsRenew, label, forget, call, kv, raw: fetcher };
}

async function jsonOf(response) {
  try {
    return await response.json();
  } catch (error) {
    return {};
  }
}

function oneDrive(auth) {
  const kind = 'onedrive';
  const G = 'https://graph.microsoft.com/v1.0/me/drive';
  const at = (path) => (clean(path) === '/' ? `${G}/root` : `${G}/root:${encodePath(path)}:`);
  const item = (raw) => ({
    name: raw.name,
    dir: Boolean(raw.folder),
    size: raw.folder ? 0 : Number(raw.size) || 0,
    mtime: Date.parse(raw.lastModifiedDateTime) || 0,
    rev: raw.eTag || raw.cTag || '',
    id: raw.id,
  });
  const call = (url, init) => auth.call(kind, url, init);

  async function list(path) {
    const out = [];
    let url = `${at(path)}/children?$top=999&$select=id,name,size,folder,file,package,lastModifiedDateTime,eTag,cTag`;
    while (url) {
      const response = await call(url);
      if (response.status === 404) return null;
      if (!response.ok) throw new CloudDown(kind, response.status);
      const data = await jsonOf(response);
      for (const raw of data.value || []) if (raw.folder || raw.file) out.push(item(raw));
      url = data['@odata.nextLink'] || '';
    }
    return out;
  }

  async function download(path) {
    const response = await call(`${at(path)}/content`);
    if (response.status === 404) return null;
    if (!response.ok) throw new CloudDown(kind, response.status);
    return new Uint8Array(await response.arrayBuffer());
  }

  async function upload(path, bytes, base) {
    const headers = { 'Content-Type': 'application/octet-stream' };
    if (base) headers['If-Match'] = base;
    let response;
    if (bytes.length <= SMALL) {
      response = await call(`${at(path)}/content`, { method: 'PUT', headers, body: bytes });
    } else {
      const made = await call(`${at(path)}/createUploadSession`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...(base ? { 'If-Match': base } : {}) }, body: JSON.stringify({ item: { '@microsoft.graph.conflictBehavior': 'replace' } }) });
      if (made.status === 412) throw new CloudClash(path);
      if (!made.ok) throw new CloudDown(kind, made.status);
      const { uploadUrl } = await jsonOf(made);
      const step = 5 * 1024 * 1024;
      for (let start = 0; start < bytes.length; start += step) {
        const end = Math.min(bytes.length, start + step);
        try {
          response = await auth.raw(uploadUrl, { method: 'PUT', headers: { 'Content-Range': `bytes ${start}-${end - 1}/${bytes.length}` }, body: bytes.subarray(start, end) });
        } catch (error) {
          throw new CloudDown(kind);
        }
        if (!response.ok && response.status !== 202) throw new CloudDown(kind, response.status);
      }
    }
    if (response.status === 412) throw new CloudClash(path);
    if (!response.ok) throw new CloudDown(kind, response.status);
    return item(await jsonOf(response));
  }

  async function mkdir(path) {
    const target = clean(path);
    if (target === '/') return;
    const response = await call(`${at(parentOf(target))}/children`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: nameOf(target), folder: {}, '@microsoft.graph.conflictBehavior': 'fail' }) });
    if (response.status === 404) {
      await mkdir(parentOf(target));
      return mkdir(target);
    }
    if (response.ok || response.status === 409) return;
    throw new CloudDown(kind, response.status);
  }

  async function remove(path) {
    const response = await call(at(path), { method: 'DELETE' });
    if (response.ok || response.status === 404) return;
    throw new CloudDown(kind, response.status);
  }

  async function move(from, to) {
    const parent = parentOf(to);
    const response = await call(at(from), { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: nameOf(to), parentReference: { path: parent === '/' ? '/drive/root:' : `/drive/root:${parent}` } }) });
    if (response.status === 409) throw new CloudClash(to);
    if (!response.ok) throw new CloudDown(kind, response.status);
  }

  async function account() {
    const response = await call('https://graph.microsoft.com/v1.0/me?$select=displayName,userPrincipalName,mail');
    if (!response.ok) return {};
    const data = await jsonOf(response);
    return { name: data.mail || data.userPrincipalName || data.displayName || '', hint: data.userPrincipalName || data.mail || '' };
  }

  return { kind, list, download, upload, mkdir, remove, move, account };
}

function dropbox(auth) {
  const kind = 'dropbox';
  const API = 'https://api.dropboxapi.com/2';
  const CONTENT = 'https://content.dropboxapi.com/2';
  const box = (path) => (clean(path) === '/' ? '' : clean(path));
  const rpc = (route, body) => auth.call(kind, `${API}/${route}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const item = (raw) => ({
    name: raw.name,
    dir: raw['.tag'] === 'folder',
    size: Number(raw.size) || 0,
    mtime: Date.parse(raw.server_modified || raw.client_modified) || 0,
    rev: raw.rev || '',
    id: raw.id,
  });
  const summary = async (response) => String((await jsonOf(response)).error_summary || '');

  async function list(path) {
    const out = [];
    let response = await rpc('files/list_folder', { path: box(path), limit: 2000 });
    while (true) {
      if (response.status === 409) return null;
      if (!response.ok) throw new CloudDown(kind, response.status);
      const data = await jsonOf(response);
      for (const raw of data.entries || []) if (raw['.tag'] === 'file' || raw['.tag'] === 'folder') out.push(item(raw));
      if (!data.has_more) return out;
      response = await rpc('files/list_folder/continue', { cursor: data.cursor });
    }
  }

  async function download(path) {
    const response = await auth.call(kind, `${CONTENT}/files/download`, { method: 'POST', headers: { 'Dropbox-API-Arg': headerJson({ path: box(path) }) } });
    if (response.status === 409) return null;
    if (!response.ok) throw new CloudDown(kind, response.status);
    return new Uint8Array(await response.arrayBuffer());
  }

  async function upload(path, bytes, base) {
    const mode = base ? { '.tag': 'update', update: base } : { '.tag': 'overwrite' };
    const response = await auth.call(kind, `${CONTENT}/files/upload`, { method: 'POST', headers: { 'Content-Type': 'application/octet-stream', 'Dropbox-API-Arg': headerJson({ path: box(path), mode, mute: true, strict_conflict: false }) }, body: bytes });
    if (response.status === 409) throw new CloudClash(path);
    if (!response.ok) throw new CloudDown(kind, response.status);
    return item(await jsonOf(response));
  }

  async function mkdir(path) {
    if (clean(path) === '/') return;
    const response = await rpc('files/create_folder_v2', { path: box(path), autorename: false });
    if (response.ok) return;
    if (response.status === 409 && /conflict/.test(await summary(response))) return;
    throw new CloudDown(kind, response.status);
  }

  async function remove(path) {
    const response = await rpc('files/delete_v2', { path: box(path) });
    if (response.ok) return;
    if (response.status === 409 && /not_found/.test(await summary(response))) return;
    throw new CloudDown(kind, response.status);
  }

  async function move(from, to) {
    const response = await rpc('files/move_v2', { from_path: box(from), to_path: box(to), autorename: false });
    if (response.status === 409) throw new CloudClash(to);
    if (!response.ok) throw new CloudDown(kind, response.status);
  }

  async function account() {
    const response = await auth.call(kind, `${API}/users/get_current_account`, { method: 'POST' });
    if (!response.ok) return {};
    const data = await jsonOf(response);
    return { name: data.email || data.name?.display_name || '', hint: data.email || '' };
  }

  return { kind, list, download, upload, mkdir, remove, move, account };
}

function googleDrive(auth) {
  const kind = 'gdrive';
  const API = 'https://www.googleapis.com/drive/v3';
  const UP = 'https://www.googleapis.com/upload/drive/v3';
  const FIELDS = 'id,name,mimeType,size,modifiedTime,md5Checksum,headRevisionId,parents';
  const ids = new Map([['/', 'root']]);
  const call = (url, init) => auth.call(kind, url, init);
  const item = (raw) => ({
    name: raw.name,
    dir: raw.mimeType === FOLDER,
    size: Number(raw.size) || 0,
    mtime: Date.parse(raw.modifiedTime) || 0,
    rev: raw.md5Checksum || raw.headRevisionId || raw.modifiedTime || '',
    id: raw.id,
  });
  const quote = (text) => String(text).replace(/\\/g, '\\\\').replace(/'/g, "\\'");

  async function children(id) {
    const out = [];
    let page = '';
    do {
      const query = new URLSearchParams({ q: `'${quote(id)}' in parents and trashed=false`, fields: `nextPageToken,files(${FIELDS})`, pageSize: '1000', spaces: 'drive' });
      if (page) query.set('pageToken', page);
      const response = await call(`${API}/files?${query}`);
      if (response.status === 404) return null;
      if (!response.ok) throw new CloudDown(kind, response.status);
      const data = await jsonOf(response);
      out.push(...(data.files || []));
      page = data.nextPageToken || '';
    } while (page);
    return out;
  }

  async function resolve(path) {
    const target = clean(path);
    if (ids.has(keyOf(target))) return ids.get(keyOf(target));
    if (target === '/') return 'root';
    const parent = await resolve(parentOf(target));
    if (!parent) return null;
    const found = await children(parent);
    if (!found) return null;
    for (const raw of found) if (!ids.has(keyOf(joined(parentOf(target), raw.name)))) ids.set(keyOf(joined(parentOf(target), raw.name)), raw.id);
    return ids.get(keyOf(target)) || null;
  }

  async function list(path) {
    const id = await resolve(path);
    if (!id) return null;
    const found = await children(id);
    if (!found) return null;
    const out = [];
    const seen = new Set();
    for (const raw of found) {
      if (raw.mimeType.startsWith('application/vnd.google-apps.') && raw.mimeType !== FOLDER) continue;
      if (seen.has(raw.name.toLowerCase())) continue;
      seen.add(raw.name.toLowerCase());
      ids.set(keyOf(joined(path, raw.name)), raw.id);
      out.push(item(raw));
    }
    return out;
  }

  async function download(path) {
    const id = await resolve(path);
    if (!id) return null;
    const response = await call(`${API}/files/${id}?alt=media`);
    if (response.status === 404) return null;
    if (!response.ok) throw new CloudDown(kind, response.status);
    return new Uint8Array(await response.arrayBuffer());
  }

  async function content(id, bytes) {
    if (bytes.length <= SMALL) return call(`${UP}/files/${id}?uploadType=media&fields=${FIELDS}`, { method: 'PATCH', headers: { 'Content-Type': 'application/octet-stream' }, body: bytes });
    const session = await call(`${UP}/files/${id}?uploadType=resumable&fields=${FIELDS}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Length': String(bytes.length) }, body: '{}' });
    if (!session.ok) throw new CloudDown(kind, session.status);
    const where = session.headers.get('Location');
    if (!where) throw new CloudDown(kind);
    return call(where, { method: 'PUT', headers: { 'Content-Type': 'application/octet-stream' }, body: bytes });
  }

  async function upload(path, bytes, base) {
    let id = await resolve(path);
    if (id && base) {
      const now = await call(`${API}/files/${id}?fields=${FIELDS}`);
      if (now.ok && item(await jsonOf(now)).rev !== base) throw new CloudClash(path);
    }
    if (!id) {
      await mkdir(parentOf(path));
      const parent = await resolve(parentOf(path));
      const made = await call(`${API}/files?fields=${FIELDS}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: nameOf(path), parents: [parent] }) });
      if (!made.ok) throw new CloudDown(kind, made.status);
      id = (await jsonOf(made)).id;
      ids.set(keyOf(path), id);
    }
    const response = await content(id, bytes);
    if (!response.ok) throw new CloudDown(kind, response.status);
    return item(await jsonOf(response));
  }

  async function mkdir(path) {
    const target = clean(path);
    if (target === '/' || (await resolve(target))) return;
    await mkdir(parentOf(target));
    const parent = await resolve(parentOf(target));
    const response = await call(`${API}/files?fields=${FIELDS}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: nameOf(target), mimeType: FOLDER, parents: [parent] }) });
    if (!response.ok) throw new CloudDown(kind, response.status);
    ids.set(keyOf(target), (await jsonOf(response)).id);
  }

  async function remove(path) {
    const id = await resolve(path);
    if (!id) return;
    const response = await call(`${API}/files/${id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ trashed: true }) });
    if (!response.ok && response.status !== 404) throw new CloudDown(kind, response.status);
    for (const key of [...ids.keys()]) if (key === keyOf(path) || key.startsWith(`${keyOf(path)}/`)) ids.delete(key);
  }

  async function move(from, to) {
    const id = await resolve(from);
    if (!id) throw new CloudDown(kind, 404);
    const before = await resolve(parentOf(from));
    await mkdir(parentOf(to));
    const after = await resolve(parentOf(to));
    const query = before === after ? '' : `?addParents=${encodeURIComponent(after)}&removeParents=${encodeURIComponent(before)}`;
    const response = await call(`${API}/files/${id}${query}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: nameOf(to) }) });
    if (!response.ok) throw new CloudDown(kind, response.status);
    for (const key of [...ids.keys()]) if (key === keyOf(from) || key.startsWith(`${keyOf(from)}/`)) ids.delete(key);
    ids.set(keyOf(to), id);
  }

  async function account() {
    const response = await call(`${API}/about?fields=user(displayName,emailAddress)`);
    if (!response.ok) return {};
    const data = await jsonOf(response);
    return { name: data.user?.emailAddress || data.user?.displayName || '', hint: data.user?.emailAddress || '' };
  }

  return { kind, list, download, upload, mkdir, remove, move, account };
}

export function provider(kind, auth) {
  if (kind === 'onedrive') return oneDrive(auth);
  if (kind === 'dropbox') return dropbox(auth);
  if (kind === 'gdrive') return googleDrive(auth);
  throw new Error(`Unknown cloud ${kind}`);
}

export class CloudStore {
  constructor(remote, cache, options = {}) {
    this.remote = remote;
    this.kind = 'cloud';
    this.cloud = remote.kind;
    this.cache = cache;
    this.home = options.home || `/Data/cloud/${remote.kind}`;
    this.kv = options.kv || memoryKv();
    this.clock = options.clock || (() => Date.now());
    this.wait = options.wait ?? 1500;
    this.device = options.device || 'this device';
    this.notice = options.notice || (() => {});
    this.meta = new Map();
    this.listed = new Map();
    this.known = new Set();
    this.loading = new Map();
    this.revs = this.kv.get(`revs:${remote.kind}`) || {};
    this.dirty = new Map(Object.entries(this.kv.get(`dirty:${remote.kind}`) || {}));
    this.timer = null;
    this.flushing = null;
    this.failures = 0;
    this.state = this.dirty.size ? 'waiting' : 'idle';
    this.error = '';
    this.last = this.kv.get(`last:${remote.kind}`) || 0;
    if (this.dirty.size) this.soon(200);
  }

  spot(path) {
    return joined(this.home, path);
  }

  remember() {
    this.kv.set(`revs:${this.cloud}`, this.revs);
    this.kv.set(`dirty:${this.cloud}`, Object.fromEntries(this.dirty));
  }

  status() {
    return { kind: this.cloud, state: this.state, waiting: this.dirty.size, last: this.last, error: this.error };
  }

  async list(path) {
    const target = clean(path);
    const fresh = this.listed.get(keyOf(target));
    if (!fresh || this.clock() - fresh > FRESH) {
      if (!this.loading.has(keyOf(target))) {
        const run = this.remote.list(target).then((items) => {
          this.absorb(target, items);
          return items;
        }).finally(() => this.loading.delete(keyOf(target)));
        this.loading.set(keyOf(target), run);
      }
      let items;
      try {
        items = await this.loading.get(keyOf(target));
      } catch (error) {
        if (!(error instanceof CloudDown) || !this.known.has(keyOf(target))) throw error;
        items = undefined;
      }
      if (items === null && !this.hasDirtyUnder(target)) return null;
    }
    const out = [];
    for (const [key, item] of this.meta) if (parentOf(key) === keyOf(target) && key !== keyOf(target)) out.push({ name: item.name, dir: item.dir, size: item.size, mtime: item.mtime });
    return out;
  }

  hasDirtyUnder(path) {
    for (const key of this.dirty.keys()) if (inside(keyOf(path), key)) return true;
    return false;
  }

  absorb(folder, items) {
    const base = keyOf(folder);
    this.listed.set(base, this.clock());
    this.known.add(base);
    const seen = new Set();
    for (const item of items || []) {
      const key = keyOf(joined(folder, item.name));
      seen.add(key);
      if (this.dirty.has(key)) {
        const mine = this.meta.get(key);
        if (mine) this.meta.set(key, { ...mine, remoteRev: item.rev, id: item.id });
        continue;
      }
      this.meta.set(key, { ...item, path: joined(folder, item.name) });
    }
    for (const key of [...this.meta.keys()]) {
      if (parentOf(key) !== base || seen.has(key) || this.dirty.has(key) || this.hasDirtyUnder(key)) continue;
      this.forgetTree(key);
    }
    if (items === null) {
      this.listed.delete(base);
      this.known.delete(base);
    }
  }

  forgetTree(key) {
    for (const other of [...this.meta.keys()]) if (other === key || inside(key, other)) this.meta.delete(other);
    for (const other of [...this.listed.keys()]) if (other === key || inside(key, other)) this.listed.delete(other);
    for (const other of [...this.known]) if (other === key || inside(key, other)) this.known.delete(other);
  }

  async stat(path) {
    const target = clean(path);
    if (target === '/') return { dir: true, size: 0, mtime: 0 };
    const key = keyOf(target);
    if (this.dirty.has(key) && this.meta.has(key)) return this.view(this.meta.get(key));
    const parent = parentOf(target);
    const fresh = this.listed.get(keyOf(parent));
    if (!fresh || this.clock() - fresh > FRESH) {
      const items = await this.list(parent);
      if (items === null) return null;
    }
    const found = this.meta.get(key);
    return found ? this.view(found) : null;
  }

  view(item) {
    return { dir: item.dir, size: item.size, mtime: item.mtime };
  }

  async read(path) {
    const target = clean(path);
    const key = keyOf(target);
    if (this.dirty.has(key)) {
      const kept = await this.cache.read(this.spot(key));
      if (kept) return kept;
    }
    const found = await this.stat(target);
    if (!found || found.dir) return null;
    const item = this.meta.get(key);
    if (item && item.rev && this.revs[key] === item.rev) {
      const kept = await this.cache.read(this.spot(key));
      if (kept) return kept;
    }
    let bytes;
    try {
      bytes = await this.remote.download(target);
    } catch (error) {
      const kept = error instanceof CloudDown && this.revs[key] ? await this.cache.read(this.spot(key)) : null;
      if (kept) return kept;
      throw error;
    }
    if (bytes === null) return null;
    await this.cache.write(this.spot(key), bytes);
    if (item) this.revs[key] = item.rev;
    this.remember();
    return bytes;
  }

  async slice(path, start, end) {
    const bytes = await this.read(path);
    return bytes ? bytes.slice(start, end) : null;
  }

  async write(path, data) {
    const target = clean(path);
    const key = keyOf(target);
    const bytes = toBytes(data);
    const old = this.meta.get(key);
    if (old && old.dir) throw Object.assign(new Error(`Is a directory: ${target}`), { name: 'IsADirectoryError' });
    await this.cache.write(this.spot(key), bytes);
    this.meta.set(key, { name: nameOf(target), path: target, dir: false, size: bytes.length, mtime: this.clock(), rev: old?.rev || '', remoteRev: old?.remoteRev || old?.rev || '', id: old?.id });
    for (let up = parentOf(target); up !== '/'; up = parentOf(up)) if (!this.meta.has(keyOf(up))) this.meta.set(keyOf(up), { name: nameOf(up), path: up, dir: true, size: 0, mtime: this.clock(), rev: '', id: null, fresh: true });
    this.dirty.set(key, { path: target, base: this.revs[key] || '', n: (this.dirty.get(key)?.n || 0) + 1 });
    this.remember();
    this.soon();
  }

  async append(path, data) {
    const before = (await this.read(path)) || new Uint8Array(0);
    const more = toBytes(data);
    const joinedBytes = new Uint8Array(before.length + more.length);
    joinedBytes.set(before);
    joinedBytes.set(more, before.length);
    await this.write(path, joinedBytes);
  }

  async truncate(path, size) {
    const before = (await this.read(path)) || new Uint8Array(0);
    const out = new Uint8Array(size);
    out.set(before.subarray(0, size));
    await this.write(path, out);
  }

  async mkdir(path) {
    const target = clean(path);
    if (target === '/') return;
    const found = await this.stat(target);
    if (found && found.dir) return;
    await this.remote.mkdir(target);
    for (let up = target; up !== '/'; up = parentOf(up)) if (!this.meta.has(keyOf(up))) this.meta.set(keyOf(up), { name: nameOf(up), path: up, dir: true, size: 0, mtime: this.clock(), rev: '', id: null });
    this.listed.set(keyOf(target), this.clock());
  }

  async remove(path) {
    const target = clean(path);
    if (target === '/') return;
    const key = keyOf(target);
    const wasDirtyOnly = this.dirty.has(key) && !this.meta.get(key)?.remoteRev;
    for (const other of [...this.dirty.keys()]) if (other === key || inside(key, other)) this.dirty.delete(other);
    if (!wasDirtyOnly) await this.remote.remove(target);
    for (const other of Object.keys(this.revs)) if (other === key || inside(key, other)) delete this.revs[other];
    this.forgetTree(key);
    await this.cache.remove(this.spot(key));
    this.remember();
  }

  async copy(from, to) {
    const source = clean(from);
    const target = clean(to);
    const found = await this.stat(source);
    if (!found) throw Object.assign(new Error(`No such file or directory: ${source}`), { name: 'FileNotFoundError' });
    if (await this.stat(target)) throw Object.assign(new Error(`File exists: ${target}`), { name: 'FileExistsError' });
    if (!found.dir) return this.write(target, await this.read(source));
    await this.mkdir(target);
    for (const item of (await this.list(source)) || []) await this.copy(joined(source, item.name), joined(target, item.name));
  }

  async move(from, to) {
    const source = clean(from);
    const target = clean(to);
    if (inside(keyOf(source), keyOf(target))) throw Object.assign(new Error('Cannot move a folder into itself'), { name: 'OSError' });
    if (!(await this.stat(source))) throw Object.assign(new Error(`No such file or directory: ${source}`), { name: 'FileNotFoundError' });
    if (keyOf(source) !== keyOf(target) && (await this.stat(target))) throw Object.assign(new Error(`File exists: ${target}`), { name: 'FileExistsError' });
    await this.flush();
    if (this.hasDirtyUnder(source) || this.dirty.has(keyOf(source))) throw new CloudDown(this.cloud);
    await this.remote.move(source, target);
    for (const [key, value] of Object.entries(this.revs)) {
      if (key === keyOf(source) || inside(keyOf(source), key)) {
        const moved = keyOf(target) + key.slice(keyOf(source).length);
        this.revs[moved] = value;
        delete this.revs[key];
        const bytes = await this.cache.read(this.spot(key));
        if (bytes) await this.cache.write(this.spot(moved), bytes);
      }
    }
    await this.cache.remove(this.spot(keyOf(source)));
    this.forgetTree(keyOf(source));
    this.listed.delete(keyOf(parentOf(source)));
    this.listed.delete(keyOf(parentOf(target)));
    this.remember();
  }

  soon(wait = this.wait) {
    clearTimeout(this.timer);
    this.state = 'waiting';
    this.timer = setTimeout(() => {
      this.flush().catch(() => {});
    }, wait);
  }

  async flush() {
    if (this.flushing) {
      await this.flushing;
      if (!this.dirty.size) return;
    }
    clearTimeout(this.timer);
    this.flushing = this.upload().finally(() => {
      this.flushing = null;
    });
    return this.flushing;
  }

  async upload() {
    if (!this.dirty.size) {
      this.state = 'idle';
      return;
    }
    this.state = 'saving';
    try {
      for (const [key, entry] of [...this.dirty]) {
        const bytes = await this.cache.read(this.spot(key));
        if (!bytes) {
          this.dirty.delete(key);
          continue;
        }
        const folder = keyOf(parentOf(entry.path));
        const up = this.meta.get(folder);
        if (up && up.fresh) {
          await this.remote.mkdir(parentOf(entry.path));
          for (const [other, item] of this.meta) if (item.fresh && (other === folder || inside(other, folder))) this.meta.set(other, { ...item, fresh: false });
        }
        let made;
        try {
          made = await this.remote.upload(entry.path, bytes, entry.base);
        } catch (error) {
          if (!(error instanceof CloudClash)) throw error;
          const dot = entry.path.lastIndexOf('.');
          const stem = dot > entry.path.lastIndexOf('/') + 1 ? entry.path.slice(0, dot) : entry.path;
          const ext = dot > entry.path.lastIndexOf('/') + 1 ? entry.path.slice(dot) : '';
          const copyPath = `${stem} (${this.device} copy)${ext}`;
          made = await this.remote.upload(copyPath, bytes, '');
          this.notice({ kind: this.cloud, clash: entry.path, copy: copyPath });
          delete this.revs[key];
          this.meta.delete(key);
          this.listed.delete(keyOf(parentOf(entry.path)));
          if (this.dirty.get(key)?.n === entry.n) this.dirty.delete(key);
          this.remember();
          continue;
        }
        const now = this.dirty.get(key);
        this.revs[key] = made.rev;
        const item = this.meta.get(key);
        if (item) this.meta.set(key, { ...item, rev: made.rev, remoteRev: made.rev, id: made.id, size: made.size || item.size, mtime: made.mtime || item.mtime });
        if (now && now.n === entry.n) this.dirty.delete(key);
        else if (now) this.dirty.set(key, { ...now, base: made.rev });
        this.remember();
      }
      this.failures = 0;
      this.error = '';
      this.last = this.clock();
      this.kv.set(`last:${this.cloud}`, this.last);
      this.state = this.dirty.size ? 'waiting' : 'idle';
      if (this.dirty.size) this.soon();
    } catch (error) {
      this.failures += 1;
      this.error = error instanceof CloudGone ? 'reconnect' : 'offline';
      this.state = this.error;
      if (!(error instanceof CloudGone)) this.soon(Math.min(60000, 2000 * 2 ** Math.min(this.failures, 5)));
      throw error;
    }
  }

  forgetAll() {
    clearTimeout(this.timer);
    this.dirty.clear();
    this.revs = {};
    this.meta.clear();
    this.listed.clear();
    this.kv.drop(`revs:${this.cloud}`);
    this.kv.drop(`dirty:${this.cloud}`);
    this.kv.drop(`last:${this.cloud}`);
  }
}
