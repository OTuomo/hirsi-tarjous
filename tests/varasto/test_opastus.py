# varasto.html:n opastustestit (29.12.2026): poisto, samankaltaiset, kate, yksikkö/arvo, paikan vahvistus, ilmoitukset, "ei vielä laskettu".
# Ajo repon juuresta:  python3 tests/varasto/test_opastus.py   (ORDERS_ROOT=<vanha orders-kansio> = negatiivinen kontrolli)
import os, sys, pathlib, datetime
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders')
OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
MOCK = (HERE / 'mock-supabase.js').read_text(encoding='utf-8')
TD = datetime.date.today().isoformat()
results = []
def check(name, cond, info=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else '  ← ' + str(info)[:400]))

def route(r):
    url = r.request.url
    if 'supabase-js' in url: return r.fulfill(body=MOCK, content_type='application/javascript')
    if url.endswith('auth-guard.js'): return r.fulfill(body='window._authReady=Promise.resolve();', content_type='application/javascript')
    if 'fonts.googleapis' in url or 'fonts.gstatic' in url: return r.fulfill(body='', content_type='text/css')
    if url.startswith('http://t.local/orders/'):
        f = ROOT / url.split('/orders/')[1].split('?')[0]
        if f.exists(): return r.fulfill(body=f.read_bytes(), content_type={'.html': 'text/html', '.js': 'application/javascript'}.get(f.suffix, 'image/svg+xml'))
    return r.abort()

# Lisärivit mock-kantaan: tiivistenauha (jm), aktiivinen ja "vain varasto" -tuotteet, joita ei ole laskettu
SEED = r'''window.__SEED = (DB) => {
  const P = (n) => 'aaaaaaaa-0000-4000-8000-0000000000' + n, I = (n) => 'bbbbbbbb-0000-4000-8000-0000000000' + n;
  const prod = (n, code, name, unit, extra) => DB.products.push(Object.assign({ id: P(n), code, name, unit, category: 'Pienrauta', active: true, status: 'stock_only', pricing_model: 'simple', supplier_code: null, barcode: null, vat_percent: 25.5, ostohinta: null, kate_percent: 0, kpl: 1 }, extra || {}));
  const item = (n, name, unit) => DB.stock_items.push({ id: I(n), name, kind: 'piece', unit, product_id: P(n), category: 'Pienrauta', active: true, width_mm: null, thickness_mm: null, unit_cost: null, supplier_code: null });
  prod('11', '5101', 'Tiivistenauha 3x8mm 150 m/rll', 'jm', { ostohinta: 0.19, supplier_code: 'TN 3815' }); item('11', 'Tiivistenauha 3x8mm 150 m/rll', 'jm');
  prod('12', '5102', 'Kiukaan asennusalusta Narvi', 'kpl', { status: 'active' }); item('12', 'Kiukaan asennusalusta Narvi', 'kpl');
  prod('13', '5103', 'Piilotettu koukku', 'kpl', { status: 'hidden', active: false }); item('13', 'Piilotettu koukku', 'kpl');
  prod('14', '5104', 'Nollasaldo naula', 'kpl'); item('14', 'Nollasaldo naula', 'kpl'); DB.stock_zero = [{ item_id: I('14'), qty: 0 }];
};'''

def new(b, width=1280, tab='inv', seed=True, pre=''):
    c = b.new_context(viewport={'width': width, 'height': 900}); q = c.new_page(); q.set_default_timeout(3000); q.route('**/*', route)
    e = []; q.on('pageerror', lambda x: e.append(str(x))); q.on('dialog', lambda d: (e.append('selaimen dialogi: ' + d.message), d.dismiss()))
    q.add_init_script((SEED if seed else '') + pre)
    q.goto('http://t.local/orders/varasto.html'); q.wait_for_timeout(500)
    q.evaluate("(t) => setTab(t)", tab); q.wait_for_timeout(200)
    return q, e

def log(q, n0=0): return q.evaluate('window.__LOG')[n0:]
def n(q): return len(q.evaluate('window.__LOG'))
def writes(q, n0): return [x for x in log(q, n0) if x.get('rpc') or x.get('op') in ('insert', 'update', 'delete')]
def txt(q, sel): return q.inner_text(sel).replace('\xa0', ' ') if q.query_selector(sel) else ''
def btn(q, name, scope='.dialog'): return q.locator(scope).get_by_role('button', name=name, exact=True)
def shot(q, name): q.screenshot(path=str(OUT / name))
def noscroll(q): return q.evaluate("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.dialog')].every(d => d.scrollWidth <= d.clientWidth + 1)")
def I(x): return 'bbbbbbbb-0000-4000-8000-0000000000' + x
def P(x): return 'aaaaaaaa-0000-4000-8000-0000000000' + x

def t_retire(b):
    q, e = new(b, tab='items')
    retire = lambda i: (q.evaluate("(i) => retireItem(itemById(i))", i), q.wait_for_timeout(150))
    retire(I('01'))
    d = txt(q, '.dialog')
    check('B1 ikkuna: saldo, historia, napit', 'saldoa 15 kpl' in d and 'Kirjaushistoria säilyy' in d and btn(q, 'Poista varastosta').count() == 1 and btn(q, 'Peruuta').count() == 1, d)
    check('B1 aktiivinen tuote: ruutu pois päältä + selite, fokus Peruuta', q.query_selector('#rtHide') and not q.is_checked('#rtHide') and 'Tuote on käytössä tarjouksissa.' in d and q.evaluate("document.activeElement.textContent") == 'Peruuta', d)
    n0 = n(q); q.keyboard.press('Escape'); check('B1 Esc peruu ilman kirjoituksia', not q.query_selector('.dialog') and not writes(q, n0))
    retire(I('01')); n0 = n(q); btn(q, 'Peruuta').click(); check('B1 Peruuta ei kirjoita', not writes(q, n0) and not q.query_selector('.dialog'))
    retire(I('11')); check('B1 vain varasto -tuote: ruutu päällä', q.is_checked('#rtHide') and 'käytössä tarjouksissa' not in txt(q, '.dialog'))
    shot(q, 'poisto.png'); n0 = n(q)
    q.evaluate("() => { const x = [...document.querySelectorAll('.dialog button')].find(y => y.textContent === 'Poista varastosta'); x.click(); x.click(); }"); q.wait_for_timeout(500)
    w = writes(q, n0)
    check('B1 järjestys: (ei saldoa) nimike pois → tuote piiloon, kerran', [(x.get('table'), x.get('op'), x['payload']) for x in w] == [('stock_items', 'update', {'active': False}), ('products', 'update', {'status': 'hidden', 'active': False})], w)
    check('B1 ilmoitus piilotuksesta', 'piilotettu hinnastosta' in txt(q, '#toast'), txt(q, '#toast'))
    n0 = n(q); q.evaluate("(i) => setItemActive(itemById(i), true)", I('11')); q.wait_for_timeout(300)
    check('B1 takaisin käyttöön: tuote yhä piilotettu -ilmoitus', 'Tuote on yhä piilotettu hinnastossa.' in txt(q, '#toast') and not [x for x in writes(q, n0) if x.get('table') == 'products'], txt(q, '#toast'))
    retire(I('11')); check('B1 jo piilotettu tuote: ei ruutua', q.query_selector('#rtHide') is None and q.query_selector('.dialog') is not None); btn(q, 'Peruuta').click()
    retire(I('01')); n0 = n(q); btn(q, 'Poista varastosta').click(); q.wait_for_timeout(500); w = writes(q, n0)
    check('B1 saldo: kirjaus ensin, ruutu pois → ei hinnastokirjoitusta', [x.get('table') for x in w] == ['stock_movements', 'stock_items'] and sum(r['qty'] for r in w[0]['payload']) == -15, w)
    q.context.close()
    for mode in ['error', 'empty']:
        q, e = new(b, tab='items'); q.evaluate("(m) => window.__FAIL = { 'products.update': m }", mode)
        q.evaluate("(i) => retireItem(itemById(i))", I('11')); q.wait_for_timeout(150); btn(q, 'Poista varastosta').click(); q.wait_for_timeout(500)
        check('B1 vain piilotus epäonnistuu (' + mode + ') → selkeä viesti', 'Nimike poistettiin varastosta, mutta piilotus hinnastosta ei onnistunut. Piilota se hinnastossa.' in txt(q, '#toast') and q.evaluate("(i) => itemById(i).active", I('11')) is False, txt(q, '#toast'))
        q.context.close()
    q, e = new(b, tab='items'); q.evaluate("window.__FAIL = { 'products.select': 'error' }")
    q.evaluate("(i) => retireItem(itemById(i))", I('11')); q.wait_for_timeout(150)
    check('B1 tilan haku epäonnistuu: ei ruutua, ohje', q.query_selector('#rtHide') is None and 'Hinnaston tilaa ei saatu haettua.' in txt(q, '.dialog'), txt(q, '.dialog'))
    q.evaluate("window.__FAIL = { 'stock_movements.insert': 'error' }"); btn(q, 'Peruuta').click()
    q.evaluate("(i) => retireItem(itemById(i))", I('01')); q.wait_for_timeout(150); n0 = n(q); btn(q, 'Poista varastosta').click(); q.wait_for_timeout(300)
    check('B1 saldon kirjaus epäonnistuu → nimikettä ei poisteta', [x.get('table') for x in writes(q, n0)] == ['stock_movements'] and q.evaluate("(i) => itemById(i).active", I('01')), writes(q, n0))
    check('B1 ei JS-virheitä', not e, e); q.context.close()
    q, e = new(b, width=390, tab='items'); q.evaluate("(i) => retireItem(itemById(i))", I('12')); q.wait_for_timeout(150); shot(q, 'm_poisto.png'); check('B1 mobiili: ei vaakavieritystä', noscroll(q)); q.context.close()

def t_similar(b):
    q, e = new(b)
    sim = lambda a, c: q.evaluate("([a, c]) => similarEntries(a, '', [{ name: c }]).length", [a, c])
    hit = [('Tiiviste 3x8mm', 'Tiivistenauha 3x8'), ('Tiivistenauha 3x8mm 150m/rll', 'Tiivistenauha 3x8'), ('Paisuva saumanauha', 'Paisuvasaumanauha 10 m/rll'),
           ('Kojerasia D=70mm', 'Kojerasia D=70 mm'), ('Kiukaan asennusalusta', 'Kiukaan asennusalusta Narvi')]
    miss = [('Tasoittajasivellin 20mm', 'Tasoittajasivellin 30mm'), ('Säleikkö 125mm, valkoinen', 'Säleikkö 125mm, musta'),
            ('Maalarinteippi 75mm x 50m', 'Maalarinteippi, krepattu 50mm x 50m'), ('Yleisruuvi Uppo, Osakierre 4x30', 'Yleisruuvi Uppo, Osakierre 4x40')]
    for a, c in hit:
        check('B2 osuu: %s ↔ %s' % (a, c), sim(a, c) == 1 and sim(c, a) == 1)
    for a, c in miss:
        check('B2 ei osu: %s ↔ %s' % (a, c), sim(a, c) == 0 and sim(c, a) == 0)
    r = q.evaluate("similarEntries('Kojerasia', 'ab 12 34', [{ name: 'Kojerasia' }, { name: 'Muu', sup: 'AB1234' }]).map(x => [x.e.name, x.bySup])")
    check('B2 sama toimittajan numero ensin', r == [['Muu', True], ['Kojerasia', False]], r)
    check('B2 lyhyt numero / lyhyet sanat eivät osu', q.evaluate("similarEntries('abc', '123', [{ name: 'abc', sup: '123' }]).length") == 0)
    check('B2 max 5', q.evaluate("similarEntries('Kojerasia', '', Array(9).fill({ name: 'Kojerasia' })).length") == 5)
    q.evaluate("openInvNewItem('Tiiviste 3x8mm')"); 
    d = txt(q, '#nnSim')
    check('B2 heti avattaessa esitäytetyllä nimellä', 'Onko se jokin näistä?' in d and 'Tiivistenauha 3x8mm 150 m/rll' in d and '5101' in d and 'saldo 0 jm' in d, d)
    q.fill('#nnName', 'jotain aivan muuta'); q.wait_for_timeout(350); check('B2 päivittyy kirjoittaessa (piiloon)', not q.is_visible('#nnSim'))
    q.fill('#nnSup', 'tn3815'); q.wait_for_timeout(350); check('B2 toimittajan numero osuu', 'sama toimittajan numero' in txt(q, '#nnSim'), txt(q, '#nnSim'))
    q.fill('#nnSup', ''); q.fill('#nnName', 'Piilotettu koukku'); q.wait_for_timeout(350); check('B2 piilotettu merkitään', 'piilotettu hinnastossa' in txt(q, '#nnSim'), txt(q, '#nnSim'))
    q.fill('#nnName', 'Kiukaan asennusalusta'); q.wait_for_timeout(350); shot(q, 'samankaltaiset.png')
    n0 = n(q); btn(q, 'Käytä tätä').click(); q.wait_for_timeout(200)
    check('B2 Käytä tätä: ikkuna kiinni, koodi haussa, kohdistus määrään', not q.query_selector('.dialog') and q.input_value('#invSearch') == '5102' and q.evaluate("document.activeElement.getAttribute('aria-label')") == 'Laskettu määrä: Kiukaan asennusalusta Narvi' and not writes(q, n0))
    q.evaluate("(i) => { itemById(i).active = false; }", I('12')); q.evaluate("openInvNewItem('Kiukaan asennusalusta')")
    check('B2 käytöstä poistettua ei ehdoteta', not q.is_visible('#nnSim')); q.evaluate('closeModal()')
    q.evaluate("openInvNewItem('100x200 sahatavara')"); q.fill('#nnName', 'Kiukaan'); q.select_option('#nnCat', 'Pienrauta'); q.fill('#nnName', 'Rullasalpa'); q.wait_for_timeout(350)
    n0 = n(q); q.fill('#nnCost', ''); btn(q, 'Luo nimike').click(); q.wait_for_timeout(400)
    check('B2 ehdotus ei estä luontia', [x.get('rpc') for x in writes(q, n0)] == ['stock_create_item'], writes(q, n0))
    check('B2 ei JS-virheitä', not e, e); q.context.close()
    q, e = new(b, width=390); q.evaluate("openInvNewItem('Tiiviste 3x8mm')"); shot(q, 'm_samankaltaiset.png'); check('B2 mobiili: ei vaakavieritystä', noscroll(q)); q.context.close()

def t_kate(b):
    q, e = new(b)
    calls = lambda: [x['args'] for x in log(q) if x.get('rpc') == 'stock_create_item']
    def form(name, cost='', kate='', sup='', cat='Pienrauta'):
        q.evaluate("while (modalStack.length) closeModal()"); q.evaluate("openInvNewItem('')")
        q.fill('#nnName', name); q.select_option('#nnCat', cat); q.fill('#nnCost', cost); q.fill('#nnSup', sup); q.is_visible('#nnKate') and q.fill('#nnKate', kate)
    go = lambda: (btn(q, 'Luo nimike').click(), q.wait_for_timeout(300))
    form('Aaa', cost='10'); btn(q, 'Luo nimike').dblclick(); q.wait_for_timeout(300)
    check('B3 kate puuttuu: ei luoda (myös kaksoisklikkaus), varoitus', not calls() and 'Kate puuttuu. Myyntihinta jää nollaan' in txt(q, '#nnWarn'), (calls(), txt(q, '#nnWarn')))
    check('B3 fokus Lisää kate', q.evaluate("document.activeElement.textContent") == 'Lisää kate')
    shot(q, 'kate_varoitus.png')
    btn(q, 'Lisää kate').click(); check('B3 Lisää kate → kenttään', q.evaluate("document.activeElement.id") == 'nnKate' and not q.is_visible('#nnWarn') and not calls())
    go(); q.fill('#nnName', 'Aaa2'); check('B3 varoitus katoaa kun kenttää muutetaan', not q.is_visible('#nnWarn'))
    go(); btn(q, 'Luo ilman katetta').click(); q.wait_for_timeout(400)
    check('B3 Luo ilman katetta luo ilman p_kate_percent', len(calls()) == 1 and 'p_kate_percent' not in calls()[0], calls())
    form('Bbb', cost='10', kate='0'); go(); check('B3 kate 0 on vastaus', len(calls()) == 2 and calls()[1]['p_kate_percent'] == 0, calls())
    form('Ccc', sup='20'); go()
    check('B3 numero 20 toimittajan kentässä (ilman ostohintaa)', len(calls()) == 2 and 'Toimittajan tuotenumerossa lukee 20. Kuuluiko se kenttään Kate %?' in txt(q, '#nnWarn'), txt(q, '#nnWarn'))
    shot(q, 'kate_siirto.png')
    btn(q, 'Siirrä kenttään Kate %').click()
    check('B3 siirto: kenttään, tyhjennys, ei luoda', q.input_value('#nnKate') == '20' and q.input_value('#nnSup') == '' and len(calls()) == 2 and not q.is_visible('#nnWarn'))
    form('Ddd', cost='10', sup='12,5'); go(); btn(q, 'Siirrä kenttään Kate %').click()
    check('B3 siirron jälkeen esikatselu päivittyy', 'Myyntihinta 11,25' in txt(q, '#nnPrice'), txt(q, '#nnPrice'))
    form('Eee', sup='20'); go(); btn(q, 'Luo näin').click(); q.wait_for_timeout(400)
    check('B3 Luo näin luo toimittajan numerolla', len(calls()) == 3 and calls()[2]['p_supplier_code'] == '20', calls()[-1])
    form('Fff', cost='10', sup='1234'); go(); check('B3 pitkä numero ei ole kate → vain kate puuttuu', 'Kate puuttuu' in txt(q, '#nnWarn'))
    q.keyboard.press('Escape'); check('B3 Esc sulkee ikkunan', not q.query_selector('.dialog') and len(calls()) == 3)
    form('100x100', cost='300', cat='Hirret'); q.fill('#nnW', '100'); q.fill('#nnT', '100'); go(); q.wait_for_timeout(200)
    check('B3 nipulla ei kysytä', len(calls()) == 4, calls())
    check('B3 ei JS-virheitä', not e, e); q.context.close()
    q, e = new(b, width=390); q.evaluate("openInvNewItem('')"); q.fill('#nnName', 'Ggg'); q.select_option('#nnCat', 'Pienrauta'); q.fill('#nnCost', '10'); btn(q, 'Luo nimike').click()
    shot(q, 'm_kate_varoitus.png'); check('B3 mobiili: ei vaakavieritystä', noscroll(q)); q.context.close()

QTY = '#invResults [aria-label="Laskettu määrä: %s"]'
TN = 'Tiivistenauha 3x8mm 150 m/rll'
def search(q, t): q.fill('#invSearch', t); q.wait_for_timeout(100)
def t_unit(b):
    q, e = new(b); search(q, '5101')
    row = '#invResults .tr.cols-inv:not(.head)'
    check('B4 yksikkö näkyy, tyhjänä ei arvoriviä', q.inner_text(row + ' .invunit') == 'jm' and not q.is_visible(row + ' .invextra'))
    q.fill(QTY % TN, '11')
    t = txt(q, row + ' .invextra')
    check('B4 arvo: 11 jm × 0,19 € = 2,09 € + title', '11 jm × 0,19 € = 2,09 €' in t and q.get_attribute(row + ' .invval', 'title') == 'Arvo ostohinnalla, alv 0', t)
    check('B4 rullanappi', 'Laskitko rullia? 11 rullaa = 1 650 jm' in t, t)
    shot(q, 'yksikko.png'); n0 = n(q)
    q.locator(row).get_by_role('button', name='Laskitko rullia?').click()
    check('B4 nappi täyttää, ei tallenna', q.input_value(QTY % TN) == '1650' and not writes(q, n0) and '313,50 €' in txt(q, row + ' .invextra') and 'rullia' not in txt(q, row))
    q.fill(QTY % TN, '150'); check('B4 määrä ≥ rulla: ei nappia', 'rullia' not in txt(q, row))
    q.fill(QTY % TN, 'x'); check('B4 virheellinen määrä: ei riviä', not q.is_visible(row + ' .invextra'))
    search(q, '5102'); q.fill(QTY % 'Kiukaan asennusalusta Narvi', '3'); check('B4 ostohinta puuttuu', 'Ostohinta puuttuu hinnastosta' in txt(q, row + ' .invextra'))
    search(q, '5101'); q.fill(QTY % TN, '7'); n0 = n(q); q.press(QTY % TN, 'Enter'); q.wait_for_timeout(400)
    check('B4 Enter tallentaa kuten ennen', [(x.get('rpc'), x['args']['p_counted_qty']) for x in writes(q, n0)] == [('stock_count', 7)] and q.evaluate("document.activeElement.id") == 'invSearch')
    check('B4 ei JS-virheitä', not e, e); q.context.close()
    q, e = new(b, width=390); search(q, '5101'); q.fill(QTY % TN, '11'); q.locator(QTY % TN).scroll_into_view_if_needed(); shot(q, 'm_yksikko.png'); check('B4 mobiili: ei vaakavieritystä', noscroll(q)); q.context.close()

def t_loc(b):
    L1 = '11111111-1111-4111-8111-111111111111'
    mem = "localStorage.setItem('varasto_last_loc', '%s');" % L1
    q, e = new(b, pre=mem); search(q, '5101'); q.fill(QTY % TN, '200'); n0 = n(q); q.press(QTY % TN, 'Enter'); q.wait_for_timeout(150)
    d = txt(q, '.dialog')
    check('B5 muistista tullut paikka kysytään', 'Lasket paikkaan Hylly 1' in d and 'jäänyt muistiin aiemmasta kerrasta' in d and not writes(q, n0) and q.evaluate("document.activeElement.textContent") == 'Kyllä, tallenna', d)
    shot(q, 'paikka_vahvistus.png')
    q.keyboard.press('Escape'); q.wait_for_timeout(100); check('B5 Esc ei tallenna, määrä säilyy', not writes(q, n0) and q.input_value(QTY % TN) == '200')
    q.press(QTY % TN, 'Enter'); btn(q, 'Vaihda paikka').click(); q.wait_for_timeout(100)
    check('B5 Vaihda paikka: ei tallennusta, fokus valitsimeen', not writes(q, n0) and q.evaluate("document.activeElement.id") == 'invLoc' and q.input_value(QTY % TN) == '200')
    q.select_option('#invLoc', ''); q.wait_for_timeout(100)
    check('B5 määrä säilyy paikan vaihdon yli', q.input_value(QTY % TN) == '200')
    q.press(QTY % TN, 'Enter'); q.wait_for_timeout(300)
    check('B5 "ei paikkaa" ei kysytä', not q.query_selector('.dialog') and [x['args']['p_location_id'] for x in writes(q, n0)] == [None], writes(q, n0))
    q.context.close()
    q, e = new(b, pre=mem); search(q, '5101'); q.fill(QTY % TN, '200'); n0 = n(q); q.press(QTY % TN, 'Enter'); btn(q, 'Kyllä, tallenna').click(); q.wait_for_timeout(400)
    check('B5 Kyllä tallentaa saman määrän', [(x['args']['p_counted_qty'], x['args']['p_location_id']) for x in writes(q, n0)] == [(200, L1)], writes(q, n0))
    q.reload(); q.wait_for_timeout(500); q.evaluate("setTab('inv')"); search(q, '5101'); q.fill(QTY % TN, '201'); n0 = n(q); q.press(QTY % TN, 'Enter'); q.wait_for_timeout(300)
    check('B5 samana päivänä ei kysytä uudelleen', not q.query_selector('.dialog') and len(writes(q, n0)) == 1)
    q.evaluate("localStorage.setItem('varasto_loc_ok', JSON.stringify({ day: '2020-01-02', loc: '%s' }))" % L1); q.reload(); q.wait_for_timeout(500); q.evaluate("setTab('inv')")
    search(q, '5101'); q.fill(QTY % TN, '202'); q.press(QTY % TN, 'Enter'); q.wait_for_timeout(150); check('B5 eilinen vahvistus → kysytään', 'Lasket paikkaan' in txt(q, '.dialog'))
    q.context.close()
    q, e = new(b); q.select_option('#invLoc', L1); search(q, '5101'); q.fill(QTY % TN, '5'); n0 = n(q); q.press(QTY % TN, 'Enter'); q.wait_for_timeout(300)
    check('B5 valikosta valittu on vahvistus', not q.query_selector('.dialog') and len(writes(q, n0)) == 1); q.context.close()
    q, e = new(b, pre=mem)
    q.evaluate("() => { Storage.prototype.setItem = () => { throw new Error('quota'); }; }"); search(q, '5101'); q.fill(QTY % TN, '5'); q.press(QTY % TN, 'Enter'); btn(q, 'Kyllä, tallenna').click(); q.wait_for_timeout(400)
    search(q, '5101'); q.fill(QTY % TN, '6'); n0 = n(q); q.press(QTY % TN, 'Enter'); q.wait_for_timeout(300)
    check('B5 localStorage rikki: kysytään vain kerran latauksessa', not q.query_selector('.dialog') and len(writes(q, n0)) == 1 and not e, e); q.context.close()
    # Pituustavara: vahvistus ikkunan sisällä
    q, e = new(b, pre=mem); q.evaluate("openLengthCount(invEntries().find(x => x.kind === 'length_piece'))")
    q.fill('.dialog [aria-label="Laskettu, rivi 1"]', '8'); n0 = n(q); btn(q, 'Tallenna laskenta').click(); q.wait_for_timeout(150)
    check('B5 pituustavara: vahvistus samassa ikkunassa', q.locator('.dialog').count() == 1 and 'Lasket paikkaan Hylly 1' in txt(q, '.dialog') and not writes(q, n0) and q.input_value('.dialog [aria-label="Laskettu, rivi 1"]') == '8')
    shot(q, 'paikka_pituus.png')
    btn(q, 'Vaihda paikka').click(); q.wait_for_timeout(150)
    check('B5 pituus, Vaihda paikka: ei tallennusta, fokus valitsimeen', not q.query_selector('.dialog') and not writes(q, n0) and q.evaluate("document.activeElement.id") == 'invLoc')
    q.select_option('#invLoc', ''); q.evaluate("openLengthCount(invEntries().find(x => x.kind === 'length_piece'))")
    check('B5 pituus: määrät takaisin uudessa paikassa', q.input_value('.dialog [aria-label="Laskettu, rivi 1"]') == '8' and q.input_value('.dialog [aria-label="Pituus, rivi 1"]') == '2,5')
    q.context.close()
    q, e = new(b, pre=mem); q.evaluate("openLengthCount(invEntries().find(x => x.kind === 'length_piece'))")
    q.fill('.dialog [aria-label="Laskettu, rivi 1"]', '9'); n0 = n(q); btn(q, 'Tallenna laskenta').click(); btn(q, 'Kyllä, tallenna').click(); q.wait_for_timeout(500)
    check('B5 pituus: Kyllä tallentaa', [(x['args']['p_counted_qty'], x['args']['p_length_mm']) for x in writes(q, n0)] == [(9, 2500)] and not q.query_selector('.dialog'), writes(q, n0))
    check('B5 ei JS-virheitä', not e, e); q.context.close()
    q, e = new(b, width=390, pre=mem); search(q, '5101'); q.fill(QTY % TN, '5'); q.press(QTY % TN, 'Enter'); shot(q, 'm_paikka_vahvistus.png'); check('B5 mobiili: ei vaakavieritystä', noscroll(q)); q.context.close()

def t_toast(b):
    q, e = new(b, width=390)
    q.evaluate("showToast('Virhe: tee näin ja näin, niin pitkä ilmoitus rivittyy puhelimessa kahdelle riville', 'error')"); q.wait_for_timeout(6500)
    check('B6 virhe pysyy', q.is_visible('#toast .toast.error')); shot(q, 'm_ilmoitus.png')
    q.evaluate("showToast('toinen')"); check('B6 uusi ilmoitus korvaa virheen', q.query_selector('#toast .toast.error') is None)
    q.evaluate("showToast('virhe', 'error')"); q.click('[aria-label="Sulje ilmoitus"]'); check('B6 ✕ sulkee', q.query_selector('#toast .toast.error') is None)
    q.wait_for_timeout(3000); check('B6 muut katoavat 2,8 s', q.query_selector('#toast .toast') is None); q.context.close()

def t_uncounted(b):
    q, e = new(b)
    s = '#invUncounted'
    check('B7 lohko näkyy, kiinni', q.is_visible(s) and not q.eval_on_selector(s, 'e => e.open') and 'Ei vielä laskettu (2)' in txt(q, '#invUncSum'), txt(q, '#invUncSum'))
    q.click('#invUncSum'); t = txt(q, s)
    check('B7 lista: vain laskemattomat (ei nollarivillistä, piilotettua eikä saldollisia)', TN in t and 'Kiukaan' in t and 'Nollasaldo' not in t and 'Piilotettu koukku' not in t and 'Rullasalpa' not in t and 'puuttuvat varaston arvosta' in t, t)
    shot(q, 'laskematta.png'); n0 = n(q)
    q.locator('#invUncList .uncrow', has_text='Kiukaan').get_by_role('button', name='Ei ole varastossa').click()
    check('B7 Ei ole varastossa: piiloon, ei kirjausta', '(1)' in txt(q, '#invUncSum') and 'Kiukaan' not in txt(q, '#invUncList') and not writes(q, n0) and 'Näytä piilotetut (1)' in txt(q, s), txt(q, s))
    q.reload(); q.wait_for_timeout(500); q.evaluate("setTab('inv')"); q.wait_for_timeout(200); q.click('#invUncSum')
    check('B7 piilotus muistetaan selaimessa', '(1)' in txt(q, '#invUncSum'))
    q.get_by_role('button', name='Näytä piilotetut (1)').click(); q.locator('#invUncList .uncrow', has_text='Kiukaan').get_by_role('button', name='Palauta listaan').click()
    check('B7 palautus', '(2)' in txt(q, '#invUncSum'))
    q.locator('#invUncList .uncrow', has_text='Tiivistenauha').get_by_role('button', name='Laske').click(); q.wait_for_timeout(100)
    check('B7 Laske: haku + kohdistus', q.input_value('#invSearch') == '5101' and q.evaluate("document.activeElement.getAttribute('aria-label')") == 'Laskettu määrä: ' + TN)
    q.evaluate('window.__APPLY = true'); q.fill(QTY % TN, '300'); q.press(QTY % TN, 'Enter'); q.wait_for_timeout(500)
    check('B7 päivittyy tallennuksen jälkeen', '(1)' in txt(q, '#invUncSum'), txt(q, '#invUncSum'))
    search(q, '5102'); q.fill(QTY % 'Kiukaan asennusalusta Narvi', '0'); q.press(QTY % 'Kiukaan asennusalusta Narvi', 'Enter'); q.wait_for_timeout(500)
    check('B7 laskettu 0 (ei kirjausta kantaan) poistuu listalta', '(0)' in txt(q, '#invUncSum'), txt(q, s))
    q.reload(); q.wait_for_timeout(500); q.evaluate("setTab('inv')"); q.wait_for_timeout(200)
    check('B7 n = 0 → lohko piilossa (mock ei säilytä kirjausta: Tiivistenauha palaa, piilotettu pysyy)', 'Ei vielä laskettu (1)' in q.inner_text('#invUncSum'), q.inner_text('#invUncSum'))
    q.click('#invUncSum'); q.locator('#invUncList .uncrow', has_text='Tiivistenauha').get_by_role('button', name='Ei ole varastossa').click(); q.reload(); q.wait_for_timeout(500); q.evaluate("setTab('inv')"); q.wait_for_timeout(200)
    check('B7 kaikki käsitelty → lohko piilossa', not q.is_visible(s))
    check('B7 ei JS-virheitä', not e, e); q.context.close()
    q, e = new(b, pre="window.__FAIL = { 'stock_balances.select': 'error' };")
    check('B7 haku epäonnistuu → ei lohkoa, sivu toimii', not q.is_visible(s) and q.query_selector('#invHere .tr') is not None and not e, e); q.context.close()
    q, e = new(b, width=390); q.click('#invUncSum'); shot(q, 'm_laskematta.png'); check('B7 mobiili: ei vaakavieritystä', noscroll(q)); q.context.close()

with sync_playwright() as p:
    b = p.chromium.launch()
    for t in (t_retire, t_similar, t_kate, t_unit, t_loc, t_toast, t_uncounted):
        try: t(b)
        except Exception as ex: check(t.__name__ + ' loppuun asti', False, str(ex)[:600])
    b.close()
ok = sum(1 for _, c in results if c)
print(f'\n{ok}/{len(results)} OK')
sys.exit(0 if ok == len(results) else 1)
