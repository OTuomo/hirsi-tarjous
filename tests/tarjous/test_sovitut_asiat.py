# Sovitut asiat + Tilausvahvistus -kontrollit tarjous.html:ssä. Playwright + Mock (tests/tulosteet/mock_rest.py), ei oikeaa kantaa.
# Ajo repon juuresta: python3 tests/tarjous/test_sovitut_asiat.py
# Negatiivinen kontrolli: ORDERS_ROOT=<vanha orders-kansio> python3 tests/tarjous/test_sovitut_asiat.py  (pitää kaatua)
import os, sys, pathlib, time
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent; TUL = HERE.parent / 'tulosteet'; sys.path.insert(0, str(TUL))
from fixtures import *; from mock_rest import Mock
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders'); OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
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
def new(q=None, url=None, vp=(1280, 900), db=None, post_delay=0.0):
    ctx = b.new_context(viewport={'width': vp[0], 'height': vp[1]}); pg = ctx.new_page(); pg.errs = []; pg.dlg = []; pg.dlg_accept = True
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    def on_dlg(d): pg.dlg.append((d.type, d.message)); d.accept() if pg.dlg_accept else d.dismiss()
    pg.on('dialog', on_dlg)
    url = url or ('tarjous.html?id=' + (q[0] if isinstance(q, list) else q)['id'] if q else 'tarjous.html')
    qs = q if isinstance(q, list) else ([q] if q else [])
    m = Mock(ROOT, dict({'quotes': qs, 'customers': [CUST, CUST2]}, **(db or {}))); pg.mock = m
    orig = m.route
    def route(r):
        if post_delay and r.request.method == 'POST' and '/rest/v1/quotes' in r.request.url: time.sleep(post_delay)
        return orig(r)
    ctx.route('**/*', route); pg.add_init_script(INIT); pg._ctx = ctx
    pg.goto('http://t.local/orders/' + url); pg.wait_for_selector('#agreedBtn', timeout=5000, state='attached'); pg.wait_for_timeout(300)
    if q:   # sivu itse tallentaa avattaessa kerran (asiakkaan asetus → autosave, sama vanhassa koodissa): odotetaan se pois ja nollataan loki
        t = time.time()
        while time.time() - t < 3.5 and not pg.mock.writes('quotes'): pg.wait_for_timeout(50)
        pg.wait_for_timeout(300); pg.mock.log.clear()
    return pg
Qd = lambda **kw: quote(**kw)
AG = [{'h': 'Kuuluu', 'out': False, 'rows': ['A-rivi', 'B-rivi']}, {'h': 'Ei kuulu', 'out': True, 'rows': ['C-rivi']}]
W = lambda pg: pg.mock.writes('quotes')
def wait_w(pg, n, ms=4500):
    t = time.time()
    while time.time() - t < ms / 1000:
        if len(W(pg)) >= n: return True
        pg.wait_for_timeout(50)
    return False
def openm(pg): pg.click('#agreedBtn'); pg.wait_for_selector('#agreedModal.open')
RI = lambda g, r: f'#agreedGroups input[data-g="{g}"][data-r="{r}"]'
vals = lambda pg: pg.evaluate("() => [...document.querySelectorAll('#agreedGroups .ag-group')].map(g => ({h: g.querySelector('.ag-head input').value, out: g.querySelector('.ag-out input').checked, rows: [...g.querySelectorAll('.ag-rows input')].map(i => i.value)}))")
active = lambda pg: pg.evaluate("() => { const a = document.activeElement; return a && a.dataset ? [a.dataset.g, a.dataset.r, a.value] : null }")
btntxt = lambda pg: pg.inner_text('#agreedBtn')
save_txt = lambda pg: pg.inner_text('#saveStatus')
def last_agreed(pg): return W(pg)[-1]['b'].get('agreed_items', 'EI')
def setrows(pg, rows):  # täytä ryhmän 0 rivit
    pass

with sync_playwright() as p:
    b = p.chromium.launch()

    def t_basic():
        pg = new()
        check('nappi: oletusteksti ilman lukumäärää ja ilman korostusta', btntxt(pg) == '🤝 Sovitut asiat' and 'has-agreed' not in pg.get_attribute('#agreedBtn', 'class'), btntxt(pg))
        check('nappi sisäisen huomion vieressä', pg.evaluate("() => document.getElementById('agreedBtn').previousElementSibling.id === 'noteToggleBtn'"))
        openm(pg)
        check('modaali: otsikko ja ohjeteksti', pg.inner_text('#agreedModal h2') == 'Sovitut asiat' and 'Nämä voivat tulostua asiakkaalle. Omat muistiinpanot → 🔒 Sisäinen huomio.' in pg.inner_text('#agreedModal'))
        check('tyhjä lista: kaksi valmista ryhmää, kummassakin yksi tyhjä rivi', vals(pg) == [{'h': 'Toimitukseen kuuluu', 'out': False, 'rows': ['']}, {'h': 'Toimitukseen ei kuulu', 'out': True, 'rows': ['']}], vals(pg))
        check('modaalissa + Lisää otsikko, Sulje, + Lisää rivi, ↑↓✕', 'Lisää otsikko' in pg.inner_text('#agreedModal') and pg.inner_text('#agreedClose') == 'Sulje' and pg.locator('#agreedModal .ag-add', has_text='+ Lisää rivi').count() == 2 and pg.locator('#agreedModal .ag-btn').count() >= 10)
        pg.click('#agreedClose'); pg.wait_for_timeout(2400)
        check('avaus+sulku ei tallenna mitään (uusi tarjous)', W(pg) == [] and 'has-agreed' not in pg.get_attribute('#agreedBtn', 'class') and btntxt(pg) == '🤝 Sovitut asiat', W(pg))
        check('avaus+sulku: ei "Muokattu"-tilaa', save_txt(pg) == '')
        check('ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
        pg = new(Qd()); pg.wait_for_selector('.section-row')
        openm(pg); pg.click('#agreedClose'); pg.wait_for_timeout(2500)
        check('avaus+sulku (olemassa oleva tarjous): ei PATCHia', W(pg) == [], W(pg)); pg._ctx.close()
    run('perus', t_basic)

    def t_typing():
        pg = new(Qd()); openm(pg); pg.click(RI(0, 0)); pg.keyboard.type('Sauna 4x4 m')
        check('kirjoitus: kohdistus säilyy samassa kentässä ja arvo täsmää', active(pg) == ['0', '0', 'Sauna 4x4 m'], active(pg))
        check('nappi: (1) ja vihreä korostus', btntxt(pg) == '🤝 Sovitut asiat (1)' and 'has-agreed' in pg.get_attribute('#agreedBtn', 'class'), btntxt(pg))
        pg.wait_for_timeout(400); check('korostus eroaa sisäisestä huomiosta (vihreä)', pg.evaluate("() => getComputedStyle(document.getElementById('agreedBtn')).backgroundColor") == 'rgb(61, 186, 110)', pg.evaluate("() => getComputedStyle(document.getElementById('agreedBtn')).backgroundColor"))
        check('autosave PATCH 2 s debouncella', wait_w(pg, 1))
        w = W(pg)[-1]
        check('payload: agreed_items oikea JSON-taulukko, ei merkkijono', w['m'] == 'PATCH' and w['b']['agreed_items'] == [{'h': 'Toimitukseen kuuluu', 'out': False, 'rows': ['Sauna 4x4 m']}, {'h': 'Toimitukseen ei kuulu', 'out': True, 'rows': []}], w['b'].get('agreed_items'))
        check('payload: order_confirmed_on-avainta ei lähetetä', 'order_confirmed_on' not in w['b'], w['b'].keys())
        pg.fill(RI(0, 0), '   '); pg.wait_for_timeout(100)
        check('pelkkä tyhjä rivi ei kasvata lukumäärää', btntxt(pg) == '🤝 Sovitut asiat' and 'has-agreed' not in pg.get_attribute('#agreedBtn', 'class'), btntxt(pg))
        check('ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
        # tyhjennys → null
        pg = new(Qd(agreed_items=AG)); openm(pg)
        for g, r in ((0, 0), (0, 1), (1, 0)): pg.fill(RI(g, r), '')
        pg.fill('#agreedGroups .ag-head input >> nth=0', 'Toimitukseen kuuluu'); pg.fill('#agreedGroups .ag-head input >> nth=1', 'Toimitukseen ei kuulu')
        wait_w(pg, 1); check('kaikki rivit tyhjennetty + oletusotsikot → agreed_items null', last_agreed(pg) is None, last_agreed(pg)); pg._ctx.close()
        pg = new(Qd(agreed_items=AG)); openm(pg)
        for g, r in ((0, 0), (0, 1), (1, 0)): pg.fill(RI(g, r), '')
        pg.fill('#agreedGroups .ag-head input >> nth=0', 'Oma otsikko'); wait_w(pg, 1)
        check('omin käsin kirjoitettu otsikko säilyy vaikka rivejä ei ole', last_agreed(pg) == [{'h': 'Oma otsikko', 'out': False, 'rows': []}, {'h': 'Ei kuulu', 'out': True, 'rows': []}], last_agreed(pg)); pg._ctx.close()
    run('kirjoitus', t_typing)

    def t_enter_paste():
        pg = new(Qd()); openm(pg); pg.click(RI(0, 0)); pg.keyboard.type('eka'); pg.keyboard.press('Enter')
        check('Enter rivissä: uusi tyhjä rivi heti perään, kohdistus siihen', vals(pg)[0]['rows'] == ['eka', ''] and active(pg) == ['0', '1', ''], (vals(pg), active(pg)))
        pg.keyboard.type('toka'); pg.click(RI(0, 0)); pg.keyboard.press('Enter')
        check('Enter ensimmäisessä rivissä lisää rivin sen jälkeen (ei lopussa)', vals(pg)[0]['rows'] == ['eka', '', 'toka'] and active(pg)[:2] == ['0', '1'], vals(pg))
        pg.click(RI(1, 0)); pg.keyboard.press('Enter'); check('Enter pitkässä listassa toisessa ryhmässä', vals(pg)[1]['rows'] == ['', ''])
        pg.click('#agreedGroups .ag-head input >> nth=0'); pg.keyboard.press('Enter')
        check('Enter otsikossa: kohdistus ryhmän ensimmäiseen riviin', active(pg)[:2] == ['0', '0'], active(pg))
        pg.click(f'#agreedGroups .ag-group >> nth=0 >> .ag-btn.del >> nth=1') if False else None
        pg._ctx.close()
        pg = new(Qd(agreed_items=[{'h': 'Vain otsikko', 'out': False, 'rows': []}])); openm(pg)
        pg.click('#agreedGroups .ag-head input'); pg.keyboard.press('Enter')
        check('Enter otsikossa ilman rivejä luo rivin ja kohdistaa siihen', vals(pg)[0]['rows'] == [''] and active(pg)[:2] == ['0', '0'], (vals(pg), active(pg))); pg._ctx.close()
        pg = new(Qd()); openm(pg)
        PASTE = "(t) => { const e = document.querySelector('#agreedGroups input[data-g=\"0\"][data-r=\"0\"]'); const dt = new DataTransfer(); dt.setData('text', t); const ev = new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}); e.dispatchEvent(ev); return ev.defaultPrevented; }"
        pg.click(RI(0, 0))
        prevented = pg.evaluate(PASTE, "- eka rivi\n• toka rivi\n\n   kolmas  \r\n-neljäs ilman välilyöntiä\n")
        check('liitto monirivisenä: jaetaan riveiksi, "- " ja "• " poistettu, tyhjät pois', prevented and vals(pg)[0]['rows'] == ['eka rivi', 'toka rivi', 'kolmas', '-neljäs ilman välilyöntiä'], vals(pg))
        check('liiton jälkeen kohdistus viimeisellä liitetyllä rivillä ja lukumäärä 4', active(pg)[:2] == ['0', '3'] and btntxt(pg).endswith('(4)'), (active(pg), btntxt(pg)))
        prevented = pg.evaluate(PASTE.replace('[data-r=\\"0\\"]', '[data-r=\\"0\\"]'), 'yksi rivi')
        check('yksirivistä liittoa ei estetä (selaimen oma toiminta)', prevented is False)
        check('ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('enter+liitto', t_enter_paste)

    def t_move_del():
        pg = new(Qd(agreed_items=AG)); openm(pg)
        G0 = pg.locator('#agreedGroups .ag-group').nth(0); G1 = pg.locator('#agreedGroups .ag-group').nth(1)
        LN = lambda i: G0.locator('.ag-rows .ag-line').nth(i)
        LN(1).locator('.ag-btn', has_text='↑').click()
        check('rivi ↑', vals(pg)[0]['rows'] == ['B-rivi', 'A-rivi'], vals(pg))
        LN(0).locator('.ag-btn', has_text='↓').click()
        check('rivi ↓', vals(pg)[0]['rows'] == ['A-rivi', 'B-rivi'], vals(pg))
        G1.locator('.ag-head .ag-btn', has_text='↑').click()
        check('ryhmä ↑', [g['h'] for g in vals(pg)] == ['Ei kuulu', 'Kuuluu'], vals(pg))
        check('ensimmäisen ryhmän ↑ ja viimeisen ↓ pois käytöstä', pg.evaluate("() => { const g = document.querySelectorAll('#agreedGroups .ag-group'); const bt = (x, t) => [...x.querySelector('.ag-head').querySelectorAll('.ag-btn')].find(b => b.textContent === t); return bt(g[0], '↑').disabled && bt(g[g.length-1], '↓').disabled; }"))
        G0.locator('.ag-head .ag-btn', has_text='↓').click()
        check('ryhmä ↓', [g['h'] for g in vals(pg)] == ['Kuuluu', 'Ei kuulu'])
        wait_w(pg, 1); check('järjestys tallentuu', [g['h'] for g in last_agreed(pg)] == ['Kuuluu', 'Ei kuulu'] and last_agreed(pg)[0]['rows'] == ['A-rivi', 'B-rivi'], last_agreed(pg))
        n = len(pg.dlg); LN(0).locator('.ag-btn.del').click()
        check('rivin poisto ei kysy vahvistusta', len(pg.dlg) == n and vals(pg)[0]['rows'] == ['B-rivi'], (pg.dlg, vals(pg)))
        pg.dlg_accept = False; G0.locator('.ag-head .ag-btn.del').click()
        check('ryhmän poisto jossa rivejä: confirm, Peruuta jättää ryhmän', pg.dlg[-1][0] == 'confirm' and len(vals(pg)) == 2, pg.dlg)
        pg.dlg_accept = True; G0.locator('.ag-head .ag-btn.del').click()
        check('ryhmän poisto jossa rivejä: OK poistaa', [g['h'] for g in vals(pg)] == ['Ei kuulu'], vals(pg))
        LN(0).locator('.ag-btn.del').click()
        n = len(pg.dlg); G0.locator('.ag-head .ag-btn.del').click()
        check('tyhjän ryhmän poisto ei kysy vahvistusta', len(pg.dlg) == n and vals(pg) == [], (pg.dlg, vals(pg)))
        pg.click('#agreedAddGroup'); pg.keyboard.type('Uusi otsikko')
        check('+ Lisää otsikko luo ryhmän, kohdistus otsikkoon', vals(pg) == [{'h': 'Uusi otsikko', 'out': False, 'rows': ['']}], vals(pg))
        pg.locator('#agreedGroups .ag-add').click(); pg.keyboard.type('x')
        check('+ Lisää rivi lisää rivin ja kohdistaa siihen', vals(pg)[0]['rows'] == ['', 'x'], vals(pg))
        pg.locator('#agreedGroups .ag-out input').check(); wait_w(pg, 2)
        check('"Ei kuulu toimitukseen" -valinta tallentuu', last_agreed(pg)[0]['out'] is True, last_agreed(pg))
        check('ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('siirrot+poistot', t_move_del)

    def t_close():
        pg = new(Qd(agreed_items=AG)); openm(pg)
        pg.mouse.move(5, 5); box = pg.locator('#agreedModal .ag-help').bounding_box()
        pg.mouse.move(box['x'] + 10, box['y'] + 5); pg.mouse.down(); pg.mouse.move(4, 4, steps=5); pg.mouse.up()
        check('veto modaalin sisältä taustalle ei sulje modaalia', pg.evaluate("() => document.getElementById('agreedModal').classList.contains('open')"))
        pg.mouse.click(4, 4); check('klikkaus taustalle sulkee', not pg.evaluate("() => document.getElementById('agreedModal').classList.contains('open')"))
        openm(pg); pg.keyboard.press('Escape'); check('Esc sulkee', not pg.evaluate("() => document.getElementById('agreedModal').classList.contains('open')"))
        openm(pg); pg.click(RI(0, 0)); pg.keyboard.type('lisä'); pg.click('#agreedClose'); pg.wait_for_timeout(700)
        check('sulkeminen tallentaa heti (ei 2 s odotusta)', len(W(pg)) == 1 and 'lisä' in str(W(pg)[0]['b']['agreed_items']), W(pg))
        pg.wait_for_timeout(2300); check('sulkemisen jälkeen ei toista tallennusta', len(W(pg)) == 1, len(W(pg)))
        openm(pg); pg.click(RI(0, 0)); pg.keyboard.type('Esc'); pg.keyboard.press('Escape'); pg.wait_for_timeout(600)
        check('Esc-sulkeminen tallentaa myös heti', len(W(pg)) == 2, len(W(pg))); pg._ctx.close()
    run('sulkeminen', t_close)

    def t_load():
        pg = new(Qd(agreed_items=AG)); 
        check('lataus: lukumäärä napissa (3 riviä) ja korostus', btntxt(pg) == '🤝 Sovitut asiat (3)' and 'has-agreed' in pg.get_attribute('#agreedBtn', 'class'), btntxt(pg))
        openm(pg); check('lataus: modaali näyttää tallennetun datan', vals(pg) == [{'h': 'Kuuluu', 'out': False, 'rows': ['A-rivi', 'B-rivi']}, {'h': 'Ei kuulu', 'out': True, 'rows': ['C-rivi']}], vals(pg)); pg._ctx.close()
        for bad in ('merkkijono', {'h': 'a'}, [None, 5, {'h': 3, 'rows': 'x'}, {'h': 'ok', 'rows': [1, None, 'riviOK']}, {'rows': ['y']}]):
            pg = new(Qd(agreed_items=bad), url='tarjous.html?id=q1'); n = btntxt(pg)
            openm(pg); v = vals(pg)
            check(f'viallinen data {str(bad)[:25]!r}: ei kaadu, näyttää kelvolliset', not pg.errs and (n.endswith('(2)') if isinstance(bad, list) else n == '🤝 Sovitut asiat'), (pg.errs, n, v)); pg._ctx.close()
    # tarjous.html?id= avaa tallennetun
    def t_load2():
        pg = new(Qd(agreed_items=AG), url='tarjous.html?id=q1'); pg.wait_for_selector('.section-row')
        check('?id=: lukumäärä napissa', btntxt(pg) == '🤝 Sovitut asiat (3)', btntxt(pg))
        openm(pg); check('?id=: modaali näyttää datan', vals(pg)[0]['rows'] == ['A-rivi', 'B-rivi'] and vals(pg)[1]['out'] is True)
        pg.click('#agreedClose'); pg.wait_for_timeout(2400); check('?id=: avaus+sulku ei tallenna', W(pg) == [], W(pg)); pg._ctx.close()
    run('lataus', t_load); run('lataus2', t_load2)

    ORD = dict(status='ORDERED', order_confirmed_on='2026-12-10')
    def t_status_date():
        pg = new(Qd(status='QUOTED'))
        check('Tilaus vahvistettu -rivi piilossa tilassa Tarjottu', not pg.is_visible('#orderConfirmBar'))
        pg.select_option('#statusSelect', 'ORDERED'); pg.wait_for_timeout(400)
        w = W(pg)
        check('status → Tilattu: PATCH ilman order_confirmed_on-avainta', len(w) == 1 and set(w[0]['b']) == {'status', 'status_changed_at'} and w[0]['b']['status'] == 'ORDERED', w)
        check('status → Tilattu: kantaan asettama päivä näkyy kentässä (PATCH-vastauksesta)', pg.input_value('#orderConfirmedOn') == '2026-12-17', pg.input_value('#orderConfirmedOn'))
        check('Tilattu: vahvistusrivi, kenttä ja kaksi painiketta näkyvät oikeilla teksteillä', pg.is_visible('#orderConfirmBar') and 'Tilaus vahvistettu' in pg.inner_text('#orderConfirmBar') and pg.inner_text('#btnConfirmCustomer') == '🖨 Tilausvahvistus (asiakkaalle)' and pg.inner_text('#btnConfirmOwn') == '🖨 Tilausvahvistus (oma)')
        pg.fill('#quoteRef', 'muistiinpano'); wait_w(pg, 2)
        check('myöhempi autosave ei lähetä order_confirmed_on:ia', len(W(pg)) >= 2 and 'order_confirmed_on' not in W(pg)[-1]['b'] and W(pg)[-1]['b']['agreed_items'] is None, W(pg)[-1]['b'].keys())
        pg.select_option('#statusSelect', 'COMPLETED'); check('Valmis: vahvistusrivi näkyy', pg.is_visible('#orderConfirmBar'))
        pg.select_option('#statusSelect', 'ARCHIVED'); check('Arkisto: vahvistusrivi piilossa', not pg.is_visible('#orderConfirmBar'))
        check('ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
        # uusi, tallentamaton tarjous
        pg = new(); pg.select_option('#statusSelect', 'ORDERED'); wait_w(pg, 1); pg.wait_for_timeout(300)
        w = W(pg)
        check('uusi tarjous → Tilattu: POST ilman order_confirmed_on-avainta ja päivä näkyy kentässä', w[0]['m'] == 'POST' and 'order_confirmed_on' not in w[0]['b'] and w[0]['b']['status'] == 'ORDERED' and pg.input_value('#orderConfirmedOn') == '2026-12-17', (w, pg.input_value('#orderConfirmedOn'))); pg._ctx.close()
        # lataus
        pg = new(Qd(**ORD)); check('lataus: päivä kentässä ja rivi näkyvissä', pg.input_value('#orderConfirmedOn') == '2026-12-10' and pg.is_visible('#orderConfirmBar')); pg._ctx.close()
        pg = new(Qd(status='ORDERED', order_confirmed_on=None)); check('vanha tilaus (päivä null): kenttä tyhjä, ei virhettä', pg.input_value('#orderConfirmedOn') == '' and not pg.errs); pg._ctx.close()
    run('status+päivä', t_status_date)

    def t_manual_date():
        pg = new(Qd(**ORD)); pg.fill('#orderConfirmedOn', '2026-12-12'); wait_w(pg, 1)
        check('käsin muutettu päivä lähtee kantaan', W(pg)[-1]['b'].get('order_confirmed_on') == '2026-12-12', W(pg)[-1]['b'].get('order_confirmed_on', 'EI AVAINTA'))
        pg.wait_for_timeout(300); pg.fill('#quoteRef', 'a'); wait_w(pg, 2)
        check('onnistuneen tallennuksen jälkeen dirty nollattu: seuraava tallennus ei lähetä päivää', 'order_confirmed_on' not in W(pg)[-1]['b'], W(pg)[-1]['b'].keys())
        check('kenttään jää tallennettu päivä', pg.input_value('#orderConfirmedOn') == '2026-12-12')
        pg.fill('#orderConfirmedOn', ''); wait_w(pg, 3)
        check('käsin tyhjennetty kenttä lähettää null', 'order_confirmed_on' in W(pg)[-1]['b'] and W(pg)[-1]['b']['order_confirmed_on'] is None, W(pg)[-1]['b'].get('order_confirmed_on', 'EI AVAINTA'))
        pg._ctx.close()
        pg = new(Qd(**ORD)); pg.mock.fail = (500, {'message': 'x'}); pg.fill('#orderConfirmedOn', '2026-12-13'); wait_w(pg, 1); pg.wait_for_timeout(400)
        check('epäonnistunut tallennus ei nollaa dirty-lippua', pg.evaluate('orderConfirmedDirty') is True and pg.input_value('#orderConfirmedOn') == '2026-12-13')
        pg.mock.fail = None; pg.fill('#quoteRef', 'b'); wait_w(pg, 2)
        check('seuraava onnistunut tallennus lähettää päivän', W(pg)[-1]['b'].get('order_confirmed_on') == '2026-12-13', W(pg)[-1]['b'].get('order_confirmed_on', 'EI AVAINTA')); pg._ctx.close()
        # kenttä muuttuu tallennuksen aikana → dirty säilyy
        pg = new(Qd(**ORD), post_delay=0); pg.fill('#orderConfirmedOn', '2026-12-14')
        pg.evaluate("() => { clearTimeout(_autoSaveTimer); window.__p = saveDraft(); document.getElementById('orderConfirmedOn').value = '2026-12-15'; document.getElementById('orderConfirmedOn').dispatchEvent(new Event('change', {bubbles: true})); return 1; }")
        pg.wait_for_timeout(600)
        check('päivä muuttui tallennuksen aikana: dirty ja uusi arvo säilyvät, vastaus ei ylikirjoita', pg.evaluate('orderConfirmedDirty') is True and pg.input_value('#orderConfirmedOn') == '2026-12-15', (pg.evaluate('orderConfirmedDirty'), pg.input_value('#orderConfirmedOn'))); pg._ctx.close()
    run('päiväkenttä', t_manual_date)

    def t_save_robust():
        pg = new(Qd()); pg.mock.fail = (400, {'code': '23514', 'message': 'x'}); pg.fill('#quoteRef', 'x'); pg.wait_for_timeout(2600)
        st = save_txt(pg)
        check('epäonnistunut tallennus: "Virhe tallennuksessa", ei "✓ Tallennettu"', st == 'Virhe tallennuksessa', st)
        pg.mock.fail = None; pg.fill('#quoteRef', 'xy'); wait_w(pg, 2); pg.wait_for_timeout(200); check('onnistunut tallennus: ✓ Tallennettu', save_txt(pg) == '✓ Tallennettu', save_txt(pg)); pg._ctx.close()
        pg = new(Qd(agreed_items=AG)); pg.evaluate("() => { window.__r = null; }")
        r = pg.evaluate("async () => { const ok1 = await saveDraft(); return ok1; }"); check('saveDraft palauttaa true onnistuessaan', r is True)
        pg.mock.db['quotes'] = []; r = pg.evaluate("async () => await saveDraft()"); check('saveDraft palauttaa false kun PATCH palauttaa tyhjän taulukon', r is False and save_txt(pg) == 'Virhe tallennuksessa', (r, save_txt(pg)))
        pg._ctx.close()
        # mallitila: ilmoitus ei katoa epäonnistuneesta tallennuksesta
        T1 = Qd(id='t1', is_template=True, template_name='Mallisauna', status='DRAFT', quote_number=None, customer_id=None)
        pg = new(T1, url='tarjous.html?id=t1'); pg.fill('#quoteRef', 'muutos'); pg.wait_for_timeout(200)
        check('mallitila: tallentamattomien muutosten ilmoitus näkyy', pg.is_visible('#tplUnsavedNotice'))
        pg.mock.fail = (500, {'message': 'x'}); pg.click('#saveDraftBtn'); pg.wait_for_timeout(500)
        check('mallitila: epäonnistunut tallennus ei poista ilmoitusta', pg.is_visible('#tplUnsavedNotice') and save_txt(pg) == 'Virhe tallennuksessa', save_txt(pg))
        pg.mock.fail = None; pg.click('#saveDraftBtn'); pg.wait_for_timeout(500)
        check('mallitila: onnistunut tallennus poistaa ilmoituksen; agreed_items null', not pg.is_visible('#tplUnsavedNotice') and W(pg)[-1]['b']['agreed_items'] is None, W(pg)[-1]['b'].get('agreed_items', 'EI')); pg._ctx.close()
    run('tallennuksen kestävyys', t_save_robust)

    def t_single_flight():
        for fail in (False, True):
            pg = new(post_delay=0.4)
            if fail: pg.mock.fail = (500, {'message': 'x'})
            openm(pg)
            pg.evaluate("() => { const i = document.querySelector('#agreedGroups input[data-g=\"0\"][data-r=\"0\"]'); for (const c of 'abc') { i.value += c; i.dispatchEvent(new Event('input', {bubbles: true})); } }")
            if not fail:
                wait_w(pg, 3, 6000); pg.wait_for_timeout(500); w = W(pg); posts = [x for x in w if x['m'] == 'POST']
                check('uusi tarjous, 3 nopeaa muutosta: täsmälleen yksi POST', len(posts) == 1, [x['m'] for x in w])
                check('muut tallennukset ovat PATCH-kutsuja luotuun riviin, data rakennettu odotuksen jälkeen', all(x['m'] == 'PATCH' and x['q'] == 'id=eq.new1' for x in w[1:]) and w[-1]['b']['agreed_items'][0]['rows'] == ['abc'], [(x['m'], x['q']) for x in w])
                check('kannassa vain yksi tarjous', len(pg.mock.db['quotes']) == 1)
                check('statusteksti lopuksi ✓ Tallennettu', save_txt(pg) == '✓ Tallennettu', save_txt(pg))
            else:
                pg.wait_for_timeout(2500)
                check('epäonnistunut luonti: POSTeja ei koskaan rinnakkain (max 1 käynnissä)', pg.evaluate('window.__maxPost') == 1 and save_txt(pg) == 'Virhe tallennuksessa', (pg.evaluate('window.__maxPost'), save_txt(pg)))
                pg.mock.fail = None; n0 = len(W(pg)); pg.evaluate("() => { const i = document.querySelector('#agreedGroups input[data-g=\"0\"][data-r=\"0\"]'); i.value += 'd'; i.dispatchEvent(new Event('input', {bubbles: true})); }")
                wait_w(pg, n0 + 1); pg.wait_for_timeout(500)
                check('luonti onnistuu kun virhe on ohi', len(pg.mock.db['quotes']) == 1 and pg.mock.db['quotes'][0]['agreed_items'][0]['rows'] == ['abcd'], pg.mock.db['quotes'])
            check('ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('single-flight', t_single_flight)

    def t_print_confirm():
        pg = new(Qd(**ORD))
        pg.dlg_accept = False; pg.click('#btnConfirmCustomer'); pg.wait_for_timeout(300)
        check('ei sovittuja asioita: confirm-kysymys tarkalla tekstillä', pg.dlg and pg.dlg[0] == ('confirm', 'Sovittuja asioita ei ole kirjattu. Tulostetaanko tilausvahvistus silti?'), pg.dlg)
        check('Peruuta: ei ikkunaa, ei tallennusta', pg.evaluate('window.__opens') == [] and W(pg) == [], pg.evaluate('window.__opens'))
        pg.dlg_accept = True; pg.click('#btnConfirmCustomer'); pg.wait_for_timeout(600)
        o = pg.evaluate('window.__opens')
        check('OK: ikkuna avataan heti tyhjänä, sitten tallennus, sitten ohjaus osoitteeseen', o and o[0] == {'via': 'open', 'url': ''} and o[-1] == {'via': 'loc', 'url': 'print_quote.html?id=q1&doc=tilaus'} and len(W(pg)) == 1, o)
        pg.evaluate('window.__opens = []'); pg.click('#btnConfirmOwn'); pg.wait_for_timeout(600)
        o = pg.evaluate('window.__opens'); check('oma kappale: &oma=1', o and o[-1] == {'via': 'loc', 'url': 'print_quote.html?id=q1&doc=tilaus&oma=1'}, o); pg._ctx.close()
        pg = new(Qd(agreed_items=AG, **ORD)); pg.click('#btnConfirmCustomer'); pg.wait_for_timeout(600)
        check('sovittuja asioita on: ei confirm-kysymystä, tulostus etenee', pg.dlg == [] and pg.evaluate('window.__opens')[-1]['url'] == 'print_quote.html?id=q1&doc=tilaus')
        pg.evaluate('window.__opens = []'); pg.fill('#agreedModal input >> nth=0', '') if False else None
        pg.evaluate("() => { document.getElementById('quoteRef').value = 'tuore'; document.getElementById('quoteRef').dispatchEvent(new Event('input', {bubbles: true})); }")
        pg.click('#btnConfirmOwn'); pg.wait_for_timeout(600)
        check('tulostus tallentaa tuoreen lomakkeen (ei odota debouncea)', W(pg)[-1]['b']['notes'] == 'tuore', W(pg)[-1]['b']['notes']); pg._ctx.close()
        pg = new(Qd(agreed_items=AG, **ORD)); pg.mock.fail = (500, {'message': 'x'}); pg.click('#btnConfirmCustomer'); pg.wait_for_timeout(700)
        o = pg.evaluate('window.__opens')
        check('tallennus epäonnistuu: ikkuna suljetaan, ei ohjausta tulostukseen', {'via': 'close'} in o and not any(x['via'] == 'loc' for x in o), o)
        check('tallennus epäonnistuu: alert kertoo ettei tulostettu', pg.dlg and pg.dlg[-1][0] == 'alert' and 'tallennus epäonnistui' in pg.dlg[-1][1], pg.dlg); pg._ctx.close()
        # Määrät asiakkaan versiossa (Tuomo 18.12.): rasti oletuksena päällä, ei tallennu, vain asiakkaan versioon.
        pg = new(Qd(agreed_items=AG, **ORD))
        check('määrärasti näkyy vahvistusrivillä, oletuksena päällä', pg.is_visible('#confirmShowQty') and pg.is_checked('#confirmShowQty') and 'Näytä määrät asiakkaan versiossa' in pg.inner_text('#orderConfirmBar'))
        n0 = len(W(pg)); pg.click('#confirmShowQty'); pg.wait_for_timeout(2500)
        check('rastin vaihto ei tallenna mitään', len(W(pg)) == n0 and not pg.is_checked('#confirmShowQty'), W(pg)[n0:])
        pg.evaluate('window.__opens = []'); pg.click('#btnConfirmCustomer'); pg.wait_for_timeout(600)
        o = pg.evaluate('window.__opens'); check('rasti pois: asiakkaan osoitteeseen &qty=0', o and o[-1] == {'via': 'loc', 'url': 'print_quote.html?id=q1&doc=tilaus&qty=0'}, o)
        check('rasti ei kulje tallennukseen', all('qty' not in k and 'show' not in k.lower() for k in W(pg)[-1]['b']), list(W(pg)[-1]['b']))
        pg.evaluate('window.__opens = []'); pg.click('#btnConfirmOwn'); pg.wait_for_timeout(600)
        o = pg.evaluate('window.__opens'); check('rasti pois: oma kappale ilman qty-parametria', o and o[-1] == {'via': 'loc', 'url': 'print_quote.html?id=q1&doc=tilaus&oma=1'}, o)
        pg.click('#confirmShowQty'); pg.evaluate('window.__opens = []'); pg.click('#btnConfirmCustomer'); pg.wait_for_timeout(600)
        o = pg.evaluate('window.__opens'); check('rasti takaisin: ei qty-parametria', o and o[-1]['url'] == 'print_quote.html?id=q1&doc=tilaus', o); pg._ctx.close()
        pg = new(Qd(agreed_items=AG, **ORD)); check('uusi avaus: rasti taas päällä (ei tallennu)', pg.is_checked('#confirmShowQty')); pg._ctx.close()
        T1 = Qd(id='t1', is_template=True, template_name='Mallisauna', status='ORDERED', quote_number=None)
        pg = new(T1, url='tarjous.html?id=t1')
        check('mallitila: Sovitut asiat -nappi ja vahvistusrivi piilossa', not pg.is_visible('#agreedBtn') and not pg.is_visible('#orderConfirmBar')); pg._ctx.close()
    run('vahvistuksen tulostus', t_print_confirm)

    def t_print_offer():
        URL = 'print_quote.html?id=q1&prices=1&tpl=0'
        pg = new(Qd()); pg.click('#btnPrintQuote'); pg.wait_for_timeout(300)
        check('ei sovittuja asioita: tulostus kuten ennen (sama URL, ei kysymystä, ei tallennusta)', pg.evaluate('window.__opens') == [{'via': 'open', 'url': URL}] and not pg.query_selector('.modal-overlay.open') and W(pg) == [], pg.evaluate('window.__opens')); pg._ctx.close()
        pg = new(Qd(agreed_items=AG)); pg.click('#btnPrintQuote'); pg.wait_for_selector('.modal-overlay.open')
        m = pg.inner_text('.modal-overlay.open')
        check('sovitut asiat: kysymys Laitetaanko sovitut asiat mukaan? + Kyllä/Ei/Peruuta', 'Laitetaanko sovitut asiat mukaan?' in m and all(x in m for x in ('Kyllä', 'Ei', 'Peruuta')) and 'undefined' not in m, m)
        pg.click('.modal-overlay.open [data-choice="fresh"]'); pg.wait_for_timeout(300)
        check('Ei: entinen URL, ei tallennusta', pg.evaluate('window.__opens') == [{'via': 'open', 'url': URL}] and W(pg) == [] and not pg.query_selector('.modal-overlay.open'), pg.evaluate('window.__opens'))
        pg.evaluate('window.__opens = []'); pg.click('#btnPrintQuote'); pg.wait_for_selector('.modal-overlay.open'); pg.click('.modal-overlay.open [data-choice=""]'); pg.wait_for_timeout(300)
        check('Peruuta: ei tapahdu mitään', pg.evaluate('window.__opens') == [] and W(pg) == [])
        pg.click('#btnPrintQuote'); pg.wait_for_selector('.modal-overlay.open'); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        check('Esc: ei tapahdu mitään, modaali sulkeutuu', pg.evaluate('window.__opens') == [] and not pg.query_selector('.modal-overlay.open'))
        pg.click('#btnPrintQuote'); pg.wait_for_selector('.modal-overlay.open'); pg.click('.modal-overlay.open [data-choice="keep"]'); pg.wait_for_timeout(700)
        o = pg.evaluate('window.__opens')
        check('Kyllä: ikkuna heti, tallennus, ohjaus samaan URLiin + &sovitut=1', o[0] == {'via': 'open', 'url': ''} and o[-1] == {'via': 'loc', 'url': URL + '&sovitut=1'} and len(W(pg)) == 1, o)
        pg.mock.fail = (500, {'message': 'x'}); pg.evaluate('window.__opens = []'); pg.click('#btnPrintQuote'); pg.wait_for_selector('.modal-overlay.open'); pg.click('.modal-overlay.open [data-choice="keep"]'); pg.wait_for_timeout(700)
        o = pg.evaluate('window.__opens'); check('Kyllä + tallennusvirhe: ikkuna suljetaan, ei tulosteta', {'via': 'close'} in o and not any(x['via'] == 'loc' for x in o), o)
        check('ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('tarjouksen tulostus', t_print_offer)

    def t_copy():
        pg = new(Qd(agreed_items=AG)); pg.click('#btnCopyQuote'); pg.wait_for_selector('.modal-overlay.open')
        cb = pg.locator('.modal-overlay.open input[type=checkbox]')
        check('kopiointi: valintaruutu "Kopioi myös sovitut asiat", oletuksena pois', cb.count() == 1 and not cb.is_checked() and 'Kopioi myös sovitut asiat' in pg.inner_text('.modal-overlay.open'))
        pg.click('.modal-overlay.open [data-choice="keep"]'); pg.wait_for_timeout(200)
        check('kopiointi ilman valintaa: ei &sovitut=1', pg.evaluate('window.__opens') == [{'via': 'open', 'url': 'tarjous.html?copy=q1&keepPrices=1'}], pg.evaluate('window.__opens'))
        pg.evaluate('window.__opens = []'); pg.click('#btnCopyQuote'); pg.wait_for_selector('.modal-overlay.open'); pg.check('.modal-overlay.open input[type=checkbox]'); pg.click('.modal-overlay.open [data-choice="fresh"]'); pg.wait_for_timeout(200)
        check('kopiointi valinnalla: &sovitut=1', pg.evaluate('window.__opens') == [{'via': 'open', 'url': 'tarjous.html?copy=q1&keepPrices=0&sovitut=1'}], pg.evaluate('window.__opens'))
        pg.evaluate('window.__opens = []'); pg.click('#btnCopyQuote'); pg.wait_for_selector('.modal-overlay.open'); pg.check('.modal-overlay.open input[type=checkbox]'); pg.click('.modal-overlay.open [data-choice=""]'); pg.wait_for_timeout(200)
        check('kopiointi Peruuta: ei mitään', pg.evaluate('window.__opens') == []); pg._ctx.close()
        pg = new(Qd()); pg.click('#btnCopyQuote'); pg.wait_for_selector('.modal-overlay.open')
        check('kopiointi ilman sovittuja asioita: ei valintaruutua', pg.locator('.modal-overlay.open input[type=checkbox]').count() == 0)
        pg.click('.modal-overlay.open [data-choice="keep"]'); pg.wait_for_timeout(200)
        check('kopiointi ilman sovittuja: URL kuten ennen', pg.evaluate('window.__opens') == [{'via': 'open', 'url': 'tarjous.html?copy=q1&keepPrices=1'}]); pg._ctx.close()
        SRC = Qd(agreed_items=AG, **ORD)
        pg = new(SRC, url='tarjous.html?copy=q1&keepPrices=1&sovitut=1'); pg.wait_for_timeout(500)
        check('kopio &sovitut=1: sovitut asiat mukana, vahvistuspäivää ei kopioida', btntxt(pg).endswith('(3)') and pg.input_value('#orderConfirmedOn') == '' and pg.evaluate('currentQuoteId') is None, (btntxt(pg), pg.input_value('#orderConfirmedOn')))
        pg.wait_for_timeout(2300); check('kopiointi ei luo riviä kantaan ennen muokkausta', W(pg) == [], W(pg))
        pg.fill('#quoteRef', 'uusi'); wait_w(pg, 1)
        w = W(pg)[0]; check('muokkauksen jälkeen POST sisältää sovitut asiat, ei vahvistuspäivää', w['m'] == 'POST' and w['b']['agreed_items'] == AG and 'order_confirmed_on' not in w['b'], w['b'].get('agreed_items')); pg._ctx.close()
        pg = new(SRC, url='tarjous.html?copy=q1&keepPrices=1'); pg.wait_for_timeout(500)
        check('kopio ilman parametria: sovittujen lista tyhjä', btntxt(pg) == '🤝 Sovitut asiat', btntxt(pg))
        pg.fill('#quoteRef', 'uusi'); wait_w(pg, 1); check('kopio ilman parametria: POST agreed_items null', W(pg)[0]['b']['agreed_items'] is None, W(pg)[0]['b']['agreed_items']); pg._ctx.close()
    run('kopiointi', t_copy)

    def t_template():
        pg = new(Qd(agreed_items=AG, **ORD)); pg.click('#btnSaveAsTemplate'); pg.fill('#tplSaveName', 'Testimalli'); pg.fill('#tplSavePrice', '10000')
        pg.click('#tplSaveModal button:has-text("Tallenna malliksi")'); pg.wait_for_timeout(600)
        posts = [x for x in W(pg) if x['m'] == 'POST']
        check('malliksi tallennus: agreed_items ja order_confirmed_on null, is_template true', len(posts) == 1 and posts[0]['b']['agreed_items'] is None and posts[0]['b'].get('order_confirmed_on', 'EI') is None and posts[0]['b']['is_template'] is True, posts[0]['b'] if posts else W(pg))
        check('malliksi tallennus: alkuperäinen tarjous ennallaan', btntxt(pg).endswith('(3)') and pg.input_value('#orderConfirmedOn') == '2026-12-10'); pg._ctx.close()
        TPL = Qd(id='tpl1', is_template=True, template_name='Pohja', status='DRAFT', quote_number=None, customer_id=None, sections_json=json.dumps([{'id': 1, 'name': 'Pohjaosio', 'active': True, 'rows': [row(1, 'Pohjarivi', 2, 'kpl', 5)]}]))
        pg = new([Qd(agreed_items=AG), TPL], url='tarjous.html?id=q1'); pg.wait_for_selector('.section-row')
        pg.select_option('#rowTemplateSelect', 'tpl1'); pg.wait_for_selector('.modal-overlay.open')
        check('applyTemplate: askKeepPrices ilman valintaruutua ja tyhjiä vihjeitä', pg.locator('.modal-overlay.open input[type=checkbox]').count() == 0 and 'undefined' not in pg.inner_text('.modal-overlay.open'))
        pg.click('.modal-overlay.open [data-choice="keep"]'); pg.wait_for_timeout(500)
        check('applyTemplate ei koske sovittuihin asioihin', btntxt(pg).endswith('(3)') and pg.evaluate('agreedItems.length') == 2 and 'Pohjarivi' in pg.inner_text('#sectionsContainer') or pg.evaluate("document.querySelector('#sectionsContainer').innerHTML.includes('Pohjarivi')"), btntxt(pg)); pg._ctx.close()
    run('malli', t_template)

    def t_evil():
        EV = ['<img src=x onerror=window.__pwn=1>', '"><b>lihava</b> & "q"', "'; alert(1); //"]
        pg = new(Qd()); openm(pg)
        pg.fill('#agreedGroups .ag-head input >> nth=0', EV[0]); pg.fill(RI(0, 0), EV[1]); pg.fill(RI(1, 0), EV[2]); wait_w(pg, 1)
        pg.click('#agreedClose'); openm(pg)
        check('HTML-tyyppinen teksti: ei injektoituja elementtejä modaalissa', pg.evaluate("() => document.querySelectorAll('#agreedModal img, #agreedModal b').length") == 0 and pg.evaluate('window.__pwn === undefined'))
        check('HTML-tyyppinen teksti: arvot tallessa sellaisenaan', vals(pg)[0]['h'] == EV[0] and vals(pg)[0]['rows'] == [EV[1]] and vals(pg)[1]['rows'] == [EV[2]], vals(pg))
        check('HTML-tyyppinen teksti: payload sellaisenaan', last_agreed(pg)[0]['rows'] == [EV[1]], last_agreed(pg)); pg._ctx.close()
        pg = new(Qd(agreed_items=[{'h': EV[0], 'out': False, 'rows': [EV[1], EV[0]]}])); openm(pg)
        check('ladattu HTML-tyyppinen data: turvallinen', pg.evaluate("() => document.querySelectorAll('#agreedModal img, #agreedModal b').length") == 0 and pg.evaluate('window.__pwn === undefined') and vals(pg)[0]['rows'][0] == EV[1] and not pg.errs, pg.errs); pg._ctx.close()
    run('escape', t_evil)

    def t_mobile():
        many = [{'h': f'Ryhmä {g} jolla on kohtalaisen pitkä otsikko teksti', 'out': g % 2 == 0, 'rows': [f'Rivi {g}.{r} ' + 'pitkä teksti ' * 6 for r in range(5)]} for g in range(6)]
        pg = new(Qd(agreed_items=many), vp=(390, 800)); base_dw = pg.evaluate('document.documentElement.scrollWidth'); openm(pg); pg.wait_for_timeout(200)
        r = pg.evaluate("() => { const m = document.querySelector('#agreedModal .modal').getBoundingClientRect(); const mm = document.querySelector('#agreedModal .modal'); return {l: m.left, r: m.right, h: m.height, sw: mm.scrollWidth, cw: mm.clientWidth, dw: document.documentElement.scrollWidth, ih: innerHeight}; }")
        check('mobiili 390 px: modaali mahtuu näytön leveyteen', r['l'] >= 0 and r['r'] <= 390 and r['sw'] <= r['cw'] + 1 and r['dw'] <= base_dw, (r, base_dw))
        check('mobiili: modaali ei ylitä näytön korkeutta ja vierittyy', r['h'] <= r['ih'] and pg.evaluate("() => { const m = document.querySelector('#agreedModal .modal'); return m.scrollHeight > m.clientHeight; }"), r)
        check('mobiili: napit (↑↓✕) näkyvät rivin oikealla puolella', pg.evaluate("() => { const l = document.querySelector('.ag-rows .ag-line'); const b = l.querySelector('.ag-btn.del').getBoundingClientRect(); return b.right <= 390 && b.left > 100; }"))
        pg.screenshot(path=str(OUT / 'sovitut_modaali_mobiili.png')); pg._ctx.close()
        pg = new(Qd(agreed_items=AG)); openm(pg); pg.screenshot(path=str(OUT / 'sovitut_modaali_tyopoyta.png'))
        check('työpöytä: modaali mahtuu ruutuun', pg.evaluate("() => { const m = document.querySelector('#agreedModal .modal').getBoundingClientRect(); return m.top >= 0 && m.bottom <= innerHeight && m.right <= innerWidth; }"))
        pg._ctx.close()
        pg = new(Qd(agreed_items=AG, **ORD)); pg.screenshot(path=str(OUT / 'tarjous_tilattu_tyopoyta.png'), full_page=True)
        pg.locator('#orderConfirmBar').screenshot(path=str(OUT / 'vahvistusrivi_tyopoyta.png')); pg._ctx.close()
        pg = new(Qd(agreed_items=AG, **ORD), vp=(390, 800)); bw = pg.evaluate('document.documentElement.scrollWidth')
        pg.locator('#orderConfirmBar').screenshot(path=str(OUT / 'vahvistusrivi_mobiili.png'))
        check('mobiili: vahvistusrivi (määrärasti + napit) mahtuu 390 px leveyteen', pg.evaluate("() => [...document.querySelectorAll('#orderConfirmBar > *')].every(e => e.getBoundingClientRect().right <= 391)"), bw); pg._ctx.close()   # sivun scrollWidth 544 johtuu yläpalkista (vanha, ei tämän muutoksen)
    run('mobiili', t_mobile)
    b.close()
print(f'\n{sum(res)}/{len(res)} OK'); sys.exit(0 if all(res) else 1)
