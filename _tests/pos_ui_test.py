#!/usr/bin/env python3
"""
Sago Loco POS · UI / UX test robot (crew tablet app).

What it does
  Serves the app (repo root, or POS_SITE) on this machine, opens it in Google Chrome (headless, via Playwright),
  and taps through real crew tasks in DEMO mode: ring a sale, Grande + add-on, Scratch & Win,
  Senior/PWD, Grab, void, close shift + Z report, day total + reopened Z report, open shift with PIN, selfie time-in.
  It repeats every task on phone, tablet (portrait + landscape), laptop and dark mode.

Safety
  Every request that is not to this Mac (127.0.0.1) is blocked, so nothing can reach
  Supabase or any live store data. Demo mode keeps everything in the test browser's storage,
  which is thrown away at the end.

On every screen it checks (UX audit)
  FAIL  sideways scrolling, JavaScript errors, a task that doesn't finish or gives a wrong total
  WARN  tap targets smaller than 44 x 44 px (touch sizes only), text smaller than 12 px,
        text contrast below WCAG AA (4.5:1, or 3:1 for large text)
  INFO  taps and seconds per task, time to first screen

Output
  tests/reports/POS_UI_Report_<mm.dd.yyyy>/report_<mm.dd.yyyy>.html  (+ screenshots)

Run
  tests/run_ui_tests.sh                 # all sizes
  tests/run_ui_tests.sh --only phone    # one size (phone, tab-p, tab-l, laptop, tab-l-dark)
  tests/run_ui_tests.sh --headed        # watch the browser
"""
import argparse, datetime, functools, html, http.server, json, pathlib, shutil, socketserver
import struct, sys, threading, time, traceback, zlib

from playwright.sync_api import sync_playwright, expect

import os
ROOT = pathlib.Path(__file__).resolve().parent
# repo copy (12.14.2026): serves the repo root (the app as it will go live); POS_SITE / POS_REPORTS / POS_CHROME override
SITE = pathlib.Path(os.environ.get('POS_SITE', ROOT.parent))
REPORTS = pathlib.Path(os.environ.get('POS_REPORTS', ROOT / 'reports'))

VIEWPORTS = [
    dict(key='phone',      label='Phone 390×844',             width=390,  height=844,  touch=True,  mobile=True),
    dict(key='tab-p',      label='Tablet portrait 800×1280',  width=800,  height=1280, touch=True),
    dict(key='tab-l',      label='Tablet landscape 1280×800', width=1280, height=800,  touch=True),
    dict(key='laptop',     label='Laptop 1440×900',           width=1440, height=900,  touch=False),
    dict(key='tab-l-dark', label='Tablet landscape · dark',   width=1280, height=800,  touch=True,  dark=True),
]

# Runs inside the page: returns layout / tap-size / text-size / contrast problems on what is visible now.
AUDIT_JS = r"""
(touch) => {
  const out = {overflowX: document.documentElement.scrollWidth - innerWidth, issues: []};
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const cx = cv.getContext('2d', {willReadFrequently: true});
  const rgba = c => { cx.clearRect(0,0,1,1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0,0,1,1);
    const d = cx.getImageData(0,0,1,1).data; return [d[0], d[1], d[2], d[3]/255] };
  const over = (top, bot) => { const a = top[3]; return [top[0]*a + bot[0]*(1-a), top[1]*a + bot[1]*(1-a), top[2]*a + bot[2]*(1-a), 1] };
  const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v/12.92 : Math.pow((v+.055)/1.055, 2.4) };
    return .2126*f(c[0]) + .7152*f(c[1]) + .0722*f(c[2]) };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x,y) + .05) / (Math.min(x,y) + .05) };
  const visible = el => {
    if (el.closest('[hidden]')) return false;
    const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) return false;
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return false;
    // must be on screen (scrolled-away content is checked when it is scrolled into view)
    return r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth;
  };
  const label = el => (el.getAttribute('aria-label') || el.innerText || el.value || el.id || el.tagName).trim().replace(/\s+/g, ' ').slice(0, 50);
  const bgOf = el => {
    const layers = [];
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
      const c = rgba(getComputedStyle(e).backgroundColor); if (c[3] > 0) layers.push(c); if (c[3] >= 1) break;
    }
    let bg = rgba(getComputedStyle(document.body).backgroundColor); if (bg[3] < 1) bg = [255,255,255,1];
    for (let i = layers.length - 1; i >= 0; i--) bg = over(layers[i], bg);
    return bg;
  };
  // tap targets
  if (touch) document.querySelectorAll('button, [data-act], a[href], input:not([type=hidden]), select, label[for]').forEach(el => {
    if (!visible(el) || el.id === 'scrim' || el.id === 'ov') return;
    if (el.matches('input[type=file]')) return;
    if (el.tagName === 'LABEL' && !el.matches('.charge, .btn')) return;   // a plain field label is not a button
    const r = el.getBoundingClientRect();
    if (r.width < 44 || r.height < 44) out.issues.push({kind: 'tap', sev: 'WARN', el: label(el),
      detail: `${Math.round(r.width)}×${Math.round(r.height)} px (needs 44×44)`});
  });
  // text size + contrast: every element that has its own text
  document.querySelectorAll('body *').forEach(el => {
    if (['SCRIPT','STYLE','SVG','PATH'].includes(el.tagName.toUpperCase())) return;
    const own = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (!own || !visible(el)) return;
    if (el.closest('button:disabled')) return;   // WCAG exempts disabled controls
    const cs = getComputedStyle(el), px = parseFloat(cs.fontSize), bold = +cs.fontWeight >= 700;
    if (px < 12) out.issues.push({kind: 'tiny', sev: 'WARN', el: label(el), detail: `${px}px text (min 12px)`});
    const bg = bgOf(el), fg = over(rgba(cs.color), bg), r = ratio(fg, bg);
    const large = px >= 24 || (bold && px >= 18.66), need = large ? 3 : 4.5;
    if (r < need) out.issues.push({kind: 'contrast', sev: 'WARN', el: label(el), detail: `contrast ${r.toFixed(2)}:1 (needs ${need}:1)`});
  });
  return out;
}
"""


def tiny_png(w=96, h=96):
    """A small valid PNG, used as the 'selfie' (the app resizes it to JPEG itself)."""
    raw = b''.join(b'\x00' + bytes([214, 150, 90]) * w for _ in range(h))
    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def serve(directory):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    handler = functools.partial(Quiet, directory=str(directory))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_clock():
    """Every run starts at 6:00 PM Manila time, yesterday, whatever the real hour is.
    The demo data has Jovy timing in at 11:57 AM and ending her break at 4:12 PM: before that hour, a robot time-out
    sorted BEFORE her time-in and "Seller timed out" failed falsely (12.13.2026). Yesterday, not today, because the
    app refuses a selfie older than 3 minutes: the page clock must never be ahead of the real one."""
    manila = datetime.timezone(datetime.timedelta(hours=8))
    day = datetime.datetime.now(manila) - datetime.timedelta(days=1)
    return day.replace(hour=18, minute=0, second=0, microsecond=0)


def peso_num(txt):
    return float(txt.replace('₱', '').replace(',', '').replace('−', '').strip() or 0)


class Run:
    """One pass of every crew task at one screen size."""

    def __init__(self, browser, base, vp, outdir):
        self.vp, self.outdir, self.base = vp, outdir, base
        self.ctx = browser.new_context(
            viewport={'width': vp['width'], 'height': vp['height']},
            has_touch=vp['touch'], is_mobile=vp.get('mobile', False),
            color_scheme='dark' if vp.get('dark') else 'light',
            reduced_motion='reduce', locale='en-PH', timezone_id='Asia/Manila')
        self.blocked = set()
        self.ctx.route('**/*', self._route)
        self.ctx.clock.install(time=test_clock())   # starts at 6 PM and keeps ticking normally
        self.page = self.ctx.new_page()
        self.page.set_default_timeout(4000)
        self.errors = []
        self.page.on('console', lambda m: m.type == 'error' and self.errors.append(m.text))
        self.page.on('pageerror', lambda e: self.errors.append(str(e)))
        self.taps = 0
        self.shots, self.tasks, self.issues, self.timing = [], [], [], {}
        self.n = 0

    def _route(self, route):
        url = route.request.url
        if url.startswith(self.base):
            return route.continue_()
        self.blocked.add(url.split('/')[2])
        return route.abort()

    # ---- helpers ----
    def loc(self, sel):
        return self.page.locator(sel).filter(visible=True).first

    def tap(self, sel):
        self.loc(sel).click()
        self.taps += 1

    def see(self, sel, text, timeout=3000):
        expect(self.page.locator(sel).first).to_contain_text(text, timeout=timeout)

    def toast(self, text):
        self.see('#toast', text)

    def phone_layout(self):
        return self.page.locator('#mbar').is_visible()

    def disc(self, cup=None):
        # C-32 (12.10.2026): discounts are added from the order, after the drink. cup = index when the order has 2+ cups
        self.tap('#mbar [data-act=discount]' if self.phone_layout() else '#ticket [data-act=discount]')
        if cup is not None: self.tap(f'.sheet [data-act=discline][data-i="{cup}"]')
        self.see('.sheet', 'Discount for')

    def charge(self, answer='no'):
        # C-25 (12.01.2026): walk-in orders with a Tall cup (or a Grande without Oreos) get ONE upsell question first.
        # answer = 'no' / 'yes' taps what the customer said; None = don't answer (the test checks the question itself)
        self.tap('#mbar [data-act=charge]' if self.phone_layout() else '#ticket [data-act=charge]')
        q = self.page.locator('.sheet [data-act=upsno]')
        try:
            q.wait_for(state='visible', timeout=400)
        except Exception:
            return False
        if answer:
            self.tap('.sheet [data-act=ups%s]' % answer)
        return True

    def total(self):
        return peso_num(self.page.locator('#ticket .row.total span').last.text_content())

    def shot(self, screen):
        self.n += 1
        fname = f"{self.vp['key']}_{self.n:02d}.jpg"
        self.page.wait_for_timeout(120)   # let the last render paint
        a = self.page.evaluate(AUDIT_JS, self.vp['touch'])
        if a['overflowX'] > 0:
            self.issues.append(dict(kind='overflow', sev='FAIL', screen=screen, el='page',
                                    detail=f"scrolls sideways by {a['overflowX']} px"))
        for i in a['issues']:
            i['screen'] = screen
            self.issues.append(i)
        self.page.screenshot(path=str(self.outdir / fname), type='jpeg', quality=72)
        self.shots.append(dict(screen=screen, file=fname))

    def task(self, name, fn, expect_taps=None):
        t0, taps0, err0 = time.time(), self.taps, len(self.errors)
        ok, err = True, ''
        try:
            fn()
        except Exception as e:  # noqa: BLE001 — any failure is a finding, keep going
            ok, err = False, (str(e).strip().splitlines() or ['error'])[0][:300]
            try:
                self.shot(f'{name} · where it failed')
            except Exception:
                pass
            self.recover()
        if len(self.errors) > err0:
            ok, err = False, err or 'JavaScript error: ' + self.errors[err0][:200]
        taps = self.taps - taps0
        self.tasks.append(dict(name=name, ok=ok, taps=taps, expect=expect_taps,
                               secs=round(time.time() - t0, 1), err=err))

    def recover(self):
        """After a failed task: close any sheet/screen and empty the cart so the next task starts clean."""
        try:
            self.page.evaluate("() => { closeOv(); closeScreen(); UI.cart = []; setTicket(false); renderAll() }")
        except Exception:
            pass

    # ---- the crew tasks ----
    def run(self):
        p = self.page
        t0 = time.time()
        p.goto(self.base + '/index.html')
        self.loc('#setupForm').wait_for()
        self.timing['first screen (ms)'] = round((time.time() - t0) * 1000)
        self.shot('First open · set up this tablet')

        def start_demo():
            self.tap('[data-act=demo]')
            self.loc('#grid .tile').wait_for()
            self.see('#storeName', 'demo')
            self.shot('Register · walk-in (demo data)')
        self.task('Start the demo', start_demo)

        def simple_sale():
            self.tap('[data-act=pick][data-id=gm-classic]')
            self.shot('Drink sheet · sizes, add-ons, promos')
            self.tap('.sheet [data-act=add][data-size=T]')
            assert self.total() == 65, f'ticket total {self.total()} (expected 65)'
            if self.phone_layout():
                p.locator('[data-act=toggleticket]').click()   # look only, not counted
                self.shot('Order sheet (phone)')
                p.locator('[data-act=hideticket]').filter(visible=True).first.click()
            self.charge()
            self.shot('Payment · cash')
            self.tap('.sheet [data-act=tend]')          # "Exact ₱65"
            self.see('#chg', '₱0')
            self.tap('.sheet [data-act=complete]')
            self.toast('saved')
        self.task('Walk-in: 1 Tall Golden Mango Classic, upsell No, exact cash', simple_sale, expect_taps=6)

        def upsell_scratch():
            self.tap('[data-act=pick][data-id=ube-dn]')
            self.tap('.sheet [data-act=ptop][data-id=pearls]')
            self.tap('.sheet [data-act=add][data-size=G]')
            self.tap('[data-act=pick][data-id=gm-regal]')
            self.tap('.sheet [data-act=add][data-size=G]')
            assert self.total() == 240, f'ticket total {self.total()} (expected 240)'
            self.charge()
            self.tap('.sheet [data-act=tend][data-v="500"]')
            self.see('#chg', '₱260')
            self.tap('.sheet [data-act=complete]')
            self.see('.sheet', 'Give 1 scratch card')
            self.shot('Scratch & Win prompt')
            self.tap('.sheet [data-act=scyes]')
            self.toast('1 scratch card')
            self.see('#upsChip', 'Upsells')
        self.task('Walk-in ₱240: Grande + pearls, Grande Regal, Oreos No, ₱500 cash, scratch card', upsell_scratch, expect_taps=11)

        def upsell_question():
            # JB 12.01.2026: Tall → "Grande na po natin?"; YES makes the cup Grande (paid) and never asks a second time
            self.tap('[data-act=pick][data-id=choco]')
            self.tap('.sheet [data-act=add][data-size=T]')
            assert self.total() == 65, f'ticket total {self.total()} (expected 65)'
            assert self.charge(answer=None), 'no upsell question on a walk-in Tall order'
            self.see('.sheet', 'Grande na po natin')
            self.see('.sheet', '+₱15')
            self.shot('Upsell question · Grande')
            self.tap('.sheet [data-act=upsyes]')
            self.see('.sheet', '₱80')                   # payment sheet now shows the Grande price
            self.tap('.sheet [data-act=closeov]')
            assert self.total() == 80, f'ticket total {self.total()} (expected 80 after YES)'
            assert not self.charge(answer=None), 'asked a second question on the same order'
            self.tap('.sheet [data-act=method][data-id=gcash]')
            self.tap('.sheet [data-act=complete]')
            self.toast('saved')
            r = p.evaluate("() => { const s = S.sales[S.sales.length-1]; return [s.upsO, s.upsR, s.total] }")
            assert r == ['grande', 'yes', 80], f'sale saved {r} (expected grande / yes / 80)'
        self.task('Upsell: Tall Rich Choco, customer says YES to Grande, GCash', upsell_question, expect_taps=8)

        def enter_key():
            self.tap('[data-act=pick][data-id=gm-regal]')
            self.tap('.sheet [data-act=add][data-size=G]')
            self.tap('#ticket [data-act=inc]') if not self.phone_layout() else p.evaluate("() => { UI.cart[0].qty++; renderTicket() }")
            assert self.total() == 220, f'ticket total {self.total()} (expected 220)'
            self.charge()
            f = p.locator('#tendered'); f.fill('300'); f.press('Enter'); self.taps += 1
            try:
                self.see('.sheet', 'scratch card', timeout=1500)
            except AssertionError:
                raise AssertionError('Pressing Enter in "Cash received" saved the ₱220 sale WITHOUT the scratch-card question')
            self.tap('.sheet [data-act=scyes]')
            self.toast('saved')
        self.task('Walk-in ₱220 typed cash + Enter key still asks about scratch cards', enter_key)

        def senior():
            self.tap('[data-act=pick][data-id=choco]')
            assert p.locator('.sheet [data-act=ppromo]').count() == 0, 'new-drink sheet should not show promos (C-32)'
            self.tap('.sheet [data-act=add][data-size=R]')
            self.disc()
            self.tap('.sheet [data-act=ppromo][data-id=scpwd]')
            self.tap('.sheet [data-act=savedisc]')
            self.toast('name and ID')
            self.shot('Senior / PWD form · missing details')
            p.locator('#scname').fill('Juan Dela Cruz'); self.taps += 1
            p.locator('#scid').fill('OSCA 1234'); self.taps += 1
            self.tap('.sheet [data-act=savedisc]')
            assert self.total() == 48, f'ticket total {self.total()} (expected 48 = 60 less 20%)'
            self.charge()
            self.tap('.sheet [data-act=method][data-id=gcash]')
            self.shot('Payment · GCash')
            self.tap('.sheet [data-act=complete]')
            self.toast('saved')
        self.task('Senior 20% on a Regular Rich Choco, paid by GCash', senior)

        def free_topping():
            # JB 11.29.2026: Scratch "free topping" = any one topping free, drink full price; never money off the drink
            self.tap('[data-act=pick][data-id=gm-classic]')
            self.tap('.sheet [data-act=add][data-size=T]')
            self.disc()
            self.tap('.sheet [data-act=ppromo][data-id=sw-top]')
            self.tap('.sheet [data-act=savedisc]')
            self.toast('free topping first')
            self.shot('Scratch free topping · no topping picked yet')
            assert p.evaluate("() => UI.cart[0].promo") is None, 'a free-topping prize with no topping was saved'
            self.tap('.sheet [data-act=ptop][data-id=cheese]')
            self.tap('.sheet [data-act=savedisc]')
            assert self.total() == 65, f'ticket total {self.total()} (expected 65: Tall ₱65 + free ₱20 Extra Cheese)'
            self.charge()
            self.tap('.sheet [data-act=tend]')
            self.tap('.sheet [data-act=complete]')
            self.toast('saved')
        self.task('Scratch free topping: blocked with no topping, ₱20 cheese free, drink full price', free_topping)

        def grab():
            self.tap('[data-act=pick][data-id=gm-classic]')
            self.tap('.sheet [data-act=add][data-size=T]')
            p.locator('[data-act=ch][data-id=grab]').click()
            self.toast('Finish or clear')
            if self.phone_layout():
                p.locator('[data-act=toggleticket]').click()
            self.tap('#ticket [data-act=clearcart]')
            if self.phone_layout():
                p.locator('[data-act=hideticket]').filter(visible=True).first.click()
            self.tap('[data-act=ch][data-id=grab]')
            self.see('[data-act=pick][data-id=gm-classic]', '105')
            self.shot('Register · Grab prices')
            self.tap('[data-act=pick][data-id=gm-classic]')
            self.tap('.sheet [data-act=add][data-size=T]')
            assert self.total() == 105, f'ticket total {self.total()} (expected Grab price 105)'
            self.charge()
            self.shot('Payment · Grab')
            self.tap('.sheet [data-act=complete]')
            self.toast('saved')
            self.tap('[data-act=ch][data-id=walkin]')
        self.task('Grab order (switching source with a full cart is blocked)', grab)

        def void():
            self.tap('[data-act=menu]')
            self.shot('Shift tools (⚙)')
            self.tap('.sheet [data-act=sales]')
            self.shot("Today's sales")
            self.tap('.sheet [data-act=void]')
            self.tap('.sheet [data-act=vreason][data-r="Training / test"]')
            self.shot('Void · choose a reason')
            self.tap('.sheet [data-act=vconfirm]')
            self.toast('voided')
            self.see('.sheet', 'Void · Training / test')
            self.tap('.sheet [data-act=closeov]')
        self.task('Void the last sale (reason: Training / test)', void, expect_taps=6)

        def close_shift():
            self.tap('[data-act=menu]')
            self.tap('.sheet [data-act=close]')
            self.loc('#counted').wait_for()
            self.shot('Close shift · count the cash (blind)')
            # blind count (C-26): the expected amount must NOT be on screen before counting
            txt = p.locator('#screen').inner_text()
            assert 'Expected' not in txt and 'Cash sales' not in txt, 'close screen shows the expected amount'
            exp = p.evaluate('summary(S.shift).expected')
            p.locator('#counted').fill(f'{exp - 150:g}'); self.taps += 1    # first count off by 150 -> asked to count again
            self.tap('[data-act=cclose]')
            self.see('#screen', 'Count again')
            txt = p.locator('#screen').inner_text()
            assert 'Expected' not in txt and 'Short' not in txt, 'second-count screen gives away the amount'
            self.shot('Close shift · count again (still blind)')
            p.locator('#counted').fill(f'{exp:g}'); self.taps += 1
            self.tap('[data-act=cclose]')
            self.see('#screen', 'Z report')
            self.see('#screen', 'Balanced')
            self.see('#screen', 'Scratch cards')
            self.see('#screen', 'Voids · 1')
            self.shot('Z report (top)')
            p.locator('#screen').evaluate('s => s.scrollTop = s.scrollHeight')
            self.shot('Z report (bottom)')
        self.task('Close shift: blind count, off once, count again, Z report', close_shift, expect_taps=6)

        def time_after_close():
            # crew report 11.26: after Close shift, Time in / out didn't work
            self.tap('[data-act=zclock]')   # straight from the Z report
            self.see('#screen', 'Time in / out')
            self.tap('[data-act=tcrew][data-id=jovy]')
            for k in '1111':
                self.tap(f'[data-act=tpin][data-k="{k}"]')
            self.loc('[data-act=tact]').first.wait_for()
            self.shot('After close · time in/out actions')
            a = p.locator('[data-act=tact]').first.get_attribute('data-a')
            self.tap(f'[data-act=tact][data-a={a}]')
            p.locator('#selfie').set_input_files(files=[{'name': 'selfie.png', 'mimeType': 'image/png', 'buffer': tiny_png()}])
            self.taps += 1
            self.toast('Jovy')
            self.tap('[data-act=clockdone]')
            self.see('#screen', 'Open a shift')
        self.task('After closing: time in / out from the Open-a-shift screen', time_after_close)

        def day_after_close():
            # JB 11.27: after closing, crew see the day's total and can reopen any Z report
            self.tap('#screen [data-act=day]')
            self.see('#screen', 'Day total')
            self.see('#screen', 'Shifts · 1')
            self.shot('Day total · after closing')
            day_net = peso_num(p.locator('#screen .kpi b').first.text_content())
            self.tap('#screen [data-act=zagain]')
            self.see('#screen', 'Reopened copy')
            z_net = peso_num(p.locator('#screen .kpi b').first.text_content())
            assert abs(day_net - z_net) < 0.01, f'day total {day_net} != Z report {z_net}'
            self.tap('#screen [data-act=day]')
            self.tap('#screen [data-act=dayset][data-id="1"]')
            self.see('#screen', 'No shifts yesterday')
            self.tap('#screen [data-act=daydone]')
            self.see('#screen', 'Open a shift')
        self.task('Day total after closing: matches the Z report, reopen it', day_after_close, expect_taps=6)

        def open_shift():
            if p.locator('[data-act=newshift]').count():
                self.tap('[data-act=newshift]')
            self.shot('Open a shift · who is on the counter')
            self.tap('[data-act=ocrew][data-id=neil]')
            for k in '1234':
                self.tap(f'[data-act=opin][data-k="{k}"]')
            self.see('#screen', 'Wrong PIN')
            self.shot('PIN pad · wrong PIN')
            for k in '2222':
                self.tap(f'[data-act=opin][data-k="{k}"]')
            self.loc('#startcash').wait_for()
            p.locator('#startcash').fill('1000'); self.taps += 1
            self.shot('Open a shift · starting cash')
            self.tap('[data-act=oopen]')
            self.see('#shiftChip', 'Neil')
            self.toast('Shift opened')
        self.task('Open a new shift: Neil, wrong PIN first, then right PIN', open_shift)

        def time_in():
            self.tap('[data-act=menu]')
            self.tap('.sheet [data-act=clock]')
            self.shot('Time in / out · crew list')
            self.tap('[data-act=tcrew][data-id=neil]')
            for k in '2222':
                self.tap(f'[data-act=tpin][data-k="{k}"]')
            self.tap('[data-act=tact][data-a=in]')
            self.shot('Time in · selfie step')
            p.locator('#selfie').set_input_files(files=[{'name': 'selfie.png', 'mimeType': 'image/png', 'buffer': tiny_png()}])
            self.taps += 1
            self.toast('Neil: Time in')
            self.see('#screen', 'On duty')
            self.shot('Time in / out · after Neil timed in')
            self.tap('[data-act=clockdone]')
        self.task('Neil times in with a selfie', time_in, expect_taps=9)

        def who_sells():
            # C-29 (12.02.2026): the seller must be on the clock. Neil (shift opener) times out; Jovy is on duty.
            p.wait_for_timeout(20)
            p.evaluate("() => { const t = Date.now(); S.time = S.time.filter(e => e.at <= t); S.time.push({id:'x1',crewId:'neil',type:'out',at:t}); S.time.push({id:'x2',crewId:'jovy',type:'in',at:t}) }")
            self.tap('[data-act=pick][data-id=gm-classic]')
            self.tap('.sheet [data-act=add][data-size=G]')
            self.tap('#mbar [data-act=charge]' if self.phone_layout() else '#ticket [data-act=charge]')
            self.see('#screen', 'Neil is timed out')
            self.shot('Before you charge · seller timed out')
            self.tap('[data-act=wscrew][data-id=jovy]')
            for k in '1111':
                self.tap(f'[data-act=wspin][data-k="{k}"]')
            q = p.locator('.sheet [data-act=upsno]')
            try:
                q.wait_for(state='visible', timeout=600); self.tap('.sheet [data-act=upsno]')
            except Exception:
                pass
            self.tap('.sheet [data-act=tend]')
            self.tap('.sheet [data-act=complete]')
            self.toast('saved')
            who = p.evaluate("S.sales[S.sales.length-1].crewId")
            assert who == 'jovy', f'sale saved under {who} (expected jovy)'
            self.see('#shiftChip', 'selling: Jovy')
            # Jovy times out too: Charge asks again; time her back in from the prompt
            p.wait_for_timeout(20)
            p.evaluate("() => S.time.push({id:'x3',crewId:'jovy',type:'out',at:Date.now()})")
            self.tap('[data-act=pick][data-id=gm-classic]')
            self.tap('.sheet [data-act=add][data-size=G]')
            self.tap('#mbar [data-act=charge]' if self.phone_layout() else '#ticket [data-act=charge]')
            self.see('#screen', 'Jovy is timed out')
            self.see('#screen', 'Nobody else is timed in')
            self.tap('[data-act=wsclock]')
            for k in '1111':
                self.tap(f'[data-act=tpin][data-k="{k}"]')
            self.tap('[data-act=tact][data-a=in]')
            p.locator('#selfie').set_input_files(files=[{'name': 'selfie.png', 'mimeType': 'image/png', 'buffer': tiny_png()}])
            self.taps += 1
            self.toast('Jovy: Time in')
            self.tap('[data-act=clockdone]')
            self.charge()
            self.tap('.sheet [data-act=tend]')
            self.tap('.sheet [data-act=complete]')
            self.toast('saved')
        self.task('Seller timed out: Charge asks who is selling (Jovy, PIN), then time-in from the prompt', who_sells)

        def day_with_open_shift():
            self.tap('[data-act=menu]')
            self.see('.sheet', 'This shift’s sales')
            self.tap('.sheet [data-act=day]')
            self.see('#screen', 'Shifts · 2')
            self.see('#screen', 'still open')
            self.shot('Day total · one closed, one open shift')
            self.tap('#screen [data-act=daydone]')
            assert p.locator('#screen').is_hidden(), 'should be back on the register'
        self.task('Day total from ⚙ while a shift is open', day_with_open_shift, expect_taps=3)

        def freq_reward():
            # Frequency Card full: FREE Tall Regal Mango / Ube Dream. Reward shows only on those drinks, Tall only, ₱0
            self.tap('[data-act=pick][data-id=gm-classic]')
            self.tap('.sheet [data-act=add][data-size=T]')
            self.disc()
            assert p.locator('.sheet [data-act=ppromo][data-id=freq-regal]').count() == 0, 'Regal reward shows on Classic'
            self.tap('.sheet [data-act=closeov]')
            if self.phone_layout(): self.tap('[data-act=toggleticket]')
            self.tap('#ticket [data-act=clearcart]')
            if self.phone_layout() and p.locator('#ticket.open').count(): self.tap('[data-act=hideticket]')
            self.tap('[data-act=pick][data-id=gm-regal]')
            self.tap('.sheet [data-act=add][data-size=G]')
            self.disc()
            self.tap('.sheet [data-act=ppromo][data-id=freq-regal]')
            self.tap('.sheet [data-act=savedisc]')
            self.toast('only for a Tall cup')
            self.shot('Frequency reward · Tall Regal only')
            self.tap('.sheet [data-act=closeov]')
            if self.phone_layout(): self.tap('[data-act=toggleticket]')
            self.tap('#ticket [data-act=clearcart]')
            if self.phone_layout() and p.locator('#ticket.open').count(): self.tap('[data-act=hideticket]')
            self.tap('[data-act=pick][data-id=gm-regal]')
            self.tap('.sheet [data-act=add][data-size=T]')
            self.disc()
            self.tap('.sheet [data-act=ppromo][data-id=freq-regal]')
            self.tap('.sheet [data-act=savedisc]')
            assert self.total() == 0, f'free Tall Regal should total 0, got {self.total()}'
            if self.phone_layout(): self.tap('[data-act=toggleticket]')
            self.tap('#ticket [data-act=clearcart]')
            if self.phone_layout() and p.locator('#ticket.open').count(): self.tap('[data-act=hideticket]')
            self.tap('[data-act=pick][data-id=ube-dp]')
            self.tap('.sheet [data-act=add][data-size=T]')
            self.disc()
            self.tap('.sheet [data-act=ppromo][data-id=freq-ube]')
            self.tap('.sheet [data-act=savedisc]')
            assert self.total() == 0
            if self.phone_layout(): self.tap('[data-act=toggleticket]')
            self.tap('#ticket [data-act=clearcart]')
            if self.phone_layout() and p.locator('#ticket.open').count(): self.tap('[data-act=hideticket]')
        self.task('Frequency Card full: FREE Tall Regal / Ube Dream (Tall only, ₱0)', freq_reward)

        def edit_line():
            # B-28: tap a drink already in the order -> same sheet, filled in; size tap saves in place
            self.tap('[data-act=pick][data-id=gm-classic]')
            self.tap('.sheet [data-act=add][data-size=T]')
            p.evaluate("() => { UI.cart[0].qty = 2; renderTicket() }")
            if self.phone_layout(): self.tap('[data-act=toggleticket]')
            self.tap('#ticket [data-act=editline][data-i="0"]')
            self.see('.sheet', 'Changing this drink')
            assert p.locator('.sheet [data-act=add][data-size=T][aria-current=true]').count() == 1, 'current size not marked'
            self.shot('Change a drink in the order')
            self.tap('.sheet [data-act=ptop][data-id=pearls]')
            self.tap('.sheet [data-act=add][data-size=G]')
            c = p.evaluate("() => UI.cart.map(l => [l.size, l.qty, l.tops.join(), l.promo])")
            assert c == [['G', 2, 'pearls', None]], f'after edit cart = {c}'
            want = p.evaluate("() => totals([mkLine('gm-classic','G','walkin',['pearls'],null,2)]).net")
            assert self.total() == want, f'total {self.total()} expected {want}'
            if self.phone_layout() and not p.locator('#ticket.open').count(): self.tap('[data-act=toggleticket]')
            self.tap('#ticket [data-act=editline][data-i="0"]')
            self.tap('.sheet [data-act=ppromo][data-id=scpwd]')
            p.locator('#scname').fill('Juan Dela Cruz'); self.taps += 1
            p.locator('#scid').fill('OSCA 1234'); self.taps += 1
            self.tap('.sheet [data-act=add][data-size=G]')
            c = p.evaluate("() => UI.cart.map(l => [l.size, l.qty, l.promo])")
            assert c == [['G', 1, 'scpwd'], ['G', 1, None]], f'Senior on a 2-cup line should split: {c}'
            if self.phone_layout() and not p.locator('#ticket.open').count(): self.tap('[data-act=toggleticket]')
            self.tap('#ticket [data-act=clearcart]')
            if self.phone_layout() and p.locator('#ticket.open').count(): self.tap('[data-act=hideticket]')
        self.task('Change a drink already in the order (size, add-on, Senior splits 2 cups)', edit_line)

        def discount_after_order():
            # C-32 (JB 12.10.2026): customer orders first, THEN shows the card
            self.tap('[data-act=pick][data-id=gm-classic]')
            self.tap('.sheet [data-act=add][data-size=T]')
            self.tap('[data-act=pick][data-id=ube-dn]')
            self.tap('.sheet [data-act=add][data-size=G]')
            self.tap('#mbar [data-act=discount]' if self.phone_layout() else '#ticket [data-act=discount]')
            self.see('.sheet', 'Which cup gets the discount?')
            self.shot('Discount · which cup')
            self.tap('.sheet [data-act=discline][data-i="1"]')
            self.tap('.sheet [data-act=ppromo][data-id=scpwd]')
            p.locator('#scname').fill('Maria Santos'); self.taps += 1
            p.locator('#scid').fill('OSCA 5678'); self.taps += 1
            self.shot('Discount · Senior on the 2nd cup')
            self.tap('.sheet [data-act=savedisc]')
            self.toast('Discount saved')
            c = p.evaluate("() => UI.cart.map(l => [l.drinkId, l.size, l.promo])")
            assert c == [['gm-classic', 'T', None], ['ube-dn', 'G', 'scpwd']], f'cart {c}'
            assert self.total() == 65 + 92, f'total {self.total()} (65 + 115 less 20%)'
            self.disc(0)
            self.tap('.sheet [data-act=ppromo][data-id=sw-upsize]')
            self.tap('.sheet [data-act=savedisc]')
            assert p.evaluate("() => [UI.cart[0].size, UI.cart[0].promo]") == ['G', 'sw-upsize'], 'upsize should save as Grande'
            assert self.total() == 65 + 92, f'free upsize keeps the Tall price, total {self.total()}'
            self.disc(0)
            self.tap('.sheet [data-act=ppromo][data-id=sw-upsize]')
            self.tap('.sheet [data-act=savedisc]')
            self.toast('Discount removed')
            assert p.evaluate("() => [UI.cart[0].size, UI.cart[0].promo]") == ['T', None], 'removing the upsize should give the Tall back'
            self.charge()
            self.tap('.sheet [data-act=tend]')
            self.tap('.sheet [data-act=complete]')
            self.toast('saved')
            last = p.evaluate("() => { const s = S.sales[S.sales.length-1]; return s.lines.map(l => [l.drinkId, l.promo, l.sc && l.sc.name]) }")
            assert last == [['gm-classic', None, None], ['ube-dn', 'scpwd', 'Maria Santos']], f'saved sale lines {last}'
        self.task('Discount after ordering: Senior on 2nd cup, upsize on/off, sale saved', discount_after_order)

        def shot_settings_tail():
            self.tap('[data-act=menu]')
            self.see('.sheet', 'App version')
            self.tap('.sheet [data-act=closeov]')
        self.task('Settings shows the app version', shot_settings_tail)

        self.ctx.close()


def dedupe(issues):
    """Same problem on the same element across many screens = one finding, listing the screens."""
    out = {}
    for i in issues:
        k = (i['sev'], i['kind'], i['el'], i['detail'] if i['kind'] != 'contrast' else i['detail'].split(' (')[1])
        o = out.setdefault(k, dict(i, screens=[]))
        if i['screen'] not in o['screens']:
            o['screens'].append(i['screen'])
    return sorted(out.values(), key=lambda x: (x['sev'] != 'FAIL', x['kind'], x['el']))


KIND = {'overflow': 'Sideways scroll', 'tap': 'Small tap target', 'tiny': 'Small text', 'contrast': 'Low contrast'}


def write_report(runs, outdir, stamp, blocked):
    esc = html.escape
    fails = sum(1 for r in runs for t in r.tasks if not t['ok']) + sum(1 for r in runs for i in r.issues if i['sev'] == 'FAIL')
    warns = sum(len([i for i in dedupe(r.issues) if i['sev'] == 'WARN']) for r in runs)
    task_names = [t['name'] for t in runs[0].tasks]
    head = ''.join(f"<th>{esc(r.vp['label'])}</th>" for r in runs)
    rows = []
    for n in task_names:
        cells, exp = [], None
        for r in runs:
            t = next((t for t in r.tasks if t['name'] == n), None)
            if not t:
                cells.append('<td>—</td>'); continue
            exp = t['expect']
            over = exp is not None and t['taps'] > exp
            cells.append(f"<td class='{'ok' if t['ok'] else 'bad'}'>{'PASS' if t['ok'] else 'FAIL'}"
                         f"<small>{t['taps']} taps{' ⚠' if over else ''} · {t['secs']} s</small>"
                         + (f"<div class='err'>{esc(t['err'])}</div>" if t['err'] else '') + '</td>')
        rows.append(f"<tr><td class='tn'>{esc(n)}{f'<small>target ≤ {exp} taps</small>' if exp else ''}</td>{''.join(cells)}</tr>")
    findings = []
    for r in runs:
        for i in dedupe(r.issues):
            findings.append(f"<tr class='{i['sev'].lower()}'><td>{i['sev']}</td><td>{esc(r.vp['label'])}</td><td>{KIND.get(i['kind'], i['kind'])}</td>"
                            f"<td>{esc(i['el'])}</td><td>{esc(i['detail'])}</td><td><small>{esc(', '.join(i['screens']))}</small></td></tr>")
    gallery = []
    for r in runs:
        figs = ''.join(f"<figure><a href='{s['file']}'><img loading='lazy' src='{s['file']}'></a><figcaption>{esc(s['screen'])}</figcaption></figure>" for s in r.shots)
        t = ' · '.join(f'{k}: {v}' for k, v in r.timing.items())
        gallery.append(f"<h3>{esc(r.vp['label'])} <small>{esc(t)}</small></h3><div class='g'>{figs}</div>")
    page = f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>POS UI/UX test · {stamp}</title>
<style>
body{{font:15px/1.45 -apple-system,system-ui,sans-serif;margin:24px;color:#251C2E;background:#F4F3F6}}
h1{{margin:0 0 4px}} h2{{margin:28px 0 8px}} small{{display:block;color:#6B6475;font-size:12px}} h3 small{{display:inline;margin-left:8px}}
.sum{{display:flex;gap:12px;flex-wrap:wrap;margin:12px 0}} .sum div{{background:#fff;border-radius:12px;padding:12px 18px;border:1px solid #DEDAE4}}
.sum b{{font-size:26px;display:block}}
table{{border-collapse:collapse;background:#fff;width:100%}} th,td{{border:1px solid #DEDAE4;padding:8px;text-align:left;vertical-align:top}}
th{{background:#ECEAF0}} td.ok{{color:#1d7a3a;font-weight:700}} td.bad{{color:#b3261e;font-weight:700;background:#fdecea}}
.err{{font-weight:400;font-size:12px;color:#b3261e;margin-top:4px}} tr.fail td{{background:#fdecea}} td.tn{{font-weight:600}}
.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}} figure{{margin:0;background:#fff;border:1px solid #DEDAE4;border-radius:10px;overflow:hidden}}
figure img{{width:100%;display:block;max-height:420px;object-fit:contain;background:#222}} figcaption{{padding:6px 8px;font-size:12px}}
</style>
<h1>Sago Loco POS · UI / UX test</h1>
<small>Crew tablet app, demo mode · {stamp} · all requests outside this Mac blocked{(' (' + esc(', '.join(sorted(blocked))) + ')') if blocked else ''}</small>
<div class=sum><div><b>{fails}</b>failures</div><div><b>{warns}</b>warnings</div><div><b>{len(task_names)}</b>crew tasks × {len(runs)} screen sizes</div></div>
<h2>Crew tasks</h2><table><tr><th>Task</th>{head}</tr>{''.join(rows)}</table>
<h2>Findings</h2>
<p><small>FAIL = must fix. WARN = check: tap targets under 44×44 px are hard to hit on a busy counter; contrast under WCAG AA is hard to read in a bright store.</small></p>
<table><tr><th></th><th>Screen size</th><th>Check</th><th>Element</th><th>Detail</th><th>Seen on</th></tr>{''.join(findings) or '<tr><td colspan=6>None</td></tr>'}</table>
<h2>Screens</h2>{''.join(gallery)}
"""
    path = outdir / f'report_{stamp}.html'
    path.write_text(page, encoding='utf-8')
    (outdir / f'results_{stamp}.json').write_text(json.dumps([dict(viewport=r.vp, tasks=r.tasks, issues=r.issues, timing=r.timing) for r in runs], indent=1, ensure_ascii=False), encoding='utf-8')
    return path, fails, warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', help='comma list of sizes: ' + ', '.join(v['key'] for v in VIEWPORTS))
    ap.add_argument('--headed', action='store_true')
    args = ap.parse_args()
    vps = [v for v in VIEWPORTS if not args.only or v['key'] in args.only.split(',')]
    stamp = datetime.date.today().strftime('%m.%d.%Y')
    outdir = REPORTS / f'POS_UI_Report_{stamp}'
    if outdir.exists():
        shutil.rmtree(outdir)   # same-day re-run replaces the day's report (test output, not a document)
    outdir.mkdir(parents=True)
    srv = serve(SITE)
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    runs, blocked = [], set()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.environ.get('POS_CHROME', 'chrome') or None, headless=not args.headed)
        for vp in vps:
            print(f"· {vp['label']} …", flush=True)
            r = Run(browser, base, vp, outdir)
            try:
                r.run()
            except Exception:
                traceback.print_exc()
                r.tasks.append(dict(name='(run stopped)', ok=False, taps=0, expect=None, secs=0, err=traceback.format_exc().splitlines()[-1]))
            blocked |= r.blocked
            runs.append(r)
            for t in r.tasks:
                print(f"   {'PASS' if t['ok'] else 'FAIL'}  {t['name']}  ({t['taps']} taps, {t['secs']} s){'  → ' + t['err'] if t['err'] else ''}")
        browser.close()
    srv.shutdown()
    path, fails, warns = write_report(runs, outdir, stamp, blocked)
    print(f'\n{fails} failure(s), {warns} warning(s)\nReport: {path}')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
