#!/usr/bin/env python3
"""Connect the UltiMag Facebook page and Instagram account to the site's automatic posting.

Run it yourself in a terminal, from the repository folder:  python3 tools/meta_setup.py

It asks for your Meta app's ID and secret and a short-lived user token from the Graph API Explorer
(see SOCIAL.md). It exchanges the token for a page token that does not expire, finds the page and
its linked Instagram account, and saves META_PAGE_TOKEN, FB_PAGE_ID and IG_USER_ID as GitHub
secrets of obanex/ultimag with the gh command. Secrets are typed hidden, sent to Meta and GitHub
only, and never printed or written to a file.
"""
import getpass
import json
import re
import shutil
import subprocess
import sys

GRAPH = 'https://graph.facebook.com/v27.0'
REPO = 'obanex/ultimag'
NEEDED = {'pages_show_list', 'pages_read_engagement', 'pages_manage_posts',
          'instagram_basic', 'instagram_content_publish'}


class Refused(Exception):
    """Meta answered with an error; the message never contains the keys."""


def get(path, params):
    """GET a Graph API path. curl reads the request from stdin, so secrets stay off the command line."""
    def q(v):
        return '"' + str(v).replace('\\', '\\\\').replace('"', '\\"') + '"'
    config = [f'url = {q(GRAPH + "/" + path)}', 'get', 'silent', 'show-error']
    config += [f'data-urlencode = {q(k + "=" + str(v))}' for k, v in params.items()]
    r = subprocess.run(['curl', '--config', '-'], input='\n'.join(config) + '\n',
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(f'Could not reach Meta: {r.stderr.strip()}')
    data = json.loads(r.stdout)
    if 'error' in data:
        raise Refused(data['error'].get('message', 'unknown error'))
    return data


def ask_hidden(label, pattern, hint):
    """Ask for a key without showing it, until what was pasted looks right."""
    while True:
        value = re.sub(r'\s+', '', getpass.getpass(f'{label} (hidden, paste once then Enter): '))
        if re.fullmatch(pattern, value):
            print(f'  Received {len(value)} characters.')
            return value
        print(f'  That does not look right ({len(value)} characters received). {hint}')


def main():
    if not shutil.which('gh'):
        sys.exit('Install the GitHub CLI first (brew install gh), then run: gh auth login')
    print('UltiMag — Facebook and Instagram setup\n')
    app_id = input('Meta app ID: ').strip()
    app_secret = None
    while True:
        app_secret = app_secret or ask_hidden(
            'Meta app secret', r'[0-9a-f]{32}',
            'The secret is 32 letters and digits: App settings > Basic > App secret > Show.')
        short = ask_hidden(
            'User token from the Graph API Explorer', r'EA[A-Za-z0-9_-]{80,}',
            'The token is long and starts with EA: copy it with the copy button beside "Access Token".')
        try:
            long_user = get('oauth/access_token', {
                'grant_type': 'fb_exchange_token', 'client_id': app_id,
                'client_secret': app_secret, 'fb_exchange_token': short})['access_token']
            break
        except Refused as e:
            print(f'  Meta refused: {e}\n  Try again, or press Ctrl+C to stop.')
            if 'secret' in str(e).lower():
                app_secret = None

    granted = {p['permission'] for p in get('me/permissions', {'access_token': long_user})['data']
               if p.get('status') == 'granted'}
    missing = NEEDED - granted
    if missing:
        sys.exit('The token is missing these permissions: ' + ', '.join(sorted(missing))
                 + '\nAdd them in the Graph API Explorer, generate a new token and run this again.')

    pages = get('me/accounts', {
        'access_token': long_user,
        'fields': 'id,name,access_token,instagram_business_account{id,username}'})['data']
    if not pages:
        sys.exit('No Facebook page found for this account. Give the app access to the UltiMag page.')
    for i, p in enumerate(pages, 1):
        ig = (p.get('instagram_business_account') or {}).get('username')
        print(f"  {i}. {p['name']}" + (f'  (Instagram: @{ig})' if ig else '  (no Instagram linked)'))
    choice = input('Number of the UltiMag page: ').strip()
    try:
        page = pages[int(choice) - 1]
    except (ValueError, IndexError):
        sys.exit('That is not one of the numbers above.')

    ig = page.get('instagram_business_account') or {}
    secrets = {'META_PAGE_TOKEN': page['access_token'], 'FB_PAGE_ID': page['id']}
    if ig.get('id'):
        secrets['IG_USER_ID'] = ig['id']
    for name, value in secrets.items():
        r = subprocess.run(['gh', 'secret', 'set', name, '--repo', REPO], input=value,
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f'Could not save {name} on GitHub: {r.stderr.strip()}')
        print(f'Saved {name}')

    print(f"\nDone. New articles will be posted to the page « {page['name']} »"
          + (f" and to Instagram @{ig['username']}." if ig.get('id') else
             '. No Instagram account is linked to this page: link it, then run this again.'))
    print('Check that the Meta app is published (SOCIAL.md, step 3): until it is, only you see the posts.')


if __name__ == '__main__':
    try:
        main()
    except Refused as e:
        sys.exit(f'Meta refused: {e}')
    except KeyboardInterrupt:
        sys.exit('\nStopped. Nothing more was saved.')
