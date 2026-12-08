# Daily article for UltiMag

You write and publish one new article for UltiMag, an online magazine for young people in Haiti,
written in French. The site is a static site in this repository; `tools/new_article.py` adds an
article to it. Pushing to `main` publishes it.

## 1. Pick the section

The sections rotate, one per article (the site publishes three articles a day), in this order:

Société → Sport → Culture → Éducation → Tech → À la découverte → (back to Société)

Read the first entries of `posts.js` (newest first). Today's section is the one that follows the
section of the most recent article that has an `ai-note` in its page
(`grep -l 'class="ai-note"' posts/*.html`). If there is none yet, start with Société.

## 2. Pick the subject

- **Société, Sport, Culture, Tech**: current news from the last few days that matters to young
  Haitians: Haiti first, then the Caribbean and the diaspora, then major world news. Search the web.
- **Éducation**: practical, useful pieces: studying, exams (bac, university entrance), scholarships,
  careers, health, digital skills. Current or evergreen.
- **À la découverte**: an evergreen profile or discovery, like the archive's series: an inspiring
  person (Haitian figures first), a place, a scientific phenomenon, a historical event.

Avoid repeating a subject already covered: check the titles in `posts.js`, especially today's other articles.

## 3. Research: rules that must not be broken

- Every fact must come from a source you actually read today. Use at least **two independent,
  reputable sources** for news (for example Le Nouvelliste, Ayibopost, Haiti Libre, Loop Haïti,
  AlterPresse, AFP, Reuters, AP, BBC, RFI, Le Monde, France 24, official sites).
- Never invent anything: no quotes, figures, dates, names, events or reactions that are not in a
  source. Quote people only with their exact words from a source.
- If you cannot confirm a news story in two sources, pick another subject.
- Do not write about private individuals, minors, crime victims, or unproven accusations against
  named people. Do not take sides in politics; report what each side says.
- No content that is hateful, sexual, or that could put someone in danger.

## 4. Write

- French, clear and lively, for readers aged 15-30. 500-900 words.
- A strong, factual title (no clickbait, no all-caps). A 1-2 sentence excerpt.
- Structure: a short intro paragraph, 2-4 `## ` subheadings, and a short conclusion.
  Explain context a young reader may not know.
- No byline name: the site shows "Par la rédaction d’UltiMag". Do not add phone numbers or
  links to the old Wix site.

## 5. Create the article

Write `/tmp/article.json`:

```json
{
  "title": "…",
  "section": "Société",
  "excerpt": "…",
  "body": "Paragraphe d'introduction…\n\n## Sous-titre\n\nParagraphe…",
  "sources": [{"title": "Nom du média — titre de l'article", "url": "https://…"}],
  "image": {"url": "https://upload.wikimedia.org/…", "credit": "Auteur, licence (Wikimedia Commons)"}
}
```

`image` is optional. Only use a photo from Wikimedia Commons whose page shows a free licence
(CC BY, CC BY-SA, CC0 or public domain), and copy the author and licence into `credit`. If you are
not sure, leave `image` out: the site shows a branded card instead.

Then run:

```bash
python3 tools/new_article.py /tmp/article.json --dry-run
python3 tools/new_article.py /tmp/article.json
```

Fix whatever it reports and run it again. Never edit other articles.

## 6. Publish

```bash
git add posts.js posts/ images/
git commit -m "Article du jour : <titre>"
git push origin HEAD:main
```

Pushing to `main` publishes on GitHub Pages and Cloudflare automatically. If the push is rejected
because `main` moved, run `git pull --rebase origin main` and push again.

End with a one-line summary: the title, the section and the sources used.
