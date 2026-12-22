// UltiMag admin dashboard. Figures come from /api/admin/* (worker/index.js); article titles from posts.js.
const SITE = 'https://ultimag.franexsolutions.com';
// The API and the sign-in cookie only exist on the main site.
if (location.hostname.endsWith('github.io')) location.replace(SITE + '/admin');

const $ = (id) => document.getElementById(id);
// Builds elements with textContent, so nothing coming from readers is ever treated as HTML.
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in node ? (node[k] = v) : node.setAttribute(k, v);
  node.append(...children.filter((c) => c != null));
  return node;
}
const nf = new Intl.NumberFormat('fr-FR');
const num = (n) => nf.format(n);
const plural = (n, one, many) => `${num(n)} ${n > 1 ? many : one}`;
const pct = (a, b) => (b ? Math.round((a / b) * 100) + ' %' : '–');
const time = (s) => (!s ? '–' : s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, '0')}`);
const dayText = (day, opts = { day: 'numeric', month: 'short' }) => new Date(day + 'T12:00:00Z').toLocaleDateString('fr-FR', { timeZone: 'UTC', ...opts });

let state = null, days = 30, sort = 'readers', shown = 15;

async function api(path, body) {
  const res = await fetch('/api/admin/' + path, body ? { method: 'POST', body: JSON.stringify(body) } : {});
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(data.error || String(res.status)), { code: data.error });
  return data;
}

/* ---------- Sign in ---------- */

const LOGIN_TEXT = {
  password: 'Mot de passe incorrect.',
  locked: 'Trop d’essais. Réessayez dans 15 minutes.',
  setup: 'Aucun mot de passe n’est encore choisi. Lancez python3 tools/admin_setup.py dans le dossier ultimag.',
};
function showLogin(code) {
  $('app').hidden = true; $('login').hidden = false;
  $('login-msg').textContent = code && code !== 'login' ? LOGIN_TEXT[code] || 'Le serveur ne répond pas. Réessayez dans un instant.' : '';
  $('password').focus();
}
$('login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    await api('login', { password: $('password').value });
    $('password').value = '';
    if (localStorage.getItem('um_skip') === null) localStorage.setItem('um_skip', '1');
    enter();
  } catch (err) { showLogin(err.code || 'network'); $('password').select(); }
});
$('logout').addEventListener('click', async () => { await api('logout', {}).catch(() => {}); showLogin(); });

/* ---------- Loading ---------- */

async function load() {
  $('figures').classList.add('loading');
  document.querySelectorAll('.seg button').forEach((b) => b.setAttribute('aria-pressed', String(+b.dataset.days === days)));
  try {
    state = await api('stats?days=' + days);
    $('error').hidden = true;
    draw();
  } catch (err) {
    if (err.code === 'login' || err.code === 'setup') { showLogin(err.code); return false; }
    $('error').textContent = 'Impossible de charger les chiffres. Vérifiez votre connexion, puis rechargez la page.';
    $('error').hidden = false;
  } finally { $('figures').classList.remove('loading'); }
  return true;
}
async function enter() {
  if (!(await load())) return;
  $('login').hidden = true; $('app').hidden = false;
  if (state) chart(); // the chart needs its real width
  loadSubscribers(); loadPublishing();
}

/* ---------- Figures ---------- */

function change(now, before) {
  if (before == null) return null;
  if (!before) return el('small', {}, 'rien sur la période d’avant');
  const p = Math.round(((now - before) / before) * 100);
  return el('small', {}, el('span', { className: p > 0 ? 'up' : p < 0 ? 'down' : '' }, `${p > 0 ? '+' : p < 0 ? '−' : ''}${Math.abs(p)} %`), ` par rapport aux ${days} jours d’avant`);
}

function draw() {
  const { total, previous, todayTotal } = state;
  $('online').textContent = num(state.online);
  $('since').textContent = `Comptage commencé le ${dayText(state.since, { day: 'numeric', month: 'long', year: 'numeric' })}. Mis à jour à ${new Date(state.now).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}.`;
  const tile = (label, value, note, delta) => el('div', { className: 'tile' }, el('p', {}, label), el('strong', {}, value), el('small', {}, note), delta);
  $('tiles').replaceChildren(
    tile('Lecteurs', num(total.readers), `${num(todayTotal.readers)} aujourd’hui`, change(total.readers, previous?.readers)),
    tile('Pages vues', num(total.views), `${num(todayTotal.views)} aujourd’hui`, change(total.views, previous?.views)),
    tile('Articles lus', num(total.reads), `${pct(total.reads, total.articleVisits)} des articles ouverts`, change(total.reads, previous?.reads)),
    tile('Temps par article', time(total.seconds / (total.articleVisits || 1)), 'en moyenne', null),
  );
  chart(); dailyTable(); articles(); breakdowns();
}

/* ---------- Daily chart: page views and readers, one axis ---------- */

const svg = (tag, attrs, text) => {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text != null) node.textContent = text;
  return node;
};
function niceMax(v) {
  if (v <= 4) return 4;
  const step = 10 ** Math.floor(Math.log10(v));
  return [1, 2, 4, 5, 8, 10].map((m) => m * step).find((m) => m >= v);
}

function chart() {
  const box = $('chart'), data = state.daily;
  if (!data.some((d) => d.views)) { box.replaceChildren(el('p', { className: 'empty' }, 'Aucune visite sur cette période. Les chiffres arriveront dès qu’un lecteur ouvrira le site.')); return; }
  const W = box.clientWidth || 800, H = box.clientHeight || 260, L = 44, R = 14, T = 10, B = 26;
  const max = niceMax(Math.max(...data.map((d) => d.views)));
  const x = (i) => (data.length === 1 ? (L + W - R) / 2 : L + (i * (W - L - R)) / (data.length - 1));
  const y = (v) => H - B - (v / max) * (H - T - B);
  const root = svg('svg', { viewBox: `0 0 ${W} ${H}`, tabindex: 0, role: 'img', 'aria-label': 'Pages vues et lecteurs par jour. Flèches gauche et droite pour parcourir les jours.' });

  for (let i = 0; i <= 4; i++) {
    const v = (max * i) / 4;
    root.append(svg('line', { class: 'grid-line', x1: L, x2: W - R, y1: y(v), y2: y(v) }), svg('text', { x: L - 8, y: y(v) + 4, 'text-anchor': 'end' }, num(v)));
  }
  const every = Math.max(1, Math.ceil(data.length / Math.max(2, Math.floor((W - L) / 90))));
  data.forEach((d, i) => {
    if ((data.length - 1 - i) % every) return;
    const last = i === data.length - 1 && data.length > 1;
    root.append(svg('text', { x: last ? W - R : x(i), y: H - 6, 'text-anchor': last ? 'end' : i === 0 && data.length > 1 ? 'start' : 'middle' }, dayText(d.day)));
  });
  const cross = svg('line', { class: 'cross', y1: T, y2: H - B, visibility: 'hidden' });
  root.append(cross);
  const series = [['views', 'Pages vues', 'var(--series-1)'], ['readers', 'Lecteurs', 'var(--series-2)']];
  const dots = series.map(([key, , color]) => {
    if (data.length > 1) root.append(svg('path', { d: data.map((d, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(d[key]).toFixed(1)}`).join(''), stroke: color }));
    const dot = svg('circle', { r: 5, fill: color, cx: x(data.length - 1), cy: y(data[data.length - 1][key]) });
    root.append(dot);
    return dot;
  });

  let at = data.length - 1;
  const point = (i) => {
    at = Math.min(data.length - 1, Math.max(0, i));
    const d = data[at], r = root.getBoundingClientRect();
    cross.setAttribute('x1', x(at)); cross.setAttribute('x2', x(at)); cross.setAttribute('visibility', 'visible');
    dots.forEach((dot, k) => { dot.setAttribute('cx', x(at)); dot.setAttribute('cy', y(d[series[k][0]])); });
    tip(r.left + x(at), r.top + T, el('p', {}, dayText(d.day, { weekday: 'long', day: 'numeric', month: 'long' })),
      ...series.map(([key, label, color]) => { const k = el('i'); k.style.background = color; return el('div', {}, k, el('b', {}, num(d[key])), label); }));
  };
  const leave = () => {
    $('tip').hidden = true; cross.setAttribute('visibility', 'hidden');
    dots.forEach((dot, k) => { dot.setAttribute('cx', x(data.length - 1)); dot.setAttribute('cy', y(data[data.length - 1][series[k][0]])); });
  };
  root.addEventListener('pointermove', (e) => {
    const px = ((e.clientX - root.getBoundingClientRect().left) * W) / root.clientWidth;
    point(data.length === 1 ? 0 : Math.round(((px - L) / (W - L - R)) * (data.length - 1)));
  });
  root.addEventListener('pointerleave', leave);
  root.addEventListener('focus', () => point(data.length - 1));
  root.addEventListener('blur', leave);
  root.addEventListener('keydown', (e) => { const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (step) { e.preventDefault(); point(at + step); } });
  box.replaceChildren(root);
}

function tip(left, top, ...content) {
  const t = $('tip');
  t.replaceChildren(...content); t.hidden = false;
  const w = t.offsetWidth;
  t.style.left = (left + 14 + w > innerWidth - 8 ? Math.max(8, left - w - 14) : left + 14) + 'px';
  t.style.top = Math.max(8, top) + 'px';
}

function dailyTable() {
  $('daily').replaceChildren(
    el('thead', {}, el('tr', {}, ...['Jour', 'Pages vues', 'Lecteurs'].map((h) => el('th', { scope: 'col' }, h)))),
    el('tbody', {}, ...[...state.daily].reverse().map((d) => el('tr', {}, el('td', {}, dayText(d.day, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })), el('td', {}, num(d.views)), el('td', {}, num(d.readers))))));
}

/* ---------- Articles ---------- */

const MONTHS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'];
const published = (p) => { const [d, m, y] = p.d.split(' '); return Date.UTC(+y, MONTHS.indexOf(m), +d); };
const COLUMNS = [['readers', 'Lecteurs'], ['views', 'Vues'], ['reads', 'Lus'], ['average', 'Temps moyen'], ['date', 'Publié']];

function rows() {
  const stats = new Map(state.articles.map((a) => [a.page, a]));
  return POSTS.map((p, order) => {
    const a = stats.get(p.file) || { views: 0, readers: 0, visits: 0, reads: 0, seconds: 0 };
    return { ...a, p, order, average: a.visits ? a.seconds / a.visits : 0, date: published(p) };
  });
}

function articles() {
  const q = $('q').value.trim().toLowerCase(), cat = $('cat').value;
  const all = rows().filter((r) => (!cat || r.p.cat === cat) && r.p.t.toLowerCase().includes(q))
    .sort((a, b) => b[sort] - a[sort] || b.date - a.date || a.order - b.order);
  const head = el('tr', {}, el('th', { scope: 'col' }, 'Titre'), ...COLUMNS.map(([key, label]) => el('th', { scope: 'col', 'aria-sort': sort === key ? 'descending' : 'none' },
    el('button', { type: 'button', 'aria-pressed': String(sort === key), onclick: () => { sort = key; articles(); } }, label + (sort === key ? ' ↓' : '')))),
  el('th', { scope: 'col' }, el('span', {}, 'Actions')));
  const body = all.slice(0, shown).map((r) => {
    const copy = el('button', { type: 'button', title: 'Copier un message prêt à coller dans WhatsApp' }, 'Copier pour WhatsApp');
    copy.addEventListener('click', async () => {
      const text = `*${r.p.t}*\n\n${r.p.x}\n\nLisez l’article sur UltiMag 👇\n${SITE}/posts/${r.p.file}?s=wa`;
      try { await navigator.clipboard.writeText(text); copy.textContent = 'Copié'; } catch { copy.textContent = 'Copie bloquée'; }
      setTimeout(() => { copy.textContent = 'Copier pour WhatsApp'; }, 1800);
    });
    return el('tr', {},
      el('td', {}, el('a', { href: `posts/${r.p.file}.html`, target: '_blank', rel: 'noopener' }, r.p.t), el('small', {}, r.p.cat)),
      el('td', {}, num(r.readers)), el('td', {}, num(r.views)),
      el('td', {}, num(r.reads), r.visits ? el('small', {}, pct(r.reads, r.visits)) : null),
      el('td', {}, time(r.average)), el('td', {}, r.p.d),
      el('td', {}, el('span', { className: 'act' }, copy, el('a', { href: `https://github.com/obanex/ultimag/edit/main/posts/${r.p.file}.html`, target: '_blank', rel: 'noopener' }, 'Modifier'))));
  });
  if (!body.length) body.push(el('tr', {}, el('td', { colSpan: 7 }, 'Aucun article ne correspond à cette recherche.')));
  $('list').replaceChildren(el('thead', {}, head), el('tbody', {}, ...body));
  $('more').hidden = all.length <= 15;
  $('more').textContent = shown >= all.length ? 'Réduire la liste' : `Voir les ${num(all.length)} articles`;
}
$('more').addEventListener('click', () => { shown = shown > 15 ? 15 : Infinity; articles(); });
$('q').addEventListener('input', articles);
$('cat').addEventListener('change', articles);
$('cat').append(...[...new Set(POSTS.map((p) => p.cat))].sort((a, b) => a.localeCompare(b, 'fr')).map((c) => el('option', { value: c }, c)));

/* ---------- Breakdowns ---------- */

function bars(id, items, unit) {
  const top = items.slice(0, 8), rest = items.slice(8).reduce((n, i) => n + i.n, 0);
  if (rest) top.push({ name: 'Autres', n: rest });
  const max = Math.max(1, ...top.map((i) => i.n));
  $(id).replaceChildren(...(top.length ? top.map((i) => {
    const bar = el('i'); bar.style.width = (i.n / max) * 100 + '%';
    return el('div', { className: 'bar', title: `${i.name} : ${plural(i.n, ...unit)}` }, el('span', {}, i.name), el('b', {}, num(i.n)), bar);
  }) : [el('p', { className: 'quiet' }, 'Rien sur cette période.')]));
}
const regions = new Intl.DisplayNames('fr', { type: 'region' });
const country = (code) => { if (code === 'XX' || code === 'T1') return 'Inconnu'; try { return regions.of(code); } catch { return code; } };

function breakdowns() {
  const readers = (list, name = (n) => n) => list.map((i) => ({ name: name(i.name), n: i.readers }));
  bars('sources', readers(state.sources), ['lecteur', 'lecteurs']);
  bars('countries', readers(state.countries, country), ['lecteur', 'lecteurs']);
  bars('devices', readers(state.devices), ['lecteur', 'lecteurs']);
  const byCat = {};
  for (const r of rows()) if (r.views) byCat[r.p.cat] = (byCat[r.p.cat] || 0) + r.views;
  bars('sections', Object.entries(byCat).map(([name, n]) => ({ name, n })).sort((a, b) => b.n - a.n), ['page vue', 'pages vues']);
}

/* ---------- Newsletter ---------- */

let people = [];
async function loadSubscribers() {
  try { people = await api('subscribers'); } catch { $('subscribers').replaceChildren(el('p', { className: 'quiet' }, 'Impossible de charger la liste.')); return; }
  $('csv').disabled = !people.length;
  $('subscribers').replaceChildren(el('p', { className: 'quiet' }, people.length ? plural(people.length, 'adresse inscrite', 'adresses inscrites') : 'Personne n’est encore inscrit. Les adresses laissées dans le formulaire du site apparaîtront ici.'),
    ...people.map((s) => {
      const remove = el('button', { type: 'button', className: 'link' }, 'Retirer');
      remove.addEventListener('click', async () => {
        if (!confirm(`Retirer ${s.email} de la newsletter ? L’adresse sera effacée.`)) return;
        try { await api('unsubscribe', { email: s.email }); } catch { alert('L’adresse n’a pas pu être retirée. Réessayez.'); }
        loadSubscribers();
      });
      return el('div', { className: 'row' }, el('span', {}, s.email), el('span', {}, new Date(s.since).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' }), ' · ', remove));
    }));
}
$('csv').addEventListener('click', () => {
  // A leading =, +, - or @ would run as a formula in Excel.
  const cell = (v) => `"${String(v).replace(/^([=+\-@])/, "'$1").replace(/"/g, '""')}"`;
  const text = '\ufeffemail,inscription\r\n' + people.map((s) => `${cell(s.email)},${new Date(s.since).toISOString().slice(0, 10)}`).join('\r\n');
  const a = el('a', { href: URL.createObjectURL(new Blob([text], { type: 'text/csv' })), download: 'ultimag-newsletter.csv' });
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
});

/* ---------- Publishing ---------- */

// The posting job runs after every deploy but only posts once the Meta keys exist (see SOCIAL.md);
// it fills this file with its first post.
const socialConnected = async () => {
  const res = await fetch('https://api.github.com/repos/obanex/ultimag/contents/tools/social-posted.json');
  return !res.ok || (await res.json()).size > 5; // an empty list is "{}"
};
const JOBS = { 'Deploy to Cloudflare': 'Mise en ligne du site', 'pages build and deployment': 'Copie GitHub Pages', 'Post to Facebook and Instagram': 'Facebook et Instagram' };
async function loadPublishing() {
  const row = (a, b) => el('div', { className: 'row' }, el('span', {}, a), el('span', {}, b));
  const [y, m, d] = state.today.split('-').map(Number);
  const count = POSTS.filter((p) => published(p) === Date.UTC(y, m - 1, d)).length;
  const list = [row('Articles publiés aujourd’hui', `${count} (objectif : 5)`), row('Articles sur le site', num(POSTS.length))];
  try {
    const res = await fetch('https://api.github.com/repos/obanex/ultimag/actions/runs?per_page=30');
    if (!res.ok) throw new Error(res.status);
    const { workflow_runs: runs } = await res.json();
    for (const [name, label] of Object.entries(JOBS)) {
      const run = runs.find((r) => r.name === name);
      if (!run) continue;
      if (name.startsWith('Post') && !(await socialConnected())) { list.push(row(label, 'pas encore connecté')); continue; }
      const result = run.status !== 'completed' ? 'en cours' : run.conclusion === 'success' ? 'réussi' : run.conclusion === 'skipped' ? 'rien à faire' : 'échec';
      const when = new Date(run.updated_at).toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
      list.push(row(label, el('a', { href: run.html_url, target: '_blank', rel: 'noopener', className: result === 'échec' ? 'down' : '' }, `${result}, ${when}`)));
    }
  } catch { list.push(el('p', { className: 'quiet' }, 'État des mises en ligne indisponible pour le moment.')); }
  $('publishing').replaceChildren(...list);
}

/* ---------- Start ---------- */

document.querySelectorAll('.seg button').forEach((b) => b.addEventListener('click', () => { days = +b.dataset.days; load(); }));
$('skip').checked = localStorage.getItem('um_skip') !== '0';
$('skip').addEventListener('change', (e) => localStorage.setItem('um_skip', e.target.checked ? '1' : '0'));
let resizing;
addEventListener('resize', () => { clearTimeout(resizing); resizing = setTimeout(() => state && !$('app').hidden && chart(), 150); });
setInterval(() => { if (!document.hidden && !$('app').hidden) load(); }, 120000);
enter();
