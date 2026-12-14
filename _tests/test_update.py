#!/usr/bin/env python3
"""Self-update robot (C-24 + C-36): proves a tablet with an OPEN shift does not switch to a normal new version,
switches after Close shift, and that UPDATE_NOW = true switches at the next idle moment but never during an order.
Demo mode only, local server, nothing reaches the database. Usage: test_update.py [index.html] [work dir]"""
import sys, shutil, threading, http.server, functools, os, re, time, tempfile, pathlib
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path(__file__).resolve().parent.parent
SRC=sys.argv[1] if len(sys.argv)>1 else str(ROOT/'index.html'); D=sys.argv[2] if len(sys.argv)>2 else tempfile.mkdtemp()
os.makedirs(D, exist_ok=True)
base=open(SRC).read()
CUR=re.search(r"const APP_VERSION = '([^']+)'",base).group(1)
assert re.search(r'^const UPDATE_NOW = (true|false);$',base,re.M), 'index.html must keep the line: const UPDATE_NOW = false; (or true)'
base=base.replace('const UPDATE_NOW = true;','const UPDATE_NOW = false;')   # an urgent release is tested the same way
V1,V2,V3=CUR+'.t1',CUR+'.t2',CUR+'.t3'
def put(ver, now=False):
    h=base.replace(f"const APP_VERSION = '{CUR}';", f"const APP_VERSION = '{ver}';")
    if now: h=h.replace("const UPDATE_NOW = false;","const UPDATE_NOW = true;")
    open(os.path.join(D,'index.html'),'w').write(h)
put(CUR)
for f in ['sw.js','manifest.webmanifest','icon-192.png','icon-512.png','apple-touch-icon.png']:
    p=os.path.join(os.path.dirname(SRC),f)
    if os.path.exists(p): shutil.copy(p,D)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Q,directory=D)); port=srv.server_port
threading.Thread(target=srv.serve_forever,daemon=True).start()
res=[]; errs=[]
def ok(name,cond): res.append((name,bool(cond))); print(('PASS ' if cond else 'FAIL ')+name)
with sync_playwright() as pw:
    b=pw.chromium.launch(channel=os.environ.get('POS_CHROME','chrome') or None); ctx=b.new_context(service_workers='block',viewport={'width':1180,'height':820})
    p=ctx.new_page(); p.on('pageerror',lambda e: errs.append(str(e)))
    p.goto(f'http://127.0.0.1:{port}/'); p.click('[data-act=demo]'); p.wait_for_timeout(1500)
    ok('no script errors on load', not errs)
    ok('demo has an open shift', p.evaluate('!!S.shift'))
    ver=lambda: p.evaluate('APP_VERSION')
    def mark(): p.evaluate('window.__m=1')
    def reloaded(): return p.evaluate('window.__m===undefined')
    # 1 normal release, shift open, register idle -> no switch
    put(V1); mark(); p.evaluate('checkUpdate()'); p.wait_for_timeout(2500); p.evaluate('applyUpdate()'); p.wait_for_timeout(1500)
    ok('normal release + open shift: no switch', not reloaded() and ver()==CUR)
    ok('new version is known (pending)', p.evaluate('UPD')==V1 and p.evaluate('UPD_NOW')==False)
    # 2 shift closed -> switches
    p.evaluate("S.shifts.push(S.shift); S.shift=null; save(); closeScreen && closeScreen(); $('ov').hidden=true")
    p.evaluate('applyUpdate()'); p.wait_for_timeout(2500)
    ok('after shift closed: switches to new version', reloaded() and ver()==V1)
    # back in demo with a shift for urgent tests
    if not p.evaluate('!!S.shift'):
        p.evaluate("localStorage.clear()"); p.reload(); p.click('[data-act=demo]'); p.wait_for_timeout(1500)
    ok('shift open again for urgent test', p.evaluate('!!S.shift'))
    # 3 urgent release with an order in the cart -> no switch
    put(V2, now=True); mark()
    p.click('[data-act=pick][data-id=gm-classic]'); p.click('.sheet [data-act=add][data-size=T]'); p.wait_for_timeout(300)
    p.evaluate('checkUpdate()'); p.wait_for_timeout(2500)
    ok('urgent release during an order: no switch', not reloaded() and p.evaluate('UI.cart.length')>0 and p.evaluate('UPD_NOW')==True)
    # 4 order cleared, shift still open -> urgent switches
    p.evaluate("UI.cart.length=0; renderTicket && renderTicket()"); p.evaluate('applyUpdate()'); p.wait_for_timeout(2500)
    ok('urgent release, idle, shift open: switches', reloaded() and ver()==V2)
    ok('no script errors overall', not errs)
    if errs: print(errs[:3])
    b.close()
n=sum(c for _,c in res); print('RESULT', n, '/', len(res)); srv.shutdown(); sys.exit(0 if n==len(res) else 1)
