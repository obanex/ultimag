#!/usr/bin/env python3
"""Choose (or change) the password of the UltiMag admin dashboard.

Run it yourself in a terminal, from the repository folder:  python3 tools/admin_setup.py

The password is typed hidden, saved as the ADMIN_PASSWORD GitHub secret of obanex/ultimag with the
gh command, and passed on to Cloudflare by the deploy job. It is never printed or written to a file.
Changing it signs out every browser that was signed in.
"""
import getpass
import shutil
import subprocess
import sys

REPO = 'obanex/ultimag'


def main():
    if not shutil.which('gh'):
        sys.exit('Install the GitHub CLI first (brew install gh), then run: gh auth login')
    password = getpass.getpass('New admin password, at least 12 characters (hidden): ')
    if len(password) < 12 or password != password.strip():
        sys.exit('Use at least 12 characters, with no space at the start or end. Nothing was changed.')
    if getpass.getpass('Same password again: ') != password:
        sys.exit('The two passwords are different. Nothing was changed.')

    r = subprocess.run(['gh', 'secret', 'set', 'ADMIN_PASSWORD', '--repo', REPO],
                       input=password, text=True, capture_output=True)
    if r.returncode:
        sys.exit('GitHub refused the secret: ' + r.stderr.strip())
    r = subprocess.run(['gh', 'workflow', 'run', 'deploy-cloudflare.yml', '--repo', REPO],
                       text=True, capture_output=True)
    if r.returncode:
        sys.exit('The password is saved, but the deploy did not start: ' + r.stderr.strip())
    print('Done. In about a minute, sign in at https://ultimag.franexsolutions.com/admin')


if __name__ == '__main__':
    main()
