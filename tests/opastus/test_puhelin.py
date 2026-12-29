# Puhelin 390 px: tuotteen valinta hinnastosta kortilta (tarjous + myymala), kohde oikeaan kenttään, yläpalkki ei leveennä sivua.
# Ajo repon juuresta: python3 tests/opastus/test_puhelin.py    (negatiivinen kontrolli: ORDERS_ROOT=<vanha orders>)
import json
from playwright.sync_api import sync_playwright
from yhteinen import *
from fixtures import CUST, quote, row
from mock_rest import Mock
def prod(i, code, name, price): return {'id': i, 'code': code, 'name': name, 'unit': 'jm', 'price': price, 'category': 'Muut', 'pricing_model': 'simple', 'kate_percent': 0.3, 'vat_percent': 25.5, 'status': 'active', 'active': True}
PRODS = [prod('p1', '100', 'Testiruuvi', 2.5)] + [prod(f'x{i}', str(200 + i), f'Muu tuote {i} pitkällä nimellä joka ei mahdu', 1) for i in range(30)]
b = None
def new(page, vp, touch=True):
    typ = 'myymala' if page == 'myymala' else 'tarjous'
    q = quote(sale_type=typ, status='IN_PROGRESS' if typ == 'tarjous' else 'COMPLETED', customer_id=None, footer_text=None,
              sections_json=json.dumps([{'id': 1, 'name': 'Osio', 'active': True, 'rows': [
                  row(1, '', '', '', '', hinnastoTeksti=''), row(2, 'Toinen', '1', 'kpl', 5, hinnastoTeksti='', desc='Toinen')]}]))
    ctx = b.new_context(viewport=vp, has_touch=touch); ctx.set_default_timeout(4000); pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
    pg.mock = Mock(ROOT, {'quotes': [q], 'customers': [CUST], 'products': PRODS}); ctx.route('**/*', pg.mock.route); pg._ctx = ctx
    pg.goto(f"http://t.local/orders/{page}.html?id={q['id']}"); pg.wait_for_selector('tbody tr', state='attached'); pg.wait_for_timeout(400)
    return pg
R = lambda pg, i=0: pg.evaluate('i => sections[0].rows[i]', i)
MOB, PC = VIEWS[1][1], VIEWS[0][1]
with sync_playwright() as p:
    b = p.chromium.launch()
    def mob(page):
        pg = new(page, MOB); card = pg.locator('.product-card').first
        card.locator('input').first.fill('Sauna A')
        check(f'{page}: kohde tallentuu kohde-kenttään, ei hinnasto-kenttään', R(pg)['nimikeTeksti'] == 'Sauna A' and not R(pg)['hinnastoTeksti'], R(pg))
        inp = card.get_by_placeholder('Hae hinnastosta...'); inp.tap(); inp.fill('testir'); pg.wait_for_timeout(100)
        opt = pg.locator('.nimike-option:visible', has_text='Testiruuvi')
        check(f'{page}: hakulista näkyy puhelimella', opt.count() == 1)
        inp.fill('muu'); pg.wait_for_timeout(100); r = pg.evaluate("(() => { const r = document.querySelector('.nimike-dropdown.open').getBoundingClientRect(); return [r.left, r.right, r.width]; })()")
        check(f'{page}: hakulista pysyy ruudulla', r[0] >= 0 and r[1] <= 390, r)
        pg.screenshot(path=str(OUT / f'puhelin_haku_{page}.png'))
        inp.fill('testir'); pg.wait_for_timeout(100); opt.tap(); pg.wait_for_timeout(300); x = R(pg)
        check(f'{page}: valinta täyttää tuotteen, hinnan, yksikön', x['productId'] == 'p1' and float(x['price']) == 2.5 and x['unit'] == 'jm' and x['nimikeTeksti'] == 'Sauna A', x)
        check(f'{page}: kortti näyttää valitun', inp.input_value() == '100 – Testiruuvi' and card.locator('[id^=pricecard-]').input_value() == '2.5' and pg.locator('.nimike-dropdown.open').count() == 0, inp.input_value())
        check(f'{page}: kohdistin siirtyy määrään', pg.evaluate('document.activeElement.id').startswith('qtycard-'), pg.evaluate('document.activeElement.id'))
        pg.keyboard.type('4'); pg.wait_for_timeout(100)
        check(f'{page}: kortin summa päivittyy heti', '10,00' in card.locator('[id^=rowsumcard-]').inner_text(), card.inner_text())
        pg.wait_for_timeout(2600); w = pg.mock.writes('quotes'); s = json.loads(w[-1]['b']['sections_json']) if w else None
        check(f'{page}: tallentuu oikein', s and s[0]['rows'][0]['productId'] == 'p1' and s[0]['rows'][0]['nimikeTeksti'] == 'Sauna A' and str(s[0]['rows'][0]['qty']) == '4' and s[0]['rows'][1]['desc'] == 'Toinen', s)
        check(f'{page}: sivu ei ole ruutua leveämpi', pg.evaluate('document.documentElement.scrollWidth') <= 390, pg.evaluate('document.documentElement.scrollWidth'))
        pg.evaluate("window.scrollTo(0, 0)"); pg.screenshot(path=str(OUT / f'puhelin_kortti_{page}.png'), full_page=True)
        check(f'{page}: ei JS-virheitä', not pg.errs, pg.errs); pg._ctx.close()
    def pc(page):
        pg = new(page, PC, False); inp = pg.locator('table.product-table [id^="nimike-1-"]').first; inp.click(); inp.fill('testir')
        pg.keyboard.press('ArrowDown'); pg.keyboard.press('Enter'); pg.wait_for_timeout(200); x = R(pg)
        check(f'{page} työpöytä: valinta näppäimistöllä ennallaan', x['productId'] == 'p1' and inp.input_value() == '100 – Testiruuvi' and pg.evaluate('document.activeElement.placeholder') == 'Kuvaus', [x, pg.evaluate('document.activeElement.placeholder')])
        w = pg.evaluate("document.querySelector('.nimike-dropdown').style.width"); check(f'{page} työpöytä: listan leveys ennallaan', float(w[:-2]) >= 320, w)
        check(f'{page} työpöytä: ei JS-virheitä', not pg.errs, pg.errs); pg._ctx.close()
    for page in ('tarjous', 'myymala'):
        run(page + ' puhelin', lambda: mob(page)); run(page + ' työpöytä', lambda: pc(page))
    b.close()
done()
