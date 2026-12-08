#!/usr/bin/env python3
"""Add one article to the UltiMag site from a JSON file.

Usage:  python3 tools/new_article.py article.json [--dry-run]

The JSON file holds:
  title    (str)  headline, 10-120 characters
  section  (str)  one of SECTIONS below
  excerpt  (str)  one or two sentences shown on cards, at most 240 characters
  body     (str)  the article in simple Markdown: paragraphs separated by a blank line,
                  "## " subheadings, "- " list items, "> " quotes, **bold**, *italic*,
                  [text](https://link). No HTML.
  sources  (list) at least one {"title": str, "url": "https://..."}
  author   (str, optional)  a real person's name; omit for "la rédaction d'UltiMag"
  image    (obj, optional)  {"url": "https://upload.wikimedia.org/...", "credit": "Auteur, licence"}

It writes posts/<slug>.html, adds the article at the top of posts.js and prints the new file name.
Nothing is written if a check fails.
"""
import html, json, math, re, sys, unicodedata, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SITE = Path(__file__).resolve().parent.parent
SECTIONS = ['Société', 'Sport', 'Culture', 'Éducation', 'Tech', 'À la découverte']
MONTHS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']
AI_NOTE = ('Cet article a été préparé par la rédaction d’UltiMag avec l’aide d’une intelligence artificielle, '
           'à partir des sources citées ci-dessus.')
PHONE = re.compile(r'\+?\(?\d{3}\)?[\s.-]?\d{4}[\s.-]?\d{4}')


def fail(msg):
    sys.exit(f'new_article: {msg}')


def slugify(s):
    s = s.replace('œ', 'oe').replace('Œ', 'Oe')
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:80].strip('-')


def inline(text):
    """Escape text, then apply **bold**, *italic* and [text](url)."""
    t = html.escape(text, quote=False)
    t = re.sub(r'\[([^\]]+)\]\((https?://[^\s)]+)\)',
               lambda m: f'<a href="{html.escape(m.group(2))}" target="_blank" rel="noopener">{m.group(1)}</a>', t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])', r'<em>\1</em>', t)
    return t


def markdown(md):
    out = []
    for block in re.split(r'\n\s*\n', md.strip()):
        lines = [l.rstrip() for l in block.strip().split('\n')]
        if lines[0].startswith('## '):
            out.append(f'<h2>{inline(lines[0][3:].strip())}</h2>')
            rest = '\n'.join(lines[1:]).strip()
            if rest:
                out.append(markdown(rest))
        elif all(l.startswith(('- ', '* ')) for l in lines):
            out.append('<ul>' + ''.join(f'<li>{inline(l[2:].strip())}</li>' for l in lines) + '</ul>')
        elif all(l.startswith('>') for l in lines):
            out.append(f'<blockquote>{inline(" ".join(l.lstrip("> ").strip() for l in lines))}</blockquote>')
        else:
            out.append(f'<p>{inline(" ".join(l.strip() for l in lines))}</p>')
    return ''.join(out)


def initials(name):
    parts = [w for w in re.split(r'[\s&-]+', name.split('&')[0]) if w]
    return (parts[0][0] + parts[-1][0]).upper()


def byline(author, meta):
    if not author:
        return f'<img src="../images/logo.png" alt=""><div><b>Par la rédaction d’UltiMag</b><br>{meta}</div>'
    return (f'<span class="avatar" aria-hidden="true">{initials(author)}</span>'
            f'<div><b>Par {html.escape(author, quote=False)}</b><br>{meta}</div>')


def load_posts():
    src = (SITE / 'posts.js').read_text(encoding='utf-8')
    return json.loads(src[src.index('['):src.rindex(']') + 1])


def save_posts(posts):
    with open(SITE / 'posts.js', 'w', encoding='utf-8') as f:
        f.write('// Article list for UltiMag (generated). Bodies live in posts/*.html.\n')
        f.write('const POSTS = ' + json.dumps(posts, ensure_ascii=False, indent=1) + ';\n')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry-run' in sys.argv
    if len(args) != 1:
        fail('usage: new_article.py article.json [--dry-run]')
    a = json.loads(Path(args[0]).read_text(encoding='utf-8'))

    title = ' '.join(str(a.get('title', '')).split())
    section = a.get('section', '')
    excerpt = ' '.join(str(a.get('excerpt', '')).split())
    body_md = str(a.get('body', ''))
    sources = a.get('sources') or []
    author = (a.get('author') or '').strip() or None
    image = a.get('image')

    # Checks
    if not 10 <= len(title) <= 120:
        fail('title must be 10-120 characters')
    if section not in SECTIONS:
        fail(f'section must be one of {SECTIONS}')
    if not 40 <= len(excerpt) <= 240:
        fail('excerpt must be 40-240 characters')
    if re.search(r'<[a-zA-Z/!]', body_md):
        fail('body must be Markdown, not HTML')
    words = len(re.sub(r'[#*>\-\[\]()]', ' ', body_md).split())
    if not 300 <= words <= 1800:
        fail(f'body has {words} words; it must have 300-1800')
    if not sources or not all(isinstance(s, dict) and str(s.get('url', '')).startswith(('https://', 'http://'))
                              and s.get('title') for s in sources):
        fail('give at least one source, each with a title and an http(s) url')
    everything = ' '.join([title, excerpt, body_md])
    if PHONE.search(everything):
        fail('remove phone numbers from the article')
    if 'wixsite' in everything:
        fail('remove links to the old Wix site')

    posts = load_posts()
    norm = lambda s: re.sub(r'\W+', '', s.lower())
    if any(norm(p['t']) == norm(title) for p in posts):
        fail('an article with this title already exists')
    slug = slugify(title)
    base, n = slug, 2
    while (SITE / 'posts' / f'{slug}.html').exists() or any(p['file'] == slug for p in posts):
        slug, n = f'{base}-{n}', n + 1

    now = datetime.now(ZoneInfo('America/Port-au-Prince'))
    date = f'{now.day} {MONTHS[now.month - 1]} {now.year}'
    minutes = max(1, math.ceil(words / 200))

    # Optional photo: only freely licensed images from Wikimedia Commons, with a credit line.
    img, cover = None, ''
    if image:
        url, credit = str(image.get('url', '')), ' '.join(str(image.get('credit', '')).split())
        if not url.startswith('https://upload.wikimedia.org/') or not credit:
            fail('image must be an https://upload.wikimedia.org/ file with a credit line')
        ext = Path(url.split('?')[0]).suffix.lower()
        if ext not in ('.jpg', '.jpeg', '.png', '.webp'):
            fail('image must be a .jpg, .png or .webp file')
        img = f'images/{slug}{ext}'
        if not dry:
            req = urllib.request.Request(url, headers={'User-Agent': 'UltiMag-site/1.0 (static site build)'})
            data = urllib.request.urlopen(req, timeout=60).read()
            if len(data) < 5000:
                fail('image download looks wrong (too small)')
            (SITE / img).write_bytes(data)
        cover = (f'<figure class="wrap article-cover"><img src="../{img}" alt="">'
                 f'<figcaption>Photo : {html.escape(credit, quote=False)}</figcaption></figure>')

    body = markdown(body_md)
    body += '<h2>Sources</h2><ul>' + ''.join(
        f'<li><a href="{html.escape(s["url"])}" target="_blank" rel="noopener">{html.escape(s["title"], quote=False)}</a></li>'
        for s in sources) + '</ul>'
    body += f'<p class="ai-note"><em>{AI_NOTE}</em></p>'

    meta = f'{date} · {minutes} min de lecture'
    from urllib.parse import quote
    page = ((SITE / 'tools' / 'post-template.html').read_text(encoding='utf-8')
            .replace('{{TITLE}}', html.escape(title))
            .replace('{{DESC}}', html.escape(excerpt))
            .replace('{{COVER}}', cover)
            .replace('{{BODY}}', body)
            .replace('{{BYLINE}}', byline(author, meta))
            .replace('{{FILE}}', slug)
            .replace('{{CATURL}}', quote(section))
            .replace('{{CAT}}', section))

    entry = {'t': title, 'd': date, 'm': minutes, 'cat': section, 'likes': 0, 'views': 0, 'c': 0,
             'x': excerpt, 'file': slug, 'img': img, 'author': author}
    if dry:
        print(json.dumps(entry, ensure_ascii=False, indent=1))
        return
    (SITE / 'posts' / f'{slug}.html').write_text(page, encoding='utf-8')
    save_posts([entry] + posts)
    print(slug)


if __name__ == '__main__':
    main()
