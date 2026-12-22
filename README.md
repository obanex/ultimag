# UltiMag

Le magazine en ligne de la jeunesse haïtienne — *Lisez UltiMag, construisons l'avenir !*

Static site (HTML, CSS, vanilla JS), no build step.

- `index.html` — front page
- `blog.html` — archives, filterable by section (`?rubrique=Sport`) with search
- `a-propos.html` — about
- `posts/` — one page per article
- `posts.js` — article list (title, date, section, cover, stats)
- `site.js` — shared header, footer and story components
- `styles.css` — design system
- `images/` — logo and article photos
- `admin.html`, `worker/` — private dashboard, audience counter and newsletter (see [ADMIN.md](ADMIN.md))

## Hosting

Live at https://ultimag.franexsolutions.com — a Cloudflare Worker serving the files as static assets
(`wrangler.jsonc`; `.assetsignore` keeps repo files out of the upload) — and at
https://obanex.github.io/ultimag/. Every push to `main` publishes to both: GitHub Pages on its own,
Cloudflare through `.github/workflows/deploy-cloudflare.yml` (needs the `CLOUDFLARE_API_TOKEN`
repository secret). To deploy Cloudflare by hand: `npx wrangler deploy`.

## Daily articles

A scheduled Claude Code task writes five articles a day (7:00, 10:00, 13:00, 16:00 and 19:00, Haiti time) by following
`tools/DAILY_ARTICLE.md`:
sections rotate (Société → Sport → Culture → Éducation → Tech → À la découverte), news is checked
against at least two sources, and each article lists its sources and says it was prepared with AI.
It adds the article with `tools/new_article.py` and pushes to `main`.

To add an article by hand, write a JSON file (see the top of `tools/new_article.py`) and run:

```bash
python3 tools/new_article.py article.json
```

## Run locally

```bash
python3 -m http.server 8766
```

Then open http://localhost:8766.

## Facebook and Instagram

Each new article is posted automatically to the UltiMag Facebook page and Instagram account by
`.github/workflows/social.yml`, once the one-time setup in `SOCIAL.md` is done.
