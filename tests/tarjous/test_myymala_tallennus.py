# myymala.html: tallennusvirheet näkyviin, ei tuplarivejä uuden ostoksen luonnissa, tallennus ennen kuittia ja pakkauslistaa,
# mallin tallennusvirhe näkyviin (myös tarjous.html). Playwright + Mock (tests/tulosteet/mock_rest.py), ei oikeaa kantaa.
# Ajo repon juuresta: python3 tests/tarjous/test_myymala_tallennus.py
# Negatiivinen kontrolli: ORDERS_ROOT=<vanha orders-kansio> python3 tests/tarjous/test_myymala_tallennus.py  (pitää kaatua)
import os, sys, pathlib, time
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent; TUL = HERE.parent / 'tulosteet'; sys.path.insert(0, str(TUL))
from fixtures import *; from mock_rest import Mock
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders')
res = []
def check(n, c, info=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else '\n    ' + str(info)[:900]))
def run(name, fn):
    try: fn()
    except Exception as e: check(name + ' (poikkeus)', False, repr(e)[:600])

INIT = """
window.__opens = [];
window.open = (u, t) => { const w = { url: u, closed: false, close() { w.closed = true; window.__opens.push({via: 'close'}); } };
  Object.defineProperty(w, 'location', { value: { set href(v) { window.__opens.push({via: 'loc', url: v}); } } });
  window.__opens.push({via: 'open', url: u}); return w; };
window.__inflight = 0; window.__maxPost = 0; const _f = window.fetch;
window.fetch = async function (u, o) { const post = o && o.method === 'POST' && String(u).includes('/rest/v1/quotes');
  if (post) { window.__inflight++; window.__maxPost = Math.max(window.__maxPost, window.__inflight); }
  try { return await _f.apply(this, arguments); } finally { if (post) window.__inflight--; } };
"""
b = None
MY = lambda **kw: quote(**dict(dict(sale_type='myymala', status='COMPLETED', valid_until=None, delivery_week=None, footer_text=None), **kw))
def new(q=None, page='myymala.html', post_delay=0.0):
    ctx = b.new_context(viewport={'width': 1280, 'height': 900}); pg = ctx.new_page(); pg.errs = []; pg.dlg = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    def on_dlg(d): pg.dlg.append((d.type, d.message)); d.accept()
    pg.on('dialog', on_dlg)
    m = Mock(ROOT, {'quotes': [q] if q else [], 'customers': [CUST, CUST2]}); pg.mock = m
    orig = m.route
    def route(r):
        if post_delay and r.request.method == 'POST' and '/rest/v1/quotes' in r.request.url: time.sleep(post_delay)
        return orig(r)
    ctx.route('**/*', route); pg.add_init_script(INIT); pg._ctx = ctx
    pg.goto('http://t.local/orders/' + page + (f"?id={q['id']}" if q else '')); pg.wait_for_selector('#saveStatus', state='attached', timeout=5000); pg.wait_for_timeout(400)
    if q:   # sivu voi tallentaa avattaessa (asiakkaan asetus → autosave): odotetaan pois ja nollataan loki
        t = time.time()
        while time.time() - t < 3.5 and not m.writes('quotes'): pg.wait_for_timeout(50)
        pg.wait_for_timeout(300); m.log.clear()
    return pg
W = lambda pg: pg.mock.writes('quotes')
st = lambda pg: pg.inner_text('#saveStatus')
def wait_w(pg, n, ms=4500):
    t = time.time()
    while time.time() - t < ms / 1000:
        if len(W(pg)) >= n: return True
        pg.wait_for_timeout(50)
    return False
def kuitti(pg):   # 29.12.2026: testiaineistossa on hinnaton rivi → myymala kysyy ensin, vastataan "Tulosta silti"
    pg.click('#printQuoteBtn'); pg.wait_for_timeout(100)
    if pg.locator('.modal-overlay.open >> text=Tulosta silti').count(): pg.click('.modal-overlay.open >> text=Tulosta silti')
def type_ref(pg, txt):   # nopeat näppäilyt Huomio-kenttään (oninput=autoSave)
    pg.evaluate("t => { const i = document.getElementById('quoteRef'); for (const c of t) { i.value += c; i.dispatchEvent(new Event('input', {bubbles: true})); } }", txt)

with sync_playwright() as p:
    b = p.chromium.launch()

    def t_status():
        pg = new(MY()); pg.mock.fail = (400, {'code': '23502', 'message': 'null value in column "price"'})
        type_ref(pg, 'x'); pg.wait_for_timeout(2700)
        check('epäonnistunut tallennus: "Virhe tallennuksessa", ei "✓ Tallennettu"', st(pg) == 'Virhe tallennuksessa', st(pg))
        pg.mock.fail = None; type_ref(pg, 'y'); wait_w(pg, 2); pg.wait_for_timeout(200)
        check('virheen jälkeen onnistunut tallennus: ✓ Tallennettu ja uusi teksti kannassa', st(pg) == '✓ Tallennettu' and pg.mock.db['quotes'][0]['notes'].endswith('xy'), (st(pg), pg.mock.db['quotes'][0].get('notes')))
        r = pg.evaluate('async () => await saveDraft()'); check('saveDraft palauttaa true onnistuessaan', r is True, r)
        pg.mock.db['quotes'] = []; r = pg.evaluate('async () => await saveDraft()')
        check('tyhjä vastaus (RLS esti rivin): false ja "Virhe tallennuksessa"', r is False and st(pg) == 'Virhe tallennuksessa', (r, st(pg)))
        check('ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('tallennuksen tila', t_status)

    def t_single_flight():
        pg = new(post_delay=0.4); type_ref(pg, 'abc'); wait_w(pg, 3, 6000); pg.wait_for_timeout(2600)
        w = W(pg); posts = [x for x in w if x['m'] == 'POST']
        check('uusi ostos, 3 nopeaa näppäilyä: täsmälleen yksi POST', len(posts) == 1, [x['m'] for x in w])
        check('POSTit eivät koskaan rinnakkain', pg.evaluate('window.__maxPost') == 1, pg.evaluate('window.__maxPost'))
        check('muut tallennukset PATCH luotuun riviin, viimeisin teksti mukana', all(x['m'] == 'PATCH' and x['q'] == 'id=eq.new1' for x in w[1:]) and pg.mock.db['quotes'][0]['notes'] == 'abc', [(x['m'], x['q']) for x in w])
        check('kannassa vain yksi ostos, sale_type myymala', len(pg.mock.db['quotes']) == 1 and pg.mock.db['quotes'][0]['sale_type'] == 'myymala', pg.mock.db['quotes'])
        check('lopuksi ✓ Tallennettu tai tyhjä', st(pg) in ('✓ Tallennettu', ''), st(pg))
        check('ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
        pg = new(post_delay=0.3); pg.mock.fail = (500, {'message': 'x'}); type_ref(pg, 'ab'); pg.wait_for_timeout(1500)
        check('epäonnistunut luonti: virhe näkyy, POSTit eivät rinnakkain, kantaan ei riviä', st(pg) == 'Virhe tallennuksessa' and pg.evaluate('window.__maxPost') == 1 and pg.mock.db['quotes'] == [], (st(pg), pg.evaluate('window.__maxPost')))
        pg.mock.fail = None; type_ref(pg, 'c'); wait_w(pg, 3, 4000); pg.wait_for_timeout(2600)
        check('luonti onnistuu virheen jälkeen, yksi rivi', len(pg.mock.db['quotes']) == 1 and pg.mock.db['quotes'][0]['notes'] == 'abc', pg.mock.db['quotes'])
        pg._ctx.close()
    run('single-flight', t_single_flight)

    def t_print():
        pg = new(MY()); type_ref(pg, 'tuore'); kuitti(pg); pg.wait_for_timeout(700)
        o = pg.evaluate('window.__opens')
        check('kuitti: ikkuna auki heti, tallennus, sitten ohjaus', o and o[0] == {'via': 'open', 'url': ''} and o[-1] == {'via': 'loc', 'url': 'print_quote.html?id=q1&prices=1&tpl=0'}, o)
        check('kuitti: alle 2 s vanha muutos tallentui ennen tulostusta', W(pg) and W(pg)[-1]['b']['notes'].endswith('tuore') and pg.mock.db['quotes'][0]['notes'].endswith('tuore'), [x['b'].get('notes') for x in W(pg)])
        n0 = len(W(pg)); pg.wait_for_timeout(2500)
        check('kuitti: debounce peruttu (ei ylimääräistä tallennusta perään)', len(W(pg)) == n0, len(W(pg)) - n0)
        pg.evaluate('window.__opens = []'); pg.mock.fail = (500, {'message': 'x'}); kuitti(pg); pg.wait_for_timeout(700)
        o = pg.evaluate('window.__opens')
        check('kuitti, tallennus epäonnistuu: ikkuna suljetaan, ei tulostusta', {'via': 'close'} in o and not any(x['via'] == 'loc' for x in o), o)
        check('kuitti, tallennus epäonnistuu: alert', pg.dlg and pg.dlg[-1] == ('alert', 'Ei tulostettu, koska tallennus epäonnistui.'), pg.dlg)
        pg.mock.fail = None; pg.evaluate('window.__opens = []'); pg.click('#btnPakkauslista'); pg.wait_for_timeout(700)
        o = pg.evaluate('window.__opens'); check('pakkauslista: tallennus ja ohjaus', o and o[-1] == {'via': 'loc', 'url': 'pakkauslista.html?id=q1'}, o)
        pg.evaluate('window.__opens = []'); pg.mock.fail = (500, {'message': 'x'}); pg.click('#btnPakkauslista'); pg.wait_for_timeout(700)
        o = pg.evaluate('window.__opens')
        check('pakkauslista, tallennus epäonnistuu: ikkuna suljetaan + alert', {'via': 'close'} in o and not any(x['via'] == 'loc' for x in o) and pg.dlg[-1] == ('alert', 'Pakkauslistaa ei avattu, koska tallennus epäonnistui.'), (o, pg.dlg))
        check('ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
        pg = new(); pg.click('#printQuoteBtn'); pg.wait_for_timeout(300)
        check('tallentamaton uusi ostos: "Tallenna ostos ensin", ei ikkunaa', pg.dlg and pg.dlg[-1] == ('alert', 'Tallenna ostos ensin.') and pg.evaluate('window.__opens') == [], (pg.dlg, pg.evaluate('window.__opens'))); pg._ctx.close()
    run('tulostus ja pakkauslista', t_print)

    def t_template():
        for page, q in (('myymala.html', MY()), ('tarjous.html', quote())):
            pg = new(q, page=page)
            pg.evaluate('saveAsTemplate()'); pg.fill('#tplSaveName', 'Testimalli'); pg.fill('#tplSavePrice', '100')
            pg.mock.fail = (500, {'message': 'x'}); pg.evaluate('confirmSaveAsTemplate()'); pg.wait_for_timeout(500)
            check(f'{page}: mallin tallennus epäonnistuu → "Mallin tallennus epäonnistui.", modaali auki', pg.dlg and pg.dlg[-1] == ('alert', 'Mallin tallennus epäonnistui.') and pg.is_visible('#tplSaveModal'), pg.dlg)
            pg.mock.fail = None; pg.evaluate('confirmSaveAsTemplate()'); pg.wait_for_timeout(500)
            check(f'{page}: onnistuu → ilmoitus ja malli kannassa', pg.dlg[-1][1].startswith('Tallennettu malliksi: "Testimalli"') and any(x.get('is_template') and x.get('template_name') == 'Testimalli' for x in pg.mock.db['quotes']), pg.dlg[-1])
            check(f'{page}: ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('mallin tallennus', t_template)

    b.close()
print(f'\n{sum(res)}/{len(res)} OK'); sys.exit(0 if all(res) else 1)
