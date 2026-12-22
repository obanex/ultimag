#!/usr/bin/env python3
"""Find articles that tell a story UltiMag has already published.

  python3 tools/repeats.py              list the subjects of the last 30 days
  python3 tools/repeats.py WORDS...     list the published articles closest to these words

tools/new_article.py calls check() and refuses an article that is too close to an earlier one.
Two articles are compared by the words they share; rare words (names, places, figures) count most.
"""
import html, json, math, re, sys, unicodedata
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SITE = Path(__file__).resolve().parent.parent
MONTHS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']
# Set on the articles of December 2026: the same story told twice scored 0.43 or more, a real
# follow-up (the Carrefour offensive, the Grenadières) 0.40 or less.
LIMIT = 0.415
DAYS = 180  # older news may come back (a yearly prize, a new school calendar)...
EVERGREEN = 'À la découverte'  # ...but a portrait or a place is told only once


def load_posts():
    src = (SITE / 'posts.js').read_text(encoding='utf-8')
    return json.loads(src[src.index('['):src.rindex(']') + 1])


def day(post):
    d, m, y = post['d'].split()
    return date(int(y), MONTHS.index(m) + 1, int(d))


def words(text):
    text = ''.join(c for c in unicodedata.normalize('NFD', text.lower()) if unicodedata.category(c) != 'Mn')
    text = re.sub(r'(?<=\d)[\s.,](?=\d{3}\b)', '', text)  # 1 329 -> 1329
    return re.findall(r'[a-z]{4,}|\d+', text)


def count(title, excerpt, body):
    return Counter(words(' '.join([title] * 3 + [excerpt] * 2 + [body])))


def published(post):
    """The words of a published article, without its photos, sources and closing note."""
    path = SITE / 'posts' / f"{post['file']}.html"
    page = path.read_text(encoding='utf-8') if path.exists() else ''
    start = page.find('<div class="article-body">')
    body = page[start:page.find('<div class="article-end">', start)] if start >= 0 else ''
    body = body.split('<h2>Sources</h2>')[0]
    body = re.sub(r'<figure.*?</figure>|<[^>]+>', ' ', body, flags=re.S)
    return count(post['t'], post['x'], html.unescape(body))


def closest(new, posts):
    """[(score from 0 to 1, post)], the closest article first."""
    docs = [published(p) for p in posts]
    seen = Counter(w for d in docs + [new] for w in d)

    def vector(doc):
        v = {w: (1 + math.log(n)) * math.log((len(docs) + 2) / (seen[w] + .5)) for w, n in doc.items()}
        size = math.sqrt(sum(x * x for x in v.values())) or 1
        return {w: x / size for w, x in v.items()}

    a = vector(new)
    scores = [(sum(x * b.get(w, 0) for w, x in a.items()), p) for p, b in zip(posts, map(vector, docs))]
    return sorted(scores, key=lambda s: s[0], reverse=True)


def check(title, section, excerpt, body, posts, today=None):
    """The published article that already tells this story, or None."""
    today = today or datetime.now(ZoneInfo('America/Port-au-Prince')).date()
    for score, post in closest(count(title, excerpt, body), posts):
        if score < LIMIT:
            return None
        if (today - day(post)).days <= DAYS or EVERGREEN in (section, post['cat']):
            return post
    return None


if __name__ == '__main__':
    posts = load_posts()
    if len(sys.argv) > 1:
        for score, p in closest(Counter(words(' '.join(sys.argv[1:]))), posts)[:6]:
            print(f"{p['d']} | {p['cat']} | {p['t']}")
    else:
        for p in posts:
            if (day(posts[0]) - day(p)).days <= 30:
                print(f"{p['d']} | {p['cat']} | {p['t']}")
