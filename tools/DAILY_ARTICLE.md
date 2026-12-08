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
- No byline name: leave `author` out; the site shows "Par la rédaction d’UltiMag". Do not add phone numbers or
  links to the old Wix site.

## 5. Create the article

Write `/tmp/article.json`:

```json
{
  "title": "…",
  "section": "Société",
  "excerpt": "…",
  "body": "Paragraphe d'introduction…\n\n## Sous-titre\n\nParagraphe…\n\n[[image 1]]\n\nParagraphe…",
  "sources": [{"title": "Nom du média — titre de l'article", "url": "https://…"}],
  "image": {"url": "https://upload.wikimedia.org/…", "caption": "Ce que montre la photo",
            "credit": "Auteur, CC BY-SA 4.0, via Wikimedia Commons"},
  "images": [{"url": "https://upload.wikimedia.org/…", "caption": "…", "credit": "…"}]
}
```

### Photos (always try)

Articles must not be plain text. The script always makes a cover poster in the UltiMag style, and
you should add real photos too:

- Find **1 to 3 photos** on Wikimedia Commons (`commons.wikimedia.org`) that show the subject:
  the person, the place, the team, the object, the event. Search Commons for the subject's name,
  or open the subject's Wikipedia page and use the photos it shows.
- Open each file's Commons page (`File:…`) and check the licence: only **CC BY, CC BY-SA, CC0 or
  public domain**. No "fair use", no non-free logos, no photos of private individuals or minors.
- Use the direct file link that starts with `https://upload.wikimedia.org/` or
  `https://thumb.wikimedia.org/` (the "Original file" link, or a 1280px version of it). The
  Commons API gives both: `commons.wikimedia.org/w/api.php?action=query&titles=File:…&prop=imageinfo&iiprop=url|extmetadata&iiurlwidth=1280&format=json`
  (`thumburl`, and the licence and author in `extmetadata`). At least 300 px on the short side.
- `credit`: the author and the licence exactly as the Commons page shows them, ending with
  "via Wikimedia Commons". `caption`: one short French sentence saying what the photo shows,
  only facts from the Commons page or your sources.
- `image` is the main photo: it goes inside the cover poster and, in colour, after the first
  paragraph. Extra photos go in `images`; place each one in `body` on its own line, with a blank
  line before and after, as `[[image 1]]`, `[[image 2]]`, … in list order. Spread them through the
  article, for example after a subheading's first paragraph.
- If you find no suitable free photo, leave `image` and `images` out: the article still gets its
  poster cover. Never use a photo from a news site, Google Images or social media.

Then run:

```bash
python3 tools/new_article.py /tmp/article.json --dry-run
python3 tools/new_article.py /tmp/article.json
```

Fix whatever it reports and run it again. Never edit other articles. The script installs Pillow
with pip if it is missing; if that fails, run `python3 -m pip install --user pillow` yourself.

## 6. Publish

```bash
git add posts.js posts/ images/
git commit -m "Article du jour : <titre>"
git push origin HEAD:main
```

Pushing to `main` publishes on GitHub Pages and Cloudflare automatically. If the push is rejected
because `main` moved, run `git pull --rebase origin main` and push again.

End with a one-line summary: the title, the section and the sources used.
