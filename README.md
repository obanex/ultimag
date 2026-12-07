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

## Hosting

Live at https://ultimag.franexsolutions.com — a Cloudflare Worker serving the files as static assets
(`wrangler.jsonc`; `.assetsignore` keeps repo files out of the upload). Publish changes with:

```bash
npx wrangler deploy
```

## Run locally

```bash
python3 -m http.server 8766
```

Then open http://localhost:8766.
