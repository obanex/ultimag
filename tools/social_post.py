#!/usr/bin/env python3
"""Post new UltiMag articles to the Facebook page and the Instagram account.

Usage:
  python3 tools/social_post.py              post every new article (at most 3 per run)
  python3 tools/social_post.py --dry-run    show what would be posted, post nothing
  python3 tools/social_post.py --check      ask Meta whether the keys work, post nothing
  python3 tools/social_post.py --queue      post the next article of tools/social-queue.json (older articles)
  python3 tools/social_post.py --slug SLUG  post this article even if it was skipped before

It reads three environment variables (GitHub secrets in .github/workflows/social.yml):
  META_PAGE_TOKEN  the Facebook page's access token (it also publishes to the linked Instagram)
  FB_PAGE_ID       the Facebook page's id
  IG_USER_ID       the id of the Instagram professional account linked to the page
Without META_PAGE_TOKEN it does nothing. Without IG_USER_ID it posts to Facebook only.

Only articles from the last two days are posted automatically, the newest ones first. An article is posted once its page and its social card (images/<slug>-social.jpg, made by
new_article.py) are live on the site. tools/social-posted.json records what was posted, so
nothing is posted twice; the workflow commits it after each run.
"""
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
SITE_URL = 'https://ultimag.franexsolutions.com'
STATE = SITE / 'tools' / 'social-posted.json'
QUEUE = SITE / 'tools' / 'social-queue.json'
GRAPH = 'https://graph.facebook.com/v27.0'
MAX_PER_RUN = 3
MAX_AGE_DAYS = 2  # older articles are not posted automatically (e.g. a backlog before the setup)
MONTHS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']
TAGS = {'Société': '#Société', 'Sport': '#Sport', 'Culture': '#Culture', 'Éducation': '#Éducation',
        'Tech': '#Tech', 'À la découverte': '#ALaDécouverte'}


def load_posts():
    src = (SITE / 'posts.js').read_text(encoding='utf-8')
    return json.loads(src[src.index('['):src.rindex(']') + 1])


def published(p):
    day, month, year = p['d'].split()
    return date(int(year), MONTHS.index(month) + 1, int(day))


def load_state():
    return json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {}


def save_state(state):
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True) + '\n', encoding='utf-8')


def is_live(url):
    try:
        req = urllib.request.Request(url, method='HEAD', headers={'User-Agent': 'UltiMag-social/1.0'})
        return urllib.request.urlopen(req, timeout=30).status == 200
    except Exception:
        return False


def graph(path, token, data=None):
    """Call the Graph API; return the JSON answer or raise RuntimeError with Meta's message."""
    url = f'{GRAPH}/{path}'
    if data is None:
        url += ('&' if '?' in url else '?') + urllib.parse.urlencode({'access_token': token})
        req = urllib.request.Request(url)
    else:
        body = urllib.parse.urlencode({**data, 'access_token': token}).encode()
        req = urllib.request.Request(url, data=body, method='POST')
    try:
        return json.loads(urllib.request.urlopen(req, timeout=120).read())
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read()).get('error', {})
            msg = f"{err.get('type', 'Error')} {err.get('code', '')}: {err.get('message', '')}"
        except Exception:
            msg = f'HTTP {e.code}'
        raise RuntimeError(msg) from None


# Cards made from another photo than the first one of the article.
CARD_PHOTO = {'gessica-geneus-la-cineaste-haitienne-qui-porte-marie-madeleine-de-cannes-aux-sal': 'images/gessica-geneus-la-cineaste-haitienne-qui-porte-marie-madeleine-de-cannes-aux-sal-1.jpg'}


def credit(p):
    """The credit of the photo on the card, from that photo's caption in the article."""
    page = SITE / 'posts' / f"{p['file']}.html"
    figures = re.findall(r'<figure[^>]*>.*?<img[^>]+src="\.\./([^"]+)".*?<figcaption>(.*?)</figcaption>',
                         page.read_text(encoding='utf-8'), re.S) if page.exists() else []
    other = CARD_PHOTO.get(p['file'])
    wanted = (other,) if other else (p.get('img'), f"images/{p['file']}-photo.jpg")
    caption = next((c for src, c in figures if src in wanted), None)
    if caption is None:
        return ''  # no photo on the card
    text = html.unescape(re.sub(r'<[^>]+>', '', caption))
    return 'Photo : ' + ' '.join(text.rsplit('Photo :', 1)[1].split()) if 'Photo :' in text else ''


def captions(p):
    url = f"{SITE_URL}/posts/{p['file']}"
    fb = f"{p['t']}\n\n{p['x']}\n\nLire l'article : {url}?s=fb"  # ?s=fb: shown as Facebook on the dashboard
    photo = credit(p)
    if photo:
        fb += f'\n\n{photo}'
    tag = TAGS.get(p['cat'], '')
    # Links do not work in Instagram captions: say which section of the site's menu holds the article.
    where = f"rubrique « {p['cat']} »" if tag else 'page « Archives »'
    ig = (f"{p['t']}\n\n{p['x']}\n\n👉 Pour lire l'article : ouvrez le lien dans la bio, puis la {where} "
          f"dans le menu.\n\n{photo + chr(10) * 2 if photo else ''}#UltiMag {tag}").strip()
    return fb, ig


def post_facebook(p, card, token, page):
    fb, _ = captions(p)
    r = graph(f'{page}/photos', token, {'url': card, 'message': fb})
    return r.get('post_id') or r.get('id')


def post_instagram(p, card, token, ig_user):
    _, ig = captions(p)
    container = graph(f'{ig_user}/media', token, {'image_url': card, 'caption': ig})['id']
    for _ in range(30):  # Instagram fetches and checks the image before it can be published
        status = graph(f'{container}?fields=status_code', token).get('status_code')
        if status == 'FINISHED':
            break
        if status in ('ERROR', 'EXPIRED'):
            raise RuntimeError(f'Instagram could not process the image ({status})')
        time.sleep(4)
    return graph(f'{ig_user}/media_publish', token, {'creation_id': container})['id']


NEEDED = {'pages_read_engagement', 'pages_manage_posts'}
NEEDED_IG = {'instagram_basic', 'instagram_content_publish'}


def check(token, page, ig_user):
    """Read-only: which accounts the keys reach, what they allow and when they expire."""
    if not (token and page):
        sys.exit('check: META_PAGE_TOKEN and FB_PAGE_ID are not set')
    ok = True
    try:
        info = graph(f'debug_token?input_token={urllib.parse.quote(token)}', token)['data']
        until = info.get('expires_at', 0)
        print('check: token', 'valid' if info.get('is_valid') else 'NOT valid', '-',
              f'expires {datetime.fromtimestamp(until, timezone.utc):%Y-%m-%d %H:%M} UTC' if until else 'does not expire')
        missing = (NEEDED | (NEEDED_IG if ig_user else set())) - set(info.get('scopes', []))
        print('check: permissions', f'MISSING {", ".join(sorted(missing))}' if missing else 'all present')
        ok = bool(info.get('is_valid')) and not missing
        print('check: Facebook page', graph(f'{page}?fields=name', token)['name'])
        if ig_user:
            print('check: Instagram @' + graph(f'{ig_user}?fields=username', token)['username'])
            quota = graph(f'{ig_user}/content_publishing_limit?fields=quota_usage,config', token)['data'][0]
            print(f"check: Instagram posts used today {quota.get('quota_usage')} of {quota.get('config', {}).get('quota_total')}")
        else:
            print('check: Instagram is not set up')
    except RuntimeError as e:
        sys.exit(f'check: Meta refused: {e}')
    if not ok:
        sys.exit(1)


def main():
    dry = '--dry-run' in sys.argv
    only = sys.argv[sys.argv.index('--slug') + 1] if '--slug' in sys.argv else None
    token = os.environ.get('META_PAGE_TOKEN', '').strip()
    page = os.environ.get('FB_PAGE_ID', '').strip()
    ig_user = os.environ.get('IG_USER_ID', '').strip()
    if '--check' in sys.argv:
        return check(token, page, ig_user)
    if not dry and not (token and page):
        print('social: META_PAGE_TOKEN and FB_PAGE_ID are not set, nothing to do')
        return

    state = load_state()
    posts = load_posts()
    done = lambda s: state.get(s, {}).get('facebook') and (state.get(s, {}).get('instagram') or not ig_user)
    if only:
        todo = [p for p in posts if p['file'] == only]
        if not todo:
            sys.exit(f'social: no article named {only}')
    elif '--queue' in sys.argv:
        # One article per run, in the order of the file.
        queue = json.loads(QUEUE.read_text(encoding='utf-8')) if QUEUE.exists() else []
        left = [s for s in queue if not done(s) and state.get(s, {}).get('tries', 0) < 3]
        print(f'social: {len(left)} of {len(queue)} queued articles left')
        by_name = {p['file']: p for p in posts}
        todo = [by_name[s] for s in left[:1]]
    else:
        # Newest first (posts.js order), only articles that have a social card and are not done yet.
        todo = [p for p in posts
                if (SITE / 'images' / f"{p['file']}-social.jpg").exists()
                and published(p) >= date.today() - timedelta(days=MAX_AGE_DAYS)
                and not state.get(p['file'], {}).get('skipped')
                and state.get(p['file'], {}).get('tries', 0) < 3
                and not done(p['file'])]
    failed = False
    # Of those picked, the newest is posted last, so it ends up on top of the page and the profile.
    for p in reversed(todo[:MAX_PER_RUN]):
        slug = p['file']
        card = f'{SITE_URL}/images/{slug}-social.jpg'
        if not (is_live(card) and is_live(f'{SITE_URL}/posts/{slug}')):
            print(f'social: {slug} is not live yet, will retry on the next run')
            continue
        entry = {k: v for k, v in state.get(slug, {}).items() if k not in ('skipped', 'error')}
        if only:
            entry.pop('tries', None)
        if dry:
            fb, ig = captions(p)
            print(f'--- {slug}\ncard: {card}\n[Facebook]\n{fb}\n[Instagram]\n{ig}\n')
            continue
        try:
            if not entry.get('facebook'):
                entry['facebook'] = post_facebook(p, card, token, page)
                print(f'social: {slug} posted to Facebook ({entry["facebook"]})')
            if ig_user and not entry.get('instagram'):
                entry['instagram'] = post_instagram(p, card, token, ig_user)
                print(f'social: {slug} posted to Instagram ({entry["instagram"]})')
            entry.pop('tries', None)
        except RuntimeError as e:
            entry['tries'] = entry.get('tries', 0) + 1
            entry['error'] = str(e)[:300]
            print(f'social: {slug} failed (attempt {entry["tries"]} of 3): {e}')
            failed = True
        entry['at'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        state[slug] = entry
        save_state(state)
    if failed:
        sys.exit(1)


if __name__ == '__main__':
    main()
