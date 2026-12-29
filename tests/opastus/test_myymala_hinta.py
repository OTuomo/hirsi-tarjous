# myymala.html: tuotteelta puuttuva hinta — hakulista, rivin ohje, kysymys ennen tulostusta. REST-mock, ei oikeaa kantaa.
# Ajo repon juuresta: python3 tests/opastus/test_myymala_hinta.py    (negatiivinen kontrolli: ORDERS_ROOT=<vanha orders>)
import json
from playwright.sync_api import sync_playwright
from yhteinen import *
from fixtures import CUST, quote, row
from mock_rest import Mock

def prod(i, code, name, price): return {'id': i, 'code': code, 'name': name, 'unit': 'kpl', 'price': price, 'category': 'Muut', 'pricing_model': 'fixed', 'kate_percent': 0.3, 'vat_percent': 25.5}
PRODS = [prod('p1', '100', 'Testiruuvi hinnalla', 2.5), prod('p2', '101', 'Testilista ilman hintaa pitkällä nimellä 21x45 höylätty', None), prod('p3', '102', 'Testitappi nollahinta', 0)]
HINT = 'Hinta puuttuu. Kirjoita hinta.'
def MY(rows, **kw):
    secs = [{'id': 1, 'name': 'Myymälämyynti', 'active': True, 'rows': rows}] + kw.pop('extra', [])
    return quote(**dict(dict(sale_type='myymala', status='COMPLETED', customer_id=None, sections_json=json.dumps(secs), footer_text=None), **kw))
b = None
def new(q=None, vp=VIEWS[0][1]):
    ctx = b.new_context(viewport=vp); ctx.set_default_timeout(4000); pg = ctx.new_page(); pg.errs = []; pg.dlg = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: (pg.dlg.append(d.message), d.accept()))
    m = Mock(ROOT, {'quotes': [q] if q else [], 'customers': [CUST], 'products': PRODS}); pg.mock = m
    ctx.route('**/*', m.route); pg.add_init_script(OPEN_SPY); pg._ctx = ctx
    pg.goto('http://t.local/orders/myymala.html' + (f"?id={q['id']}" if q else '')); pg.wait_for_selector('tbody tr', state='attached'); pg.wait_for_timeout(300)
    return pg
W = lambda pg: pg.mock.writes('quotes')
hints = lambda pg: [e.inner_text() for e in pg.locator('.price-missing:visible').all()]
modal = lambda pg: pg.locator('.modal-overlay.open:has-text("ei ole hintaa")')
opens = lambda pg: pg.evaluate('window.__opens')

with sync_playwright() as p:
    b = p.chromium.launch()

    def t_haku():
        pg = new(); inp = pg.locator('[id^="nimike-1-"]').first; inp.click()
        dd = pg.locator('.nimike-dropdown.open'); opt = lambda n: dd.locator('.nimike-option', has_text=n)
        check('haku: null-hinta → "hinta puuttuu"', 'hinta puuttuu' in opt('ilman hintaa').inner_text())
        check('haku: 0-hinta → "hinta puuttuu"', 'hinta puuttuu' in opt('nollahinta').inner_text())
        check('haku: hinnallisella ei merkintää', 'hinta puuttuu' not in opt('hinnalla').inner_text())
        check('haku: varoitus ei leikkaudu pitkällä nimellä', dd.evaluate('d => [...d.querySelectorAll(".no-price-tag")].length == 2 && [...d.querySelectorAll(".no-price-tag")].every(t => t.getBoundingClientRect().right <= d.getBoundingClientRect().right)'))
        pg.screenshot(path=str(OUT / 'myymala_haku_pc.png'))
        opt('ilman hintaa').click(); pg.wait_for_timeout(300)
        check('valinta: ohje näkyy hintakentän alla', hints(pg) == [HINT], hints(pg))
        sent = json.loads(W(pg)[-1]['b']['sections_json'])[0]['rows'][0]
        check('tallennettava rivi ennallaan (hinta tyhjä, ei uusia kenttiä)', sent['price'] == '' and sent['productId'] == 'p2' and set(sent) == {'id','productId','nimikeTeksti','hinnastoTeksti','desc','qty','unit','price','priceManual','basePrice','isAssembly','katePercent','vatPercent','hidden'}, sent)
        price = pg.locator('[id^="price-1-"]').first; price.press_sequentially('5')
        check('hinta annettu → ohje katoaa heti', hints(pg) == [], hints(pg))
        price.fill(''); check('hinta tyhjennetty → ohje palaa', hints(pg) == [HINT], hints(pg))
        price.fill('0'); check('hinta 0 → ohje, ei "-100%"', hints(pg) == [HINT] and pg.locator('.discount-badge').count() == 0, hints(pg))
        pg.locator('button:has-text("+ Lisää tuoterivi")').click(); pg.wait_for_timeout(200)
        check('uudelleenpiirto: ohje säilyy, uudella tyhjällä rivillä ei ohjetta', hints(pg) == [HINT], hints(pg))
        check('ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('haku ja rivi', t_haku)

    def t_ladattu():
        for tag, vp in VIEWS:
            pg = new(MY([row(1, 'Lista', 3, 'kpl', '', productId='p2', basePrice=None), row(2, 'Ruuvi', 2, 'kpl', 2.5, productId='p1'), row(3, 'Vapaa rivi', 1, 'kpl', '')]), vp)
            pg.wait_for_timeout(2600)
            check(f'ladattu ostos {tag}: ohje vain tuoterivillä ilman hintaa', hints(pg) == [HINT], hints(pg))
            check(f'ladattu ostos {tag}: ei autosavea', W(pg) == [], W(pg))
            # koko sivu vierii vaakaan jo ennestään 390 px:llä (yläpalkin napit) → tarkistetaan rivit ja kortit
            check(f'{tag}: ohje ja rivit eivät ylitä ruutua', pg.evaluate("[...document.querySelectorAll('.price-missing, .product-card, .product-card *')].every(e => !e.offsetParent || e.getBoundingClientRect().right <= innerWidth)"))
            pg.locator('.price-missing:visible').first.scroll_into_view_if_needed()
            pg.screenshot(path=str(OUT / f'myymala_rivi_{tag}.png'))
            if tag == 'mob':
                pg.locator('[id^="pricecard-1-1"]').fill('4')
                check('mobiilikortti: hinta annettu → ohje katoaa', hints(pg) == [], hints(pg))
            check(f'{tag}: ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('ladattu ostos + mobiili', t_ladattu)

    def t_print():
        rows = [row(1, '<img src=x onerror=window.__xss=1>', 3, 'kpl', '', productId='p2'), row(2, 'Kuva', 2, 'kpl', 0, desc='Kuvausrivi nolla'),
                row(3, 'Ruuvi', 2, 'kpl', 2.5), row(4, 'EI MÄÄRÄÄ', 0, 'kpl', ''), row(5, 'PIILOTETTU', 1, 'kpl', '', hidden=True), row(6, '', 2, 'kpl', '')]
        passive = [{'id': 2, 'name': 'Pois', 'active': False, 'rows': [row(7, 'PASSIIVINEN', 1, 'kpl', '')]}]
        for tag, vp in VIEWS:
            pg = new(MY(rows, extra=passive), vp); pg.click('#printQuoteBtn'); pg.wait_for_timeout(200)
            check(f'{tag}: modaali "2 rivillä ei ole hintaa"', modal(pg).count() == 1 and pg.inner_text('.modal-overlay.open h2') == '2 rivillä ei ole hintaa')
            items = pg.locator('.modal-overlay.open li').all_inner_texts()
            check(f'{tag}: rivien nimet tekstinä; määrätön, piilotettu, tyhjä ja passiivinen pois', items == ['<img src=x onerror=window.__xss=1>', 'Kuvausrivi nolla'] and not pg.evaluate('!!window.__xss'), items)
            check(f'{tag}: ikkunaa ei avattu eikä tallennettu vielä', opens(pg) == [] and W(pg) == [], (opens(pg), W(pg)))
            check(f'{tag}: fokus "Palaa korjaamaan", role=dialog aria-modal', pg.evaluate('document.activeElement.textContent') == 'Palaa korjaamaan' and pg.locator('.modal-overlay.open [role=dialog][aria-modal=true]').count() == 1)
            check(f'{tag}: modaali mahtuu ruudulle', modal_fits(pg)); pg.screenshot(path=str(OUT / f'myymala_kysymys_{tag}.png'))
            pg.click('text=Palaa korjaamaan'); pg.wait_for_timeout(200)
            check(f'{tag}: palaa → ei tulostusta, fokus puuttuvassa hintakentässä', modal(pg).count() == 0 and opens(pg) == [] and W(pg) == [] and pg.evaluate('document.activeElement.id').startswith('price' if tag == 'pc' else 'pricecard'), pg.evaluate('document.activeElement.id'))
            pg.click('#printQuoteBtn'); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
            check(f'{tag}: Esc sulkee, ei tulostusta', modal(pg).count() == 0 and opens(pg) == [])
            pg.click('#printQuoteBtn'); pg.mouse.click(5, 5); pg.wait_for_timeout(200)
            check(f'{tag}: taustan klikkaus sulkee, ei tulostusta', modal(pg).count() == 0 and opens(pg) == [])
            pg.click('#printQuoteBtn'); pg.click('text=Tulosta silti'); pg.wait_for_timeout(600)
            o = opens(pg)
            check(f'{tag}: "Tulosta silti" → yksi ikkuna klikkauksessa, tallennus ja kuitti', len(o) == 1 and o[0]['gesture'] and o[0]['url'] == 'print_quote.html?id=q1&prices=1&tpl=0' and len(W(pg)) == 1, (o, len(W(pg))))
            check(f'{tag}: hintaa ei keksitty tallennukseen', W(pg) and json.loads(W(pg)[0]['b']['sections_json'])[0]['rows'][0]['price'] == '')
            check(f'{tag}: ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('kysymys ennen tulostusta', t_print)

    def t_muut():
        pg = new(MY([row(i, f'Rivi {i}', 1, 'kpl', '') for i in range(1, 9)], requires_invoice=True)); pg.click('#printQuoteBtn'); pg.wait_for_timeout(200)
        items = pg.locator('.modal-overlay.open li').all_inner_texts()
        check('tilausvahvistus kysyy myös; enintään 5 nimeä + "…ja 3 muuta"', pg.inner_text('.modal-overlay.open h2') == '8 rivillä ei ole hintaa' and items == [f'Rivi {i}' for i in range(1, 6)] + ['…ja 3 muuta'], items)
        pg.mock.fail = (500, {'message': 'x'}); pg.click('text=Tulosta silti'); pg.wait_for_timeout(600)
        check('tallennus epäonnistuu → ikkuna suljetaan + suomenkielinen ilmoitus', opens(pg) and opens(pg)[0]['closed'] and pg.dlg[-1:] == ['Ei tulostettu, koska tallennus epäonnistui.'], (opens(pg), pg.dlg))
        pg._ctx.close()
        pg = new(MY([row(1, 'Ruuvi', 2, 'kpl', 2.5), row(2, 'Määrätön', '', 'kpl', '')], discount_percent=100)); pg.click('#printQuoteBtn'); pg.wait_for_timeout(600)
        check('hinta > 0 (myös alennus 100 %) → ei kysymystä, tulostus suoraan', modal(pg).count() == 0 and len(opens(pg)) == 1 and opens(pg)[0]['url'].startswith('print_quote.html'), opens(pg))
        check('ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('rajat ja virhepolku', t_muut)
    b.close()
done()
