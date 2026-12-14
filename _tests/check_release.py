#!/usr/bin/env python3
"""Release checks for a pull request (C-36 step 2). Compares the branch with main (BASE_REF, default origin/main)
and the live site. Fails on: index.html changed without a higher APP_VERSION, version not higher than live,
missing UPDATE_NOW line, CNAME changed, secret-looking text, no change-log entry. Prints plain reasons."""
import os, re, subprocess, sys, urllib.request

BASE = os.environ.get('BASE_REF', 'origin/main')
LIVE = os.environ.get('LIVE_URL', 'https://pos.sagoloco.com/')
fails, notes = [], []

def git(*a):
    return subprocess.run(['git', *a], capture_output=True, text=True).stdout

def ver(html):
    m = re.search(r"^const APP_VERSION = '(\d{4}-\d{2}-\d{2})\.(\d+)';$", html, re.M)
    return (m.group(1), int(m.group(2))) if m else None

changed = [f for f in git('diff', '--name-only', f'{BASE}...HEAD').split('\n') if f]
print('Changed files:', ', '.join(changed) or '(none)')
new = open('index.html', encoding='utf-8').read()
old = git('show', f'{BASE}:index.html')

v_new = ver(new)
if not v_new:
    fails.append("APP_VERSION line missing or not in the form const APP_VERSION = 'YYYY-MM-DD.N';")
if not re.search(r'^const UPDATE_NOW = (true|false);$', new, re.M):
    fails.append('UPDATE_NOW line missing: keep "const UPDATE_NOW = false;" (true only for an urgent fix).')
elif re.search(r'^const UPDATE_NOW = true;$', new, re.M):
    notes.append('UPDATE_NOW = true: tablets will switch mid-shift at the next idle moment. Urgent fixes only; set it back to false next release.')

if 'index.html' in changed and v_new:
    v_old = ver(old)
    if v_old and v_new <= v_old:
        fails.append(f'index.html changed but APP_VERSION {v_new[0]}.{v_new[1]} is not higher than main ({v_old[0]}.{v_old[1]}). Tablets would never update.')
    try:
        live = urllib.request.urlopen(urllib.request.Request(LIVE + '?v=check', headers={'Cache-Control': 'no-cache'}), timeout=20).read().decode('utf-8', 'replace')
        v_live = ver(live)
        if v_live and v_new <= v_live:
            fails.append(f'APP_VERSION {v_new[0]}.{v_new[1]} is not higher than the LIVE site ({v_live[0]}.{v_live[1]}).')
        elif v_live:
            print(f'Version: live {v_live[0]}.{v_live[1]} -> this PR {v_new[0]}.{v_new[1]}')
    except Exception as e:
        notes.append(f'Could not read the live site ({e}); version only checked against main.')

if 'CNAME' in changed:
    fails.append('CNAME changed: never touch it (it is the domain).')

secret = re.compile(r'service_role|sb_secret_|eyJ[A-Za-z0-9_-]{20,}\.eyJ[A-Za-z0-9_-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY|ghp_[A-Za-z0-9]{20,}|xkeysib-|AKIA[0-9A-Z]{16}')
diff = git('diff', f'{BASE}...HEAD', '--unified=0')
cur = ''
for line in diff.splitlines():
    if line.startswith('+++ '): cur = line[6:]; continue
    if cur == '_tests/check_release.py': continue   # this file holds the patterns themselves
    if line.startswith('+') and secret.search(line):
        fails.append(f'Something that looks like a secret key was added in {cur}: ' + line[:60] + '…  This repo is public.')
        break

app_files = [f for f in changed if f in ('index.html', 'hq/index.html', 'sw.js')]
if app_files and not any(f.startswith('change_log_') for f in changed):
    fails.append('App files changed (' + ', '.join(app_files) + ') but no change_log_MM.DD.YYYY.md entry was added or updated.')

for n in notes: print('NOTE:', n)
for f in fails: print('FAIL:', f)
print('Release checks:', 'FAILED' if fails else 'passed')
sys.exit(1 if fails else 0)
