#!/usr/bin/env python3
"""Add one article to the UltiMag site from a JSON file.

Usage:  python3 tools/new_article.py article.json [--dry-run] [--allow-repeat]

An article that tells a story already published is refused (tools/repeats.py); --allow-repeat skips
that check, only when UltiMag's owner asks for a second article on the same subject.

The JSON file holds:
  title    (str)  headline, 10-120 characters
  section  (str)  one of SECTIONS below
  excerpt  (str)  one or two sentences shown on cards, at most 240 characters
  body     (str)  the article in simple Markdown: paragraphs separated by a blank line,
                  "## " subheadings, "- " list items, "> " quotes, **bold**, *italic*,
                  [text](https://link). No HTML.
  sources  (list) at least one {"title": str, "url": "https://..."}
  author   (str, optional)  a real person's name; omit for "la rédaction d'UltiMag"
  image    (obj, optional)  the cover photo: {"url": "...", "caption": "Ce que montre la photo",
                  "credit": "where it comes from, e.g. Le Nouvelliste or AFP / Le Monde"}.
  images   (list, optional) more photos, same fields. Place each one in the body on its own line
                  as [[image 1]], [[image 2]], ... (numbered in list order).

A photo url can be a direct image link or the link of a web page (a news article, for example):
for a page, the script takes the page's main photo (its og:image). When there is a cover photo, it
is the article's cover; when there is none, the cover is a poster in the UltiMag style
(tools/poster.py).

It writes posts/<slug>.html, adds the article at the top of posts.js and prints the new file name.
Nothing is written if a check fails.
"""
import html, io, json, math, re, subprocess, sys, unicodedata, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SITE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SITE / 'tools'))

try:
    from PIL import Image
except ImportError:  # the cloud sandbox may not have Pillow yet
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', '--user', 'pillow'], check=True)
    import site
    sys.path.insert(0, site.getusersitepackages())
    from PIL import Image
import poster
import repeats
import social_card
from repeats import MONTHS, load_posts

SITE_URL = 'https://ultimag.franexsolutions.com'
SECTIONS = ['Société', 'Sport', 'Culture', 'Éducation', 'Tech', 'À la découverte']
AI_NOTE = ('Cet article a été préparé par la rédaction d’UltiMag avec l’aide d’une intelligence artificielle, '
           'à partir des sources citées ci-dessus.')
# Recap or "why it matters to you" sections that make articles read like AI.
STOCK_HEADING = re.compile(
    r"retenir|en r[ée]sum[ée]|conclusion|pour (les )?jeunes|pour la jeunesse|pour toi|pour vous|"
    r"t['’]apprendre|vous apprendre|te concerne|vous concerne|ce que cela (signifie|change)|"
    r"pourquoi (c['’]est|cela|ça) (compte|important)", re.I)
# The writer talking about its own research ("nous n'avons pu lire que le début de l'article").
RESEARCH_TALK = re.compile(
    r"nous n['’]avons (pas |rien )?(pu|trouvé|lu|recoupé|vérifié)|nous avons (pu )?(consult|recoup|lu\b|vérifi)|"
    r"(articles?|sources?|pages?|médias?) (que nous avons |qu['’]UltiMag a )?(consultée?s? ne|citée?s? ne|consultés? par)|"
    r"(le reste|la suite|l['’]article)( de l['’]article)? (étant|est|reste) (payante?|réservée? aux abonnés)|"
    r"nous ne détaillons", re.I)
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


def check_photo(ph, what):
    if not isinstance(ph, dict):
        fail(f'{what} must be an object with url, caption and credit')
    url = str(ph.get('url', ''))
    if not url.startswith(('https://', 'http://')):
        fail(f'{what}: url must be an http(s) link')
    if not ' '.join(str(ph.get('credit', '')).split()):
        fail(f'{what}: give the credit (where the photo comes from)')
    if not ' '.join(str(ph.get('caption', '')).split()):
        fail(f'{what}: give a short caption')


BROWSER = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
           '(KHTML, like Gecko) Chrome/131.0 Safari/537.36')


def download(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': BROWSER, 'Accept': '*/*'})
        return urllib.request.urlopen(req, timeout=60).read()
    except Exception:  # e.g. a Python without CA certificates: try curl
        r = subprocess.run(['curl', '-sfL', '--max-time', '60', '-A', BROWSER, url], capture_output=True)
        if r.returncode or not r.stdout:
            fail(f'could not download {url}: pick another photo or leave it out')
        return r.stdout


def page_photo(page_url, data):
    """The main photo of a web page: its og:image or twitter:image."""
    from urllib.parse import urljoin
    text = data[:400000].decode('utf-8', 'ignore')
    for prop in ('og:image:secure_url', 'og:image', 'twitter:image', 'twitter:image:src'):
        for tag in re.findall(r'<meta\b[^>]*>', text, re.I):
            if re.search(rf'(?:property|name)\s*=\s*["\']{re.escape(prop)}["\']', tag, re.I):
                m = re.search(r'content\s*=\s*["\']([^"\']+)', tag, re.I)
                if m:
                    return urljoin(page_url, html.unescape(m.group(1).strip()))
    fail(f'{page_url} is a page without a main photo: give a direct image link or another page')


def fetch_photo(url, dest, min_width=600):
    """Download a photo (or the main photo of a page), shrink it to at most 1600 px, save as JPEG."""
    data = download(url)
    if data.lstrip()[:15].lower().startswith((b'<!doctype', b'<html', b'<head', b'<meta')) or b'<html' in data[:2000].lower():
        url = page_photo(url, data)
        data = download(url)
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception:
        fail(f'{url} is not an image')
    if im.width < min_width or min(im.size) < 300:
        fail(f'{url} is too small ({im.width}x{im.height}, at least {min_width} px wide needed): '
             f'find a bigger version or another photo')
    im = im.convert('RGB')
    im.thumbnail((1600, 1600), Image.LANCZOS)
    im.save(dest, 'JPEG', quality=85, optimize=True, progressive=True)


def share_image(src, dest, crop):
    """Light image for link previews (og:image). WhatsApp often drops the preview when the image is
    heavy, so this stays under 250 KB. Landscape photos are cropped to 1200x630; square and portrait
    ones are placed whole on a blurred copy of themselves; posters (crop=False) keep their shape,
    since cropping would cut the title. Small photos get a 600x315 image. Returns (width, height)."""
    from PIL import ImageEnhance, ImageFilter, ImageOps
    im = Image.open(src)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        im = Image.alpha_composite(Image.new('RGBA', im.size, 'white'), im)
    im = im.convert('RGB')
    size = (1200, 630) if im.width >= 700 else (600, 315)
    if not crop:
        im.thumbnail((1200, 1200), Image.LANCZOS)
    elif crop != 'whole' and im.width / im.height >= 1.4:
        im = ImageOps.fit(im, size, Image.LANCZOS, centering=(0.5, 0.4))
    else:
        corners = [im.getpixel((x, y)) for x in (0, im.width - 1) for y in (0, im.height - 1)]
        if min(min(c) for c in corners) > 240:  # logos and drawings on white stay on white
            back = Image.new('RGB', size, 'white')
        else:
            back = ImageOps.fit(im, size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(size[0] / 40))
            back = ImageEnhance.Brightness(back).enhance(0.7)
        whole = ImageOps.contain(im, size, Image.LANCZOS)
        back.paste(whole, ((size[0] - whole.width) // 2, (size[1] - whole.height) // 2))
        im = back
    for quality in (82, 74, 66, 58, 50):
        im.save(dest, 'JPEG', quality=quality, optimize=True, progressive=False)
        if Path(dest).stat().st_size < 250_000:
            break
    return im.size


def _structure(path, n=16):
    from PIL import ImageOps
    im = ImageOps.grayscale(Image.open(path)).resize((n + 1, n), Image.LANCZOS)
    px = im.tobytes()
    return [px[r * (n + 1) + c] > px[r * (n + 1) + c + 1] for r in range(n) for c in range(n)]


def _colours(path):
    data = Image.open(path).convert('RGB').resize((128, 128)).tobytes()
    h = [0] * 512
    for i in range(0, len(data), 3):
        h[(data[i] >> 5) * 64 + (data[i + 1] >> 5) * 8 + (data[i + 2] >> 5)] += 1
    total = sum(h)
    return [x / total for x in h]


def same_scene(a, b):
    """True when two photos are the same shot or the same moment taken seconds apart.
    Thresholds were set on the site's own photos: such pairs share most of their colours and much
    of their structure; different photos of the same story do not share both."""
    colours = sum(min(x, y) for x, y in zip(_colours(a), _colours(b)))
    structure = sum(x != y for x, y in zip(_structure(a), _structure(b)))
    return colours > 0.6 and structure <= 108


def attr(escaped):
    """Already-escaped text, made safe inside a double-quoted attribute."""
    return escaped.replace('"', '&quot;')


def figure(src, ph):
    cap = html.escape(' '.join(str(ph['caption']).split()), quote=False)
    credit = html.escape(' '.join(str(ph['credit']).split()), quote=False)
    return (f'<figure><img src="../{src}" alt="{attr(cap)}" loading="lazy">'
            f'<figcaption>{cap} · Photo : {credit}</figcaption></figure>')


def initials(name):
    parts = [w for w in re.split(r'[\s&-]+', name.split('&')[0]) if w]
    return (parts[0][0] + parts[-1][0]).upper()


def byline(author, meta):
    if not author:
        return f'<img src="../images/logo.png" alt=""><div><b>Par la rédaction d’UltiMag</b><br>{meta}</div>'
    return (f'<span class="avatar" aria-hidden="true">{initials(author)}</span>'
            f'<div><b>Par {html.escape(author, quote=False)}</b><br>{meta}</div>')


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
    talk = RESEARCH_TALK.search(re.sub(r'«[^»]*»', ' ', f'{excerpt} {body_md}'))
    if talk:
        fail(f'"{talk.group(0)}": do not tell readers about your research or a paywall. Drop the sentence, and use '
             f'only what you read in the source, or another source (see section 4 of tools/DAILY_ARTICLE.md)')
    for h in re.findall(r'^##\s+(.+)$', body_md, re.M):
        if STOCK_HEADING.search(h):
            fail(f'remove the stock section "{h.strip()}": end on a strong last paragraph instead '
                 f'(see section 4 of tools/DAILY_ARTICLE.md)')

    posts = load_posts()
    norm = lambda s: re.sub(r'\W+', '', s.lower())
    if any(norm(p['t']) == norm(title) for p in posts):
        fail('an article with this title already exists')
    if '--allow-repeat' not in sys.argv:
        old = repeats.check(title, section, excerpt, re.sub(r'\]\([^)]*\)|\[\[image \d+\]\]', ' ', body_md), posts)
        if old:
            fail(f'UltiMag already told this story on {old["d"]}: "{old["t"]}" (posts/{old["file"]}.html). '
                 f'Pick another subject. Only if something important has happened since then, rewrite the '
                 f'article around the new facts and keep the background to a sentence or two.')
    og_size = (1200, 630)
    slug = slugify(title)
    base, n = slug, 2
    while (SITE / 'posts' / f'{slug}.html').exists() or any(p['file'] == slug for p in posts):
        slug, n = f'{base}-{n}', n + 1

    now = datetime.now(ZoneInfo('America/Port-au-Prince'))
    date = f'{now.day} {MONTHS[now.month - 1]} {now.year}'
    minutes = max(1, math.ceil(words / 200))

    # Photos: the main one (in the cover poster and after the first paragraph) and extra ones
    # placed with [[image N]] markers.
    extra = a.get('images') or []
    if not isinstance(extra, list):
        fail('images must be a list')
    if image:
        check_photo(image, 'image')
    links = [str(ph.get('url', '')) for ph in ([image] if image else []) + list(extra) if isinstance(ph, dict)]
    if len(set(links)) != len(links):
        fail('the same photo link is used twice: every photo must be different')
    for i, ph in enumerate(extra, 1):
        check_photo(ph, f'images[{i - 1}]')
        if f'[[image {i}]]' not in body_md:
            fail(f'place images[{i - 1}] in the body with a line [[image {i}]]')
    if any(int(k) > len(extra) for k in re.findall(r'\[\[image (\d+)\]\]', body_md)):
        fail('the body has an [[image N]] marker without a matching entry in images')

    img = f'images/{slug}.jpg'
    bg = f'images/{slug}-bg.jpg'  # the poster without text, for the front-page card
    if not dry:
        for i, ph in enumerate(extra, 1):
            fetch_photo(ph['url'], SITE / f'images/{slug}-{i}.jpg')
        if image:
            fetch_photo(image['url'], SITE / img, min_width=1000)
            bg = img
        else:
            poster.make(SITE / img, title, section, author, None, SITE / bg)
        photos = ([('image', SITE / img)] if image else []) + \
                 [(f'images[{i - 1}]', SITE / f'images/{slug}-{i}.jpg') for i in range(1, len(extra) + 1)]
        for i in range(len(photos)):
            for j in range(i + 1, len(photos)):
                if same_scene(photos[i][1], photos[j][1]):
                    for _, path in photos:
                        path.unlink(missing_ok=True)
                    fail(f'{photos[j][0]} shows the same scene as {photos[i][0]}: every photo must show '
                         f'something different. Drop it or pick a different photo.')
        # Portrait card for Instagram and Facebook (tools/social_post.py posts it).
        social_card.make(SITE / f'images/{slug}-social.jpg', title, section, SITE / img if image else None)
        og_size = share_image(SITE / img, SITE / f'images/{slug}-og.jpg', crop=bool(image))
    elif image:
        bg = img
    if image:
        cap = html.escape(' '.join(str(image['caption']).split()), quote=False)
        credit = html.escape(' '.join(str(image['credit']).split()), quote=False)
        cover = (f'<figure class="wrap article-cover"><img src="../{img}" alt="{attr(cap)}">'
                 f'<figcaption>{cap} · Photo : {credit}</figcaption></figure>')
    else:
        cover = f'<figure class="wrap article-cover"><img src="../{img}" alt=""></figure>'

    body = markdown(body_md)
    for i, ph in enumerate(extra, 1):
        body = body.replace(f'<p>[[image {i}]]</p>', figure(f'images/{slug}-{i}.jpg', ph))
    if '[[image' in body:
        fail('put each [[image N]] marker on its own line, with a blank line before and after')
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
            .replace('{{OGIMAGE}}', f'{SITE_URL}/images/{slug}-og.jpg')
            .replace('{{OGW}}', str(og_size[0])).replace('{{OGH}}', str(og_size[1]))
            .replace('{{URL}}', f'{SITE_URL}/posts/{slug}')
            .replace('{{CATURL}}', quote(section))
            .replace('{{CAT}}', section))

    entry = {'t': title, 'd': date, 'm': minutes, 'cat': section, 'likes': 0, 'views': 0, 'c': 0,
             'x': excerpt, 'file': slug, 'img': img, 'bg': bg, 'author': author}
    if dry:
        print(json.dumps(entry, ensure_ascii=False, indent=1))
        return
    (SITE / 'posts' / f'{slug}.html').write_text(page, encoding='utf-8')
    save_posts([entry] + posts)
    print(slug)


if __name__ == '__main__':
    main()
