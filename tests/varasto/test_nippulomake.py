# varasto.html: Uusi nippu ja Pikasyöttö (29.12.2026) — nimikettä ei arvata, ja vuoden alussa kysytään, oliko nippu varastossa jo 31.12.
# Ajo repon juuresta:  python3 tests/varasto/test_nippulomake.py   (ORDERS_ROOT=<vanha orders-kansio> = negatiivinen kontrolli)
import os, sys, pathlib
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders')
OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
MOCK = (HERE / 'mock-supabase.js').read_text(encoding='utf-8')
res = []
def check(n, c, info=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ← ' + str(info)[:400]))
def route(r):
    u = r.request.url
    if 'supabase-js' in u: return r.fulfill(body=MOCK, content_type='application/javascript')
    if u.endswith('auth-guard.js'): return r.fulfill(body='window._authReady=Promise.resolve();', content_type='application/javascript')
    if u.startswith('http://t.local/orders/'):
        f = ROOT / u.split('/orders/')[1].split('?')[0]
        if f.exists(): return r.fulfill(body=f.read_bytes(), content_type={'.html': 'text/html', '.js': 'application/javascript'}.get(f.suffix, 'image/svg+xml'))
    return r.abort()
I2 = 'bbbbbbbb-0000-4000-8000-0000000000ee'
def new(b, now, locks='[]', two=True, width=1280):
    c = b.new_context(viewport={'width': width, 'height': 900}, timezone_id='Europe/Helsinki'); c.set_default_timeout(3000); q = c.new_page(); q.route('**/*', route); q.errs = []
    q.on('pageerror', lambda e: q.errs.append(str(e))); q.clock.set_fixed_time(now)
    q.add_init_script("window.__SEED = (DB) => { const L = %s; if (L) DB.stock_inventory_locks = L; %s };" % (locks, "DB.stock_items.push({ id: '%s', name: '50x150', kind: 'lot_length', unit: 'kpl', product_id: null, category: null, active: true, width_mm: 150, thickness_mm: 50, unit_cost: 280 });" % I2 if two else ''))
    q.goto('http://t.local/orders/varasto.html'); q.wait_for_timeout(500); return q
BTN = lambda q, n: q.locator('.dialog').get_by_role('button', name=n, exact=True)
ERR = lambda q: q.inner_text('.dialog .banner.err') if q.is_visible('.dialog .banner.err') else ''
SENT = lambda q: [x['args'] for x in q.evaluate('window.__LOG') if x.get('rpc') == 'stock_receive_lot']
def pick(q, f, name): q.click(f); q.locator('.combo-opt', has_text=name).first.dispatch_event('mousedown')
FORMS = (('Uusi nippu', 'openNewLot()', 'nl', 'Tallenna nippu'), ('Pikasyöttö', 'openBulkLots()', 'bk', 'Tallenna nippuja'))
def fill(q, k):
    if k == 'nl':
        q.fill('#nlNo', 'T1'); BTN(q, '4,2').click(); q.locator('.dialog [aria-label="Kappaleet, rivi 1"]').fill('10')
    else: q.fill('#bkNos', '1001..1002'); q.fill('#bkLen', '4,2'); q.fill('#bkQty', '10')
JAN = '2027-01-05T10:00:00+02:00'; DEC = '2026-12-29T19:00:00+02:00'
def t(b):
    for nimi, call, k, save in FORMS:
        D, ASK = f'#{k}Date', f'#{k}DateAsk'
        q = new(b, DEC); q.evaluate(call); q.wait_for_timeout(100)
        check(f'{nimi}: nimike tyhjä, kun nippunimikkeitä on useita', q.input_value(f'#{k}Item') == '', q.input_value(f'#{k}Item'))
        check(f'{nimi} joulukuussa: ei kysymystä, päivä tänään', not q.is_visible(ASK) and q.input_value(D) == '2026-12-29')
        fill(q, k); BTN(q, save).click(); q.wait_for_timeout(100)
        check(f'{nimi}: ilman nimikettä ei tallennu', 'Valitse nimike' in ERR(q) and not SENT(q), [ERR(q), SENT(q)])
        pick(q, f'#{k}Item', '50x150'); BTN(q, save).click(); q.wait_for_timeout(200)
        check(f'{nimi}: valittu nimike ja tämä päivä lähtevät', SENT(q) and SENT(q)[0]['p_item_id'] == I2 and SENT(q)[0]['p_arrived_on'] == '2026-12-29', SENT(q)); check(f'{nimi}: ei JS-virheitä', not q.errs, q.errs); q.context.close()
        q = new(b, DEC, two=False); q.evaluate(call); check(f'{nimi}: ainoa nimike on valmiina', q.input_value(f'#{k}Item') == '100x200'); q.context.close()
        q = new(b, DEC); q.evaluate("flt.item = '%s'" % I2); q.evaluate(call); check(f'{nimi}: listan suodatin valitsee nimikkeen', q.input_value(f'#{k}Item') == '50x150'); q.context.close()

        for ans, day in (('Kyllä, oli jo', '2026-12-31'), ('Ei, tuli myöhemmin', '2027-01-05')):
            q = new(b, JAN); q.evaluate(call); q.wait_for_timeout(100); pick(q, f'#{k}Item', '50x150'); fill(q, k)
            if ans[0] == 'K':
                check(f'{nimi} tammikuussa: kysytään', q.is_visible(ASK) and 'Oliko varastossa jo 31.12.2026?' in q.inner_text(ASK))
                BTN(q, save).click(); q.wait_for_timeout(100); check(f'{nimi}: ilman vastausta ei tallennu', 'Vastaa kysymykseen' in ERR(q) and not SENT(q), [ERR(q), SENT(q)])
                q.screenshot(path=str(OUT / f'nippu_{k}_kysymys.png'))
            BTN(q, ans).click(); check(f'{nimi} "{ans}": päivä {day}', q.input_value(D) == day, q.input_value(D))
            BTN(q, save).click(); q.wait_for_timeout(200); s = SENT(q)
            check(f'{nimi} "{ans}": kantaan {day}', s and all(x['p_arrived_on'] == day for x in s), s); q.context.close()
        q = new(b, JAN); q.evaluate(call); BTN(q, 'Kyllä, oli jo').click(); BTN(q, 'Ei, tuli myöhemmin').click()
        check(f'{nimi}: vastauksen vaihto palauttaa tämän päivän', q.input_value(D) == '2027-01-05', q.input_value(D))
        q.fill(D, '2026-12-15'); check(f'{nimi}: käsin valittu vanha päivä = kyllä, päivä säilyy', BTN(q, 'Kyllä, oli jo').get_attribute('aria-pressed') == 'true' and q.input_value(D) == '2026-12-15')
        BTN(q, 'Kyllä, oli jo').click(); check(f'{nimi}: kyllä ei muuta jo oikeaa vanhaa päivää', q.input_value(D) == '2026-12-15'); q.context.close()
        L = lambda st: "[{ id: 'x', lock_date: '2026-12-31', status: '%s' }]" % st
        for locks, vis, sel in ((L('voimassa'), False, 'lukittu → ei kysytä'), (L('avattu'), True, 'lukitus avattu → kysytään'), ('null', True, 'lukituksen haku epäonnistuu → kysytään')):
            q = new(b, JAN, locks); q.evaluate(call); q.wait_for_timeout(150); check(f'{nimi}: {sel}', q.is_visible(ASK) == vis and not q.errs, q.errs); q.context.close()
        q = new(b, '2027-04-01T10:00:00+03:00'); q.evaluate(call); check(f'{nimi} huhtikuussa: ei kysymystä', not q.is_visible(ASK)); q.context.close()
        q = new(b, JAN, width=390); q.evaluate(call); q.wait_for_timeout(100); q.locator(ASK).scroll_into_view_if_needed(); q.screenshot(path=str(OUT / f'm_nippu_{k}.png'))
        check(f'{nimi} puhelin: ei vaakavieritystä', q.evaluate("[...document.querySelectorAll('.dialog')].every(d => d.scrollWidth <= d.clientWidth + 1)")); q.context.close()
    q = new(b, JAN); q.evaluate('openNewLot()'); BTN(q, 'Kopioi pituudet edellisestä nipusta').click(); q.wait_for_timeout(50); check('Kopioi pituudet ilman nimikettä: neuvotaan', 'Valitse ensin nimike' in q.inner_text('body')); q.context.close()
with sync_playwright() as p:
    b = p.chromium.launch()
    try: t(b)
    except Exception as e: check('loppuun asti', False, repr(e)[:500])
    b.close()
print(f'\n{sum(res)}/{len(res)} OK'); sys.exit(0 if all(res) else 1)
