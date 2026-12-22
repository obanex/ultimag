// UltiMag's server side: the audience counter, the newsletter form and the data for /admin.
// Every page is still a static file. Only /api/* runs this code (see wrangler.jsonc).
import { DurableObject } from 'cloudflare:workers';

const SITES = ['https://ultimag.franexsolutions.com', 'https://obanex.github.io'];
const PAGES = ['@home', '@blog', '@about'];
const BOTS = /(?<!cu)bot|crawl|spider|slurp|preview|headless|lighthouse|facebookexternalhit|whatsapp\/|python|curl|wget/i;
const SESSION_DAYS = 30;

const dayFormat = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Port-au-Prince' });
const haitiDay = (ts = Date.now()) => dayFormat.format(ts); // 2026-12-22
const shiftDay = (day, n) => new Date(Date.parse(day + 'T12:00:00Z') + n * 864e5).toISOString().slice(0, 10);

const json = (data, status = 200, headers = {}) =>
  new Response(JSON.stringify(data), { status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...headers } });

/* ---------- Where a visit comes from ---------- */

const SHARE_KEYS = { wa: 'WhatsApp', fb: 'Facebook', ig: 'Instagram', x: 'X (Twitter)', copy: 'Lien copié', nl: 'Newsletter' };
const HOSTS = [
  [/(^|\.)(facebook\.com|fb\.com|fb\.me|messenger\.com)$/, 'Facebook'],
  [/(^|\.)instagram\.com$/, 'Instagram'],
  [/(^|\.)(whatsapp\.com|wa\.me)$/, 'WhatsApp'],
  [/(^|\.)(t\.co|twitter\.com|x\.com)$/, 'X (Twitter)'],
  [/(^|\.)google\.[a-z.]+$/, 'Google'],
  [/(^|\.)(bing\.com|duckduckgo\.com|yahoo\.com|ecosia\.org|qwant\.com)$/, 'Autres moteurs'],
  [/(^|\.)(tiktok\.com)$/, 'TikTok'],
  [/(^|\.)(linkedin\.com|lnkd\.in)$/, 'LinkedIn'],
  [/(^|\.)(youtube\.com|youtu\.be)$/, 'YouTube'],
  [/(^|\.)(chatgpt\.com|claude\.ai|perplexity\.ai|gemini\.google\.com)$/, 'Assistants IA'],
];

export function sourceOf(share, referrer, ua) {
  if (Object.hasOwn(SHARE_KEYS, share)) return SHARE_KEYS[share];
  let host = '';
  try { host = new URL(referrer).hostname.toLowerCase(); } catch { /* no referrer */ }
  if (host && !SITES.some((s) => new URL(s).hostname === host)) {
    return HOSTS.find(([re]) => re.test(host))?.[1] || host.replace(/^www\./, '').slice(0, 60);
  }
  if (/Instagram/.test(ua)) return 'Instagram';
  if (/FBAN|FBAV|FB_IAB/.test(ua)) return 'Facebook';
  return host ? 'Interne' : 'Direct';
}

const deviceOf = (ua) => (/iPad|Tablet|Android(?!.*Mobile)/i.test(ua) ? 'Tablette' : /Mobi|iPhone|Android/i.test(ua) ? 'Téléphone' : 'Ordinateur');

/* ---------- Admin session: a signed cookie, valid until the password changes ---------- */

const enc = new TextEncoder();
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
const sha = (s) => crypto.subtle.digest('SHA-256', enc.encode(s));

async function sameText(a, b) {
  const [x, y] = await Promise.all([sha(a), sha(b)]);
  return crypto.subtle.timingSafeEqual(x, y);
}

async function sign(payload, password) {
  const key = await crypto.subtle.importKey('raw', await sha('ultimag-session:' + password), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return hex(await crypto.subtle.sign('HMAC', key, enc.encode(payload)));
}

async function isAdmin(request, env) {
  const token = /(?:^|;\s*)__Host-um_admin=([^;]+)/.exec(request.headers.get('cookie') || '')?.[1];
  if (!token || !env.ADMIN_PASSWORD) return false;
  const [expires, nonce, mac] = token.split('.');
  if (!mac || !(Number(expires) > Date.now())) return false;
  return sameText(mac, await sign(`${expires}.${nonce}`, env.ADMIN_PASSWORD));
}

const cookie = (value, maxAge) => `__Host-um_admin=${value}; Path=/; Max-Age=${maxAge}; HttpOnly; Secure; SameSite=Strict`;

/* ---------- Routes ---------- */

const store = (env) => env.STATS.get(env.STATS.idFromName('ultimag'));

async function readBody(request, max = 2000) {
  const text = await request.text();
  if (text.length > max) return null;
  try { const v = JSON.parse(text); return v && typeof v === 'object' ? v : null; } catch { return null; }
}

async function hit(request, env, origin) {
  const ua = request.headers.get('user-agent') || '';
  const b = await readBody(request);
  const done = new Response(null, { status: 204, headers: { 'access-control-allow-origin': origin } });
  if (!b || BOTS.test(ua) || !/^[\w-]{8,40}$/.test(b.v || '')) return done;

  const page = String(b.p || '');
  if (!PAGES.includes(page)) {
    // Only count articles that exist, so nobody can fill the list with invented ones.
    if (!/^[a-z0-9-]{1,200}$/.test(page)) return done;
    const file = await env.ASSETS.fetch(new Request(new URL(`/posts/${page}`, request.url), { method: 'HEAD' }));
    if (file.status !== 200) return done;
  }
  await store(env).hit({
    ip: request.headers.get('cf-connecting-ip') || '', page, visitor: b.v, view: b.t === 'view',
    read: b.d === 1 && !page.startsWith('@'), seconds: Math.min(1800, Math.max(0, Math.round(Number(b.s) || 0))),
    source: sourceOf(b.k, b.r, ua), country: request.cf?.country || 'XX', device: deviceOf(ua),
  });
  return done;
}

async function subscribe(request, env, origin) {
  const cors = { 'access-control-allow-origin': origin };
  const b = await readBody(request);
  const email = String(b?.email || '').trim().toLowerCase();
  if (b?.site) return json({ ok: true }, 200, cors); // hidden field, filled in only by robots
  if (email.length > 200 || !/^[^\s@<>"',;]+@[^\s@<>"',;]+\.[a-z]{2,}$/.test(email)) return json({ error: 'email' }, 400, cors);
  const ok = await store(env).subscribe(email, request.headers.get('cf-connecting-ip') || '');
  return ok ? json({ ok: true }, 200, cors) : json({ error: 'slow' }, 429, cors);
}

async function admin(request, env, url) {
  const path = url.pathname.slice('/api/admin/'.length);
  const post = request.method === 'POST';
  // Changes must come from the dashboard itself, never from another site.
  if (post && request.headers.get('origin') !== url.origin) return json({ error: 'origin' }, 403);
  if (!env.ADMIN_PASSWORD) return json({ error: 'setup' }, 503);

  if (path === 'login' && post) {
    const ip = request.headers.get('cf-connecting-ip') || '';
    const db = store(env);
    if (!(await db.mayTry(ip))) return json({ error: 'locked' }, 429);
    const b = await readBody(request);
    if (!(await sameText(String(b?.password || ''), env.ADMIN_PASSWORD))) return json({ error: 'password' }, 401);
    await db.forgive(ip);
    const payload = `${Date.now() + SESSION_DAYS * 864e5}.${crypto.randomUUID()}`;
    return json({ ok: true }, 200, { 'set-cookie': cookie(`${payload}.${await sign(payload, env.ADMIN_PASSWORD)}`, SESSION_DAYS * 86400) });
  }
  if (path === 'logout' && post) return json({ ok: true }, 200, { 'set-cookie': cookie('', 0) });

  if (!(await isAdmin(request, env))) return json({ error: 'login' }, 401);
  if (path === 'stats' && !post) {
    const days = Number(url.searchParams.get('days'));
    return json(await store(env).stats([7, 30, 90].includes(days) ? days : 0));
  }
  if (path === 'subscribers' && !post) return json(await store(env).subscribers());
  if (path === 'unsubscribe' && post) {
    const b = await readBody(request);
    return json({ removed: await store(env).unsubscribe(String(b?.email || '')) });
  }
  return json({ error: 'not found' }, 404);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (!url.pathname.startsWith('/api/')) return env.ASSETS.fetch(request);
    if (url.pathname.startsWith('/api/admin/')) return admin(request, env, url);

    const from = request.headers.get('origin');
    if (request.method !== 'POST' || !(from === url.origin || SITES.includes(from))) return json({ error: 'not found' }, 404);
    if (url.pathname === '/api/hit') return hit(request, env, from);
    if (url.pathname === '/api/subscribe') return subscribe(request, env, from);
    return json({ error: 'not found' }, 404);
  },
};

/* ---------- Storage ---------- */

// One row per visitor, page and day. "visitor" is a random number kept in the reader's browser:
// no name, no IP address. Every figure on the dashboard is computed from this table.
export class Stats extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.recent = new Map(); // requests per IP in the current minute, in memory only
    this.minute = 0;
    this.sql.exec(`
      CREATE TABLE IF NOT EXISTS visits (
        day TEXT NOT NULL, page TEXT NOT NULL, visitor TEXT NOT NULL,
        views INTEGER NOT NULL DEFAULT 0, read INTEGER NOT NULL DEFAULT 0, seconds INTEGER NOT NULL DEFAULT 0,
        source TEXT NOT NULL, country TEXT NOT NULL, device TEXT NOT NULL, last INTEGER NOT NULL,
        PRIMARY KEY (day, page, visitor)
      ) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS subscribers (email TEXT PRIMARY KEY, since INTEGER NOT NULL) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS attempts (ip TEXT NOT NULL, at INTEGER NOT NULL);
    `);
  }

  rows(query, ...args) { return this.sql.exec(query, ...args).toArray(); }

  // Generous on purpose: in Haiti many phones share one address.
  tooMany(key, limit) {
    const minute = Math.floor(Date.now() / 60000);
    if (minute !== this.minute) { this.minute = minute; this.recent.clear(); }
    const n = (this.recent.get(key) || 0) + 1;
    this.recent.set(key, n);
    return n > limit;
  }

  hit(h) {
    if (this.tooMany('hit' + h.ip, 300)) return;
    const now = Date.now();
    if (h.view) {
      this.sql.exec(
        `INSERT INTO visits (day, page, visitor, views, source, country, device, last) VALUES (?, ?, ?, 1, ?, ?, ?, ?)
         ON CONFLICT DO UPDATE SET views = views + 1, last = excluded.last`,
        haitiDay(now), h.page, h.visitor, h.source, h.country, h.device, now);
    } else {
      // Time spent goes to the visitor's latest visit, which may have started before midnight.
      this.sql.exec(
        `UPDATE visits SET seconds = MIN(seconds + ?, 7200), read = MAX(read, ?), last = ?
         WHERE page = ? AND visitor = ? AND day = (SELECT MAX(day) FROM visits WHERE page = ? AND visitor = ? AND day >= ?)`,
        h.seconds, h.read ? 1 : 0, now, h.page, h.visitor, h.page, h.visitor, shiftDay(haitiDay(now), -1));
    }
  }

  subscribe(email, ip) {
    if (this.tooMany('sub' + ip, 10)) return false;
    this.sql.exec('INSERT OR IGNORE INTO subscribers (email, since) VALUES (?, ?)', email, Date.now());
    return true;
  }

  subscribers() { return this.rows('SELECT email, since FROM subscribers ORDER BY since DESC'); }

  unsubscribe(email) { return this.sql.exec('DELETE FROM subscribers WHERE email = ?', email).rowsWritten > 0; }

  // Eight password attempts per address every fifteen minutes.
  mayTry(ip) {
    this.sql.exec('DELETE FROM attempts WHERE at < ?', Date.now() - 15 * 60000);
    if (this.rows('SELECT COUNT(*) AS n FROM attempts WHERE ip = ?', ip)[0].n >= 8) return false;
    this.sql.exec('INSERT INTO attempts (ip, at) VALUES (?, ?)', ip, Date.now());
    return true;
  }

  forgive(ip) { this.sql.exec('DELETE FROM attempts WHERE ip = ?', ip); }

  totals(from, to) {
    return this.rows(
      `SELECT COALESCE(SUM(views), 0) AS views, COUNT(DISTINCT visitor) AS readers,
         COALESCE(SUM(CASE WHEN page LIKE '@%' THEN 0 ELSE views END), 0) AS articleViews,
         COALESCE(SUM(CASE WHEN page LIKE '@%' THEN 0 ELSE 1 END), 0) AS articleVisits,
         COALESCE(SUM(read), 0) AS reads,
         COALESCE(SUM(CASE WHEN page LIKE '@%' THEN 0 ELSE seconds END), 0) AS seconds
       FROM visits WHERE day BETWEEN ? AND ?`, from, to)[0];
  }

  // days = 0 means everything since the counter started.
  stats(days) {
    const today = haitiDay();
    const first = this.rows('SELECT MIN(day) AS d FROM visits')[0].d || today;
    const from = days ? shiftDay(today, 1 - days) : first;
    const start = from > first ? from : first; // no empty days from before the counter existed
    const by = (column) => this.rows(
      `SELECT ${column} AS name, COUNT(DISTINCT visitor) AS readers FROM visits
       WHERE day BETWEEN ? AND ? GROUP BY ${column} ORDER BY readers DESC`, from, today);

    const found = new Map(this.rows(
      `SELECT day, SUM(views) AS views, COUNT(DISTINCT visitor) AS readers FROM visits
       WHERE day BETWEEN ? AND ? GROUP BY day`, from, today).map((r) => [r.day, r]));
    const daily = [];
    for (let d = start; d <= today; d = shiftDay(d, 1)) daily.push(found.get(d) || { day: d, views: 0, readers: 0 });

    const before = days ? shiftDay(from, -days) : null;
    return {
      now: Date.now(), today, since: first, from, days, daily,
      total: this.totals(from, today),
      // Compare only with a full earlier period, otherwise the change would mean nothing.
      previous: before && before >= first ? this.totals(before, shiftDay(from, -1)) : null,
      todayTotal: this.totals(today, today),
      online: this.rows('SELECT COUNT(DISTINCT visitor) AS n FROM visits WHERE day >= ? AND last > ?', shiftDay(today, -1), Date.now() - 10 * 60000)[0].n,
      articles: this.rows(
        `SELECT page, SUM(views) AS views, COUNT(DISTINCT visitor) AS readers, COUNT(*) AS visits, SUM(read) AS reads, SUM(seconds) AS seconds
         FROM visits WHERE day BETWEEN ? AND ? GROUP BY page`, from, today),
      sources: this.rows(
        `SELECT source AS name, COUNT(DISTINCT visitor) AS readers FROM visits
         WHERE day BETWEEN ? AND ? AND source <> 'Interne' GROUP BY source ORDER BY readers DESC`, from, today),
      countries: by('country'), devices: by('device'),
      subscribers: this.rows('SELECT COUNT(*) AS n FROM subscribers')[0].n,
    };
  }
}
