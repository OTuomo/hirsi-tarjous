# Myymälän ostos avattuna tarjouslomakkeella (Tomin löydös 17.12.2026): sovittuja asioita ja tilausvahvistusta ei tarjota.
# Ajo repon juuresta: python3 tests/tarjous/test_myymalaostos.py
import os, sys, pathlib
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent / 'tulosteet'))
from fixtures import *; from mock_rest import Mock
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders')
AG = [{'h': 'Toimitukseen kuuluu', 'out': False, 'rows': ['Vanha asia']}]
res = []
def check(n, c, info=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else f'  ← {info}'))
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, kw, label, shop in (('kuitti', dict(sale_type='myymala'), 'Tulosta kuitti', True),
                                  ('laskutettava', dict(sale_type='myymala', requires_invoice=True), 'Tulosta vahvistus (myymälä)', True),
                                  ('tarjous', {}, 'Tulosta tarjous', False), ('vanha tarjous, tyyppi puuttuu', dict(sale_type=None), 'Tulosta tarjous', False)):
        for status in ('IN_PROGRESS', 'ORDERED'):
            T = f'{name}/{status}'; ctx = b.new_context(viewport={'width': 1280, 'height': 900}); pg = ctx.new_page()
            m = Mock(ROOT, {'quotes': [quote(status=status, agreed_items=AG, **kw)], 'customers': [{**CUST, 'is_active': True}]})
            ctx.route('**/*', m.route); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto('http://t.local/orders/tarjous.html?id=q1'); pg.wait_for_timeout(700)
            vis = lambda s: pg.locator(s).is_visible()
            check(f'{T}: Sovitut asiat -nappi {"piilossa" if shop else "näkyvissä"}', vis('#agreedBtn') != shop)
            check(f'{T}: myymäläilmoitus', pg.locator('#myymalaNotice').count() == 1 and vis('#myymalaNotice') == shop)
            check(f'{T}: vahvistusnapit', vis('#orderConfirmBar') == (status == 'ORDERED' and not shop))
            check(f'{T}: tulostusnapin teksti', label in pg.inner_text('#btnPrintQuote'), pg.inner_text('#btnPrintQuote'))
            if shop:
                with ctx.expect_page() as pi: pg.click('#btnPrintQuote')
                w = pi.value; w.wait_for_selector('.page-wrap')
                check(f'{T}: ei kysymystä, kuitti/vahvistus aukeaa suoraan', pg.locator('.modal-overlay.open').count() == 0 and 'sovitut' not in w.url and 'Vanha asia' not in w.content(), w.url)
                pg.select_option('#statusSelect', 'COMPLETED'); pg.wait_for_timeout(200); check(f'{T}: tilan vaihto ei tuo vahvistusnappeja', not vis('#orderConfirmBar'))
                pg.evaluate('saveDraft()'); pg.wait_for_timeout(300)
                check(f'{T}: kirjatut asiat säilyvät tallennuksessa', m.db['quotes'][0]['agreed_items'] == AG and m.db['quotes'][0]['sale_type'] == 'myymala')
            else:
                pg.click('#btnPrintQuote'); pg.wait_for_timeout(200)
                with ctx.expect_page() as pi: pg.click('[data-choice=keep]')
                w = pi.value; w.wait_for_url('**/print_quote.html*'); w.wait_for_selector('.page-wrap')
                check(f'{T}: Kyllä → TARJOUS, jossa sovitut asiat näkyvät', 'TARJOUKSEN SISÄLTÖ' in w.content() and 'Vanha asia' in w.content() and w.inner_text('.doc-title').strip() == 'TARJOUS')
            check(f'{T}: ei JS-virheitä', not errs, errs); ctx.close()
    b.close()
print(f'\n{sum(res)}/{len(res)} OK'); sys.exit(0 if all(res) else 1)
