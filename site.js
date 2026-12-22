// Shared chrome (masthead, nav, footer) and story renderers for UltiMag.
// Post data comes from posts.js. Pages in posts/ set data-root="../".

const root = () => document.body.dataset.root || '';
const SECTIONS = ['Société', 'Sport', 'Culture', 'Éducation', 'Tech', 'À la découverte'];
const MONTHS = { 'janv.': 0, 'févr.': 1, 'mars': 2, 'avr.': 3, 'mai': 4, 'juin': 5, 'juil.': 6, 'août': 7, 'sept.': 8, 'oct.': 9, 'nov.': 10, 'déc.': 11 };

const ICON = {
  fb: '<svg viewBox="0 0 24 24"><path d="M14 8V6c0-.9.6-1 1-1h3V1h-4c-3.6 0-4 2.7-4 4.4V8H7v4h3v11h4V12h3.4l.6-4z"/></svg>',
  x: '<svg viewBox="0 0 24 24"><path d="M17.8 2h3.4l-7.4 8.5L22.5 22h-6.8l-5.3-7-6.1 7H.9l7.9-9.1L.5 2h7l4.8 6.4L17.8 2zm-1.2 18h1.9L6.5 3.9H4.5L16.6 20z"/></svg>',
  wa: '<svg viewBox="0 0 24 24"><path d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm5.8 14.2c-.2.7-1.4 1.3-2 1.4-.5 0-1.1.2-3.6-.8-3-1.2-4.9-4.3-5.1-4.5-.1-.2-1.2-1.6-1.2-3s.8-2.2 1-2.5c.3-.3.6-.4.8-.4h.6c.2 0 .4 0 .6.5l.9 2.1c.1.2.1.4 0 .5l-.3.5-.4.5c-.1.1-.3.3-.1.6.2.3.8 1.3 1.7 2.1 1.2 1 2.1 1.3 2.4 1.5.3.1.5.1.6-.1l.9-1.1c.2-.3.4-.2.7-.1l2 1c.3.1.5.2.5.3.1.2.1.7-.1 1.4z"/></svg>',
  link: '<svg viewBox="0 0 24 24"><path d="M10.6 13.4a1 1 0 0 1 0-1.4l3.4-3.4a1 1 0 1 1 1.4 1.4L12 13.4a1 1 0 0 1-1.4 0zM8.5 20a4.5 4.5 0 0 1-3.2-7.7l2.1-2.1a1 1 0 1 1 1.4 1.4l-2.1 2.1a2.5 2.5 0 0 0 3.5 3.5l2.1-2.1a1 1 0 0 1 1.4 1.4l-2.1 2.1A4.5 4.5 0 0 1 8.5 20zm7.5-6.4a1 1 0 0 1-.7-1.7l2.1-2.1a2.5 2.5 0 0 0-3.5-3.5l-2.1 2.1a1 1 0 0 1-1.4-1.4l2.1-2.1a4.5 4.5 0 0 1 6.4 6.4l-2.1 2.1a1 1 0 0 1-.8.2z"/></svg>',
  search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>',
};

// The server part (worker/index.js) only exists on the main site; the GitHub Pages copy calls it there.
const API = location.hostname.endsWith('github.io') ? 'https://ultimag.franexsolutions.com' : '';

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const postHref = (p) => `${root()}posts/${p.file}.html`;
const sectionHref = (s) => `${root()}blog.html?rubrique=${encodeURIComponent(s)}`;
const dateValue = (d) => { const [day, m, y] = d.split(' '); return new Date(+y, MONTHS[m] ?? 0, +day).getTime(); };

// Newest first; the launch announcement is kept out of the news flow.
const byDate = () => [...POSTS].sort((a, b) => dateValue(b.d) - dateValue(a.d));
const news = () => byDate().filter((p) => p.cat !== 'Annonce');

// bg: use the poster without text (p.bg) when there is one, for cards that overlay the headline.
function frame(p, { tag = false, bg = false } = {}) {
  const t = tag ? `<span class="tag">${esc(p.cat)}</span>` : '';
  const src = (bg && p.bg) || p.img;
  if (src) {
    const brand = src.endsWith('logo.png') ? ' brand' : '';
    return `<a class="frame${brand}" href="${postHref(p)}" tabindex="-1" aria-hidden="true"><img src="${root()}${src}" alt="" loading="lazy">${t}</a>`;
  }
  return `<a class="frame placeholder" href="${postHref(p)}" tabindex="-1" aria-hidden="true"><span>${esc(p.t)}</span>${t}</a>`;
}

// One story block. opts: img, dek, cls (extra class), tag (label on image), kicker, h (heading tag),
// bg (image without text, see frame)
function story(p, { img = true, dek = false, cls = '', tag = false, kicker = true, h = 'h3', bg = false } = {}) {
  return `<article class="story ${cls}">
    ${img ? frame(p, { tag, bg }) : ''}
    <div class="text">
      ${kicker ? `<a class="kicker" href="${sectionHref(p.cat)}">${esc(p.cat)}</a>` : ''}
      <${h} class="hl"><a href="${postHref(p)}">${esc(p.t)}</a></${h}>
      ${dek ? `<p class="dek">${esc(p.x)}</p>` : ''}
      <div class="byline"><b>${esc(p.author || 'UltiMag')}</b> · ${p.d} · ${p.m} min</div>
    </div>
  </article>`;
}

function chrome(active) {
  const item = (href, label, key) => `<a class="item" href="${href}"${active === key ? ' aria-current="page"' : ''}>${label}</a>`;
  return `
  <div class="topbar"><div class="wrap bar">
    <a class="brand" href="${root()}index.html" aria-label="UltiMag — accueil">
      <img src="${root()}images/logo.png" alt="">
      <span class="wordmark"><span class="a">ULTI</span><span class="b">MAG</span></span>
    </a>
    <nav class="links" aria-label="Rubriques">
      ${item(`${root()}index.html`, 'À la une', 'home')}
      ${SECTIONS.map((s) => item(sectionHref(s), s, 'sec:' + s)).join('')}
      ${item(`${root()}blog.html`, 'Archives', 'blog')}
      ${item(`${root()}a-propos.html`, 'À propos', 'about')}
    </nav>
    <div class="actions">
      <a class="icon-btn" href="${root()}blog.html#q" aria-label="Rechercher">${ICON.search}</a>
      <a class="btn solid" href="#newsletter">S'abonner</a>
    </div>
  </div></div>`;
}

function footer() {
  return `
  <section class="wrap newsletter" id="newsletter"><div class="nl-card">
    <div>
      <h2>Recevez UltiMag dans votre boîte mail.</h2>
      <p>Nos derniers articles, nos chroniques et nos découvertes — sans spam, promis.</p>
    </div>
    <div>
      <form class="subscribe">
        <label class="sr-only" for="nl-email">Adresse e-mail</label>
        <input id="nl-email" type="email" required placeholder="Votre adresse e-mail">
        <input class="sr-only" name="site" tabindex="-1" autocomplete="off" aria-hidden="true">
        <button type="submit">S'abonner</button>
      </form>
      <div class="subscribe-msg" role="status"></div>
    </div>
  </div></section>
  <footer><div class="wrap">
    <div class="cols">
      <div>
        <a class="brand" href="${root()}index.html" aria-label="UltiMag"><img src="${root()}images/logo.png" alt=""><span class="wordmark"><span class="a">ULTI</span><span class="b">MAG</span></span></a>
        <p class="about">UltiMag — d'Ultime et Magazine. Un espace ouvert, la porte-voix des jeunes. Lisez UltiMag, construisons l'avenir !</p>
      </div>
      <div><h4>Rubriques</h4><ul>${SECTIONS.map((s) => `<li><a href="${sectionHref(s)}">${s}</a></li>`).join('')}</ul></div>
      <div><h4>Magazine</h4><ul>
        <li><a href="${root()}index.html">À la une</a></li>
        <li><a href="${root()}blog.html">Archives</a></li>
        <li><a href="${root()}a-propos.html">À propos</a></li>
        <li><a href="${root()}posts/lancement-officiel-du-magazine-ultimag.html">Notre manifeste</a></li>
      </ul></div>
      <div><h4>Contact</h4><ul>
        <li><a href="mailto:ultimag@gmail.com">ultimag@gmail.com</a></li>
        <li><a href="https://www.facebook.com/ultimag/" target="_blank" rel="noopener">Facebook</a></li>
        <li><a href="https://twitter.com/ultimaght/" target="_blank" rel="noopener">X (Twitter)</a></li>
      </ul></div>
    </div>
    <div class="legal"><span>© 2019–${new Date().getFullYear()} UltiMag. Tous droits réservés.</span><span><a href="${root()}confidentialite.html">Confidentialité</a> · Haïti · Magazine en ligne</span></div>
  </div></footer>`;
}

// Article pages: reading progress, share buttons, related stories.
function articleExtras() {
  // data-post holds the article's file name.
  const key = document.body.dataset.post;
  const p = key && POSTS.find((x) => x.file === key);
  if (!p) return;

  const bar = document.createElement('div');
  bar.className = 'progress';
  document.body.prepend(bar);
  const body = document.querySelector('.article-body');
  const onScroll = () => {
    const r = body.getBoundingClientRect();
    const pct = Math.min(1, Math.max(0, -r.top / Math.max(1, r.height - innerHeight * 0.6)));
    bar.style.width = (pct * 100) + '%';
  };
  addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  // ?s= tells the admin dashboard which button the readers came from.
  const link = (s) => `${location.origin}${location.pathname}?s=${s}`;
  const share = document.querySelector('.share');
  if (share) {
    share.innerHTML = `<span>Partager</span>
      <a href="https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(link('fb'))}" target="_blank" rel="noopener" aria-label="Partager sur Facebook">${ICON.fb}</a>
      <a href="https://twitter.com/intent/tweet?url=${encodeURIComponent(link('x'))}&text=${encodeURIComponent(p.t)}" target="_blank" rel="noopener" aria-label="Partager sur X">${ICON.x}</a>
      <a href="https://wa.me/?text=${encodeURIComponent(p.t + ' ' + link('wa'))}" target="_blank" rel="noopener" aria-label="Partager sur WhatsApp">${ICON.wa}</a>
      <button type="button" aria-label="Copier le lien">${ICON.link}</button>`;
    share.querySelector('button').addEventListener('click', async (e) => {
      const b = e.currentTarget;
      try { await navigator.clipboard.writeText(link('copy')); b.title = 'Lien copié'; } catch { /* clipboard blocked */ }
    });
  }

  const rel = document.querySelector('.related .grid4');
  if (rel) {
    const same = news().filter((q) => q !== p && q.cat === p.cat);
    const others = news().filter((q) => q !== p && q.cat !== p.cat);
    rel.innerHTML = [...same, ...others].slice(0, 4).map((q) => story(q, { cls: 'card' })).join('');
  }
}

// Audience counter for the admin dashboard. The visitor number is random, stays in this browser and is
// replaced after 13 months; no name, address or IP is stored. Browsers signed in to /admin are skipped.
function visitorId() {
  try {
    const saved = JSON.parse(localStorage.getItem('um_v') || 'null');
    if (saved && Date.now() - saved.t < 395 * 864e5) return saved.id;
    const id = Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, '0')).join('');
    localStorage.setItem('um_v', JSON.stringify({ id, t: Date.now() }));
    return id;
  } catch { return null; /* storage blocked: this visit is not counted */ }
}

function countVisit() {
  const page = document.body.dataset.post || { home: '@home', blog: '@blog', about: '@about' }[document.body.dataset.page];
  let skip = navigator.webdriver;
  try { skip = skip || localStorage.getItem('um_skip') === '1'; } catch { /* storage blocked */ }
  const id = page && !skip && visitorId();
  if (!id) return;

  const params = new URLSearchParams(location.search);
  const share = params.get('s') || '';
  if (share) { // keep the address clean, so a copied link does not carry the wrong origin
    params.delete('s');
    history.replaceState(null, '', location.pathname + (params.toString() ? '?' + params : '') + location.hash);
  }
  const send = (data) => navigator.sendBeacon(API + '/api/hit', JSON.stringify({ v: id, p: page, ...data }));

  // "Read" means at least 20 seconds on screen and half of the article scrolled.
  const text = document.querySelector('.article-body');
  let since = 0, unsent = 0, total = 0, half = false, reported = false;
  const look = () => {
    if (!text || half) return;
    const r = text.getBoundingClientRect();
    half = innerHeight - r.top >= r.height / 2;
  };
  const pause = () => {
    if (!since) return;
    const s = Math.min(1800, (Date.now() - since) / 1000);
    since = 0; unsent += s; total += s;
    const read = half && total >= 20;
    if (unsent < 1 && read === reported) return;
    send({ t: 'time', s: Math.round(unsent), d: read ? 1 : 0 });
    unsent = 0; reported = read;
  };
  const start = () => { since = Date.now(); look(); };
  let counted = false;
  const onVisibility = () => {
    if (document.visibilityState === 'hidden') return pause();
    if (!counted) { counted = true; send({ t: 'view', r: document.referrer, k: share }); }
    start();
  };
  document.addEventListener('visibilitychange', onVisibility);
  addEventListener('pagehide', pause);
  addEventListener('scroll', look, { passive: true });
  onVisibility();
}

document.addEventListener('DOMContentLoaded', () => {
  document.querySelector('header').innerHTML = chrome(document.body.dataset.page);
  document.querySelector('footer').outerHTML = footer();

  const bar = document.querySelector('.topbar');
  const onScroll = () => bar.classList.toggle('scrolled', scrollY > 8);
  addEventListener('scroll', onScroll, { passive: true });
  onScroll();
  bar.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest', inline: 'center' });

  document.querySelector('.subscribe').addEventListener('submit', async (e) => {
    e.preventDefault();
    const form = e.target, msg = document.querySelector('.subscribe-msg'), button = form.querySelector('button');
    button.disabled = true;
    msg.textContent = '';
    try {
      const res = await fetch(API + '/api/subscribe', { method: 'POST', body: JSON.stringify({ email: form.querySelector('[type=email]').value, site: form.elements.site.value }) });
      if (res.ok) { form.reset(); msg.textContent = 'Merci ! Vous êtes inscrit·e à la lettre d’UltiMag.'; }
      else msg.textContent = res.status === 400 ? 'Cette adresse e-mail ne semble pas valide.' : 'L’inscription n’a pas fonctionné. Réessayez dans une minute.';
    } catch { msg.textContent = 'Pas de connexion. Réessayez dans un instant.'; }
    button.disabled = false;
  });

  articleExtras();
  countVisit();
  document.dispatchEvent(new Event('ultimag:ready'));
});
