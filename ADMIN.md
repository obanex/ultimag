# Admin dashboard

https://ultimag.franexsolutions.com/admin shows how many people read the magazine, which articles
they read, where they come from, the newsletter addresses and the state of the latest deploys.

## Set or change the password

```bash
python3 tools/admin_setup.py
```

It asks for the password (hidden), saves it as the `ADMIN_PASSWORD` GitHub secret and starts a deploy
that passes it to Cloudflare. Changing it signs out every browser.

## What is counted

- **Lecteurs**: different browsers. The same person on a phone and a computer counts twice.
- **Pages vues**: every page opened, reloads included.
- **Articles lus**: the reader stayed at least 20 seconds and reached the middle of the article.
- **Temps par article**: time with the page on screen.
- Days follow Haiti time. Robots and link previews are left out, and so are browsers that signed in
  to the dashboard (there is a checkbox at the bottom of the page to change that).

Readers get a random number stored in their browser (`um_v`), replaced after 13 months. Names, IP
addresses and precise locations are not stored; the country comes from Cloudflare.

Share buttons add `?s=wa`, `?s=fb`, `?s=x` or `?s=copy` to links, which is how WhatsApp readers are
recognised: WhatsApp itself does not say where a visit comes from. Use `?s=ig` for the Instagram bio.

## How it works

- `site.js` (`countVisit`) sends a short message when a page opens and when it is closed.
- `worker/index.js` receives it at `/api/hit`, stores it in a Durable Object (Cloudflare's built-in
  SQLite database) and answers the dashboard at `/api/admin/*`.
- `admin.html`, `admin.css`, `admin.js` are the dashboard. They contain no private data.

The data lives in the `Stats` class: do not rename or delete it in `wrangler.jsonc`, that would erase
the figures. The free Cloudflare plan covers about 100,000 counter messages a day.

## Run it locally

Put a test password in `.dev.vars` (ignored by git), as `ADMIN_PASSWORD=...`, then `npx wrangler dev`.
