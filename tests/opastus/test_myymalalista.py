# tarjoukset.html: Myymälä-välilehti (29.12.2026). Kassaan maksetut myymäläostokset pois Valmis-listalta. REST-mock, ei oikeaa kantaa.
# Ajo repon juuresta: python3 tests/opastus/test_myymalalista.py    (negatiivinen kontrolli: ORDERS_ROOT=<vanha orders>)
from playwright.sync_api import sync_playwright
from yhteinen import *
from fixtures import quote
from mock_rest import Mock
def Q(i, nimi, **k): return quote(**dict(dict(id=str(i), quote_number=f'2026-{i}', customers={'name': nimi}, delivery_week=None, created_at=f'2026-12-{i - 90:02d}T10:00:00+00:00'), **k))
SHOP = dict(sale_type='myymala', status='COMPLETED', delivery_type=None)
DB = lambda: {'quotes': [
    Q(101, 'Kassa Eka', **SHOP, total_gross=12.5), Q(102, 'Kassa Toka', **SHOP, total_gross=99), Q(103, 'Lasku Oy', **SHOP, total_gross=300, requires_invoice=True),
    Q(104, 'Valmis Tarjous', status='COMPLETED', total_gross=5000), Q(105, 'Vanha Rivi', status='COMPLETED', sale_type=None),
    Q(106, 'Arkistoitu Kassa', **{**SHOP, 'status': 'ARCHIVED'}), Q(107, 'Aktiivinen', status='ORDERED'), Q(108, 'Malli', sale_type='myymala', status='COMPLETED', is_template=True, template_name='Myymälämalli')]}
KASSA = ['Kassa Toka', 'Kassa Eka']; LASKU = 'Lasku Oy'
with sync_playwright() as p:
    b = p.chromium.launch()
    def sivu(vp, db=None, page='tarjoukset.html'):
        ctx = b.new_context(viewport=vp, timezone_id='Europe/Helsinki'); ctx.set_default_timeout(4000); pg = ctx.new_page(); m = Mock(ROOT, DB() if db is None else db); ctx.route('**/*', m.route)
        pg.errs = []; pg.dlg = []; pg.mock = m; pg._ctx = ctx; pg.on('pageerror', lambda e: pg.errs.append(str(e))); pg.on('dialog', lambda d: (pg.dlg.append(d.message), d.accept()))
        pg.add_init_script("window._supabaseClient = { auth: { getSession: async () => ({ data: { session: null } }) } };")
        pg.goto('http://t.local/orders/' + page); pg.wait_for_timeout(400); return pg
    def t(tag, vp):
        mob = tag == 'mob'; pg = sivu(vp); n = lambda i: pg.inner_text('#cnt-' + i).strip()
        nimet = lambda: [x.strip() for x in (pg.locator('.quote-card-name') if mob else pg.locator('#quotesBody tr td:nth-child(2)')).all_inner_texts()]
        lista = lambda: pg.inner_text('#quoteCardList' if mob else '#quotesBody')
        check(f'{tag}: aloitus Tarjoukset / Aktiiviset ennallaan', nimet() == ['Aktiivinen'] and n('all') == '1' and 'active' in pg.get_attribute('#tab-quotes', 'class'), nimet())
        check(f'{tag}: laskurit: Valmis 3, Myymälä 3, Arkisto 1, Mallit 1', [n(i) for i in ('completed', 'shop', 'archived', 'template')] == ['3', '3', '1', '1'], [n(i) for i in ('completed', 'shop', 'archived', 'template')])
        pg.click('#card-completed'); check(f'{tag}: Valmis: tarjoukset, vanha rivi ilman tyyppiä ja laskutettava, ei kassamyyntejä', nimet() == ['Vanha Rivi', 'Valmis Tarjous', LASKU], nimet())
        check(f'{tag}: Valmis-listalla ei maksutietoa', 'Maksettu' not in lista() and 'Laskutetaan' not in lista(), lista())
        pg.click('#card-archived'); check(f'{tag}: arkistoitu ostos pysyy Arkistossa', nimet() == ['Arkistoitu Kassa'], nimet())
        pg.fill('#searchInput', 'arkisto')
        pg.click('#tab-shop'); check(f'{tag}: Myymälä: kaikki kolme ostosta, tarjousten haku ei rajaa', nimet() == [LASKU] + KASSA, nimet())
        check(f'{tag}: vain Myymälä-välilehti korostettu', [pg.evaluate(f"document.getElementById('tab-{x}').classList.contains('active')") for x in ('quotes', 'shop', 'templates')] == [False, True, False])
        check(f'{tag}: Maksettu ja Laskutetaan', lista().count('Maksettu') == 2 and lista().count('Laskutetaan') == 1, lista())
        check(f'{tag}: tarjousten laatikot ja suodattimet piilossa', not pg.is_visible('.summary-row') and not pg.is_visible('#searchInput') and pg.is_visible('#shopSearch'))
        check(f'{tag}: sivu ei ole ruutua leveämpi', pg.evaluate('document.documentElement.scrollWidth') <= vp['width'], pg.evaluate('document.documentElement.scrollWidth'))
        check(f'{tag}: välilehdet mahtuvat ruudulle', pg.evaluate("Math.max(...[...document.querySelectorAll('.tab-btn')].map(e => e.getBoundingClientRect().right))") <= vp['width'])
        if not mob:
            otsikot = [x.strip(' ↓↑').lower() for x in pg.evaluate("[...document.querySelectorAll('thead th')].filter(e => e.offsetParent).map(e => e.innerText)")]
            check('pc: sarakkeet', otsikot == ['kuittinro', 'asiakas', 'päivämäärä', 'summa €', 'maksu', 'status', ''], otsikot)
            check('pc: solut otsikoiden kohdalla', pg.evaluate("""() => { const v = r => [...r.cells].filter(c => c.offsetParent).map(c => Math.round(c.getBoundingClientRect().left)); const h = v(document.querySelector('thead tr')); return [...document.querySelectorAll('#quotesBody tr')].every(r => { const c = v(r); return c.length === h.length && c.slice(0, 6).every((x, i) => x === h[i]); }); }"""))
            check('pc: määrä alla', pg.inner_text('#footerCount') == '3 ostosta', pg.inner_text('#footerCount'))
            pg.click('#th-total_gross'); check('pc: järjestys summan mukaan', nimet() == ['Kassa Eka', 'Kassa Toka', LASKU], nimet()); pg.click('#th-created_at')
        pg.screenshot(path=str(OUT / f'myymalalista_{tag}.png'))
        pg.fill('#shopSearch', 'toka'); check(f'{tag}: haku asiakkaalla', nimet() == ['Kassa Toka'], nimet())
        pg.fill('#shopSearch', '2026-103'); check(f'{tag}: haku kuittinumerolla', nimet() == [LASKU], nimet())
        pg.fill('#shopSearch', 'xyz'); check(f'{tag}: tyhjä haku kertoo asian', 'Ei myymäläostoksia tällä haulla' in lista(), lista()); pg.fill('#shopSearch', '')
        pg.click('#tab-templates'); check(f'{tag}: Mallipohjat: ei ostoksia eikä tarjouksia mallien alla', pg.is_visible('#templatesGrid') and not pg.is_visible('#quoteCardList') and not pg.is_visible('#quotesTableWrap') and not pg.is_visible('#shopSearch'))
        pg.fill('#searchInput', '') if pg.is_visible('#searchInput') else pg.evaluate("document.getElementById('searchInput').value = ''")
        pg.click('#tab-quotes'); check(f'{tag}: takaisin Tarjouksiin: sama suodatin ja sarakkeet', nimet() == ['Arkistoitu Kassa'] and pg.inner_text('#thNroText').lower() == 'tarjousnro' if not mob else nimet() == ['Arkistoitu Kassa'], nimet())
        if not mob:
            pg.click('#tab-shop'); pg.locator('#quotesBody tr', has_text='Kassa Eka').locator('.badge-completed').click(); pg.locator('.status-menu.open .status-item', has_text='Arkisto').click(); pg.wait_for_timeout(300)
            check('pc: ostoksen arkistointi: pois Myymälästä, Arkistoon, laskurit mukana', 'Kassa Eka' not in nimet() and [n('shop'), n('archived')] == ['2', '2'] and pg.mock.log[-1]['b'] == {'is_template': False, 'status': 'ARCHIVED'}, [nimet(), n('shop'), n('archived'), pg.mock.log])
        else: pg.click('#tab-shop')
        (pg.locator('.quote-card', has_text='Kassa Toka') if mob else pg.locator('#quotesBody tr td', has_text='Kassa Toka')).click(); pg.wait_for_timeout(300)
        check(f'{tag}: ostos aukeaa myymälään', '/myymala.html?id=102' in pg.url and not pg.errs and not pg.dlg, [pg.url, pg.errs, pg.dlg]); pg._ctx.close()
        pg = sivu(vp, {'quotes': [Q(107, 'Aktiivinen', status='ORDERED')]}); pg.click('#tab-shop')
        check(f'{tag}: ei ostoksia: teksti, eivätkä tarjoukset jää näkyviin', 'Ei myymäläostoksia vielä' in lista() and 'Aktiivinen' not in lista(), lista()); pg._ctx.close()
        pg = sivu(vp, page='tarjoukset.html?tila=completed'); check(f'{tag}: etusivun linkki ?tila=completed: 3 riviä kuten luku', len(nimet()) == 3 and n('completed') == '3', nimet()); pg._ctx.close()
    for tag, vp in VIEWS: run(tag, lambda: t(tag, vp))
    def virhe():
        ctx = b.new_context(viewport=VIEWS[0][1]); ctx.set_default_timeout(4000); pg = ctx.new_page(); m = Mock(ROOT, DB())
        ctx.route('**/*', lambda r: r.fulfill(status=500, body='{"message":"boom"}', content_type='application/json') if '/rest/v1/' in r.request.url else m.route(r))
        pg.add_init_script("window._supabaseClient = { auth: { getSession: async () => ({ data: { session: null } }) } };")
        pg.goto('http://t.local/orders/tarjoukset.html'); pg.wait_for_timeout(400); pg.click('#tab-shop'); pg.wait_for_timeout(100); x = pg.inner_text('body')
        check('latausvirhe: Myymälä ei väitä, ettei ostoksia ole', 'ei saatu ladattua' in x and 'Ei myymäläostoksia' not in x, x[:400]); ctx.close()
    run('virhe', virhe); b.close()
done()
