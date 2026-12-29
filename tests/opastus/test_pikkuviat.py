# 29.12.2026: myymäläostos aukeaa myymälään, "tänään" ja eräpäivä paikallisena päivänä, supabase-js lukittu versio. Mock, ei oikeaa kantaa.
# Ajo repon juuresta: python3 tests/opastus/test_pikkuviat.py    (negatiivinen kontrolli: ORDERS_ROOT=<vanha orders>)
import json, re
from playwright.sync_api import sync_playwright
from yhteinen import *
from fixtures import quote, row
from mock_rest import Mock
MOCK = (HERE / 'mock-js.js').read_text()
AUTH = "window._authReady = Promise.resolve(); window._currentUser = {id:'u1'}; window._supabaseClient = window.supabase.createClient();"
b = None
def js(page, db, now):
    ctx = b.new_context(viewport=VIEWS[0][1], timezone_id='Europe/Helsinki'); ctx.set_default_timeout(4000); pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e))); pg.on('dialog', lambda d: d.accept()); pg.clock.set_fixed_time(now)
    def route(r):
        u = r.request.url.split('?')[0]
        if 'supabase-js' in u: return r.fulfill(body=MOCK, content_type='application/javascript')
        if u.endswith('auth-guard.js'): return r.fulfill(body=AUTH, content_type='application/javascript')
        if u.startswith('http://t.local/orders/') and (ROOT / u.split('/orders/')[1]).is_file():
            f = ROOT / u.split('/orders/')[1]; return r.fulfill(body=f.read_bytes(), content_type={'.js': 'application/javascript', '.svg': 'image/svg+xml'}.get(f.suffix, 'text/html; charset=utf-8'))
        return r.fulfill(body='', content_type='text/css' if 'css' in r.request.url else 'application/javascript')
    ctx.route('**/*', route); pg.add_init_script(f'window.__DB = {json.dumps(db)};'); pg._ctx = ctx
    pg.goto('http://t.local/orders/' + page); pg.wait_for_timeout(500); return pg
def rest(page, db, now=None, spy=False):
    ctx = b.new_context(viewport=VIEWS[0][1], timezone_id='Europe/Helsinki'); ctx.set_default_timeout(4000); pg = ctx.new_page(); m = Mock(ROOT, db); ctx.route('**/*', m.route); pg.errs = []; pg.mock = m; pg._ctx = ctx
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.add_init_script("window._supabaseClient = { auth: { getSession: async () => ({ data: { session: null } }) } };")
    if now: pg.clock.set_fixed_time(now)
    if spy: pg.add_init_script(OPEN_SPY)
    pg.goto('http://t.local/orders/' + page); pg.wait_for_timeout(500); return pg
YO = '2027-01-05T00:30:00+02:00'   # puoli yksi yöllä: UTC-päivä on vielä 4.1.
def Q(i, **k): return quote(**dict(dict(id=i, quote_number='2026-' + i, customer_id='c1', deleted_at=None, customers={'name': 'Testi Oy'}), **k))
with sync_playwright() as p:
    b = p.chromium.launch()
    CASES = (('valmis myymäläostos', dict(sale_type='myymala', status='COMPLETED'), 'myymala.html'), ('arkistoitu myymäläostos (myymälä palauttaisi sen valmiiksi)', dict(sale_type='myymala', status='ARCHIVED'), 'tarjous.html'),
             ('valmis tarjous', dict(sale_type='tarjous', status='COMPLETED'), 'tarjous.html'), ('vanha rivi ilman tyyppiä', dict(sale_type=None, status='COMPLETED'), 'tarjous.html'))
    def linkit():
        for nimi, kw, dest in CASES:
            pg = rest('tarjoukset.html', {'quotes': [Q('7', **kw)]}); pg.evaluate("avaaQuote('7')"); pg.wait_for_timeout(300)
            check(f'tarjouslista: {nimi} → {dest}', f'/{dest}?id=7' in pg.url, pg.url); pg._ctx.close()
            pg = rest('asiakkaat.html', {'quotes': [Q('7', **kw)], 'customers': [{'id': 'c1', 'name': 'Testi Oy'}]}, spy=True); pg.evaluate("loadOrders('c1')"); pg.wait_for_timeout(200); pg.click('#orderList .order-row .order-kohde', force=True) if pg.is_visible('#orderList .order-row') else pg.evaluate("document.querySelector('#orderList .order-row').click()")
            check(f'asiakkaan historia: {nimi} → {dest}', [o['url'] for o in pg.evaluate('__opens')] == [f'{dest}?id=7'] and not pg.errs, [pg.evaluate('__opens'), pg.errs]); pg._ctx.close()
        for st, dest in (('myymala', 'myymala.html'), ('tarjous', 'tarjous.html')):
            pg = js('laskutus.html', {'quotes': [{'id': 'q1', 'quote_number': '2026-1', 'total_gross': 100, 'status': 'COMPLETED', 'sale_type': st, 'requires_invoice': True, 'customers': {'name': 'T'}}], 'invoice_items': []}, YO)
            pg.evaluate("openDetail('q1')"); check(f'laskutus: {st} → {dest}', pg.get_attribute('#detailLink', 'href') == f'{dest}?id=q1', pg.get_attribute('#detailLink', 'href')); pg._ctx.close()
    run('linkit', linkit)
    def ostos():   # listalta avattu ostos ei saa muuttua pelkästä avaamisesta
        secs = [{'id': 1, 'name': 'Myymälämyynti', 'active': True, 'rows': [row(1, 'Ruuvi', 4, 'kpl', 2.5)]}]
        q = Q('7', sale_type='myymala', status='COMPLETED', sections_json=json.dumps(secs), total_net=10, total_vat=2.55, total_gross=12.55, footer_text=None); ennen = dict(q)
        pg = rest('myymala.html?id=7', {'quotes': [q], 'customers': [{'id': 'c1', 'name': 'Testi Oy', 'is_active': True}]}); pg.wait_for_timeout(2500)
        nyt = pg.mock.db['quotes'][0]; K = ('customer_id', 'quote_number', 'status', 'sale_type', 'total_net', 'total_vat', 'total_gross', 'discount_amount', 'extra_discount_percent')
        check('myymälä: ostos aukeaa, summat ja asiakas säilyvät', 'Ruuvi' in pg.evaluate("[...document.querySelectorAll('input,textarea')].map(e => e.value).join('|')") and all(nyt.get(k) == ennen.get(k) for k in K) and len(pg.mock.db['quotes']) == 1 and not pg.errs, [{k: (ennen.get(k), nyt.get(k)) for k in K if ennen.get(k) != nyt.get(k)}, pg.errs]); pg._ctx.close()
    run('ostos', ostos)
    def paivat():
        inv = lambda d: {'quotes': [], 'order_milestones': [], 'forest_spots': [], 'todos': [], 'invoice_items': [{'id': 'i1', 'name': 'Erä', 'amount': 100, 'due_date': d, 'status': 'lahetetty', 'quote_id': 'q1', 'quotes': {'quote_number': '1', 'customers': {'name': 'T'}, 'deleted_at': None}}]}
        for d, late in (('2027-01-04', True), ('2027-01-05', False)):
            pg = js('kalenteri.html', inv(d), YO); e = pg.query_selector('.event-invoice')
            check(f'kalenteri klo 0.30: eräpäivä {d} {"erääntynyt" if late else "ei erääntynyt"}', e and ('overdue' in e.get_attribute('class')) == late and not pg.errs, [e and e.get_attribute('class'), pg.errs]); pg._ctx.close()
        for page in ('tarjous.html', 'myymala.html'):
            pg = rest(page, {}, YO); check(f'{page} klo 0.30: uuden päivä on tänään', pg.input_value('#quoteDate') == '2027-01-05', pg.input_value('#quoteDate'))
            if page == 'tarjous.html': check('tarjous: voimassa 14 pv', pg.input_value('#quoteValid') == '2027-01-19', pg.input_value('#quoteValid'))
            pg._ctx.close()
        db = {'quotes': [{'id': 'q1', 'quote_number': '1', 'total_gross': 1000, 'status': 'ORDERED', 'customers': {'name': 'T'}}], 'invoice_items': [{'id': 'i1', 'quote_id': 'q1', 'name': 'Erä', 'percent': 100, 'amount': 1000, 'status': 'odottaa', 'sort_order': 1}]}
        for now, sent, due, sel in ((YO, '2027-01-05', '2027-01-12', 'yöllä'), ('2027-03-25T12:00:00+02:00', '2027-03-25', '2027-04-01', 'kesäaikaan siirryttäessä'), ('2026-10-22T12:00:00+03:00', '2026-10-22', '2026-10-29', 'talviaikaan siirryttäessä')):
            for call, mika in ((f"activeQuoteId='q1'; activeSentItemId='i1'; document.getElementById('sentDate').value='{sent}'; saveSent()", 'yksi erä'), ("activeQuoteId='q1'; markAllSent()", 'kaikki erät')):
                pg = js('laskutus.html', db, now); pg.evaluate(call); pg.wait_for_timeout(300); u = [x['body'] for x in pg.evaluate('__LOG') if x['t'] == 'invoice_items' and x['op'] == 'update']
                check(f'laskutus {sel}, {mika}: lähetetty {sent}, eräpäivä {due}', u and u[0]['sent_date'] == sent and u[0]['due_date'] == due, u); pg._ctx.close()
        pg = js('todo.html', {'todos': [{'id': 't1', 'title': 'Eilinen', 'due_date': '2027-01-04', 'priority': 'normal', 'is_shared': True, 'is_done': False, 'user_id': 'u1'}], 'checklists': []}, YO); eil = pg.inner_html('#listYhteiset')
        pg.evaluate("todos[0].due_date = '2027-01-05'; renderAll()"); check('todo klo 0.30: eilinen näkyy myöhässä, tämä päivä ei', eil.replace('4.1', 'X') != pg.inner_html('#listYhteiset').replace('5.1', 'X') and not pg.errs, [eil[:300], pg.errs]); pg._ctx.close()
    run('päivät', paivat)
    def kirjasto():
        v = {f.name: re.findall(r'@supabase/supabase-js@([^"/]+)', f.read_text(encoding='utf-8')) for f in ROOT.glob('*.html')}; v = {k: x for k, x in v.items() if x}
        check('supabase-js: sama tarkka versio joka sivulla', len(v) >= 18 and len({y for x in v.values() for y in x}) == 1 and re.fullmatch(r'\d+\.\d+\.\d+', next(iter(v.values()))[0]), v)
    run('kirjasto', kirjasto); b.close()
done()
