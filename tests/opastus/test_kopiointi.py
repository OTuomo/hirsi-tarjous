# tarjoukset.html "Kopioi uudeksi tarjoukseksi" ja asiakkaat.html "Kopioi": kolmen napin hintavalinta. REST-mock.
# Ajo repon juuresta: python3 tests/opastus/test_kopiointi.py    (negatiivinen kontrolli: ORDERS_ROOT=<vanha orders>)
from playwright.sync_api import sync_playwright
from yhteinen import *
from fixtures import CUST, quote
from mock_rest import Mock

AUTH = """window._authReady = Promise.resolve();
window._supabaseClient = { auth: { getSession: async () => ({ data: { session: null } }) } };"""
C = dict(CUST, is_active=True)
b = None
def new(page, vp):
    ctx = b.new_context(viewport=vp); ctx.set_default_timeout(4000); pg = ctx.new_page(); pg.errs = []; pg.dlg = []; pg.navs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: (pg.dlg.append(d.message), d.dismiss()))
    m = Mock(ROOT, {'quotes': [quote(is_template=True, template_name='Testimalli', status='DRAFT'), quote(id='q2', customers={'name': C['name']})], 'customers': [C]}); pg.mock = m
    ctx.route('**/*', m.route)
    ctx.route('**/auth-guard.js', lambda r: r.fulfill(body=AUTH, content_type='application/javascript'))
    ctx.route('**/tarjous.html*', lambda r: (pg.navs.append(r.request.url.split('/orders/')[1]), r.fulfill(body='<p>tarjous</p>', content_type='text/html')))
    pg.add_init_script(OPEN_SPY); pg._ctx = ctx
    pg.goto('http://t.local/orders/' + page); pg.wait_for_timeout(400)
    return pg
ov = lambda pg: pg.locator('.modal-overlay.open')
def modal_checks(pg, tag, title, keep):
    check(f'{tag}: modaalin otsikko ja kolme nappia', ov(pg).count() == 1 and pg.inner_text('.modal-overlay.open h2') == title and pg.locator('.modal-overlay.open button').count() == 3
          and keep in ov(pg).inner_text() and 'Hae uudet hinnat hinnastosta' in ov(pg).inner_text() and 'Peruuta' in ov(pg).inner_text())
    check(f'{tag}: ei confirm-ikkunaa, role=dialog, fokus säilytä-napissa', pg.dlg == [] and pg.locator('.modal-overlay.open [role=dialog][aria-modal=true]').count() == 1 and pg.evaluate('document.activeElement.dataset.choice') == 'keep', pg.dlg)
    check(f'{tag}: modaali mahtuu ruudulle', modal_fits(pg))

with sync_playwright() as p:
    b = p.chromium.launch()
    def t_tarjoukset(tag, vp):
        pg = new('tarjoukset.html', vp); pg.evaluate("switchTab('templates')"); btn = pg.locator('text=+ Kopioi uudeksi tarjoukseksi')
        T = f'tarjoukset {tag}'
        btn.click(); modal_checks(pg, T, 'Ladataanko mallin hinnat?', 'Säilytä mallin hinnat'); pg.screenshot(path=str(OUT / f'tarjoukset_kopiointi_{tag}.png'))
        for how, f in (('Peruuta', lambda: pg.click('.modal-overlay.open >> text=Peruuta')), ('Esc', lambda: pg.keyboard.press('Escape')), ('tausta', lambda: pg.mouse.click(5, 5))):
            if not ov(pg).count(): btn.click()
            f(); pg.wait_for_timeout(250)
            check(f'{T}: {how} → ei mitään', ov(pg).count() == 0 and pg.navs == [] and pg.url.endswith('tarjoukset.html') and pg.mock.log == [], (pg.navs, pg.url))
        for sel, v in (('keep', '1'), ('fresh', '0')):
            pg.navs.clear(); pg.goto('http://t.local/orders/tarjoukset.html'); pg.wait_for_timeout(400); pg.evaluate("switchTab('templates')")
            btn.click(); pg.click(f'.modal-overlay.open [data-choice={sel}]'); pg.wait_for_timeout(400)
            check(f'{T}: {sel} → tarjous.html?copy=q1&keepPrices={v}', pg.navs == [f'tarjous.html?copy=q1&keepPrices={v}'], pg.navs)
        check(f'{T}: ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    def t_asiakkaat(tag, vp):
        pg = new('asiakkaat.html', vp); pg.click('.customer-item'); btn = pg.locator('.copy-order-btn').first; btn.wait_for()
        T = f'asiakkaat {tag}'
        opens = lambda: pg.evaluate('window.__opens')
        btn.click(); modal_checks(pg, T, 'Kopioidaanko hinnat ja alennukset?', 'Säilytä hinnat ja alennukset'); pg.screenshot(path=str(OUT / f'asiakkaat_kopiointi_{tag}.png'))
        for how, f in (('Peruuta', lambda: pg.click('.modal-overlay.open >> text=Peruuta')), ('Esc', lambda: pg.keyboard.press('Escape')), ('tausta', lambda: pg.mouse.click(5, 5))):
            if not ov(pg).count(): btn.click()
            f(); pg.wait_for_timeout(250)
            check(f'{T}: {how} → ei avata mitään', ov(pg).count() == 0 and opens() == [], opens())
        for sel, v in (('keep', '1'), ('fresh', '0')):
            pg.evaluate('window.__opens = []'); btn.click(); pg.click(f'.modal-overlay.open [data-choice={sel}]'); pg.wait_for_timeout(250)
            o = opens()
            exp = f'tarjous.html?copy=q1&keepPrices={v}&customer=c1&name=TESTI%20ASIAKAS%20OY'
            check(f'{T}: {sel} → yksi ikkuna klikkauksessa, URL ennallaan', len(o) == 1 and o[0]['gesture'] and o[0]['url'].replace('copy=q2', 'copy=q1') == exp, o)
        check(f'{T}: rivin klikkaus ei lauennut kopioinnista, ei kirjoituksia', pg.mock.log == [] and not any('?id=' in x['url'] for x in opens()), pg.mock.log)
        check(f'{T}: ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    for tag, vp in VIEWS:
        run(f'tarjoukset {tag}', lambda: t_tarjoukset(tag, vp))
        run(f'asiakkaat {tag}', lambda: t_asiakkaat(tag, vp))
    b.close()
done()
